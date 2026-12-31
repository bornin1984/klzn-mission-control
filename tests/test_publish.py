"""Exercise the published files with Chromium's real HTTP cache enabled."""
import csv
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import json
import re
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
    def test_latest_attributes_are_independent_of_import_order(self):
        from tools.commander_attributes import CommanderAttributes
        captures = [
            ("2027-01-03T10:00:00-05:00", {"P003": {"allianceRole": "R3", "kills": 10694}}),
            ("2027-01-03T15:30:00+00:00", {"P085": {"allianceRole": "R1", "power": "51.1M", "hqLevel": "28"}}),
            ("2027-01-04T09:00:00-05:00", {"P085": {"allianceRole": "R1", "power": "", "hqLevel": "29"}}),
        ]
        for order in (captures, reversed(captures)):
            index = CommanderAttributes({"P003": "P085"})
            for when, rows in order:
                index.observe("2026-12-28", when, rows)
            values = index.get_latest_commander_attributes("P003")
            self.assertEqual(values["allianceRole"].value, "R1")
            self.assertEqual(values["power"].value, "51.1M")
            self.assertEqual(values["power"].observed_at, captures[1][0])
            self.assertEqual(values["hqLevel"].value, "29")
            self.assertEqual(values["kills"].value, 10694)
            self.assertEqual(values["kills"].observed_at, captures[0][0])
            index.observe("2026-12-28", "2027-01-05T10:00:00-05:00",
                          {"P085": {"allianceRole": "R2", "kills": 10700}})
            self.assertEqual(index.get_latest_commander_attributes("P085")["allianceRole"].value, "R2")
            with self.assertRaises(ValueError):
                index.observe("2026-12-28", "2027-01-05T15:00:00+00:00", {"P085": {"allianceRole": "R4"}})

    def test_member_readings_in_build(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp) / "_site"
            build_site.build(site, "a" * 40)
            readings = json.loads((site / "data/member-stats.json").read_text())
            self.assertFalse((site / "members").exists())
            self.assertFalse((site / "screenshots").exists())
            root = build_site.ROOT
            players = json.loads((root / "data/players.json").read_text())
            self.assertFalse((site / "kills").exists())
            expected = {}
            for path in sorted((root / "members/captures").glob("*.csv")):
                meta = json.loads((root / "members/identities" / (path.stem + ".json")).read_text())
                day = meta.get("observedOn")
                if not day:
                    day = datetime.fromisoformat(meta["observedAt"]).astimezone(ZoneInfo("America/New_York")).date().isoformat()
                with path.open(newline="", encoding="utf-8") as source:
                    for row in csv.DictReader(source):
                        pid = meta["playerIds"][row["Commander"]]
                        for key, col in [("power", "Power"), ("hqLevel", "HQ Level")]:
                            if row[col]:
                                expected.setdefault(players["merged"].get(pid, pid), {})[key] = (row[col], day)
            kills = {}
            for path in sorted((root / "kills/captures").glob("*.csv")):
                with (root / "kills/identities" / path.name).open() as f:
                    ids = {int(r["Rank"]): r["Player ID"] for r in csv.DictReader(f)}
                with path.open(encoding="utf-8") as f:
                    for row in csv.DictReader(f):
                        pid = ids[int(row["Rank"])]
                        kills[players["merged"].get(pid, pid)] = int(row["Kills"])
            joined = {}
            for path in sorted((root / "joined/captures").glob("*.csv")):
                meta = json.loads((root / "joined/identities" / (path.stem + ".json")).read_text())
                with path.open(newline="", encoding="utf-8") as source:
                    days = {meta["playerIds"][r["Commander"]]: (int(r["Joined Days Ago"]), "screenshot")
                            for r in csv.DictReader(source)}
                days.update({pid: (value, "manual") for pid, value in meta["manualDaysAgo"].items()})
                for pid, (value, source) in days.items():
                    joined[players["merged"].get(pid, pid)] = {
                        "daysAgo": value, "observedOn": path.stem, "source": source,
                        "approximateJoinDate": (date.fromisoformat(path.stem) - timedelta(days=value)).isoformat()}
            for pid, entry in json.loads((root / "joined/manual.json").read_text()).items():
                pid = players["merged"].get(pid, pid)
                day, value = entry["asOf"], entry["daysAgo"]
                if pid not in joined or joined[pid]["observedOn"] < day:
                    joined[pid] = {"daysAgo": value, "observedOn": day, "source": "manual",
                                   "approximateJoinDate": (date.fromisoformat(day) - timedelta(days=value)).isoformat()}
            estimates = json.loads((root / "joined/estimates.json").read_text())
            for pid, estimate in estimates.items():
                day, value = estimate["asOf"], estimate["daysAgo"]
                joined.setdefault(players["merged"].get(pid, pid), {
                    "daysAgo": value, "observedOn": day, "source": "estimate",
                    "approximateJoinDate": (date.fromisoformat(day) - timedelta(days=value)).isoformat()})
            self.assertEqual({pid: data["joined"] for pid, data in readings.items() if "joined" in data}, joined)
            self.assertEqual(set(readings), set(expected) | set(kills) | set(joined))
            self.assertEqual({pid: data["kills"]["total"] for pid, data in readings.items() if "kills" in data}, kills)
            for pid, fields in expected.items():
                stats = readings[pid]
                self.assertFalse(set(stats) - {"power", "hqLevel", "observedOn", "dates", "kills", "joined"})
                for key, (value, day) in fields.items():
                    self.assertEqual(stats[key], value)
                    self.assertEqual(stats.get("dates", {}).get(key, stats["observedOn"]), day)

    def test_later_kills_or_members_and_historical_badge(self):
        from unittest.mock import patch
        with TemporaryDirectory() as tmp, patch.object(build_site, "ROOT", Path(tmp)):
            root = Path(tmp)
            def put(name, content):
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(content if isinstance(content, str) else json.dumps(content))
            put("data/players.json", {"merged": {}})
            history = {"2026-12-28": {"P085": "R3", "P099": "R5"}}
            put("data/alliance-roles.json", history)
            put("kills/captures/2026-12-28.csv", "Rank,Commander,Kills\n1,Other,20000\n02,Consider1234,10694\n")
            put("kills/identities/2026-12-28.csv", "Rank,Player ID\n1,P099\n2,P085\n")
            put("members/captures/2026-12-28.csv", "Commander,Power,HQ Level\nConsider1234,51.1M,28\nJay,99.9M,30\n")
            put("members/identities/2026-12-28.json", {"observedAt": "2027-01-04T02:00:00Z", "memberCount": 2,
                                                     "playerIds": {"Consider1234": "P085", "Jay": "P015"}})
            put("members/roles/2026-12-28.json", {"P085": "R1", "P015": "R5"})
            for hour, expected in [(20, {"P085": "R1", "P015": "R5"}), (22, history["2026-12-28"])]:
                put("kills/observations/2026-12-28.json", {"observedAt": f"2027-01-03T{hour}:00:00-05:00"})
                site = root / str(hour)
                put(f"{hour}/data/alliance-roles.json", history)
                build_site.publish_attributes(site)
                badges = json.loads((site / "data/alliance-roles.json").read_text())
                self.assertEqual(badges.pop("latestMembers"), {"roles": expected, "observedOn": "2027-01-03"})
                self.assertEqual(badges, history)
                stats = json.loads((site / "data/member-stats.json").read_text())
                self.assertEqual(stats["P085"]["kills"], {"total": 10694, "observedOn": "2027-01-03"})
                attrs = build_site.load_attributes(root).get_latest_commander_attributes("P085")
                self.assertEqual(attrs["kills"].value, 10694)
                self.assertEqual(attrs["power"].value, "51.1M")

            put("members/roles/2026-12-28.json", {"P085": "R7", "P015": "R5"})
            with self.assertRaisesRegex(ValueError, "roles"):
                build_site.load_attributes(root)

    def test_joined_days_latest_reading_without_changing_roster(self):
        from tools.commander_attributes import CommanderAttributes, calculate_approximate_join_date
        captures = [("2026-12-31T14:00:00-05:00", {"P003": 400}, {"P033": 500}),
                    ("2027-01-31T23:30:00-05:00", {"P085": 3}, {})]
        for order in (captures, captures[::-1]):
            index = CommanderAttributes({"P003": "P085"})
            index.observe("2026-12-21", "2026-12-30", {"P085": {"allianceRole": "R1"}})
            for when, captured, manual in order:
                index.observe_joined_days(when, captured, manual)
            attributes = index.get_latest_commander_attributes("P003")
            reading = attributes["joinedDaysAgo"]
            self.assertEqual((reading.value, reading.observed_on, reading.source), (3, "2027-01-31", "screenshot"))
            self.assertEqual(calculate_approximate_join_date(reading), "2027-01-28")
            self.assertEqual(attributes["allianceRole"].value, "R1")
            manual = index.get_latest_commander_attributes("P033")["joinedDaysAgo"]
            self.assertEqual((manual.value, manual.source), (500, "manual"))
            self.assertEqual(calculate_approximate_join_date(manual), "2025-08-18")
            self.assertEqual(index.roster, {"P085"})
            self.assertEqual(index.roster_date, "2026-12-30")
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            index.observe_joined_days("2027-02-01T04:30:00Z", {"P085": 4}, {})

    def test_joined_days_in_published_data(self):
        """Build a copy of the site before and after a joined capture is added."""
        import shutil
        from unittest.mock import patch
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            shutil.copytree(build_site.ROOT, root, ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "screenshots", "joined", "_site"))
            with patch.object(build_site, "ROOT", root):
                build_site.build(Path(tmp) / "before", "a" * 40)
                for folder in ("captures", "identities"):
                    (root / "joined" / folder).mkdir(parents=True)
                (root / "joined/captures/2026-12-31.csv").write_text("Commander,Joined Days Ago\nConsider1234,0\n")
                (root / "joined/identities/2026-12-31.json").write_text(json.dumps({
                    "observedAt": "2026-12-31T14:00:00-05:00", "memberCount": 3,
                    "playerIds": {"Consider1234": "P085"}, "manualDaysAgo": {"P033": 500}, "unavailable": ["P015"]}))
                (root / "joined/manual.json").write_text(json.dumps({
                    "P085": {"asOf": "2026-12-31", "daysAgo": 20},
                    "P003": {"asOf": "2026-12-31", "daysAgo": 258}}))
                (root / "joined/estimates.json").write_text(json.dumps({
                    "P033": {"asOf": "2027-01-01", "daysAgo": 263},
                    "P085": {"asOf": "2027-01-01", "daysAgo": 100}}))
                build_site.build(Path(tmp) / "after", "a" * 40)
            before, after = (json.loads((Path(tmp) / name / "ai/alliance.json").read_text())
                             for name in ("before", "after"))
            self.assertNotIn("joined", json.loads((Path(tmp) / "before/data/member-stats.json").read_text())["P085"])
            stats = json.loads((Path(tmp) / "after/data/member-stats.json").read_text())
            self.assertEqual(stats["P085"]["joined"], {"daysAgo": 0, "observedOn": "2026-12-31",
                                                       "source": "screenshot", "approximateJoinDate": "2026-12-31"})
            self.assertEqual(stats["P033"]["joined"], {"daysAgo": 500, "observedOn": "2026-12-31",
                                                       "source": "manual", "approximateJoinDate": "2025-08-18"})
            self.assertNotIn("joined", stats["P015"])
            self.assertFalse((Path(tmp) / "after/joined").exists())
            fields = ("joinedDaysAgo", "joinedAsOf", "joinedSource", "approximateJoinDate")
            people = {r["id"]: r for r in after["tables"]["commanders"]}
            self.assertEqual([people["P085"][f] for f in fields], [0, "2026-12-31", "screenshot", "2026-12-31"])
            self.assertEqual([people["P033"][f] for f in fields], [500, "2026-12-31", "manual", "2025-08-18"])
            self.assertFalse(set(fields) & set(people["P015"]))
            self.assertEqual([people["P003"][f] for f in fields], [258, "2026-12-31", "manual", "2026-04-17"])
            for row in people.values():
                for field in fields:
                    row.pop(field, None)
            self.assertEqual(after["tables"], before["tables"])
            for data in (before, after):  # The publication time differs between the two builds.
                data["guide"] = [line.replace(data["generatedAt"], "") for line in data["guide"]]
            self.assertEqual(after["guide"][:-1], before["guide"])
            self.assertIn("approximateJoinDate", after["guide"][-1])
            guide = (Path(tmp) / "after/ai/index.html").read_text()
            self.assertIn("approximateJoinDate", guide)
            self.assertLess(len(guide.encode()), 60000)
            self.assertIn("2025-08-18", (Path(tmp) / "after/ai/commanders/P033/index.html").read_text())
            badges = [json.loads((Path(tmp) / name / "data/alliance-roles.json").read_text())
                      for name in ("before", "after")]
            self.assertEqual(*badges)

    def test_agent_guide_and_history(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            build_site.build(site, "a" * 40)
            folder = site / "ai"
            html = (folder / "index.html").read_text()
            self.assertNotIn("<script", html.lower())
            self.assertNotIn("player-notes", html)
            self.assertNotIn("This account used to belong", html)
            data = json.loads((folder / "alliance.json").read_text())
            self.assertEqual(data["revision"], "a" * 40)
            tables = data["tables"]
            for key, rows in tables.items():
                with (folder / (key + ".csv")).open(newline="") as source:
                    self.assertEqual(len(list(csv.DictReader(source))), len(rows))
                self.assertIn(f'href="{key}.csv"', html)
            self.assertLess(len(html.encode()), 60000)
            self.assertNotIn('id="scores"', html)
            for member in tables["review"]:
                self.assertIn(f'href="commanders/{member["id"]}/"', html)
            self.assertIn('href="weeks/"', html[:5000])
            self.assertIn('href="observations/"', html[:5000])
            self.assertIn('href="trains/"', html[:5000])
            self.assertIn('href="commanders/"', html[:5000])
            self.assertIn('href="alliance.json"', html[:5000])
            self.assertIn("BongoClaus69", (folder / "commanders/P033/index.html").read_text())
            self.assertIn("incomplete", (folder / "weeks/2026-12-21/index.html").read_text())
            self.assertIn("10694", (folder / "observations/2026-12-21/Kills/index.html").read_text())
            self.assertIn("R1", (folder / "observations/2026-12-21/Members/index.html").read_text())
            self.assertIn("2026-12-18", (folder / "days/2026-12-18/index.html").read_text())

            self.assertIn("Jamkers", (folder / "weeks/2026-12-07/index.html").read_text())
            self.assertIn("joining or rejoining week", html)
            self.assertIn("save", html)
            self.assertIn("Latest VS minimum", html)
            root = build_site.ROOT
            meta = json.loads((root / "rankings/data/index.json").read_text())
            files = [json.loads((root / "rankings/data/weeks" / (w["week"] + ".json")).read_text())
                     for w in meta["weeks"]]
            self.assertEqual(len(tables["scores"]), sum(len(f["rows"]) for f in files))
            with (root / "trains/data/alliance-trains.csv").open(newline="") as source:
                self.assertEqual(len(tables["trains"]), len(list(csv.DictReader(source))))
            weeks = {w["week"]: w for w in tables["weeks"]}
            self.assertEqual(weeks["2026-12-21"]["status"], "incomplete")
            self.assertEqual(weeks["2026-12-21"]["missing"], "Fri Sat")
            self.assertTrue(any(r["id"] == "P033" and r["name"] == "BongoClaus69" for r in tables["scores"]))
            self.assertTrue(any(r["id"] == "P085" and r["role"] == "R1" and r["source"] == "Members"
                                for r in tables["observations"]))
            self.assertFalse(any("Note" in r for r in tables["trains"]))
            # Check the frozen historical period even as new weeks arrive.
            jam = [r for r in tables["weekly"] if r["id"] == "P093" and r["strategy"] == "win"
                   and r["week"] in ("2026-12-07", "2026-12-14")]
            self.assertEqual(sum(r["misses"] for r in jam), 2)
            self.assertIn("Made in Palm Coast", html)
            self.assertIn('name="robots" content="noindex"', html)

    def test_agent_history_expands_without_growing_the_guide(self):
        from tools.agent_page import render_reference
        with TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            build_site.build(site, "a" * 40)
            original = site / "ai"
            data = json.loads((original / "alliance.json").read_text())
            tables = data["tables"]
            # Add a long archive without changing the roster or its current figures.
            tables["trains"] += [dict(id="P999999", name="Older name", arrival=f"2020-01-01 00:{i//60:02}:{i%60:02}")
                                 for i in range(165)]
            tables["commanders"].append(dict(id="P999999", name="<i>test & name</i>"))
            tables["weekly"] += [dict(tables["weekly"][0], id="P999999") for _ in range(25)]
            target = Path(tmp) / "expanded"
            render_reference(target, data)
            self.assertEqual((target / "index.html").read_bytes(), (original / "index.html").read_bytes())
            self.assertIn("&lt;i&gt;test &amp; name&lt;/i&gt;", (target / "commanders/P999999/index.html").read_text())
            self.assertIn("2020-01-01 00:00:00", (target / "commanders/P999999/trains-4/index.html").read_text())
            self.assertTrue((target / "trains-3/index.html").exists())
            self.assertIn('href="../../../weeks/', (target / 'commanders/P999999/weekly-2/index.html').read_text())
            for root in (original, target):
                pending = [root / "index.html"]
                visited = set()
                while pending:
                    path = pending.pop()
                    if path in visited:
                        continue
                    visited.add(path)
                    text = path.read_text()
                    self.assertNotIn("<script", text.lower())
                    self.assertNotIn("player-notes", text)
                    self.assertNotIn("This account used to belong", text)
                    for href in re.findall('href="([^"]+)"', text):
                        if href.endswith("/"):
                            linked = (path.parent / href / "index.html").resolve()
                            self.assertTrue(linked.is_relative_to(root.resolve()))
                            pending.append(linked)
                        else:
                            download = original / path.parent.relative_to(root) / href
                            self.assertTrue(download.resolve().is_file(), download)
                self.assertEqual(visited, set(root.rglob("index.html")))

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
            stats = json.loads((site / "data/member-stats.json").read_text())
            dates = page.locator("#rows tr:has(.alliance-role)").evaluate_all("""rows => Object.fromEntries(
                rows.map(row => [new URL(row.querySelector('.cm a').href).searchParams.get('id'),
                                 row.querySelector('.joined time')?.dateTime ?? null]))""")
            self.assertEqual(dates, {pid: stats.get(pid, {}).get("joined", {}).get("approximateJoinDate")
                                     for pid in roster["roles"]})
            page.goto(base + "/rankings/commander/?id=P085")
            self.assertEqual(page.locator(".alliance-role").first.get_attribute("data-role"), "R1")
        browser.close()
