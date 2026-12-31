"""Proves tools/verify.py catches tampering. Each test changes one thing in a scratch copy and expects a failure.

Run from the repo root:  python3 -m unittest tests/test_verify.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_verify(repo, *args):
    return subprocess.run([sys.executable, str(repo / "tools" / "verify.py"), *args], capture_output=True, text=True)


class CommanderIdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        shutil.copytree(ROOT / "tools", self.repo / "tools")
        (self.repo / "docs").mkdir()
        (self.repo / "docs/player-notes.csv").write_text("Player ID,Note\n", encoding="utf-8")
        (self.repo / "data").mkdir()
        (self.repo / "rankings/data/weeks").mkdir(parents=True)
        self.players = {"players": {"P001": "Nova", "P002": "Moon"}, "merged": {"P003": "P001"}}
        self.weeks = []
        self.fingerprints = {}

    def add_week(self, monday, entries):
        self.weeks.append({"week": monday, "min": 10})
        folder = self.repo / "rankings/captures" / monday
        folder.mkdir(parents=True)
        rows = [["Mon", i, name, 100 - i, pid] for i, (name, pid) in enumerate(entries, 1)]
        with (folder / "mon.csv").open("w") as f:
            f.write("Rank,Commander,Points\n")
            for _, rank, name, points, _ in rows:
                f.write(f"{rank},{name},{points}\n")
        capture = folder / "mon.csv"
        self.fingerprints[str(capture.relative_to(self.repo))] = hashlib.sha256(capture.read_bytes()).hexdigest()
        path = self.repo / "rankings/data/weeks" / f"{monday}.json"
        path.write_text(json.dumps({"week": monday, "rows": rows}))

    def check_identities(self):
        (self.repo / "data/players.json").write_text(json.dumps(self.players))
        (self.repo / "rankings/data/index.json").write_text(json.dumps({"weeks": self.weeks}))
        (self.repo / "locks.json").write_text(json.dumps({"files": self.fingerprints}))
        return run_verify(self.repo)

    def prepare_members(self):
        self.add_week("2026-12-21", [("Nova", "P001"), ("Moon", "P002")])
        self.assertEqual(self.check_identities().returncode, 0)
        self.capture = self.repo / "members/captures/2026-12-21.csv"
        self.mapping = self.repo / "members/identities/2026-12-21.json"
        self.shot = self.repo / "screenshots/klzn-members/2026-12-21/members_01.png"
        for path in (self.capture, self.mapping, self.shot):
            path.parent.mkdir(parents=True)
        self.capture.write_text('Commander,Power,HQ Level\nMoon,"12,345",30\nNova,,\n')
        self.kills = self.repo / "kills/captures/2026-12-21.csv"
        for name, contents in {
            "members/roles/2026-12-21.json": '{"P001":"R5","P002":"R1"}',
            "kills/captures/2026-12-21.csv": "Rank,Commander,Kills\n1,Nova,200\n2,Moon,100\n",
            "kills/identities/2026-12-21.csv": "Rank,Player ID\n1,P001\n2,P002\n",
            "screenshots/klzn-kills/2026-12-21/kills_01.jpg": "original",
            "data/alliance-roles.json": '{"2026-12-21":{"P001":"R5","P002":"R4"}}',
        }.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(contents)
        self.metadata = {"observedOn": "2026-12-30", "memberCount": 2,
                         "playerIds": {"Nova": "P001", "Moon": "P002"}}
        self.mapping.write_text(json.dumps(self.metadata))
        self.shot.write_bytes(b"original")

    def lock_members(self):
        return subprocess.run([sys.executable, str(self.repo / "tools/lock.py")],
                              capture_output=True, text=True)

    def test_members_require_independent_roles(self):
        self.prepare_members()
        roles = self.repo / "members/roles/2026-12-21.json"
        roles.unlink()
        self.assertNotEqual(self.lock_members().returncode, 0)
        for data in ['{"P001":"R5"}', '{"P001":"R5","P099":"R1"}',
                     '{"P001":"R5","P002":"R6"}', '{"P001":"R5","P002":"R5"}',
                     '{"P001":"R5","P002":"R3","P002":"R1"}']:
            roles.write_text(data)
            self.assertNotEqual(self.lock_members().returncode, 0, data)

    def test_new_members_timestamp_required_and_locked(self):
        self.prepare_members()
        for folder in ["kills/captures", "kills/identities", "members/captures", "members/identities",
                       "members/roles", "screenshots/klzn-kills", "screenshots/klzn-members"]:
            path = next((self.repo / folder).iterdir())
            path.rename(path.with_name("2026-12-28" + path.suffix))
        badges = self.repo / "data/alliance-roles.json"
        badges.write_text(badges.read_text().replace("2026-12-21", "2026-12-28"))
        stamp = self.repo / "kills/observations/2026-12-28.json"
        stamp.parent.mkdir()
        stamp.write_text('{"observedAt":"2027-01-03T08:00:00-05:00"}')
        mapping = self.repo / "members/identities/2026-12-28.json"
        self.assertNotEqual(self.lock_members().returncode, 0)
        del self.metadata["observedOn"]
        for bad in ["2027-01-03", "2027-01-03T13:00:00Z", "2027-01-09T21:00:00-05:00"]:
            mapping.write_text(json.dumps(dict(self.metadata, observedAt=bad)))
            self.assertNotEqual(self.lock_members().returncode, 0)
        mapping.write_text(json.dumps(dict(self.metadata, observedAt="2027-01-03T13:05:00Z")))
        result = self.lock_members()
        self.assertEqual(result.returncode, 0, result.stdout)
        stamp.write_text('{"observedAt":"2027-01-03T09:00:00-05:00"}')
        self.assertIn("locked file was changed", run_verify(self.repo).stdout)

    def test_members_lock_and_resume(self):
        self.prepare_members()
        result = self.lock_members()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(run_verify(self.repo).returncode, 0)
        for path in (self.capture, self.mapping, self.shot, self.repo / "members/roles/2026-12-21.json"):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            self.assertIn("locked file was changed", run_verify(self.repo).stdout)
            path.write_bytes(original)

    def test_members_inconsistent_identity_and_metadata(self):
        self.prepare_members()
        for change in ({"observedOn": "2026-12-25"}, {"observedOn": "2027-01-03"}, {"memberCount": 3},
                       {"playerIds": {"Nova": "P002", "Moon": "P001"}},
                       {"playerIds": {"Nova": "P001", "Moon": "P001"}},
                       {"playerIds": {"Nova": "P001", "Moon": "P999"}}):
            self.mapping.write_text(json.dumps(dict(self.metadata, **change)))
            self.assertIn("members/", run_verify(self.repo).stdout.split("not locked yet")[0])
            self.assertNotEqual(self.lock_members().returncode, 0)
        self.assertEqual(json.loads((self.repo / "locks.json").read_text())["files"], self.fingerprints)

    def test_members_need_matching_kills_week(self):
        self.prepare_members()
        self.kills.unlink()
        self.assertIn("missing matching weekly Kills", run_verify(self.repo).stdout)

    def test_members_power_as_displayed(self):
        self.prepare_members()
        original = self.capture.read_text()
        for value in ("0.5M", "1234.5M", "12.34M", "12.3", "12.3m", "012.3M", "12.3M "):
            self.capture.write_text(original.replace('"12,345"', value))
            self.assertIn("invalid commander power", run_verify(self.repo).stdout)
        self.capture.write_text(original.replace('"12,345"', "120.3M"))
        self.assertEqual(self.lock_members().returncode, 0)

    def test_members_bad_readings_or_incomplete_bundle(self):
        self.prepare_members()
        original = self.capture.read_text()
        for value in ("12M,30", "0,30", "123,31", "123,0", "12,345,30"):
            self.capture.write_text(original.replace('"12,345",30', value))
            self.assertNotEqual(self.lock_members().returncode, 0)
        self.capture.write_text(original)
        for path in (self.shot, self.mapping, self.capture):
            original = path.read_bytes()
            path.unlink()
            self.assertNotEqual(self.lock_members().returncode, 0)
            path.write_bytes(original)

    def expect_identity_error(self, message):
        result = self.check_identities()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(message, result.stdout)
        return result.stdout

    def test_duel_strategy_can_precede_captures(self):
        self.add_week("2026-12-21", [("Nova", "P001")])
        self.assertEqual(self.check_identities().returncode, 0)
        path = self.repo / "rankings/data/index.json"
        def verify(strategies):
            path.write_text(json.dumps({"weeks": self.weeks, "strategyByWeek": strategies}))
            return run_verify(self.repo)
        result = verify({"2026-12-21": "save", "2026-12-28": "win"})
        self.assertEqual(result.returncode, 0, result.stdout)
        for invalid in ([], {"2026-12-21": "won"}, {"2026-12-29": "win"}, {"2026-12-99": "save"}):
            with self.subTest(invalid=invalid):
                result = verify(invalid)
                self.assertEqual(result.returncode, 1)
                self.assertIn("strategyByWeek", result.stdout)

    def test_only_complete_weeks_lock_but_each_capture_locks_immediately(self):
        monday = "2026-12-07"
        self.add_week(monday, [("Nova", "P001")])
        (self.repo / "data/players.json").write_text(json.dumps(self.players))
        (self.repo / "rankings/data/index.json").write_text(json.dumps({"weeks": self.weeks}))
        week_file = f"rankings/data/weeks/{monday}.json"
        capture_dir = f"rankings/captures/{monday}"
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        for captured in (days[:2] + days[3:], days):
            for day in captured:
                (self.repo / capture_dir / f"{day.lower()}.csv").write_text("Rank,Commander,Points\n1,Nova,99\n")
            rows = [[day, 1, "Nova", 99, "P001"] for day in captured]
            (self.repo / week_file).write_text(json.dumps({"week": monday, "rows": rows}))
            result = subprocess.run([sys.executable, str(self.repo / "tools/lock.py")], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            locks = json.loads((self.repo / "locks.json").read_text())["files"]
            self.assertEqual(week_file in locks, len(captured) == 6)
            if len(captured) < 6:
                premature = dict(locks)
                premature[week_file] = hashlib.sha256((self.repo / week_file).read_bytes()).hexdigest()
                (self.repo / "locks.json").write_text(json.dumps({"files": premature}))
                self.assertIn("incomplete week cannot be locked", run_verify(self.repo).stdout)
                (self.repo / "locks.json").write_text(json.dumps({"files": locks}))
            for day in captured:
                self.assertIn(f"{capture_dir}/{day.lower()}.csv", locks)

    def test_swapped_ids_for_historical_names(self):
        self.add_week("2026-11-30", [("Star", "P003"), ("Luna", "P002")])
        self.add_week("2026-12-07", [("Star", "P002"), ("Luna", "P001")])
        errors = self.expect_identity_error("2026-12-07.json Mon rank 1")
        self.assertIn("'Star' belongs to P001, got P002", errors)
        self.assertIn("'Luna' belongs to P002, got P001", errors)

    def test_current_name_cannot_be_assigned_to_another_id(self):
        self.add_week("2026-11-30", [("Nova", "P002")])
        self.expect_identity_error("'Nova' belongs to P001, got P002")

    def test_rename_and_merged_id_preserve_identity(self):
        self.add_week("2026-11-30", [("Star", "P003")])
        self.add_week("2026-12-07", [("Star", "P001")])
        self.add_week("2026-12-14", [("Nova", "P001")])
        result = self.check_identities()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_merged_ids_cannot_score_twice_on_one_day(self):
        self.add_week("2026-11-30", [("Star", "P003"), ("Nova", "P001")])
        self.expect_identity_error("a player ID appears twice")

    def test_merged_id_must_be_retired(self):
        self.players["players"]["P003"] = "Star"
        self.expect_identity_error("merged ID P003 must be removed from players")


class JoinedDaysTests(unittest.TestCase):
    """joined/captures/<date>.csv: "Joined N day(s) ago" from Alliance > Members > Manage."""

    DAY = "2026-12-31"
    add_week = CommanderIdentityTests.add_week
    check_identities = CommanderIdentityTests.check_identities
    lock = CommanderIdentityTests.lock_members

    def setUp(self):
        CommanderIdentityTests.setUp(self)
        self.players["players"].update({"P004": "Star", "P005": "Jay"})
        self.add_week("2026-12-21", [("Nova", "P001"), ("Moon", "P002")])
        result = self.check_identities()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.capture = self.repo / f"joined/captures/{self.DAY}.csv"
        self.mapping = self.repo / f"joined/identities/{self.DAY}.json"
        self.shots = self.repo / f"screenshots/klzn-joined/{self.DAY}"
        for folder in (self.capture.parent, self.mapping.parent, self.shots):
            folder.mkdir(parents=True)
        self.write("Moon,412", "Nova,0")
        self.metadata = {"observedAt": "2026-12-31T14:05:09-05:00", "memberCount": 4,
                         "playerIds": {"Moon": "P002", "Nova": "P001"},
                         "manualDaysAgo": {"P004": 500}, "unavailable": ["P005"]}
        self.write_metadata()
        self.shot(1)
        self.shot(2)

    def write(self, *rows, header="Commander,Joined Days Ago"):
        self.capture.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")

    def write_metadata(self, **changes):
        self.mapping.write_text(json.dumps(dict(self.metadata, **changes)), encoding="utf-8")

    def shot(self, number, name="joined_{:02d}.jpg"):
        path = self.shots / name.format(number)
        path.write_bytes(b"original")
        return path

    def assert_rejected(self, message):
        result = run_verify(self.repo)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stdout.split("not locked yet")[0])
        before = (self.repo / "locks.json").read_bytes()
        self.assertNotEqual(self.lock().returncode, 0)
        self.assertEqual((self.repo / "locks.json").read_bytes(), before)

    def test_complete_capture_locks_every_file(self):
        self.assertIn(f"not locked yet: joined/captures/{self.DAY}.csv", run_verify(self.repo).stdout)
        result = self.lock()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for path in (self.capture, self.mapping, self.shots / "joined_01.jpg"):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            self.assertIn(f"locked file was changed: {path.relative_to(self.repo)}", run_verify(self.repo).stdout)
            path.write_bytes(original)

    def test_days_must_be_whole_numbers(self):
        for value in ("-1", "", "1.5", "007", "12 days", "99999", "\u0661"):
            with self.subTest(value=value):
                self.write(f"Moon,{value}", "Nova,0")
                self.assert_rejected("invalid Joined Days Ago")

    def test_capture_format(self):
        self.write("Moon,412", "Nova,0", header="Commander,Days")
        self.assert_rejected("expected Commander,Joined Days Ago")
        self.write("Moon,412,1", "Nova,0")
        self.assert_rejected("expected two fields")

    def test_manual_days_must_be_whole_numbers(self):
        for value in (-1, True, "500", 1.5, None, 99999):
            with self.subTest(value=value):
                self.write_metadata(manualDaysAgo={"P004": value})
                self.assert_rejected("manualDaysAgo")

    def test_every_member_accounted_for_once(self):
        for change in ({"memberCount": 5}, {"unavailable": []}, {"manualDaysAgo": {}},
                       {"memberCount": True}, {"memberCount": "4"}):
            with self.subTest(change=change):
                self.write_metadata(**change)
                self.assert_rejected("memberCount")
        for change in ({"unavailable": ["P004"]}, {"unavailable": ["P001"]}, {"manualDaysAgo": {"P003": 5}},
                       {"playerIds": {"Moon": "P001", "Nova": "P001"}}):
            with self.subTest(change=change):
                self.write_metadata(**change)
                self.assert_rejected("duplicate player ID")

    def test_unknown_ids(self):
        for change in ({"unavailable": ["P999"]}, {"manualDaysAgo": {"P999": 5}},
                       {"playerIds": {"Moon": "P999", "Nova": "P001"}}, {"unavailable": [None]},
                       {"playerIds": {"Moon": ["P002"], "Nova": "P001"}}):
            with self.subTest(change=change):
                self.write_metadata(**change)
                self.assert_rejected("unknown player ID")

    def test_names_match_the_mapping_and_known_identity(self):
        self.write_metadata(playerIds={"Moon": "P001", "Nova": "P002"})
        self.assert_rejected("belongs to P002, got P001")
        self.write_metadata(playerIds={"Moon": "P002", "Nove": "P001"})
        self.assert_rejected("playerIds must name exactly the captured commanders")
        self.write_metadata()
        self.write("Moon,412", "Moon,412")
        self.assert_rejected("playerIds must name exactly the captured commanders")

    def test_metadata_shape(self):
        for broken in ({}, [], {k: v for k, v in self.metadata.items() if k != "unavailable"},
                       dict(self.metadata, joinedOn="2025-01-01"), dict(self.metadata, unavailable={"P005": 0}),
                       dict(self.metadata, manualDaysAgo=["P004"]), dict(self.metadata, playerIds=[])):
            with self.subTest(broken=broken):
                self.mapping.write_text(json.dumps(broken))
                self.assert_rejected(f"joined/identities/{self.DAY}.json")
        self.mapping.write_text(json.dumps(self.metadata).replace('"P004": 500', '"P004": 5, "P004": 500'))
        self.assert_rejected("duplicate")

    def test_timestamp_must_agree_with_eastern_date(self):
        for bad in ("2026-12-31", "2026-12-31T14:05:09", "2026-12-31T14:05-05:00", "2027-01-01T00:00:00-05:00",
                    "2026-12-31T04:59:59Z", "2026-13-31T14:05:09-05:00", None):
            with self.subTest(observedAt=bad):
                self.write_metadata(observedAt=bad)
                self.assert_rejected("invalid observedAt")
        self.write_metadata(observedAt="2027-01-01T04:59:59Z")
        self.assertEqual(self.lock().returncode, 0)

    def test_one_screenshot_per_row(self):
        extra = self.shot(3)
        self.assert_rejected("expected 2 screenshots")
        extra.unlink()
        (self.shots / "joined_02.jpg").rename(self.shots / "joined_03.jpg")
        self.assert_rejected("expected 2 screenshots")
        self.shot(1, "joined_01.png")
        (self.shots / "joined_03.jpg").unlink()
        self.assert_rejected("expected 2 screenshots")

    def test_screenshot_names(self):
        for name in ("joined_2.jpg", "joined_002.jpg", "joined-02.jpg", "joined_02.jpeg"):
            with self.subTest(name=name):
                shot = self.shot(2, name)
                self.assert_rejected("joined_01.jpg")
                shot.unlink()
        self.shot(1).write_bytes(b"")
        self.assert_rejected("joined_01.jpg")

    def test_more_than_99_rows(self):
        names = [f"Member {i}" for i in range(1, 102)]
        ids = [f"P{i + 100}" for i in range(1, 102)]
        self.players["players"].update(zip(ids, names))
        self.assertIn("not locked yet", self.check_identities().stdout)
        self.write(*(f"{name},{i}" for i, name in enumerate(names)))
        self.write_metadata(playerIds=dict(zip(names, ids)), memberCount=103)
        for i in range(1, 102):
            self.shot(i)
        result = self.lock()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_incomplete_bundle(self):
        for path in (self.capture, self.mapping):
            original = path.read_bytes()
            path.unlink()
            self.assert_rejected(self.DAY)
            path.write_bytes(original)
        shutil.rmtree(self.shots)
        self.assert_rejected("expected 2 screenshots")

    def test_file_name_must_be_a_real_date(self):
        for name in ("2026-02-30.csv", "today.csv", "2026-12-30.txt"):
            with self.subTest(name=name):
                stray = self.capture.with_name(name)
                stray.write_text("")
                self.assert_rejected(f"joined/captures/{name}: expected a capture date")
                stray.unlink()


class VerifyCatchesTampering(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        self.final = sorted(json.loads((self.repo / "locks.json").read_text())["files"])
        self.final_week = next(p for p in self.final if p.startswith("rankings/data/weeks/"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def expect_fail(self, contains):
        r = run_verify(self.repo)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(contains, r.stdout)

    def test_clean_copy_passes(self):
        r = run_verify(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_changed_points_in_finished_week(self):
        p = self.repo / self.final_week
        d = json.loads(p.read_text(encoding="utf-8"))
        d["rows"][5][3] -= 1
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.expect_fail("locked file was changed")

    def test_changed_name_in_raw_capture(self):
        p = self.repo / "rankings/captures/2026-12-07/mon.csv"
        lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
        r, n, pts = lines[3].rstrip("\n").split(",", 2)
        lines[3] = f"{r},{n}x,{pts}\n"
        p.write_text("".join(lines), encoding="utf-8")
        self.expect_fail("locked file was changed")

    def test_page_data_differs_from_capture(self):
        # an unfinished week: its week file is not locked, but must still equal the captures
        weeks = json.loads((self.repo / "rankings/data/index.json").read_text())["weeks"]
        wk = weeks[-1]["week"]
        p = self.repo / f"rankings/data/weeks/{wk}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        if f"rankings/data/weeks/{wk}.json" in self.final:
            self.skipTest("latest week is finished")
        d["rows"][0][3] += 1000
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.expect_fail("does not match rankings/captures")

    def test_deleted_week_file(self):
        (self.repo / self.final_week).unlink()
        self.expect_fail("week files are")

    def test_lock_removed_is_caught_against_history(self):
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"], cwd=self.repo, check=True)
        lk = self.repo / "locks.json"
        d = json.loads(lk.read_text())
        rel = self.final_week
        del d["files"][rel]
        # also change the file, as someone hiding an edit would
        p = self.repo / rel
        w = json.loads(p.read_text(encoding="utf-8"))
        w["rows"][0][3] -= 1
        p.write_text(json.dumps(w, ensure_ascii=False), encoding="utf-8")
        lk.write_text(json.dumps(d))
        r = run_verify(self.repo, "--base", "HEAD")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("lock removed since HEAD", r.stdout)

    def test_changed_screenshot(self):
        shots = sorted((self.repo / "screenshots").rglob("*.jpg"))
        if not shots:
            self.skipTest("no screenshots yet")
        with shots[0].open("ab") as f:
            f.write(b"x")
        self.expect_fail("locked file was changed")

    def test_badly_named_screenshot(self):
        shots = sorted((self.repo / "screenshots").rglob("*.jpg"))
        if not shots:
            self.skipTest("no screenshots yet")
        shots[0].rename(shots[0].with_name("photo.jpg"))
        self.expect_fail("name must look like")

    def _png_shot(self, name="2026-12-19_sat_daily-rank_99.png", lock=True):
        shot = self.repo / "screenshots/klzn-rankings/2026-12-14" / name
        shot.parent.mkdir(parents=True, exist_ok=True)
        shot.write_bytes(b"\x89PNG original")
        if lock:
            lk = self.repo / "locks.json"
            d = json.loads(lk.read_text())
            d["files"][str(shot.relative_to(self.repo))] = hashlib.sha256(shot.read_bytes()).hexdigest()
            lk.write_text(json.dumps(d))
        return shot

    def test_locked_png_screenshot_passes(self):
        self._png_shot()
        r = run_verify(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_unlocked_png_screenshot_fails(self):
        self._png_shot(lock=False)
        self.expect_fail("not locked yet")

    def test_changed_png_screenshot_fails(self):
        shot = self._png_shot()
        with shot.open("ab") as f:
            f.write(b"x")
        self.expect_fail("locked file was changed")

    def test_stray_entry_in_players_file_fails(self):
        p = self.repo / "data/players.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["P001"] = "Somebody"
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.expect_fail("data/players.json: unexpected top-level entry P001")

    def test_other_image_format_fails(self):
        self._png_shot(name="2026-12-19_sat_daily-rank_99.jpeg", lock=False)
        self.expect_fail("name must look like")

    def test_unknown_player_id(self):
        weeks = json.loads((self.repo / "rankings/data/index.json").read_text())["weeks"]
        wk = weeks[-1]["week"]
        p = self.repo / f"rankings/data/weeks/{wk}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["rows"][0][4] = "P999"
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.expect_fail("not in data/players.json")


class AllianceTrainTampering(unittest.TestCase):
    """trains/data/alliance-trains.csv only ever grows: past trains can't change, and new ones are checked."""

    TRAINS = "trains/data/alliance-trains.csv"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        self.path = self.repo / self.TRAINS
        self.lines = self.path.read_text(encoding="utf-8").splitlines(keepends=True)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def commit_base(self):
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "base"]):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.repo, check=True)

    def write(self, lines):
        self.path.write_text("".join(lines), encoding="utf-8")

    def expect_fail(self, contains, *args):
        r = run_verify(self.repo, *args)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(contains, r.stdout)

    def test_clean_copy_passes_with_trains(self):
        self.assertTrue(self.path.exists())
        r = run_verify(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_bad_header(self):
        self.write(["Date,Conductor\n"] + self.lines[1:])
        self.expect_fail("alliance-trains.csv: header must be")

    def test_changed_past_train_is_caught_against_history(self):
        self.commit_base()
        self.lines[1] = self.lines[1].replace(self.lines[1].split(",")[1], "Someone Else", 1)
        self.write(self.lines)
        self.expect_fail("alliance-trains.csv: past trains changed since HEAD", "--base", "HEAD")

    def test_removed_past_train_is_caught_against_history(self):
        self.commit_base()
        self.write(self.lines[:1] + self.lines[2:])
        self.expect_fail("alliance-trains.csv: past trains changed since HEAD", "--base", "HEAD")

    def test_deleted_train_file_is_caught_against_history(self):
        self.commit_base()
        for shot in (self.repo / "screenshots/klzn-trains").rglob("*.jpg"):
            shot.unlink()
        lk = self.repo / "locks.json"
        d = json.loads(lk.read_text())
        d["files"] = {k: v for k, v in d["files"].items() if not k.startswith("screenshots/klzn-trains/")}
        lk.write_text(json.dumps(d))
        self.path.unlink()
        self.expect_fail("alliance-trains.csv was removed since HEAD", "--base", "HEAD")

    def test_unknown_base_ref_fails_instead_of_skipping(self):
        self.commit_base()
        self.expect_fail("base nosuchref not found", "--base", "nosuchref")

    def test_lock_tool_refuses_a_stray_train_screenshot(self):
        shot = self.repo / "screenshots/klzn-trains/2026-12/2026-12-18_050000_train-departed.jpg"
        shot.write_bytes(b"jpg")
        r = subprocess.run([sys.executable, str(self.repo / "tools" / "lock.py")], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertNotIn(str(shot.relative_to(self.repo)), json.loads((self.repo / "locks.json").read_text())["files"])

    def test_appending_a_new_train_passes_against_history(self):
        self.commit_base()
        self.write(self.lines + ["2099-01-01 03:00:00,Nova,P013,\n"])
        shot = self.repo / "screenshots/klzn-trains/2099-01/2099-01-01_030000_train-departed.jpg"
        shot.parent.mkdir(parents=True)
        shot.write_bytes(b"jpg")
        lk = self.repo / "locks.json"
        d = json.loads(lk.read_text())
        d["files"][str(shot.relative_to(self.repo))] = hashlib.sha256(b"jpg").hexdigest()
        lk.write_text(json.dumps(d))
        r = run_verify(self.repo, "--base", "HEAD")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_trains_out_of_order(self):
        self.write(self.lines[:1] + [self.lines[2], self.lines[1]] + self.lines[3:])
        self.expect_fail("alliance-trains.csv: trains must be oldest first")

    def test_bad_arrival_time(self):
        self.lines[1] = "17/11/2026" + self.lines[1][19:]
        self.write(self.lines)
        self.expect_fail("arrival must look like 2026-12-18 03:03:58")

    def test_unknown_player_id(self):
        self.lines[1] = self.lines[1].replace(",P013,", ",P999,")
        self.write(self.lines)
        self.expect_fail("player ID P999 is not in data/players.json")

    def test_blank_player_id_needs_a_note(self):
        self.lines[1] = self.lines[1].replace(",P013,", ",,")
        self.write(self.lines)
        self.expect_fail("blank player ID needs a note")

    def test_new_train_without_screenshot(self):
        (self.repo / "screenshots/klzn-trains/2026-12/2026-12-18_030358_train-departed.jpg").unlink()
        self.expect_fail("no screenshot for the train arriving 2026-12-18 03:03:58")

    def test_screenshot_without_a_train(self):
        shot = self.repo / "screenshots/klzn-trains/2026-12/2026-12-18_040000_train-departed.jpg"
        shot.write_bytes(b"jpg")
        self.expect_fail("matches no train in")

    def test_train_screenshot_is_locked(self):
        shot = self.repo / "screenshots/klzn-trains/2026-12/2026-12-18_030358_train-departed.jpg"
        with shot.open("ab") as f:
            f.write(b"x")
        self.expect_fail("locked file was changed")


class StrengthRankingKillsTampering(unittest.TestCase):
    """kills/captures/<Monday>.csv: Alliance > Strength Ranking > Kills, captured once a week after Saturday 9 PM ET."""

    MONDAY = "2099-01-05"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        self.capture = self.repo / "kills/captures" / f"{self.MONDAY}.csv"
        self.capture.parent.mkdir(parents=True, exist_ok=True)
        self.shots = self.repo / "screenshots/klzn-kills" / self.MONDAY
        self.shots.mkdir(parents=True)
        self.write("Rank,Commander,Kills\n1,Nova,300\n2,Moon,200\n3,Star,200\n")
        self.ids = self.repo / "kills/identities" / self.capture.name
        self.ids.parent.mkdir(exist_ok=True)
        self.ids.write_text("Rank,Player ID\n1,P001\n2,P002\n3,P003\n")
        self.roles = self.repo / "data/alliance-roles.json"
        self.history = json.loads(self.roles.read_text()) if self.roles.exists() else {}
        self.history[self.MONDAY] = {"P001": "R4", "P002": "R2", "P003": "R5"}
        self.roles.write_text(json.dumps(self.history))
        self.add_shot("kills_01.jpg")
        self.stamp = self.repo / "kills/observations" / f"{self.MONDAY}.json"
        self.stamp.parent.mkdir(exist_ok=True)
        self.stamp.write_text('{"observedAt":"2099-01-11T10:00:00-05:00"}')
        self.lock(self.stamp)

    def test_new_kills_require_capture_time(self):
        self.stamp.unlink()
        self.expect_fail("kills/observations")
        for bad in ["2099-01-11", "2099-01-11T10:00:00", "2099-01-10T20:59:59-05:00"]:
            self.stamp.write_text(json.dumps({"observedAt": bad}))
            self.expect_fail("invalid observedAt")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def lock(self, path):
        lk = self.repo / "locks.json"
        d = json.loads(lk.read_text())
        d["files"][str(path.relative_to(self.repo))] = hashlib.sha256(path.read_bytes()).hexdigest()
        lk.write_text(json.dumps(d))

    def write(self, text):
        self.capture.write_text(text, encoding="utf-8")

    def add_shot(self, name):
        shot = self.shots / name
        shot.write_bytes(b"jpg")
        return shot

    def lock_all(self):
        self.lock(self.ids)
        self.lock(self.capture)
        for shot in self.shots.iterdir():
            self.lock(shot)

    def expect_fail(self, contains):
        r = run_verify(self.repo)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(contains, r.stdout)

    def test_alliance_roles_require_matching_ids_and_valid_roles(self):
        for invalid in ({"P001": "R1"}, {"P001": "R0", "P002": "R2", "P003": "R3"},
                        {"P001": "R1", "P002": "R2", "P004": "R3"}):
            self.history[self.MONDAY] = invalid
            self.roles.write_text(json.dumps(self.history))
            self.expect_fail("alliance-roles.json")
        del self.history[self.MONDAY]
        self.roles.write_text(json.dumps(self.history))
        self.expect_fail("alliance-roles.json")

    def test_kills_need_one_leader(self):
        self.lock_all()
        for roles in ({"P001": "R3", "P002": "R2", "P003": "R1"},
                      {"P001": "R5", "P002": "R2", "P003": "R5"}):
            self.history[self.MONDAY] = roles
            self.roles.write_text(json.dumps(self.history))
            self.expect_fail("exactly one R5")

    def test_duplicate_alliance_role_rejected(self):
        self.lock_all()
        self.roles.write_text(self.roles.read_text().replace('"P001": "R4"', '"P001": "R3", "P001": "R4"'))
        self.expect_fail("duplicate alliance role key")

    def test_protect_past_alliance_roles(self):
        self.lock_all()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "add", "data/alliance-roles.json"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"], cwd=self.repo, check=True)
        self.history[self.MONDAY]["P001"] = "R3"
        self.roles.write_text(json.dumps(self.history))
        r = run_verify(self.repo, "--base", "HEAD")
        self.assertIn("past alliance roles changed", r.stdout)
        self.assertNotEqual(r.returncode, 0)

    def test_missing_kill_identities(self):
        self.ids.unlink()
        self.expect_fail("missing kill identities")

    def test_unlocked_kill_identities(self):
        self.expect_fail(f"not locked yet: kills/identities/{self.ids.name}")

    def test_incomplete_kill_identities(self):
        self.ids.write_text("Rank,Player ID\n1,P001\n3,P003\n")
        self.expect_fail("must match capture ranks")

    def test_unknown_kill_identity(self):
        self.ids.write_text("Rank,Player ID\n1,P999999\n2,P002\n3,P003\n")
        self.expect_fail("unknown player ID")

    def test_duplicate_kill_identity_after_merge(self):
        directory = self.repo / "data/players.json"
        data = json.loads(directory.read_text())
        data["merged"]["P999999"] = "P001"
        directory.write_text(json.dumps(data))
        self.ids.write_text("Rank,Player ID\n1,P001\n2,P999999\n3,P003\n")
        self.expect_fail("duplicate player ID P001")

    def test_wrong_kill_identity_for_historical_name(self):
        self.write("Rank,Commander,Kills\n1,BongoMan69,300\n2,Moon,200\n3,Star,200\n")
        self.expect_fail("belongs to P033, got P001")

    def test_wrong_kill_identity_for_train_alias(self):
        self.write("Rank,Commander,Kills\n1,Dash Potatoes,300\n2,Moon,200\n3,Star,200\n")
        self.expect_fail("belongs to P030, got P001")

    def test_orphan_kill_identities(self):
        self.capture.unlink()
        self.expect_fail(f"kills/identities/{self.ids.name} has no capture")

    def test_locked_capture_passes(self):
        self.lock_all()
        r = run_verify(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_unlocked_capture_fails(self):
        self.lock(self.shots / "kills_01.jpg")
        self.expect_fail(f"not locked yet: kills/captures/{self.MONDAY}.csv")

    def test_changed_capture_fails(self):
        self.lock_all()
        self.write("Rank,Commander,Kills\n1,Nova,999\n2,Moon,200\n3,Star,200\n")
        self.expect_fail("locked file was changed")

    def test_bad_header(self):
        self.write("Rank,Commander,Points\n1,Nova,300\n")
        self.lock_all()
        self.expect_fail("header must be Rank,Commander,Kills")

    def test_rank_gap(self):
        self.write("Rank,Commander,Kills\n1,Nova,300\n3,Moon,200\n")
        self.lock_all()
        self.expect_fail("ranks must run 1..N")

    def test_kills_go_up_as_rank_goes_down(self):
        self.write("Rank,Commander,Kills\n1,Nova,300\n2,Moon,400\n")
        self.lock_all()
        self.expect_fail("kills go up from rank 1 to rank 2")

    def test_commander_twice(self):
        self.write("Rank,Commander,Kills\n1,Nova,300\n2,Nova,200\n")
        self.lock_all()
        self.expect_fail("Nova appears twice")

    def test_week_must_be_a_monday(self):
        self.capture.rename(self.capture.with_name("2099-01-06.csv"))
        self.expect_fail("kills/captures/2099-01-06.csv: name must be the Monday")

    def test_capture_without_screenshots(self):
        (self.shots / "kills_01.jpg").unlink()
        self.lock(self.capture)
        self.expect_fail("no screenshots in screenshots/klzn-kills/2099-01-05/")

    def test_screenshots_without_capture(self):
        self.capture.unlink()
        self.lock(self.shots / "kills_01.jpg")
        self.expect_fail(f"screenshots/klzn-kills/{self.MONDAY}/ has no capture")

    def test_badly_named_screenshot(self):
        self.add_shot("kill-1.jpg")
        self.lock_all()
        self.expect_fail("name must look like kills_01.jpg")


class PlayerNotesTampering(unittest.TestCase):
    """docs/player-notes.csv: Sean's notes about a commander, one row per note, keyed by player ID."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))
        self.path = self.repo / "docs/player-notes.csv"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def expect_fail(self, contains):
        r = run_verify(self.repo)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(contains, r.stdout)

    def test_missing_notes_file_fails(self):
        self.path.unlink()
        self.expect_fail("docs/player-notes.csv: missing notes file")

    def test_duplicate_notes_sources_fail(self):
        for old_path in ("data/player-notes.csv", "docs/commander-notes.json"):
            with self.subTest(path=old_path):
                extra = self.repo / old_path
                extra.touch()
                self.expect_fail(f"{old_path}: keep commander notes only in docs/player-notes.csv")
                extra.unlink()

    def test_valid_note_passes(self):
        self.path.write_text("Player ID,Note\nP001,Some note\n", encoding="utf-8")
        r = run_verify(self.repo)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_bad_header(self):
        self.path.write_text("ID,Note\nP001,Some note\n", encoding="utf-8")
        self.expect_fail("player-notes.csv: header must be Player ID,Note")

    def test_unknown_player_id(self):
        self.path.write_text("Player ID,Note\nP999,Some note\n", encoding="utf-8")
        self.expect_fail("player-notes.csv line 2: player ID P999 is not in data/players.json")

    def test_blank_note(self):
        self.path.write_text("Player ID,Note\nP001,\n", encoding="utf-8")
        self.expect_fail("player-notes.csv line 2: note is blank")


if __name__ == "__main__":
    unittest.main()
