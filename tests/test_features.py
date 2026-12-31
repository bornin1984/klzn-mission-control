"""One automated test per feature in rankings/FEATURES.md (test_F01_..., test_F02_..., ...).

Expected values are worked out here, in Python, straight from the data files. They do not reuse
any page code, so a bug in the page cannot hide itself.

Needs: pip install playwright && python3 -m playwright install chromium
Run from the repo root:  python3 -m unittest tests/test_features.py -v
"""
import csv
import functools
import http.server
import json
import math
import re
import socketserver
import subprocess
import sys
import threading
import unittest
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
EVENT = {"Mon": "Drone Day", "Tue": "Building Day", "Wed": "Research Day", "Thu": "Hero Day", "Fri": "Total Mobilization", "Sat": "Buster Day"}
EVENT_KO = {"Mon": "레이더 훈련", "Tue": "기지 건설", "Wed": "테크 연구", "Thu": "영웅 육성", "Fri": "전면 준비", "Sat": "적군 토벌"}
START = date(2026, 11, 30)
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ---------------------------------------------------------------- independent model of the data

def short(n):
    return f"{n / 1e9:.2f}B" if n >= 1e9 else f"{n / 1e6:.1f}M"


def js_round(x):
    return math.floor(x + 0.5)


def plural(n, w):
    return f"{n} {w}{'' if n == 1 else 's'}"


def wdate(week, day):
    y, m, d = map(int, week.split("-"))
    return date(y, m, d) + timedelta(days=DAYS.index(day))


class Data:
    def __init__(self):
        idx = json.loads((ROOT / "rankings/data/index.json").read_text(encoding="utf-8"))
        pl = json.loads((ROOT / "data/players.json").read_text(encoding="utf-8"))
        self.merged, self.current = pl.get("merged", {}), pl.get("players", {})
        self.strategy = idx["strategyByWeek"]
        self.weeks_meta = {w["week"]: w for w in idx["weeks"]}
        self.weeks = sorted(self.weeks_meta, reverse=True)  # newest first
        self.H = []
        for w in sorted(self.weeks_meta):
            for d, rank, name, pts, pid in json.loads((ROOT / f"rankings/data/weeks/{w}.json").read_text(encoding="utf-8"))["rows"]:
                pid = self.canon(pid)
                dn = (date.fromisoformat(w) - START).days // 7 * 6 + DAYS.index(d) + 1
                self.H.append(dict(w=w, d=d, rank=rank, name=name, p=pts, id=pid, dn=dn, min=self.min_for(w)))

    def canon(self, i):
        n = 0
        while i in self.merged and n < 50:
            i, n = self.merged[i], n + 1
        return i

    def min_for(self, w):
        m = None
        for x in sorted(self.weeks_meta):
            if x <= w or m is None:
                m = self.weeks_meta[x]["min"] if x <= w or m is None else m
        return m

    def rows(self, v):
        return self.H if v == "all" else [r for r in self.H if r["w"] == v]

    def finished(self, v):
        return v != "all" and (v != self.weeks[0] or any(r["d"] == "Sat" for r in self.rows(v)))

    def has_gap(self, v):
        if v == "all":
            return any(self.has_gap(w) for w in self.weeks)
        days = {r["d"] for r in self.rows(v)}
        return len(days) < (6 if self.finished(v) else max(DAYS.index(d) for d in days) + 1)

    def players(self, v):
        rows = self.rows(v)
        last_day = max(r["dn"] for r in rows)
        by = {}
        for r in rows:
            p = by.setdefault(r["id"], dict(id=r["id"], name=r["name"], ndn=r["dn"], total=0, days=0, zeros=0, missed=0, day={}))
            if r["dn"] >= p["ndn"]:
                p["name"], p["ndn"] = r["name"], r["dn"]
            p["day"][r["d"]] = r["p"]
            p["total"] += r["p"]
            p["days"] += 1
            p["zeros"] += r["p"] == 0
            p["missed"] += r["p"] < r["min"]
        if v == "all":
            for p in by.values():
                p["name"] = self.current.get(p["id"], p["name"])
        hits = defaultdict(set)
        for r in self.H:
            if r["dn"] <= last_day and r["p"] >= r["min"]:
                hits[r["id"]].add(r["dn"])
        recorded = sorted({r["dn"] for r in self.H if r["dn"] <= last_day})
        for p in by.values():
            best = run = 0
            for day in recorded:
                run = run + 1 if day in hits[p["id"]] else 0
                best = max(best, run)
            p["best"], p["cur"] = best, run
        for p in by.values():
            p["former"] = v == "all" and p["ndn"] != last_day
        lst = sorted(by.values(), key=lambda p: (p["former"], -p["total"], p["name"].casefold()))
        cnt = Counter(p["days"] for p in lst)
        full = sorted(cnt, key=lambda k: (-cnt[k], -k))[0]
        irl = set() if v == "all" else {self.canon(i) for i in self.weeks_meta[v].get("irl", [])}
        for i, p in enumerate(lst):
            p["rank"], p["part"], p["irl"] = (None if p["former"] else i + 1), p["days"] < full, p["id"] in irl
        return lst

    def day_stats(self, v):
        """[(week, day, hit, n, total)] for each captured day."""
        out = defaultdict(lambda: [0, 0, 0])
        for r in self.rows(v):
            o = out[(r["w"], r["d"])]
            o[1] += 1
            o[2] += r["p"]
            o[0] += r["p"] >= r["min"]
        return out

    def prev_week(self, v):
        i = self.weeks.index(v)
        return self.weeks[i + 1] if i + 1 < len(self.weeks) else None

    def joined_left(self, v):
        rosters = defaultdict(set)
        names = {}
        for row in sorted(self.H, key=lambda r: r["dn"]):
            if row["w"] <= v:
                rosters[wdate(row["w"], row["d"])].add(row["id"])
                names[row["id"]] = row["name"]
        came, gone = set(), set()
        for day in DAYS:
            today = wdate(v, day)
            prior = max((date for date in rosters if date < today), default=None)
            if today in rosters and prior in rosters:
                came.update(rosters[today] - rosters[prior])
                gone.update(rosters[prior] - rosters[today])
        return [names[i] for i in came], [names[i] for i in gone]


D = Data()
VIEWS = D.weeks + ["all"]


def h(v):
    return "#all-time" if v == "all" else f"#week-{v}"


