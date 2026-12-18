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

    def expect_identity_error(self, message):
        result = self.check_identities()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(message, result.stdout)
        return result.stdout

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

    def test_unknown_player_id(self):
        weeks = json.loads((self.repo / "rankings/data/index.json").read_text())["weeks"]
        wk = weeks[-1]["week"]
        p = self.repo / f"rankings/data/weeks/{wk}.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        d["rows"][0][4] = "P999"
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        self.expect_fail("not in data/players.json")


if __name__ == "__main__":
    unittest.main()
