"""Proves tools/verify.py catches tampering. Each test changes one thing in a scratch copy and expects a failure.

Run from the repo root:  python3 -m unittest tests/test_verify.py
"""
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
