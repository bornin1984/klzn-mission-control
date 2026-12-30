"""Exercise the published files with Chromium's real HTTP cache enabled."""
import csv
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from playwright.sync_api import sync_playwright

from tools import build_site


class CachedFiles(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "max-age=600")
        super().end_headers()

    def log_message(self, *args):
        pass


class Publication(unittest.TestCase):
    def test_member_readings_in_build(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp) / "_site"
            build_site.build(site, "a" * 40)
            readings = json.loads((site / "data/member-stats.json").read_text())
            self.assertFalse((site / "members").exists())
            self.assertFalse((site / "screenshots").exists())
            root = build_site.ROOT
            players = json.loads((root / "data/players.json").read_text())
            expected = {}
            for path in sorted((root / "members/captures").glob("*.csv")):
                meta = json.loads((root / "members/identities" / (path.stem + ".json")).read_text())
                with path.open(newline="", encoding="utf-8") as source:
                    for row in csv.DictReader(source):
                        pid = meta["playerIds"][row["Commander"]]
                        expected[players["merged"].get(pid, pid)] = {
                            "observedOn": meta["observedOn"], "power": row["Power"], "hqLevel": row["HQ Level"]}
            self.assertEqual(readings, expected)

    def test_unversioned_script_blocks_build(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / "index.html").write_text("<script src=local.js></script>")
            with self.assertRaisesRegex(ValueError, "Unversioned"):
                build_site.version_scripts(site, "a" * 40)

    def test_rankings_load_with_old_script_cached(self):
        with TemporaryDirectory() as tmp, sync_playwright() as pw:
            site = Path(tmp) / "_site"
            revision = "a" * 40
            build_site.build(site, revision)
            with ThreadingHTTPServer(("127.0.0.1", 0), partial(CachedFiles, directory=site)) as server:
                Thread(target=server.serve_forever, daemon=True).start()
                try:
                    self.check_pages(pw, site, f"http://127.0.0.1:{server.server_port}", revision)
                finally:
                    server.shutdown()

    def check_pages(self, pw, site, base, revision):
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(8000)
        # Cache a module that predates the roster comparison method.
        module = site / "shared/alliance-duel.js"
        current = module.read_text()
        older = current.replace("allianceRosterChangesForWeek,", "")
        self.assertNotEqual(current, older)
        module.write_text(older)
        (site / "old.html").write_text("""<script type="module">
            import * as duel from './shared/alliance-duel.js';
            window.loaded = !!duel.allianceDuelHistory;
        </script>""")
        page.goto(base + "/old.html")
        self.assertTrue(page.evaluate("window.loaded"))
        module.write_text(current)
        # Routing via Playwright would disable the cache. Observe requests only.
        for path, selector in (("/rankings/", "#rows tr"), ("/rankings/commander/?id=P033", "#dayRecord"),
                               ("/trains/", "tbody tr")):
            scripts = []
            def observe(request):
                if request.resource_type == "script" and request.url.startswith(base):
                    scripts.append(request.url)
            page.on("request", observe)
            page.goto(base + path, wait_until="domcontentloaded")
            page.locator(selector).first.wait_for()
            self.assertTrue(scripts)
            for url in scripts:
                self.assertTrue(url.endswith("?v=" + revision), url)
            page.remove_listener("request", observe)
        history = json.loads((site / "data/alliance-roles.json").read_text())
        roster = history.pop("latestMembers", None)
        if max(history) == "2026-12-21":
            self.assertEqual(history["2026-12-21"]["P085"], "R3")
            self.assertEqual(roster["observedOn"], "2026-12-30")
            self.assertEqual(len(roster["roles"]), 96)
            page.goto(base + "/rankings/#all-time")
            page.locator("#rows .alliance-role").first.wait_for()
            displayed = page.locator("#rows .cm:has(.alliance-role)").evaluate_all("""cells => Object.fromEntries(
                cells.map(cell => [new URL(cell.querySelector('a').href).searchParams.get('id'),
                                   cell.querySelector('.alliance-role').dataset.role]))""")
            self.assertEqual(displayed, roster["roles"])
            page.goto(base + "/rankings/commander/?id=P085")
            self.assertEqual(page.locator(".alliance-role").first.get_attribute("data-role"), "R1")
        browser.close()