# ---------------------------------------------------------------- browser

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Features(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Q, directory=str(ROOT)))
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}/rankings/"
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()
        cls.errors = []

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()

    def setUp(self):
        self.ctx = self.browser.new_context(viewport={"width": 1280, "height": 900})
        self.page = self.ctx.new_page()
        # Keep historical fixtures stable. F38 exercises the actual reset boundary.
        self.page.clock.set_fixed_time(D.weeks[0] + "T16:00:00Z")
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))

    def tearDown(self):
        self.ctx.close()

    def open(self, hash_=""):
        self.page.goto(self.base + hash_)
        self.page.wait_for_function("document.querySelectorAll('#rows tr').length>0 && !document.querySelector('#sum').innerText.includes('Loading')")
        self.page.wait_for_timeout(100)

    def go(self, hash_):
        self.page.evaluate(f"location.hash={json.dumps(hash_)}")
        self.page.wait_for_timeout(250)

    def sum_lines(self):
        return self.page.eval_on_selector_all("#sum > li", "e=>e.map(x=>x.innerText.trim())")

    def table(self):
        return self.page.eval_on_selector_all("#rows tr", "rs=>rs.map(r=>[...r.cells].map(c=>c.innerText.trim()))")

    def heads(self):
        return self.page.eval_on_selector_all("#head th", "e=>e.map(x=>x.innerText.trim())")

    # ---------------------------------------------------------------- header and navigation

    def test_F01_header_shows_alliance(self):
        self.open()
        self.assertEqual(self.page.inner_text(".unit").strip(), "[KLZN] Killzone")

    def test_F02_picker_lists_weeks(self):
        self.open()
        opts = self.page.eval_on_selector_all("#view option", "o=>o.map(x=>[x.value,x.text])")
        self.assertEqual([o[0] for o in opts], D.weeks + ["all", "trains"])
        for (val, text) in opts[:-2]:
            mon, sat = wdate(val, "Mon"), wdate(val, "Sat")
            end = f"{sat.day}" if mon.month == sat.month else f"{MON[sat.month - 1]} {sat.day}"
            self.assertEqual(text, f"Week of {MON[mon.month - 1]} {mon.day}–{end}")
        self.assertEqual(opts[-2][1], "All time")
        self.assertEqual(opts[-1][1], "Train History")
        self.page.set_viewport_size({"width": 375, "height": 760})
        for suffix, label in [("", "Train History"), ("/ko", "연맹 열차 기록")]:
            self.open("#all-time" + suffix)
            original = self.page.url
            target = self.page.locator("#trainHistory").evaluate("a => a.href")
            self.page.select_option("#view", label=label)
            self.page.wait_for_url(target)
            self.page.wait_for_selector("tbody tr")
            self.page.go_back()
            self.page.wait_for_selector("#rows tr")
            self.assertEqual(self.page.url, original)
            self.assertEqual(self.page.input_value("#view"), "all")

    def test_F03_opens_on_newest_week(self):
        self.open()
        self.assertEqual(self.page.input_value("#view"), D.weeks[0])

    def test_F04_picker_switches_view_and_link(self):
        self.open()
        for v in VIEWS:
            self.page.select_option("#view", "all" if v == "all" else v)
            self.page.wait_for_timeout(150)
            self.assertTrue(self.page.url.endswith(h(v)), self.page.url)

    def test_F05_links_open_views(self):
        w = D.weeks[-1]
        self.open(f"#week-{w}/by-day/ko")
        self.assertEqual(self.page.input_value("#view"), w)
        self.assertEqual(self.page.get_attribute("html", "lang"), "ko")
        self.assertEqual(self.page.get_attribute("#segD", "aria-pressed"), "true")
        self.go("#all-time")
        self.assertEqual(self.page.input_value("#view"), "all")
        self.assertEqual(self.page.get_attribute("html", "lang"), "en")
        self.go("#week-1999-01-04")
        self.assertEqual(self.page.input_value("#view"), D.weeks[0])

    def test_F06_language_button(self):
        self.open(h(D.weeks[0]))
        self.assertEqual(self.page.inner_text("#lang").strip(), "한국어")
        self.page.click("#lang")
        self.page.wait_for_timeout(150)
        self.assertEqual(self.page.get_attribute("html", "lang"), "ko")
        self.assertEqual(self.page.inner_text("#lang").strip(), "English")
        self.assertTrue(self.page.url.endswith("/ko"))
        self.assertEqual(self.page.inner_text("#segT").strip(), "합계")
        self.page.click("#lang")
        self.page.wait_for_timeout(150)
        self.assertEqual(self.page.get_attribute("html", "lang"), "en")
        self.assertFalse(self.page.url.endswith("/ko"))

    def test_F07_korean_day_names(self):
        w = next(x for x in D.weeks if D.finished(x))
        self.open(f"#week-{w}/by-day/ko")
        names = [r[0].split("\n")[0].strip() for r in self.table()]
        self.assertEqual(names, [EVENT_KO[d] for d in DAYS])

    def test_F08_days_counted(self):
        labels_en = ["Mon/Drone", "Tues/Bldg", "Wed/Rsrch", "Thur/Hero", "Fri/Mob", "Sat/Buster"]
        labels_ko = ["월/레이더", "화/건설", "수/연구", "목/영웅", "금/준비", "토/토벌"]
        visible = "e=>e.map(x=>[...x.querySelectorAll('.dn,.ev')].map(s=>s.innerText.trim()).join('/'))"
        for v in D.weeks:
            self.open(h(v))
            got = {r["d"] for r in D.rows(v)}
            on = self.page.eval_on_selector_all("#days .dy", "e=>e.map(x=>x.classList.contains('on'))")
            self.assertEqual(on, [d in got for d in DAYS], v)
            self.assertEqual(self.page.eval_on_selector_all("#days .dy", visible), labels_en, v)
        self.go(h(D.weeks[0]) + "/ko")
        self.assertEqual(self.page.eval_on_selector_all("#days .dy", visible), labels_ko)
        self.go("#all-time")
        self.assertTrue(self.page.eval_on_selector("#days", "e=>e.hidden"))
        # phone width: day above event, all six labels inside the screen
        ctx = self.browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        # Friday UTC, still Thursday after the game reset in Eastern time.
        page.clock.set_fixed_time("2026-12-18T03:30:00Z")
        for lang in ("", "/ko"):
            page.goto(self.base + "#week-2026-12-14" + lang)
            page.wait_for_selector("#days .dy")
            page.wait_for_timeout(150)
            today = page.locator('#days .dy[aria-current="date"]')
            self.assertEqual(today.locator(".dn").all_text_contents(), ["목" if lang else "Thur"])
            highlight = today.evaluate("""e => {
                const style = getComputedStyle(e, '::before');
                return [style.backgroundColor, style.borderRadius, style.inset];
            }""")
            self.assertEqual(highlight, ["rgba(243, 239, 223, 0.08)", "6px", "-4px"])
            boxes = page.eval_on_selector_all("#days .dy", "e=>e.map(x=>{const a=x.querySelector('.dn').getBoundingClientRect(),b=x.querySelector('.ev').getBoundingClientRect();return [a.bottom<=b.top+1, x.getBoundingClientRect().right]})")
            self.assertTrue(all(b[0] for b in boxes), lang)
            self.assertTrue(all(b[1] <= 390 for b in boxes), lang)
            tops = page.eval_on_selector_all("#days .dy", "e=>e.map(x=>Math.round(x.getBoundingClientRect().top))")
            self.assertEqual(len(set(tops)), 1, (lang, 'all six days on one row', tops))
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 390, lang)
        page.goto(self.base + "#week-2026-12-07")
        page.wait_for_function("document.querySelector('#view').value === '2026-12-07'")
        self.assertEqual(today.count(), 0)
        ctx.close()

    # ---------------------------------------------------------------- summary

    def test_F09_leader_line(self):
        for v in VIEWS:
            self.open(h(v))
            top = D.players(v)[0]
            line = self.sum_lines()[0]
            if v == "all":
                nd = len(D.day_stats(v))
                want = f"{top['name']} leads all time with {short(top['total'])} over {nd} VS {'day' if nd == 1 else 'days'}"
                self.assertEqual(self.page.locator("#podlead").count(), 0)
            elif D.has_gap(v):
                self.assertFalse(any("led the alliance" in x or "leads the alliance" in x for x in self.sum_lines()))
                continue
            elif D.finished(v):
                want = f"{top['name']} led the alliance with {short(top['total'])}"
            else:
                nd = len(D.day_stats(v))
                want = f"{top['name']} leads the alliance with {short(top['total'])} over {nd} {'day' if nd == 1 else 'days'}"
            self.assertEqual(line, want, v)

    def test_F10_missed_minimums_line(self):
        for v in D.weeks:
            self.open(h(v))
            L = [p for p in D.players(v) if p["rank"] is not None]
            want = f"{plural(sum(1 for p in L if p['missed']), 'commander')} missed minimums {plural(sum(p['missed'] for p in L), 'time')}"
            self.assertEqual(self.sum_lines()[1 - int(D.has_gap(v))], want, v)

    def test_F11_zero_days_line(self):
        for v in D.weeks:
            self.open(h(v))
            L = [p for p in D.players(v) if p["rank"] is not None]
            want = f"{plural(sum(p['zeros'] for p in L), 'zero day')}, from {plural(sum(1 for p in L if p['zeros']), 'commander')}"
            self.assertEqual(self.sum_lines()[2 - int(D.has_gap(v))], want, v)

    def test_F12_missed_every_day_line(self):
        for v in D.weeks:
            self.open(h(v))
            nd = len(D.day_stats(v))
            ev = {p["name"] for p in D.players(v) if p["days"] == nd and p["missed"] == nd and not p["irl"]}
            suffix = " missed minimums every recorded day" if D.has_gap(v) else " missed minimums every day"
            line = next((x for x in self.sum_lines() if x.endswith(suffix)), None)
            if nd <= 2 or not ev:
                self.assertIsNone(line, v)
                continue
            got = set(re.split(r", | and ", line[: -len(suffix)]))
            self.assertEqual(got, ev, v)
            irl_names = {p["name"] for p in D.players(v) if p["irl"]}
            self.assertFalse(got & irl_names, v)

    def test_F16_recent_all_time_counts(self):
        self.open("#all-time")
        latest = max(r["dn"] for r in D.H)
        current = {r["id"] for r in D.H if r["dn"] == latest}
        expected = []
        for strategy in ("save", "win"):
            days = defaultdict(list)
            for r in D.H:
                if r["id"] in current and r["w"] in D.weeks[:4] and D.strategy.get(r["w"]) == strategy:
                    days[r["dn"]].append(r)
            if days:
                for field in ("hit", "zero"):
                    count = sum((r["p"] >= r["min"] if field == "hit" else r["p"] == 0)
                                for day in days.values() for r in day)
                    expected.append(str(math.floor(count / len(days) + 0.5)))
        self.assertEqual(self.page.locator("#sum .detail b").all_text_contents(), expected)
        self.page.click("#lang")
        self.assertEqual(self.page.locator("#sum .detail b").all_text_contents(), expected)
        if expected:
            self.assertIn("최근 4주", self.sum_lines()[1])

    def test_F16_equal_day_weight(self):
        week = "2026-12-07"
        self.gap_page({week: ["Mon", "Wed"]}, "2026-12-10T12:00:00Z")
        self.page.route("**/rankings/data/index.json", lambda route: route.fulfill(
            json={"weeks": [{"week": week, "min": 10}], "strategyByWeek": {week: "save"}}))
        # Monday's only current member hit exactly the minimum. On Wednesday
        # one of two hit and one scored zero. Tuesday has no capture.
        rows = [["Mon", 1, "Nova", 10, "P001"], ["Mon", 2, "Former", 0, "P003"],
                ["Wed", 1, "Moon", 15, "P002"], ["Wed", 2, "Nova", 0, "P001"]]
        self.page.route("**/weeks/*.json", lambda r: r.fulfill(json={"week": week, "rows": rows}))
        self.open("#all-time")
        self.assertEqual(self.page.locator("#sum .detail").count(), 1)
        self.assertIn("save weeks", self.sum_lines()[2])
        self.assertEqual(self.page.locator("#sum .detail li").all_text_contents(),
                         ["1 current member met minimums", "1 current member scored zero"])

    def test_F13_joined_left(self):
        for v in VIEWS:
            self.open(h(v))
            lines = self.sum_lines()
            j = next((x for x in lines if x.endswith(" joined the alliance")), None)
            l_ = next((x for x in lines if x.endswith(" left the alliance")), None)
            came, gone = ([], []) if v == "all" else D.joined_left(v)
            for line, want, tail in ((j, came, " joined the alliance"), (l_, gone, " left the alliance")):
                if not want:
                    self.assertIsNone(line, v)
                else:
                    self.assertIsNotNone(line, (v, want))
                    self.assertEqual(set(re.split(r", | and ", line[: -len(tail)])), set(want), v)

    def test_F13_leave_return_and_missing_capture(self):
        week = "2026-12-14"
        self.gap_page({week: ["Mon", "Tue", "Wed", "Fri"]}, "2026-12-18T23:00:00Z")
        rows = [[day, 1, "Nova", 20, "P001"] for day in ("Mon", "Tue", "Wed", "Fri")]
        rows += [["Mon", 2, "Moon", 0, "P002"], ["Wed", 2, "Moon", 10, "P002"],
                 ["Fri", 2, "Star", 10, "P003"]]
        self.page.route("**/weeks/*.json", lambda route: route.fulfill(json={"week": week, "rows": rows}))
        self.open(h(week))
        changes = [line for line in self.sum_lines() if line.endswith((" joined the alliance", " left the alliance"))]
        self.assertEqual(changes, ["Moon and Star joined the alliance", "Moon left the alliance"])

    def test_F14_irl_line(self):
        for v in VIEWS:
            self.open(h(v))
            irl = {p["name"] for p in D.players(v) if p["irl"]}
            line = next((x for x in self.sum_lines() if x.endswith(" off for IRL")), None)
            if not irl:
                self.assertIsNone(line, v)
                continue
            verb = "was" if len(irl) == 1 else "were"
            self.assertTrue(line.endswith(f" {verb} off for IRL"), line)
            self.assertEqual(set(re.split(r", | and ", line[: -len(f" {verb} off for IRL")])), irl)

    def test_F15_best_worst_day(self):
        for v in D.weeks:
            self.open(h(v))
            st = D.day_stats(v)
            hs = {k: o[0] for k, o in st.items()}
            hi, lo = max(hs.values()), min(hs.values())
            names = lambda hv: [f"{EVENT[d]} ({d})" for (w, d) in sorted(st, key=lambda k: DAYS.index(k[1])) if hs[(w, d)] == hv]  # noqa: E731
            lines = self.sum_lines()
            best = [x for x in lines if x.startswith("Best day")]
            worst = [x for x in lines if x.startswith("Worst day")]
            tied = [x for x in lines if " tied, " in x]
            if len(st) <= 2:
                self.assertEqual(best + worst + tied, [], v)
            elif hi == lo:
                self.assertEqual(len(tied), 1, v)
                for n in names(hi):
                    self.assertIn(n, tied[0])
            else:
                self.assertEqual(len(best), 1, v)
                self.assertEqual(len(worst), 1, v)
                for n in names(hi):
                    self.assertIn(n, best[0])
                for n in names(lo):
                    self.assertIn(n, worst[0])
                self.assertIn(f"{hi} of ", best[0])
                self.assertIn(f"{lo} of ", worst[0])

    def test_summary_after_three_recorded_days(self):
        week = D.weeks[0]  # the week setUp's fixed clock is in, so it stays in progress
        self.page.route("**/rankings/data/index.json", lambda r: r.fulfill(json={
            "weeks": [{"week": week, "min": 10}]}))
        rows = []
        self.page.route("**/weeks/*.json", lambda r: r.fulfill(json={"week": week, "rows": rows}))
        for count, day in enumerate(("Mon", "Tue", "Wed"), 1):
            rows.extend([[day, 1, "Nova", 15 if count == 3 else 9, "P001"],
                         [day, 2, "Sky", 0, "P002"]])
            self.open()
            for language in ("en", "ko"):
                if language == "ko":
                    self.page.click("#lang")
                lines = self.sum_lines()
                self.assertEqual(len(lines), 3 if count <= 2 else 6, (count, language, lines))
                if count == 3:
                    self.assertIn("Sky", lines[3])
                    self.assertIn("Best day" if language == "en" else "최고의 날", lines[4])
                    self.assertIn("Worst days" if language == "en" else "최악의 날", lines[5])

    def test_F16_summary_order(self):
        order = ["lead", "missed minimums ", "zero day", "every day", "joined", "left the", "off for IRL", "Best day", "Worst day"]

        def kind(x):
            if " led the alliance" in x or " leads " in x:
                return 0
            if x.endswith((" missed minimums every day", " missed minimums every recorded day")):
                return 3
            if " missed minimums " in x:
                return 1
            if "zero day" in x:
                return 2
            if x.endswith("joined the alliance"):
                return 4
            if x.endswith("left the alliance"):
                return 5
            if x.endswith(" off for IRL"):
                return 6
            if x.startswith("Best day") or " tied, " in x:
                return 7
            if x.startswith("Worst day"):
                return 8
            return 99

        for v in VIEWS:
            self.open(h(v))
            if v == "all":
                strategies = {D.strategy.get(w) for w in D.weeks[:4]} & {"save", "win"}
                self.assertEqual(len(self.sum_lines()), 2 + len(strategies) if strategies else 1)
                self.assertIn("leads all time", self.sum_lines()[0])
                if strategies:
                    self.assertEqual(self.sum_lines()[1], "LAST 4 VS WEEKS")
                continue
            ks = [kind(x) for x in self.sum_lines()]
            self.assertNotIn(99, ks, (v, self.sum_lines()))
            self.assertEqual(ks, sorted(ks), (v, order))

    # ---------------------------------------------------------------- figures and podium

    def test_F17_key_figures(self):
        for v in VIEWS:
            self.open(h(v))
            L = D.players(v)
            figs = self.page.eval_on_selector_all("#figs .fg", "e=>e.map(x=>[x.querySelector('b').innerText.trim(),x.querySelector('span').innerText.trim()])")
            mins = {D.min_for(w) for w in (D.weeks if v == "all" else [v])}
            mlab = short(next(iter(mins))) + " " if len(mins) == 1 else ""
            every = "every recorded day" if D.has_gap(v) else "every day"
            ranked = [p for p in L if p["rank"] is not None]
            count = len(D.day_stats(v))
            eligible = [p for p in ranked if (p["days"] == count if D.has_gap(v) else not p["part"])]
            want = [[short(sum(p["total"] for p in L)), "alliance total"],
                    [str(sum(not p["former"] for p in L)), "commanders ranked"],
                    [str(sum(1 for p in eligible if p["missed"] == 0)), "always hit minimums" if v == "all" else f"hit {mlab or 'the '}minimum {every}"],
                    [str(sum(1 for p in ranked if p["missed"] > 0)), "missed mins at least once"]]
            self.assertEqual(figs, want, v)

    def test_F18_podium(self):
        for v in VIEWS:
            self.open(h(v))
            got = set(self.page.eval_on_selector_all("#pod .nm", "e=>e.map(x=>x.innerText.trim())"))
            self.assertEqual(got, {p["name"] for p in D.players(v)[:3] if not p["former"]}, v)

    # ---------------------------------------------------------------- totals table

    def test_F19_totals_columns(self):
        self.open()
        self.assertEqual(self.heads(), ["Rank", "Name", "Total", "Joined", "Zero days", "Missed minimums", "Current streak", "Best streak"])

    def test_F19_joined_dates(self):
        for view in ("all", D.weeks[0]):
            players = [p for p in D.players(view) if not p["former"]]
            a, b, c = players[:3]
            stats = {p["id"]: {"joined": {"approximateJoinDate": day}} for p, day in
                     [(a, "2026-04-27"), (b, "2025-12-25"), (c, "2026-04-27")]}
            self.page.route("**/data/member-stats.json*", lambda r: r.fulfill(json=stats))
            # Each view uses different mocked IDs, so force a fresh metadata load.
            self.page.goto("about:blank")
            self.open(h(view))
            self.assertEqual(self.heads()[3], "Joined")
            self.assertEqual([r[3] for r in self.table()[:4]], ["Apr 27, 26", "Dec 25, 25", "Apr 27, 26", "—"])
            self.page.click("[data-k=joined]")
            jay = next(p for p in players if p["id"] == "P015")
            self.assertEqual([[r[0], r[1].rstrip("*")] for r in self.table()[:4]],
                             [["1", jay["name"]], ["2", b["name"]], ["3", a["name"]], ["4", c["name"]]])
            self.assertEqual(self.table()[0][3], "—")
            self.assertEqual(self.table()[4][0], "–")
            self.page.click("[data-k=joined]")
            self.assertEqual([r[0] for r in self.table()[:5]], ["4", "3", "2", "1", "–"])
            self.assertEqual(self.table()[3][1].rstrip("*"), jay["name"])
            self.page.click("#lang")
            self.assertEqual(self.heads()[3], "가입일")
            self.assertTrue(self.page.url.endswith("/joined-desc/ko"))
            self.assertIn("26. 4. 27.", self.table()[0][3])

    def test_F20_totals_match_data(self):
        for v in VIEWS:
            self.open(h(v))
            got = {r[1].rstrip("*"): (int(r[2].replace(",", "")), int(r[-4]), int(r[-3])) for r in self.table()}
            want = {p["name"]: (p["total"], p["zeros"], p["missed"]) for p in D.players(v)}
            self.assertEqual(got, want, v)

    def test_F21_streaks_match_data(self):
        for v in VIEWS:
            self.open(h(v))
            got = {r[1].rstrip("*"): (int(r[-2]), int(r[-1])) for r in self.table()}
            want = {p["name"]: (p["cur"], p["best"]) for p in D.players(v)}
            self.assertEqual(got, want, v)

    def test_F22_default_order(self):
        for v in VIEWS:
            self.open(h(v))
            t = self.table()
            players = D.players(v)
            self.assertEqual([r[1].rstrip("*") for r in t], [p["name"] for p in players], v)
            self.assertEqual([r[0] for r in t], [str(p["rank"] or "–") for p in players], v)

    def test_F22_former_leader(self):
        week = "2026-12-07"
        self.gap_page({week: ["Mon", "Tue"]}, "2026-12-09T12:00:00Z")
        rows = [["Mon", 1, "Moon", 1000000, "P002"], ["Mon", 2, "Nova", 100000, "P001"],
                ["Tue", 1, "Nova", 0, "P001"]]
        self.page.route("**/weeks/*.json", lambda r: r.fulfill(json={"week": week, "rows": rows}))
        self.open("#all-time")
        self.assertEqual([r[:2] for r in self.table()], [["1", "Nova"], ["–", "Moon"]])
        self.assertEqual(self.page.locator("#pod .nm").all_text_contents(), ["Nova"])
        self.assertIn("Nova leads all time", self.sum_lines()[0])
        self.assertEqual(len(self.sum_lines()), 1)  # No strategy recorded in this fixture.
        self.assertEqual(self.page.locator("#sub").count(), 0)
        self.assertEqual(self.page.locator("#figs b").first.inner_text(), "1.1M")
        self.assertEqual(self.page.locator("#figs b").nth(1).inner_text(), "1")
        self.page.fill("#q", "Moon")
        self.assertEqual(self.table()[0][:2], ["–", "Moon"])
        self.assertEqual(self.page.locator("#rows .former").count(), 1)
        self.page.fill("#q", "")
        self.go(h(week))
        self.assertEqual(self.table()[0][0], "1")
        self.assertEqual(self.page.locator("#rows .former").count(), 0)

    def test_F23_sort_by_column(self):
        self.open("#all-time")
        former = {p["name"] for p in D.players("all") if p["former"]}
        for key in ("zeros", "name", "rank", "total", "missed", "cur", "best"):
            for reverse in (True, False):
                self.page.click(f"#head button[data-k='{key}']")
                rows = self.table()
                flags = [r[1] in former for r in rows]
                self.assertEqual(flags, sorted(flags), key)
                active = [int(r[0]) for r in rows if r[1] not in former]
                self.assertEqual(sorted(active), list(range(1, len(active) + 1)))
                self.assertTrue(all(r[0] == "–" for r in rows if r[1] in former))
                if reverse:
                    ranks = {r[1]: r[0] for r in rows}
                else:
                    self.assertEqual({r[1]: r[0] for r in rows}, ranks, key)
                if key == "zeros":
                    for group in (False, True):
                        z = [int(r[-4]) for r in rows if (r[1] in former) == group]
                        self.assertEqual(z, sorted(z, reverse=reverse))
                if key == "name" and reverse:
                    names = [r[1].casefold() for r in rows if r[1] not in former]
                    self.assertEqual(names[0], min(names))

    def test_F23_standings_follow_sort_before_search(self):
        for view in ("all", D.weeks[0]):
            self.open(h(view))
            players = D.players(view)
            count = sum(not p["former"] for p in players)
            podium = self.page.inner_text("#pod")
            for key in ("zeros", "missed", "cur", "best", "total"):
                # The most misses/zeros come first on click, but earn the last rank.
                best_first = key not in ("zeros", "missed")
                for first_click in (True, False):
                    self.page.click(f"#head button[data-k='{key}']")
                    rows = self.table()
                    ranked = rows[:count]
                    former = rows[count:]
                    if first_click != best_first:
                        ranked.reverse()
                        former.reverse()
                    self.assertEqual([int(r[0]) for r in ranked], list(range(1, count + 1)))
                    self.assertTrue(all(r[0] == "–" for r in former))
                    column = {"total": 2, "zeros": -4, "missed": -3, "cur": -2, "best": -1}[key]
                    for group in (ranked, former):
                        values = [((-1 if best_first else 1) * int(r[column].replace(",", "")),
                                   -int(r[2].replace(",", ""))) for r in group]
                        self.assertEqual(values, sorted(values), (view, key))
                    if first_click:
                        previous = ranked
                    else:
                        self.assertEqual(previous, ranked, (view, key))
            self.page.click("#head button[data-k=missed]")
            target = self.table()[0]
            self.assertEqual(target[0], str(count))
            self.page.fill("#q", target[1].rstrip("*"))
            self.assertIn(target, self.table())
            self.assertEqual(self.page.inner_text("#pod"), podium)
            self.page.fill("#q", "")

    def test_F23_equal_totals_break_ties_by_name(self):
        week = "2026-12-07"
        self.gap_page({week: ["Mon", "Tue"]}, "2026-12-09T12:00:00Z")
        rows = [[day, i, name, points, pid] for day in ("Mon", "Tue")
                for i, name, points, pid in [(1, "Nova", 8, "P001"), (2, "Moon", 8, "P002")]]
        self.page.route("**/weeks/*.json", lambda r: r.fulfill(json={"week": week, "rows": rows}))
        for view in (week, "all"):
            self.open(h(view) + "/missed-asc")
            self.assertEqual([r[:2] for r in self.table()], [["1", "Moon"], ["2", "Nova"]])
            self.page.click("#head button[data-k=missed]")
            self.assertEqual([r[:2] for r in self.table()], [["2", "Nova"], ["1", "Moon"]])

    def test_F23_share_sort_links(self):
        week = h(D.weeks[0])
        for base, default in [("#all-time", "total-desc"), (week + "/by-day", "day-asc")]:
            self.open(base)
            keys = self.page.locator("#head button").evaluate_all("buttons => buttons.map(b => b.dataset.k)")
            for key in keys:
                for _ in range(2):
                    button = self.page.locator(f"#head button[data-k='{key}']")
                    button.click()
                    order = button.get_attribute("aria-sort")
                    token = key + ("-asc" if order == "ascending" else "-desc")
                    expected = base if token == default else base + "/" + token
                    self.assertEqual(self.page.evaluate("location.hash"), expected)
                    rows = self.table()
                    self.page.reload()
                    self.page.wait_for_selector("#rows tr")
                    self.assertEqual(button.get_attribute("aria-sort"), order)
                    self.assertEqual(self.table(), rows)
        self.go(week + "/missed-desc/ko")
        self.assertEqual(self.page.get_attribute("#head [data-k=missed]", "aria-sort"), "descending")
        self.page.click("#lang")
        self.assertTrue(self.page.url.endswith(week + "/missed-desc"))
        for suffix in ("", "/bogus-desc", "/day-asc"):
            self.go(week + suffix)
            self.assertTrue(self.page.url.endswith(week))
            self.assertEqual(self.page.get_attribute("#head [data-k=total]", "aria-sort"), "descending")

    def test_F24_search(self):
        self.open("#all-time")
        name = D.players("all")[0]["name"]
        part = name[1:4].upper()
        self.page.fill("#q", part)
        self.page.wait_for_timeout(100)
        names = [r[1].rstrip("*") for r in self.table()]
        self.assertIn(name, names)
        self.assertTrue(all(part.lower() in x.lower() for x in names))
        self.page.fill("#q", "zzqqxxnomatch")
        self.page.wait_for_timeout(100)
        self.assertEqual(self.table(), [["No commander matches that name."]])

    def test_F25_partial_marker(self):
        for v in VIEWS:
            self.open(h(v))
            got = {r[1].rstrip("*") for r in self.table() if re.search(r"(?<!\*)\*$", r[1]) or r[1].endswith("***")}
            want = {p["name"] for p in D.players(v) if p["part"] and v != "all"}
            if v == "all":
                self.assertTrue(self.page.is_hidden("#note1"))
            self.assertEqual(got, want, v)
            if want:
                self.assertTrue(self.page.inner_text("#note1").startswith("* "))

    def test_F26_irl_marker(self):
        for v in VIEWS:
            self.open(h(v))
            got = {r[1].rstrip("*") for r in self.table() if r[1].endswith("**")}
            want = {p["name"] for p in D.players(v) if p["irl"]}
            self.assertEqual(got, want, v)
            hidden = self.page.eval_on_selector("#note3", "e=>e.hidden")
            self.assertEqual(hidden, not want, v)

    def test_F27_names_by_view(self):
        for v in VIEWS:
            self.open(h(v))
            names = {r[1].rstrip("*") for r in self.table()}
            if v == "all":
                self.assertEqual(names, {D.current[p["id"]] for p in D.players("all")})
            else:
                last = {}
                for r in D.rows(v):
                    last[r["id"]] = r["name"]  # rows are in day order, so the last one wins
                self.assertEqual(names, set(last.values()), v)

    # ---------------------------------------------------------------- by day table

    def test_F28_by_day_rows(self):
        for v in D.weeks:
            self.open(f"#week-{v}/by-day")
            t = self.table()
            got = {r["d"] for r in D.rows(v)}
            self.assertEqual(len(t), 6, v)
            labels = {r[0].split("\n")[0].strip(): r for r in t}
            for d in DAYS:
                row = labels[EVENT[d]]
                if d in got:
                    self.assertEqual(len(row), 6)
                else:
                    missing = D.finished(v) or any(DAYS.index(k) > DAYS.index(d) for k in got)
                    self.assertEqual(row[1], "Missing" if missing else "Not counted yet", (v, d))

    def test_F29_by_day_numbers(self):
        for v in D.weeks:
            self.open(f"#week-{v}/by-day")
            t = {r[0].split("\n")[0].strip(): r for r in self.table()}
            L = D.players(v)
            for d in sorted({r["d"] for r in D.rows(v)}, key=DAYS.index):
                row = t[EVENT[d]]
                dt = wdate(v, d)
                self.assertIn(f"{d} {MON[dt.month - 1]} {dt.day}", row[0])
                e = [p for p in L if d in p["day"]]
                mn = D.min_for(v)
                top = None
                for p in e:
                    if top is None or p["day"][d] > top["day"][d]:
                        top = p
                self.assertEqual(row[1], short(sum(p["day"][d] for p in e)), (v, d))
                self.assertTrue(row[2].startswith(f"{sum(1 for p in e if p['day'][d] >= mn)} of {len(e)}"), (v, d, row[2]))
                self.assertEqual(row[3], str(sum(1 for p in e if p["day"][d] < mn)), (v, d))
                self.assertTrue(row[4].startswith(str(sum(1 for p in e if p["day"][d] == 0))), (v, d))
                self.assertEqual(row[5], f"{top['name']} {short(top['day'][d])}", (v, d))

    def test_F30_change_markers(self):
        for v in D.weeks:
            self.open(f"#week-{v}/by-day")
            prev = D.prev_week(v)
            marks = self.page.eval_on_selector_all("#rows tr", """rs=>rs.map(r=>[...r.querySelectorAll('.dlt')].map(s=>[s.className,s.innerText.trim(),s.title]))""")
            if not prev:
                self.assertTrue(all(m == [] for m in marks), v)
                self.assertTrue(self.page.eval_on_selector("#note4", "e=>e.hidden"))
                continue
            self.assertFalse(self.page.eval_on_selector("#note4", "e=>e.hidden"))
            t = self.table()
            cur, old = D.day_stats(v), D.day_stats(prev)
            for row, mk in zip(t, marks):
                d = next(k for k, ev in EVENT.items() if row[0].startswith(ev))
                if (v, d) not in cur or (prev, d) not in old:
                    continue
                ch, cn, _ = cur[(v, d)]
                oh, on, _ = old[(prev, d)]
                rd = js_round(ch / cn * 100 - oh / on * 100)
                cz = sum(1 for r in D.rows(v) if r["d"] == d and r["p"] == 0)
                oz = sum(1 for r in D.rows(prev) if r["d"] == d and r["p"] == 0)
                hit_m, zero_m = mk
                if rd == 0:
                    self.assertEqual(hit_m[1], "–")
                else:
                    self.assertEqual(hit_m[1], ("▲" if rd > 0 else "▼") + f"{abs(rd)}%")
                    self.assertIn("up" if rd > 0 else "dn", hit_m[0])
                self.assertIn(f"Last week: {oh} of {on}", hit_m[2])
                dz = cz - oz
                if dz == 0:
                    self.assertEqual(zero_m[1], "–")
                else:
                    self.assertEqual(zero_m[1], ("▲" if dz > 0 else "▼") + str(abs(dz)))
                    self.assertIn("dn" if dz > 0 else "up", zero_m[0])  # fewer zeros is better (green)
                self.assertEqual(zero_m[2], f"Last week: {oz}")

    def test_F31_totals_by_day_switch(self):
        v = D.weeks[0]
        self.open(h(v))
        self.page.click("#segD")
        self.page.wait_for_timeout(150)
        self.assertTrue(self.page.url.endswith(f"#week-{v}/by-day"))
        self.assertTrue(self.page.eval_on_selector("#q", "e=>e.hidden"))
        self.assertEqual(self.heads(), ["Day", "Alliance total", "Hit minimum", "Missed", "Zeros", "Top commander"])
        self.page.click("#segT")
        self.page.wait_for_timeout(150)
        self.assertTrue(self.page.url.endswith(f"#week-{v}"))
        self.assertFalse(self.page.eval_on_selector("#q", "e=>e.hidden"))
        self.go("#all-time")
        self.assertTrue(self.page.eval_on_selector("#seg", "e=>e.hidden"))

    # ---------------------------------------------------------------- layout

    def test_F32_sticky_bar_and_headings(self):
        self.open("#all-time")
        self.page.evaluate("window.scrollTo(0, 2500)")
        self.page.wait_for_timeout(300)
        self.assertGreater(self.page.evaluate("window.scrollY"), 1000)
        bar = self.page.eval_on_selector("#bar", "e=>e.getBoundingClientRect().toJSON()")
        th = self.page.eval_on_selector("#head th", "e=>e.getBoundingClientRect().toJSON()")
        self.assertLessEqual(abs(bar["top"]), 1)
        self.assertLessEqual(abs(th["top"] - bar["bottom"]), 2)

    def test_F33_phone_layout(self):
        ctx = self.browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        for hh in ["#all-time", h(D.weeks[0]), f"#week-{D.weeks[0]}/by-day", f"#week-{D.weeks[0]}/by-day/ko"]:
            page.goto(self.base + hh)
            page.wait_for_selector("#rows tr")
            page.wait_for_timeout(150)
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 390, hh)
            u = page.eval_on_selector(".unit", "e=>e.getBoundingClientRect().toJSON()")
            p = page.eval_on_selector("#view", "e=>e.getBoundingClientRect().toJSON()")
            b = page.eval_on_selector("#lang", "e=>e.getBoundingClientRect().toJSON()")
            mid = lambda r: (r["top"] + r["bottom"]) / 2  # noqa: E731
            self.assertLess(abs(mid(u) - mid(p)), 20, hh)
            self.assertLess(abs(mid(p) - mid(b)), 20, hh)
        ctx.close()

    # ---------------------------------------------------------------- footer

    def test_F34_footer(self):
        self.open()
        order = self.page.evaluate("""()=>{const a=document.getElementById('note2'),b=document.getElementById('src'),c=[...document.querySelectorAll('footer em')].find(e=>e.innerText.includes('Made in Palm Coast'));
          return [!!a&&!!b&&!!c, a.compareDocumentPosition(b)&4, b.compareDocumentPosition(c)&4, c.parentElement.innerText.trim(), a.innerText.slice(0,8)]}""")
        self.assertTrue(order[0])
        self.assertTrue(order[1] and order[2])
        self.assertEqual(order[3], "Made in Palm Coast 🌴")
        self.assertEqual(order[4], "Streaks:")

    # ---------------------------------------------------------------- quality

    def test_train_history(self):
        self.page.set_viewport_size({"width": 375, "height": 760})
        self.open()
        link = self.page.locator("footer a#trainHistory")
        self.assertEqual(link.all_text_contents(), ["🚂"])
        link.click()
        self.page.wait_for_selector("tbody tr")
        self.assertIn("noindex", self.page.locator('meta[name=robots]').get_attribute("content"))
        with (ROOT / "trains/data/alliance-trains.csv").open(encoding="utf-8", newline="") as f:
            history = list(csv.DictReader(f))
        self.assertEqual(self.page.locator("#since time").get_attribute("datetime"), history[0]["Arrival"][:10])
        def rows():
            return self.page.locator("tbody tr").evaluate_all("""rows => rows.map(r =>
                [r.querySelector('time').dateTime, r.querySelector('.name').textContent, r.querySelector('.count')?.textContent])""")
        self.assertEqual(self.page.locator("th").all_text_contents(), ["Conductor", "Total", "Last conducted"])
        self.assertEqual(self.page.locator("th").last.get_attribute("aria-sort"), "descending")
        self.assertEqual(self.page.locator("#history, #conductors").count(), 0)
        expected = defaultdict(list)
        for r in history:
            key = D.canon(r["Player ID"]) if r["Player ID"] else r["Conductor"]
            expected[key].append(r["Arrival"])
        ordered = sorted(expected, key=lambda key: max(expected[key]), reverse=True)
        self.assertEqual(rows(), [[max(expected[k])[:10], D.current.get(k, k), str(len(expected[k]))] for k in ordered])
        self.page.locator("th button").last.click()
        self.assertEqual([r[1] for r in rows()], [D.current.get(k, k) for k in reversed(ordered)])
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.page.fill("input", "dash potatoes")
        self.assertIn(D.current[D.canon("P030")], self.page.inner_text("tbody"))
        self.page.click(".expand-trips")
        self.assertEqual(self.page.locator(".expand-trips").first.get_attribute("aria-expanded"), "true")
        self.assertEqual(self.page.locator(".trips time").evaluate_all("a=>a.map(t=>t.dateTime)"),
                         [d[:10] for d in reversed(expected[D.canon("P030")])])
        self.assertIn("Dash Potatoes", self.page.inner_text("tbody"))
        self.page.click(".expand-trips")
        self.assertEqual(self.page.locator(".trips:visible").count(), 0)
        self.page.click("#lang")
        self.page.wait_for_selector("html[lang=ko] tbody tr")
        self.assertIn("연맹", self.page.inner_text("h1"))
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_train_empty_final_note_without_newline(self):
        self.page.route("**/alliance-trains.csv", lambda r: r.fulfill(body=(
            "Arrival,Conductor,Player ID,Note\n"
            "2026-12-14 10:00:00,Bongo,P033,\n"
            "2026-12-15 11:00:00,Bongo,P033,")))
        self.page.goto(self.base + "../trains/")
        self.page.wait_for_selector("tbody tr")
        self.assertEqual(self.page.locator(".count").all_text_contents(), ["2"])
        self.page.goto(self.base + "commander/?id=P033")
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.locator("#trains tbody tr").count(), 2)

    def test_train_history_aliases_and_sort(self):
        self.page.route("**/data/players.json", lambda r: r.fulfill(
            json={"players": {"P001": "Nova"}, "merged": {"P002": "P001"}}))
        self.page.route("**/alliance-trains.csv", lambda r: r.fulfill(body=(
            'Arrival,Conductor,Player ID,Note\r\n'
            '2026-12-17 22:00:00,"Nova, Jr.",P002,"old, name"\r\n'
            '2026-12-18 01:00:00,Nova,P001,\r\n'
            '2026-12-18 02:00:00,Guest,,No ID')))
        self.page.goto(self.base + "../trains/")
        self.page.wait_for_selector("tbody tr")
        self.assertEqual(self.page.locator(".name").all_text_contents(), ["Guest", "Nova"])
        self.page.locator("th button").nth(1).click()
        self.assertEqual(self.page.locator(".name").all_text_contents(), ["Nova", "Guest"])
        self.assertEqual(self.page.locator(".count").all_text_contents(), ["2", "1"])
        self.page.locator("th button").nth(1).click()
        self.assertEqual(self.page.locator(".count").all_text_contents(), ["1", "2"])
        self.page.locator("th button").first.click()
        self.assertEqual(self.page.locator(".name").all_text_contents(), ["Guest", "Nova"])
        self.page.locator("th button").first.click()
        self.assertEqual(self.page.locator(".name").all_text_contents(), ["Nova", "Guest"])
        self.page.fill("input", "Nova, Jr.")
        self.assertEqual(self.page.locator(".count").all_text_contents(), ["2"])

    def test_F39_commander_links(self):
        self.page.set_viewport_size({"width": 375, "height": 800})
        self.open("#all-time/ko")
        self.assertTrue(self.page.locator("#sum li:first-child a").count())
        self.assertEqual(self.page.locator("#pod a").count(), 0)
        self.page.click('#head [data-k="name"]')
        self.page.fill("#q", D.current["P033"])
        link = self.page.locator('#rows a[href*="id=P033"]')
        self.assertEqual(link.count(), 1)
        link.scroll_into_view_if_needed()
        scroll_y = self.page.evaluate("scrollY")
        link.click()
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.inner_text("h1"), D.current["P033"])
        self.assertEqual(self.page.get_attribute("html", "lang"), "ko")
        self.page.click("#back")
        self.page.wait_for_selector("#rows a")
        self.page.wait_for_function("y => Math.abs(scrollY-y)<3", arg=scroll_y, timeout=3000)
        self.assertTrue(self.page.url.endswith("#all-time/name-asc/ko"))
        self.assertEqual(self.page.input_value("#q"), D.current["P033"])
        self.assertEqual(self.page.get_attribute('#head [data-k="name"]', "aria-sort"), "ascending")
        self.open("#week-2026-12-14/by-day")
        self.assertEqual(self.page.locator("#rows .topc a").count(), 6)
        self.page.goto(self.base + "../trains/")
        self.page.wait_for_selector("tbody tr")
        self.page.fill("#search", "dash potatoes")
        self.page.click(".expand-trips")
        self.page.locator('.trips a[href*="id=P030"]').first.click()
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.inner_text("h1"), D.current["P030"])
        self.page.click("#back")
        self.page.wait_for_selector(".trips")
        self.assertEqual(self.page.input_value("#search"), "dash potatoes")

    def test_F43_profile_power_hq(self):
        self.page.set_viewport_size({"width": 320, "height": 700})
        url = self.base + "commander/?id=P033"
        self.page.route("**/data/alliance-roles.json", lambda route: route.fulfill(
            json={"2026-12-21": {"P033": "R4"}}))
        readings = {"P033": {"power": "128.6M", "hqLevel": "30", "observedOn": "2026-12-30"}}
        self.page.route("**/data/member-stats.json*", lambda route: route.fulfill(json=readings))
        self.page.goto(url)
        self.page.wait_for_selector("#dayRecord")
        self.assertNotIn("Week of Dec 21", self.page.inner_text(".identity"))
        self.assertEqual(self.page.inner_text("#power"), "128.6M")
        self.assertEqual(self.page.inner_text("#hqLevel"), "30")
        self.assertIn("Last updated Dec 30, 2026", self.page.inner_text("#memberUpdated"))
        self.assertEqual(self.page.locator("#memberUpdated").evaluate("e=>getComputedStyle(e).fontStyle"), "italic")
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.page.click("#lang")
        self.assertIn("2026. 12. 30.", self.page.inner_text("#memberUpdated"))
        self.assertIn("본부", self.page.inner_text("#memberStats"))
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        readings["P033"]["dates"] = {"power": "2026-12-23", "hqLevel": "2026-12-30"}
        self.page.goto(url)
        self.page.wait_for_selector("#dayRecord")
        self.assertIn("Dec 23", self.page.inner_text("#powerLabel"))
        self.assertNotIn("Dec 23", self.page.inner_text("#hqLabel"))
        del readings["P033"]["dates"]
        readings["P033"]["power"] = ""
        self.page.goto(url)
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.inner_text("#power"), "—")
        self.assertEqual(self.page.inner_text("#hqLevel"), "30")
        readings.clear()
        self.page.goto(url)
        self.page.wait_for_selector("#dayRecord")
        self.assertTrue(self.page.is_hidden("#memberStats"))

    def test_F43_undated_earliest_member(self):
        self.page.route("**/data/member-stats.json*", lambda route: route.fulfill(json={}))
        self.page.goto(self.base + "commander/?id=P015")
        self.page.wait_for_selector("#dayRecord")
        self.assertTrue(self.page.is_visible("#joined"))
        self.assertEqual(self.page.inner_text("#joined"), "Joined —")
        self.page.click("#lang")
        self.assertEqual(self.page.inner_text("#joined"), "가입일 —")
        self.assertIsNone(self.page.get_attribute("#joinedDate", "datetime"))

    def test_F43_profile_joined(self):
        self.page.set_viewport_size({"width": 320, "height": 700})
        url = self.base + "commander/?id=P079"
        member = {"power": "72.6M", "hqLevel": "30", "observedOn": "2026-12-30"}
        self.page.route("**/data/member-stats.json*", lambda route: route.fulfill(json={"P079": member}))
        def load():
            self.page.goto(url)
            self.page.wait_for_selector("#dayRecord")
        load()
        self.assertEqual(self.page.inner_text("#hqLabel"), "HQ")
        self.assertTrue(self.page.is_hidden("#joined"))
        member["joined"] = {"approximateJoinDate": "2026-04-27", "daysAgo": 248,
                            "observedOn": "2026-12-31", "source": "screenshot"}
        load()
        self.assertIn("Apr 27, 2026", self.page.inner_text("#joined"))
        self.assertIn("Dec 30, 2026", self.page.inner_text("#memberUpdated"))
        self.assertEqual(self.page.locator("button#joined, #joinedNote").count(), 0)
        self.page.click("#lang")
        self.assertIn("가입", self.page.inner_text("#joined"))
        self.assertIn("2026. 4. 27.", self.page.inner_text("#joined"))
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        member.clear()
        member["joined"] = {"approximateJoinDate": "2026-12-31", "daysAgo": 0,
                            "observedOn": "2026-12-31", "source": "manual"}
        load()
        self.assertIn("Dec 31, 2026", self.page.inner_text("#joined"))
        self.assertTrue(self.page.is_hidden("#memberUpdated"))
        self.assertTrue(self.page.is_hidden("#power"))

    def test_F44_commander_total_kills(self):
        url = self.base + "commander/?id=P033"
        member = {"kills": {"total": 6012027, "week": "2026-12-21"}}
        self.page.route("**/data/member-stats.json*", lambda r: r.fulfill(json={"P033": member}))
        self.page.set_viewport_size({"width": 320, "height": 720})
        self.page.goto(url)
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.locator("#totalKills").all_text_contents(), ["6,012,027"])
        self.assertIn("Week of Dec 21", self.page.inner_text("#killsNote"))
        self.assertTrue(self.page.is_hidden("#memberStats"))
        self.page.click("#lang")
        self.assertIn("총 처치 수", self.page.inner_text("#killsLabel"))
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        member["kills"] = {"total": 0, "observedOn": "2027-01-03"}
        self.page.goto(url)
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.inner_text("#totalKills"), "0")
        self.assertIn("Jan 3, 2027", self.page.inner_text("#killsNote"))
        member.clear()
        self.page.goto(url)
        self.page.wait_for_selector("#dayRecord")
        self.assertTrue(self.page.is_hidden("#killsMetric"))

    def test_commander_profile(self):
        self.page.set_viewport_size({"width": 375, "height": 800})
        url = self.base + "commander/?id=P033"
        self.assertTrue(self.page.goto(url).ok)
        self.page.wait_for_selector("#dayRecord")
        self.assertIn("noindex", self.page.locator("meta[name=robots]").get_attribute("content"))
        self.page.route("https://fonts.googleapis.com/**", lambda r: r.abort())
        for player in D.players("all"):
            pid = player["id"]
            self.page.goto(self.base + "commander/?id=" + pid, wait_until="domcontentloaded")
            self.page.wait_for_selector("#dayRecord")
            self.assertEqual(self.page.inner_text("h1"), D.current[pid])
            for field, key in (("current", "cur"), ("best", "best"), ("missed", "missed"), ("zeros", "zeros")):
                self.assertEqual(self.page.text_content("#" + field), str(player[key]), pid)
            daily = [r for r in D.H if r["id"] == pid]
            weekly = defaultdict(list)
            for r in daily:
                weekly[r["w"]].append(r["p"])
            self.assertEqual(self.page.locator("#dayRecord").get_attribute("data-score"), str(max(r["p"] for r in daily)))
            top = max((sum(points) for points in weekly.values() if len(points) == 6), default=None)
            self.assertEqual(self.page.locator("#weekRecord").get_attribute("data-score"), str(top) if top is not None else None)
        self.page.goto(self.base + "commander/?id=P033", wait_until="domcontentloaded")
        self.page.wait_for_selector("#dayRecord")
        self.page.click("#trains summary")
        self.assertIn("BongoClaus69", self.page.inner_text("#trains"))
        self.page.click("#scores summary")
        self.assertEqual(self.page.locator("#scores tbody tr").count(), sum(r["id"] == "P033" for r in D.H))
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))
        self.page.click("#lang")
        self.assertEqual(self.page.locator("html").get_attribute("lang"), "ko")
        self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_commander_profile_missing_days(self):
        self.gap_page({"2026-12-07": ["Mon", "Tue", "Thu", "Fri", "Sat"]}, "2026-12-14T20:00:00Z")
        self.assertTrue(self.page.goto(self.base + "commander/?id=P001").ok)
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.inner_text("#current"), "5")
        self.assertIsNone(self.page.locator("#weekRecord").get_attribute("data-score"))
        self.page.goto(self.base + "commander/?id=P002", wait_until="domcontentloaded")
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.inner_text("#current"), "2")
        self.assertEqual(self.page.inner_text("#zeros"), "1")
        self.assertEqual(self.page.inner_text("#missed"), "1")
        self.assertEqual(self.page.locator("#calendar .cell").all_text_contents(), ["✓", "✓", "?", "0", "✓", "✓"])
        self.page.click("#calendar .unrecorded")
        self.assertIn("Data not recorded", self.page.inner_text("#info"))
        self.page.click("#lang")
        self.page.click("#calendar .unrecorded")
        self.assertIn("데이터 미기록", self.page.inner_text("#info"))

    def test_F42_consistency_states(self):
        week = "2026-12-28"
        self.page.set_viewport_size({"width": 375, "height": 812})
        self.gap_page({week: ["Mon", "Tue"]}, "2026-12-31T01:59:00Z")
        rows = [["Mon", 1, "Nova", 10, "P001"], ["Tue", 1, "Moon", 0, "P002"]]
        self.page.route("**/weeks/*.json", lambda r: r.fulfill(json={"week": week, "rows": rows}))
        self.page.goto(self.base + "commander/?id=P001")
        cells = self.page.locator("#calendar .cell")
        cells.first.wait_for()
        self.assertEqual(cells.all_text_contents(), ["✓", "–", "", "", "", ""])
        self.assertIn("Not on roster", cells.nth(1).get_attribute("aria-label"))
        self.assertIn("Upcoming", cells.nth(3).get_attribute("aria-label"))
        cells.nth(2).click()
        self.assertIn("In progress", self.page.inner_text("#info"))
        self.page.clock.set_fixed_time("2026-12-31T02:00:00Z")
        self.page.evaluate("window.dispatchEvent(new Event('focus'))")
        self.assertIn("Not counted yet", self.page.inner_text("#info"))
        self.assertEqual(cells.all_text_contents(), ["✓", "–", "", "", "", ""])
        self.assertEqual(self.page.inner_text("#rate"), "1 of 1 days met minimum")
        for lang in ("en", "ko"):
            if lang == "ko":
                self.page.click("#lang")
            words = ["Met minimums", "Missed minimums", "Zero points", "Data not recorded"] if lang == "en" else [
                "최소 기준 달성", "최소 기준 미달", "0점", "데이터 미기록"]
            for word in words:
                self.assertIn(word, self.page.inner_text("#legend"))
            self.assertEqual(self.page.locator("#legend i").all_text_contents()[-3:], ["–", "?", ""])
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertIn("명단에 없음", cells.nth(1).get_attribute("aria-label"))
        self.assertIn("아직 집계 안 됨", cells.nth(2).get_attribute("aria-label"))
        self.assertIn("진행 중", cells.nth(3).get_attribute("aria-label"))
        self.assertIn("예정", cells.nth(4).get_attribute("aria-label"))

    def test_F42_shared_duel_calendar(self):
        self.open("#all-time")
        def calendar(captured, through, active):
            return self.page.evaluate("""async ([captured, through, active]) => {
                const {duelWeekCalendar} = await import('/shared/alliance-duel.js');
                const result = duelWeekCalendar('2026-12-28', new Set(captured), through, active);
                return [result.status, result.missingDays, result.days.map(d => [d.date, d.state])];
            }""", [captured, through, active])

        status, missing, days = calendar(["Mon", "Wed"], "2026-12-30", "2027-01-01")
        self.assertEqual((status, missing), ("progress", ["Tue"]))
        self.assertEqual(days, [["2026-12-28", "recorded"], ["2026-12-29", "missing"],
                                ["2026-12-30", "recorded"], ["2026-12-31", "pending"],
                                ["2027-01-01", "active"], ["2027-01-02", "upcoming"]])
        self.assertEqual(calendar(DAYS, "2027-01-02", "2027-01-03")[:2], ["complete", []])
        for through, active in [("2026-12-31", "2027-01-03"), ("2027-01-04", "2027-01-01")]:
            self.assertEqual(calendar(DAYS[:4], through, active)[:2], ["incomplete", ["Fri", "Sat"]])
        self.assertEqual(calendar(["Mon", "Sat"], "2027-01-02", "2027-01-02")[:2],
                         ["incomplete", ["Tue", "Wed", "Thu", "Fri"]])

    def test_F42_pending_days_match_rankings(self):
        # Monday to Friday stay viewable in game after the 9 PM reset, so a day
        # is only lost once a later day is captured or the week closes.
        week = "2026-12-28"
        self.gap_page({week: ["Mon", "Wed"]}, "2027-01-03T01:59:00Z")
        cells = self.page.locator("#calendar .cell")
        for closed in (False, True):
            if closed:
                self.page.clock.set_fixed_time("2027-01-03T02:00:00Z")
            self.open(h(week) + "/by-day")
            by_day = dict(zip(DAYS, self.table()))
            self.page.goto(self.base + "commander/?id=P001")
            cells.first.wait_for()
            for i, day in enumerate(DAYS):
                if day in ("Mon", "Wed"):
                    continue
                missing = by_day[day][1] == "Missing"
                self.assertEqual(missing, closed or day == "Tue", (day, closed))
                self.assertEqual(cells.nth(i).inner_text(), "?" if missing else "", (day, closed))
                label = "Data not recorded" if missing else "In progress" if day == "Sat" else "Not counted yet"
                self.assertIn(label, cells.nth(i).get_attribute("aria-label"), (day, closed))

    def test_unavailable_train_history_is_not_zero_trips(self):
        self.page.route("**/alliance-trains.csv", lambda r: r.abort())
        self.page.goto(self.base + "commander/?id=P033")
        self.page.wait_for_selector("#dayRecord")
        self.assertIn("Unavailable", self.page.inner_text("#trains summary"))

    def test_commander_identity_across_views(self):
        week = "2026-12-14"
        self.page.route("**/data/players.json", lambda r: r.fulfill(json={
            "players": {"P001": "Nova", "P003": "Sky"}, "merged": {"P002": "P001"}}))
        self.page.route("**/rankings/data/index.json", lambda r: r.fulfill(json={
            "weeks": [{"week": week, "min": 10}]}))
        self.page.route("**/weeks/*.json", lambda r: r.fulfill(json={"week": week, "rows": [
            ["Mon", 1, "Moon", 15, "P002"], ["Mon", 2, "Sky", 0, "P003"],
            ["Tue", 1, "Nova", 20, "P001"], ["Tue", 2, "Sky", 11, "P003"]]}))
        self.page.route("**/alliance-trains.csv", lambda r: r.fulfill(body=(
            "Arrival,Conductor,Player ID,Note\n2026-12-14 10:00:00,Moon,P002,\n"
            "2026-12-15 11:00:00,Nova,P001,\n2026-12-16 12:00:00,Moon,,Unknown ID")))
        self.open("#all-time")
        self.assertEqual(len(self.table()), 2)
        self.assertEqual(self.table()[0][2:], ["35", "—", "18", "0", "0", "2", "2"])
        self.page.goto(self.base + "commander/?id=P002")
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.inner_text("h1"), "Nova")
        self.assertIn("Moon", self.page.inner_text("#alias"))
        self.assertEqual(self.page.inner_text("#current"), "2")
        self.assertEqual(self.page.locator("#trains tbody tr").count(), 2)
        self.page.goto(self.base + "../trains/")
        self.page.wait_for_selector("tbody tr")
        self.assertEqual(self.page.locator(".name").all_text_contents(), ["Moon", "Nova"])
        self.assertEqual(self.page.locator("a.name").all_text_contents(), ["Nova"])
        self.assertTrue(self.page.get_attribute("a.name", "href").endswith("commander/?id=P001"))
        self.assertEqual(self.page.locator(".count").all_text_contents(), ["1", "2"])

    def test_duel_streak_cutoff_and_changed_minimum(self):
        first, second = "2026-12-07", "2026-12-14"
        self.page.route("**/data/players.json", lambda r: r.fulfill(json={
            "players": {"P001": "Nova", "P002": "Moon"}}))
        self.page.route("**/rankings/data/index.json", lambda r: r.fulfill(json={
            "weeks": [{"week": first, "min": 10}, {"week": second, "min": 20}]}))
        fixtures = {
            first: [["Fri", 1, "Nova", 10, "P001"], ["Sat", 1, "Nova", 10, "P001"]],
            second: [["Mon", 1, "Nova", 15, "P001"], ["Wed", 1, "Nova", 21, "P001"],
                     ["Thu", 1, "Moon", 24, "P002"], ["Fri", 1, "Nova", 20, "P001"]]}
        def serve_week(route):
            week = Path(route.request.url).stem
            route.fulfill(json={"week": week, "rows": fixtures[week]})
        self.page.route("**/weeks/*.json", serve_week)
        self.open(h(first))
        self.assertEqual(self.table()[0][2:], ["20", "—", "0", "0", "2", "2"])
        self.go(h(second))
        self.assertEqual(self.table()[0][2:], ["56", "—", "0", "1", "1", "2"])
        self.go("#all-time")
        self.assertEqual(self.table()[0][2:], ["76", "—", "15", "0", "1", "1", "2"])
        self.page.goto(self.base + "commander/?id=P001")
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual([self.page.inner_text("#" + k) for k in ("missed", "current", "best")], ["1", "1", "2"])
        self.assertIsNone(self.page.locator("#weekRecord").get_attribute("data-score"))
        self.assertEqual(self.page.locator("#calendar .cell").all_text_contents()[-6:], ["!", "?", "✓", "–", "✓", "?"])

    def test_F35_no_script_errors(self):
        for v in VIEWS:
            for suffix in ["", "/by-day", "/ko", "/by-day/ko"]:
                if v == "all" and "by-day" in suffix:
                    continue
                self.open(h(v) + suffix)
        self.assertEqual(self.errors, [])

    def test_F36_snapshots(self):
        r = subprocess.run([sys.executable, str(ROOT / "tests/test_pages.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_F37_data_integrity(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools/verify.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        r = subprocess.run([sys.executable, "-m", "unittest", "tests/test_verify.py"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def gap_page(self, weeks, instant):
        self.page.clock.set_fixed_time(instant)
        self.page.route("**/rankings/data/index.json", lambda route: route.fulfill(
            json={"weeks": [{"week": w, "min": 10} for w in weeks]}))
        self.page.route("**/data/players.json", lambda route: route.fulfill(
            json={"players": {"P001": "Nova", "P002": "Moon"}}))
        def week_data(route):
            w = Path(route.request.url).stem
            rows = []
            for day in weeks[w]:
                rows.append([day, 1, "Nova", 20, "P001"])
                rows.append([day, 2, "Moon", 0 if day == "Thu" else 10, "P002"])
            route.fulfill(json={"week": w, "rows": rows})
        self.page.route("**/weeks/*.json", week_data)

    def test_F38_partial_week_keeps_daily_results(self):
        week, following = "2026-12-07", "2026-12-14"
        self.gap_page({week: ["Mon", "Tue", "Thu", "Fri", "Sat"], following: ["Mon"]},
                      "2026-12-14T20:00:00Z")
        self.open(h(week))
        self.assertEqual(self.table()[0][2:], ["100", "—", "0", "0", "5", "5"])
        self.assertEqual(self.table()[1][2:], ["40", "—", "1", "1", "2", "2"])
        self.assertEqual(self.page.inner_text("#weekStatus"), "5 of 6 days recorded · Research data unavailable")
        self.assertIn("recorded day", self.page.inner_text("#figs"))
        self.go(h(week) + "/by-day")
        self.assertIn("Missing", self.page.inner_text("#rows"))
        self.assertEqual(self.table()[2][1], "Missing")
        self.assertIn("missing", self.page.locator("#days .dy").nth(2).get_attribute("title"))
        self.assertIn("missing", self.page.locator("#days .dy .sr").nth(2).text_content())
        self.go(h(week) + "/ko")
        self.assertEqual(self.page.inner_text("#weekStatus"), "6일 중 5일 집계 · 테크 연구 기록 없음")
        self.go(h(following))
        self.assertTrue(self.page.is_hidden("#weekStatus"))
        self.assertEqual(self.table()[0][-2:], ["6", "6"])
        self.go("#all-time")
        self.assertEqual(self.table()[0][2:], ["120", "—", "20", "0", "0", "6", "6"])

    def test_F38_unavailable_events_on_phone(self):
        self.page.set_viewport_size({"width": 375, "height": 800})
        week = "2026-12-21"
        self.gap_page({week: DAYS[:4]}, "2026-12-27T02:01:00Z")
        self.open(h(week))
        for suffix, expected in [
            ("", "4 of 6 days recorded · Mobilization and Buster data unavailable"),
            ("/ko", "6일 중 4일 집계 · 전면 준비, 적군 토벌 기록 없음"),
        ]:
            if suffix:
                self.go(h(week) + suffix)
            status = self.page.locator("#weekStatus")
            self.assertTrue(status.is_visible())
            self.assertEqual(status.inner_text(), expected)
            self.assertNotIn("연맹 1위" if suffix else "led the alliance", self.page.inner_text("#sum"))
            self.assertIn("최소 기준 1회 미달" if suffix else "missed minimums", self.sum_lines()[0])
            self.assertTrue(status.evaluate("el => el.scrollWidth <= el.clientWidth"))

    def test_F38_missing_saturday_at_reset(self):
        week = "2026-12-07"
        self.gap_page({week: DAYS[:-1]}, "2026-12-13T01:59:00Z")
        self.open(h(week) + "/by-day")
        self.assertIn("Not counted yet", self.page.inner_text("#rows"))
        self.assertIn("leads the alliance", self.sum_lines()[0])
        self.page.clock.set_fixed_time("2026-12-13T02:00:00Z")
        self.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        self.assertEqual(self.page.inner_text("#weekStatus"), "5 of 6 days recorded · Buster data unavailable")
        self.assertNotIn("led the alliance", self.page.inner_text("#sum"))
        self.assertIn("Missing", self.page.inner_text("#rows"))

    def test_F40_duel_strategy(self):
        self.page.set_viewport_size({"width": 375, "height": 800})
        weeks = {"2026-12-07": DAYS, "2026-12-14": DAYS, "2026-12-21": DAYS[:4]}
        self.gap_page(weeks, "2026-12-27T03:00:00Z")
        self.page.route("**/rankings/data/index.json", lambda route: route.fulfill(json={
            "weeks": [{"week": w, "min": 10} for w in weeks],
            "strategyByWeek": {"2026-12-14": "win", "2026-12-21": "save", "2026-12-28": "win"},
        }))
        self.open()
        self.assertEqual(self.page.input_value("#view"), "2026-12-21")
        self.assertEqual(self.page.locator('#view option[value="2026-12-28"]').count(), 0)
        self.assertIn("Mobilization and Buster", self.page.inner_text("#weekStatus"))
        for week, en, ko in [("2026-12-21", "Save week", "저축 주간"), ("2026-12-14", "Win week", "승리 목표 주간")]:
            for suffix, label in [("", en), ("/ko", ko)]:
                self.go(h(week) + suffix)
                self.assertEqual(self.page.locator("#duelStrategy").count(), 1)
                self.assertEqual(self.page.inner_text("#duelStrategy"), label)
                self.assertTrue(self.page.is_visible("#duelStrategy"))
        for view in (h("2026-12-07"), "#all-time"):
            self.go(view)
            self.assertTrue(self.page.is_hidden("#duelStrategy"))

        self.page.set_viewport_size({"width": 320, "height": 800})
        self.page.goto(self.base + "commander/?id=P001")
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.locator("#calendar .week").count(), 3)
        for labels in (["Win week", "Save week"], ["승리 목표 주간", "저축 주간"]):
            badges = self.page.locator("button.week")
            self.assertEqual(badges.count(), 2)
            self.assertEqual(badges.locator(".strategy").all_text_contents(), ["W", "S"])
            for i, label in enumerate(labels):
                self.assertEqual(badges.nth(i).get_attribute("title"), label)
                badges.nth(i).click()
                self.assertIn(label, self.page.inner_text("#info"))
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            self.page.click("#lang")

    def test_F41_commander_alliance_role(self):
        self.page.set_viewport_size({"width": 375, "height": 800})
        history = json.loads((ROOT / "data/alliance-roles.json").read_text(encoding="utf-8"))
        latest = {D.canon(pid): role for pid, role in history[max(history)].items()}
        self.open("#week-2026-12-14")
        self.go("#all-time")
        displayed = self.page.locator("#rows .cm").evaluate_all("""cells => Object.fromEntries(
            cells.map(cell => [new URL(cell.querySelector('a').href).searchParams.get('id'),
                               cell.querySelector('.alliance-role')?.dataset.role ?? null]))""")
        self.assertEqual(displayed, {pid: latest.get(pid) for pid in {row["id"] for row in D.H}})

        self.page.goto("about:blank")
        # Freeze the rankings period so later roster changes cannot remove the example commander.
        self.page.route("**/rankings/data/index.json", lambda r: r.fulfill(json={
            "weeks": [D.weeks_meta[w] for w in sorted(D.weeks) if w <= "2026-12-28"]
        }))
        self.page.route("**/data/alliance-roles.json", lambda r: r.fulfill(json={
            "2026-12-14": {"P033": "R2", "P027": "R3"}, "2026-12-21": {"P033": "R4"}
        }))
        self.open("#week-2026-12-14")
        badge = self.page.locator('#rows .cm:has(a[href*="id=P033"]) .alliance-role')
        self.assertEqual(badge.count(), 1)
        self.assertEqual(badge.get_attribute("data-role"), "R2")
        self.assertTrue(badge.is_visible())
        self.go("#week-2026-12-28")
        self.assertEqual(badge.count(), 1)
        self.assertEqual(badge.get_attribute("data-role"), "R4")
        self.assertIn("2026-12-21", badge.get_attribute("title"))
        self.assertEqual(self.page.locator("#rows .alliance-role").count(), 1)
        self.assertTrue(badge.evaluate("el => el.previousElementSibling.matches('a.profile-link')"))
        for width in (320, 375, 390):
            self.page.set_viewport_size({"width": width, "height": 800})
            self.assertTrue(self.page.locator(".scroll").evaluate("el => el.scrollWidth <= el.clientWidth"))
            self.assertTrue(badge.evaluate("""el => {
                const rect = el.getBoundingClientRect(), cell = el.closest('td').getBoundingClientRect();
                return rect.left >= cell.left && rect.right <= cell.right;
            }"""))
        self.go("#week-2026-12-07")
        self.assertEqual(self.page.locator(".alliance-role").count(), 0)
        self.go("#all-time/ko")
        self.assertEqual(badge.get_attribute("data-role"), "R4")
        self.assertEqual(self.page.locator(".alliance-role").count(), 1)
        self.assertIn("연맹", badge.get_attribute("aria-label"))
        self.page.goto(self.base + "commander/?id=P033")
        self.page.wait_for_selector("#dayRecord")
        self.assertEqual(self.page.get_attribute("h1 .alliance-role", "data-role"), "R4")
        self.page.click("#lang")
        self.assertIn("2026-12-21", self.page.get_attribute("h1 .alliance-role", "title"))
        self.page.route("**/data/alliance-roles.json", lambda r: r.abort())
        self.open("#all-time")
        self.assertEqual(self.page.locator(".alliance-role").count(), 0)

    def test_F45_alliance_reference(self):
        from tempfile import TemporaryDirectory
        from tools.build_site import build
        with TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            build(site, "a" * 40)
            tables = json.loads((site / "ai/alliance.json").read_text())["tables"]
            strategies = json.loads((ROOT / "rankings/data/index.json").read_text()).get("strategyByWeek", {})
            by_day = defaultdict(set)
            exempt = {w: {D.canon(pid) for pid in meta.get("irl", [])} for w, meta in D.weeks_meta.items()}
            for r in D.H:
                by_day[r["dn"]].add(r["id"])
            dates = sorted(by_day)
            for before, after in zip(dates, dates[1:]):
                week = next(r["w"] for r in D.H if r["dn"] == after)
                exempt[week].update(by_day[after] - by_day[before])
            self.assertEqual({r["id"] for r in tables["review"]}, by_day[dates[-1]])
            for row in tables["review"]:
                eligible = [r for r in D.H if r["id"] == row["id"] and row["id"] not in exempt[r["w"]]]
                for plan in ("win", "save", "all"):
                    rows = [r for r in eligible if plan == "all" or strategies.get(r["w"]) == plan]
                    self.assertEqual(row[plan + "Days"], len(rows))
                    self.assertEqual(row[plan + "Misses"], sum(r["p"] < r["min"] for r in rows))
                    self.assertEqual(row[plan + "Zeros"], sum(r["p"] == 0 for r in rows))
                    if rows:
                        self.assertAlmostEqual(row[plan + "Avg"], sum(r["p"] for r in rows)/len(rows), delta=0.5)
                    else:
                        self.assertIsNone(row[plan + "Avg"])
            self.page.set_viewport_size({"width": 375, "height": 800})
            self.page.goto((site / "ai/index.html").as_uri())
            self.assertEqual(self.page.locator("#review tbody tr").count(), len(tables["review"]))
            headers = self.page.locator("#review th").all_text_contents()
            cells = self.page.locator("#review tbody tr").evaluate_all(
                "rows => rows.map(r => Array.from(r.cells, c => c.textContent))")
            displayed = {row[0]: dict(zip(headers, row)) for row in cells}
            official = {p["id"]: p for p in D.players("all")}
            for review in tables["review"]:
                row = displayed[review["id"]]
                player = official[review["id"]]
                for label, field in [("Recorded days", "days"), ("Official misses", "missed"),
                                     ("Official zeros", "zeros"), ("VS rank", "rank"),
                                     ("Current streak", "cur"), ("Best streak", "best")]:
                    self.assertEqual(row[label], str(player[field]))
                for label, field in [("Eligible days", "allDays"), ("Review misses", "allMisses"),
                                     ("Review zeros", "allZeros"), ("Review avg/day", "allAvg")]:
                    self.assertEqual(row[label], str(review[field]) if review[field] is not None else "—")
            self.assertEqual(self.page.locator("#scores").count(), 0)
            self.assertLess(len(self.page.inner_text("body")), 20000)
            self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_F46_profile_standings(self):
        self.open("#all-time/avg-desc")
        self.assertEqual(self.heads()[4], "Avg VS")
        players = D.players("all")
        current = [p for p in players if not p["former"]]
        def average(p):
            return int(p["total"] / p["days"] + 0.5)
        ordered = sorted(players, key=lambda p: (p["former"], -average(p), -p["total"], p["name"].casefold()))
        rows = self.table()
        self.assertEqual([(r[1], r[4]) for r in rows], [(p["name"], f'{average(p):,}') for p in ordered])
        positions = {r[1]: r[0] for r in rows}
        self.assertEqual([r[0] for r in rows[:len(current)]], [str(i+1) for i in range(len(current))])
        self.page.click("[data-k=avg]")
        self.assertEqual(self.table()[:len(current)], rows[:len(current)][::-1])
        for width in (320, 390, 620):
            self.page.set_viewport_size({"width": width, "height": 800})
            self.assertTrue(self.page.evaluate("roster.offsetWidth <= roster.parentElement.clientWidth"))
        self.go(h(D.weeks[0]) + "/avg-desc")
        self.assertNotIn("Avg VS", self.heads())
        self.page.set_viewport_size({"width": 320, "height": 700})
        first, second = current[0]["id"], current[1]["id"]
        readings = {first: {"power": "72.6M", "kills": {"total": 0, "week": "2026-12-21"}},
                    second: {"power": "128,600,000", "kills": {"total": 45, "week": "2026-12-21"}},
                    current[2]["id"]: {"power": "50.1M"},  # No Kills observation.
                    next(p["id"] for p in players if p["former"]): {"power": "222.2M"}}
        self.page.route("**/data/member-stats.json*", lambda route: route.fulfill(json=readings))
        for p in (current[0], current[1], current[-1], current[-2]):
            pid = p["id"]
            self.page.goto(self.base + "commander/?id=" + pid)
            self.page.wait_for_selector("#dayRecord")
            self.assertEqual(self.page.locator("#standings strong").all_text_contents(),
                             (["#2", "#2"] if pid == first else ["#1", "#1"] if pid == second else ["—", "—"])
                             + [f'#{p["rank"]}', '#' + positions[p["name"]]])
            buttons = self.page.locator("#standings button")
            for i, value in enumerate((readings.get(pid, {}).get("power"), 0 if pid == first else 45,
                                       p["total"], average(p))):
                button = buttons.nth(i)
                if i < 2 and pid not in readings:
                    self.assertTrue(button.is_disabled())
                    continue
                button.click()
                info = self.page.inner_text("#standingInfo")
                self.assertIn(value if isinstance(value, str) else f"{value:,}", info)
                self.assertIn("of " + str((3, 2, len(current), len(current))[i]), info)
            buttons.last.click()
            self.assertEqual(self.page.text_content("#standingInfo"), "")
            self.page.click("#lang")
            self.assertIn("평균", buttons.last.inner_text())
            self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > innerWidth"))

    def test_every_feature_has_a_test(self):
        listed = set(re.findall(r"\*\*(F\d\d)\*\*", (ROOT / "rankings/FEATURES.md").read_text(encoding="utf-8")))
        tested = {m[5:8] for m in dir(self) if m.startswith("test_F")}
        self.assertEqual(listed, tested)


if __name__ == "__main__":
    unittest.main()
