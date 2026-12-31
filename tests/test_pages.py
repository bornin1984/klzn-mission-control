"""Opens the real pages in a headless browser and checks what they show.

1. Every week and All time: each commander's total, zero days and missed minimums on the page
   equal numbers worked out here, separately, straight from the data files.
2. Every view, in English and Korean, matches its saved snapshot in tests/snapshots/.
   A snapshot only changes on purpose: run with --update, then the change shows in the diff.
3. No script errors on any page.

Needs: pip install playwright && python3 -m playwright install chromium
Run from the repo root:  python3 tests/test_pages.py            (check)
                         python3 tests/test_pages.py --update   (rewrite snapshots after an intended change)
"""
import functools
import http.server
import json
import socketserver
import sys
import threading
from collections import defaultdict
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "tests" / "snapshots"
UPDATE = "--update" in sys.argv
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
problems = []


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def expected():
    """Totals worked out from the data files, without using any page code."""
    idx = json.loads((ROOT / "rankings/data/index.json").read_text(encoding="utf-8"))
    pl = json.loads((ROOT / "data/players.json").read_text(encoding="utf-8"))
    merged, names = pl.get("merged", {}), pl.get("players", {})
    canon = lambda i: merged.get(i, i)  # noqa: E731
    views = {}
    allt = defaultdict(lambda: {"total": 0, "zeros": 0, "missed": 0})
    for w in idx["weeks"]:
        wk, mn = w["week"], w["min"]
        rows = json.loads((ROOT / f"rankings/data/weeks/{wk}.json").read_text(encoding="utf-8"))["rows"]
        per = defaultdict(lambda: {"total": 0, "zeros": 0, "missed": 0, "name": None, "last": -1})
        for d, _rank, name, pts, pid in rows:
            p = per[canon(pid)]
            p["total"] += pts
            p["zeros"] += pts == 0
            p["missed"] += pts < mn
            if DAYS.index(d) >= p["last"]:
                p["last"], p["name"] = DAYS.index(d), name
            a = allt[canon(pid)]
            a["total"] += pts
            a["zeros"] += pts == 0
            a["missed"] += pts < mn
        views[f"week-{wk}"] = {p["name"]: (p["total"], p["zeros"], p["missed"]) for p in per.values()}
    views["all-time"] = {names[i]: (a["total"], a["zeros"], a["missed"]) for i, a in allt.items()}
    last_day = max(rows, key=lambda r: DAYS.index(r[0]))[0]
    current = {names[canon(r[4])] for r in rows if r[0] == last_day}
    return views, current


def table(page):
    return page.eval_on_selector_all(
        "#rows tr", "rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")


def text_of(page):
    return page.evaluate("""()=>{const t=s=>[...document.querySelectorAll(s)].map(e=>e.innerText.trim()).filter(Boolean).join('\\n');
      return ['VIEW '+document.querySelector('#view').selectedOptions[0].text,'SUMMARY',t('#sum > li'),'FIGURES',t('#figs .fg'),
              'HEAD',t('#head th'),'ROWS',[...document.querySelectorAll('#rows tr')].map(r=>[...r.cells].map(c=>c.innerText.trim().replace(/\\s+/g,' ')).join(' | ')).join('\\n'),
              'NOTES',t('#note1:not([hidden]),#note3:not([hidden]),#note4:not([hidden]),#note2')].join('\\n')}""")


def snapshot(name, got):
    f = SNAP / f"{name}.txt"
    if UPDATE or not f.exists():
        f.write_text(got + "\n", encoding="utf-8")
        return
    if f.read_text(encoding="utf-8") != got + "\n":
        problems.append(f"{name}: page output differs from tests/snapshots/{name}.txt")


def main():
    SNAP.mkdir(parents=True, exist_ok=True)
    httpd, base = serve()
    exp, current = expected()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        page = br.new_page(viewport={"width": 1280, "height": 900})
        # This source-only server has no generated stats. Freeze optional metadata
        # so a new join reading never rewrites finished VS week snapshots.
        page.route("**/data/member-stats.json*", lambda route: route.fulfill(json={}))
        # Compare the same data at the same point in the latest week on every run.
        latest = max(key[5:] for key in exp if key.startswith("week-"))
        page.clock.set_fixed_time(latest + "T16:00:00Z")
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        page.goto(base + "/#all-time")
        page.wait_for_selector("#rows tr")
        if not page.url.endswith("/rankings/#all-time"):
            problems.append(f"site root should send visitors to rankings/, ended at {page.url}")

        for view, want in exp.items():
            for lang in ("", "/ko"):
                for tab in ([""] if view == "all-time" else ["", "/by-day"]):
                    h = view + tab + lang
                    page.goto(base + "/rankings/#" + h)
                    page.wait_for_selector("#rows tr")
                    page.wait_for_timeout(150)
                    snapshot(h.replace("/", "_"), text_of(page))
                    if tab or lang:
                        continue
                    got = {}
                    for cells in table(page):
                        name = cells[1].rstrip("*")
                        got[name] = (int(cells[2].replace(",", "")), int(cells[-4]), int(cells[-3]))
                    if got != want:
                        miss = sorted(set(want) ^ set(got))[:5]
                        diff = [n for n in want if n in got and got[n] != want[n]][:5]
                        problems.append(f"{view}: table does not match data. Names only on one side: {miss}. Different numbers: {diff}")
                    roster = table(page)
                    ranked = current if view == "all-time" else set(want)
                    for i, row in enumerate(roster):
                        name = row[1].rstrip("*")
                        if (name in ranked) != (i < len(ranked)):
                            problems.append(f"{view}: wrong group for {name}")
                        if row[0] != (str(i + 1) if name in ranked else "–"):
                            problems.append(f"{view}: incorrect rank for {name}")
                    for group in (roster[:len(ranked)], roster[len(ranked):]):
                        totals = [int(c[2].replace(",", "")) for c in group]
                        if totals != sorted(totals, reverse=True):
                            problems.append(f"{view}: rows are not in order of total within group")
        br.close()
    httpd.shutdown()
    if errs:
        problems.append(f"script errors: {sorted(set(errs))[:5]}")
    if problems:
        print(f"FAILED: {len(problems)} problem(s)")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print(f"OK: {len(exp)} views match the data; {len(list(SNAP.glob('*.txt')))} snapshots {'written' if UPDATE else 'match'}; no script errors.")


if __name__ == "__main__":
    main()
