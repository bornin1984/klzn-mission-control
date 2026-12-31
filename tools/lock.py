#!/usr/bin/env python3
"""Add fingerprints to locks.json for files that must now be locked.

Run from the repo root after adding a capture:
    python3 tools/lock.py

It locks every raw capture file, every kill, Members and Joined ID mapping, every screenshot, and the week file of every finished week (all six days captured).
It only ADDS entries. It never changes or removes an existing one. Run tools/verify.py first:
this refuses to lock anything while the data has problems.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import verify  # noqa: E402

final_weeks, names, directory = verify.check_rankings()
verify.check_alliance_trains(None, verify.check_screenshots(), names, directory)
verify.check_strength_ranking_kills(names, directory)
verify.check_alliance_members(names, directory)
verify.check_joined_days(names, directory)
if verify.errors:
    print("Data has problems, nothing locked. Run python3 tools/verify.py to see them.")
    sys.exit(1)

path = ROOT / "locks.json"
locks = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"files": {}}
files = locks.setdefault("files", {})
added = []
for rel in sorted(verify.must_lock(final_weeks)):
    if rel not in files:
        files[rel] = verify.sha256(ROOT / rel)
        added.append(rel)
locks["files"] = dict(sorted(files.items()))
path.write_text(json.dumps(locks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Locked {len(added)} new file(s):" if added else "Nothing new to lock.")
for a in added:
    print(" +", a)
sys.exit(subprocess.call([sys.executable, str(ROOT / "tools" / "verify.py")]))
