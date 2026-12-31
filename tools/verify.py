#!/usr/bin/env python3
"""Check that KLZN Mission Control data is intact.

Run from the repo root:
    python3 tools/verify.py                 # check the files as they are now
    python3 tools/verify.py --base origin/main   # also check no lock was removed or changed since that commit

Exit code 0 means every check passed. Anything else means do not publish.
Uses only the Python standard library, so any machine with Python 3 can run it.
"""
import argparse
from datetime import date
if __package__:
    from .commander_attributes import LEGACY_KILLS, LEGACY_MEMBERS, capture_time, joined_days_capture_time, supplemental_join_readings, valid_alliance_roles
else:
    from commander_attributes import LEGACY_KILLS, LEGACY_MEMBERS, capture_time, joined_days_capture_time, supplemental_join_readings, valid_alliance_roles
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
DAY_FILE = {d: d.lower() + ".csv" for d in DAYS}
WEEK_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^P\d{3,}$")

errors = []


def fail(msg):
    errors.append(msg)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path, *, object_pairs_hook=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=object_pairs_hook)
    except Exception as e:  # noqa: BLE001
        fail(f"{path.relative_to(ROOT)}: not valid JSON ({e})")
        return None


def read_capture(path):
    rows = []
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != ["Rank", "Commander", "Points"]:
            fail(f"{path.relative_to(ROOT)}: header must be Rank,Commander,Points")
            return rows
        for i, r in enumerate(reader, start=2):
            if len(r) != 3:
                fail(f"{path.relative_to(ROOT)} line {i}: expected 3 columns")
                continue
            try:
                rows.append((int(r[0]), r[1], int(r[2])))
            except ValueError:
                fail(f"{path.relative_to(ROOT)} line {i}: rank and points must be whole numbers")
    return rows


def check_day(label, rows):
    """rows: list of (rank, name, points)."""
    ranks = [r[0] for r in rows]
    if ranks != list(range(1, len(rows) + 1)):
        fail(f"{label}: ranks must run 1..{len(rows)} with no gaps or repeats")
    for a, b in zip(rows, rows[1:]):
        if b[2] > a[2]:
            fail(f"{label}: rank {b[0]} has more points than rank {a[0]}")
    names = [r[1] for r in rows]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        fail(f"{label}: commander listed twice: {sorted(dup)}")
    for r in rows:
        if r[2] < 0:
            fail(f"{label}: negative points at rank {r[0]}")
        if not r[1] or r[1] != r[1].strip():
            fail(f"{label}: blank name or extra spaces at rank {r[0]}")


def check_commander_name(commander_ids_by_name, name, commander_id, source):
    expected = commander_ids_by_name.setdefault(name, commander_id)
    if expected != commander_id:
        fail(f"{source}: commander {name!r} belongs to {expected}, got {commander_id}")


def check_rankings():
    base = ROOT / "rankings"
    index = load_json(base / "data" / "index.json")
    players = load_json(ROOT / "data" / "players.json")
    if index is None or players is None:
        return set(), {}, {}
    for k in players:
        if k not in ("players", "merged"):
            fail(f"data/players.json: unexpected top-level entry {k} (names go inside \"players\")")
    pl = players.get("players", {})
    merged = players.get("merged", {})
    for k, v in merged.items():
        if k in pl:
            fail(f"data/players.json: merged ID {k} must be removed from players")
        if v not in pl:
            fail(f"data/players.json: merged {k} points to {v}, which is not in players")

    # Names can change, but each exact spelling must resolve to one commander.
    # Start with the current roster and retain old names across all weeks.
    commander_ids_by_name = {}

    for commander_id, current_name in pl.items():
        check_commander_name(commander_ids_by_name, current_name, commander_id, "data/players.json")

    strategies = index.get("strategyByWeek", {})
    if not isinstance(strategies, dict):
        fail("rankings/data/index.json: strategyByWeek must map Mondays to win or save")
    else:
        for monday, strategy in strategies.items():
            try:
                valid = WEEK_RE.fullmatch(monday) and date.fromisoformat(monday).weekday() == 0
            except ValueError:
                valid = False
            if not valid or strategy not in ("win", "save"):
                fail(f"rankings/data/index.json: strategyByWeek needs a Monday and win or save, got {monday!r} and {strategy!r}")

    weeks = [w.get("week") for w in index.get("weeks", [])]
    if weeks != sorted(weeks) or len(set(weeks)) != len(weeks):
        fail("rankings/data/index.json: weeks must be unique and oldest first")
    for w in index.get("weeks", []):
        if not WEEK_RE.match(str(w.get("week"))):
            fail(f"rankings/data/index.json: bad week {w.get('week')}")
        if not isinstance(w.get("min"), int) or w["min"] <= 0:
            fail(f"rankings/data/index.json: week {w.get('week')} needs a whole-number min")
    files = sorted(p.stem for p in (base / "data" / "weeks").glob("*.json"))
    if files != sorted(weeks):
        fail(f"rankings/data/index.json lists {weeks} but week files are {files}")

    final_weeks = set()
    for wk in weeks:
        path = base / "data" / "weeks" / f"{wk}.json"
        data = load_json(path)
        if data is None:
            continue
        label = f"rankings/data/weeks/{wk}.json"
        if data.get("week") != wk:
            fail(f"{label}: 'week' field must be {wk}")
        by_day = {}
        for i, r in enumerate(data.get("rows", [])):
            if not (isinstance(r, list) and len(r) == 5):
                fail(f"{label} row {i}: must be [day, rank, name, points, id]")
                continue
            d, rank, name, pts, pid = r
            if d not in DAYS:
                fail(f"{label} row {i}: bad day {d}")
                continue
            if not (isinstance(rank, int) and isinstance(pts, int) and isinstance(name, str)):
                fail(f"{label} row {i}: rank and points must be whole numbers, name text")
                continue
            if not (isinstance(pid, str) and ID_RE.match(pid)):
                fail(f"{label} row {i}: bad player ID {pid}")
            elif pid not in pl and pid not in merged:
                fail(f"{label} row {i}: player ID {pid} is not in data/players.json")
            else:
                pid = merged.get(pid, pid)
                check_commander_name(commander_ids_by_name, name, pid, f"{label} {d} rank {rank}")
            by_day.setdefault(d, []).append((rank, name, pts, pid))
        order = [r[0] for r in data.get("rows", []) if isinstance(r, list) and r and r[0] in DAYS]
        if order != sorted(order, key=DAYS.index):
            fail(f"{label}: days must be in Mon..Sat order")
        for d, rows in by_day.items():
            check_day(f"{label} {d}", [r[:3] for r in rows])
            ids = [r[3] for r in rows]
            if len(set(ids)) != len(ids):
                fail(f"{label} {d}: a player ID appears twice")
        # every day must match its raw capture exactly
        cap_dir = base / "captures" / wk
        cap_days = sorted((p.name for p in cap_dir.glob("*.csv")), key=lambda n: [DAY_FILE[d] for d in DAYS].index(n) if n in DAY_FILE.values() else 99) if cap_dir.exists() else []
        for n in cap_days:
            if n not in DAY_FILE.values():
                fail(f"rankings/captures/{wk}/{n}: file name must be mon.csv .. sat.csv")
        json_days = [d for d in DAYS if d in by_day]
        if [DAY_FILE[d] for d in json_days] != [n for n in cap_days if n in DAY_FILE.values()]:
            fail(f"{label}: days {json_days} do not match captures {cap_days}")
        for d in json_days:
            cap = cap_dir / DAY_FILE[d]
            if not cap.exists():
                continue
            raw = read_capture(cap)
            check_day(f"rankings/captures/{wk}/{DAY_FILE[d]}", raw)
            pub = [r[:3] for r in by_day[d]]
            if raw != pub:
                bad = next((i for i, (a, b) in enumerate(zip(raw, pub)) if a != b), min(len(raw), len(pub)))
                fail(f"{label} {d}: does not match rankings/captures/{wk}/{DAY_FILE[d]} (first difference at row {bad + 1})")
        if json_days == DAYS:
            final_weeks.add(wk)
    return final_weeks, commander_ids_by_name, players


SHOT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_(mon|tue|wed|thu|fri|sat)_daily-rank_\d{2,}\.(?:jpg|png)$")
STRENGTH_RANKING_KILLS_SHOT_RE = re.compile(r"^kills_\d{2,}\.(?:jpg|png)$")
ALLIANCE_TRAIN_SHOT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})_(\d{2})(\d{2})(\d{2})_train-departed\.jpg$")


def check_screenshots():
    """Check screenshot names and places. Returns the arrival times ("YYYY-MM-DD HH:MM:SS") that have a train screenshot.

    Daily Rank: screenshots/klzn-rankings/<Monday>/<game day>_<day>_daily-rank_NN.jpg (or .png, kept in the format taken)
    Strength Ranking Kills: screenshots/klzn-kills/<Monday>/kills_NN.jpg (or .png)
    Joined days ago: screenshots/klzn-joined/<date>/joined_NN.jpg (or .png)
    Alliance Train mail: screenshots/klzn-trains/<YYYY-MM>/<YYYY-MM-DD>_<HHMMSS>_train-departed.jpg (the arrival time in the mail)
    """
    alliance_train_shot_times = set()
    base = ROOT / "screenshots"
    if not base.exists():
        return alliance_train_shot_times
    for p in sorted(base.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(ROOT)
        parts = rel.parts
        if len(parts) == 4 and parts[1] == "klzn-trains":
            m = ALLIANCE_TRAIN_SHOT_RE.match(parts[3])
            if not m:
                fail(f"{rel}: name must look like 2026-12-18_030358_train-departed.jpg")
            elif parts[2] != f"{m.group(1)}-{m.group(2)}":
                fail(f"{rel}: goes in screenshots/klzn-trains/{m.group(1)}-{m.group(2)}/")
            else:
                alliance_train_shot_times.add(f"{m.group(1)}-{m.group(2)}-{m.group(3)} {m.group(4)}:{m.group(5)}:{m.group(6)}")
            continue
        if len(parts) == 4 and parts[1] == "klzn-members":
            if not MEMBERS_SHOT_RE.fullmatch(parts[3]) or not p.stat().st_size:
                fail(f"{rel}: expected a nonempty members_01.jpg or .png style screenshot")
            continue
        if len(parts) == 4 and parts[1] == "klzn-joined":
            if joined_shot_number(parts[3]) is None or not p.stat().st_size:
                fail(f"{rel}: name must look like joined_01.jpg (or .png) and the file must not be empty")
            continue
        if len(parts) == 4 and parts[1] == "klzn-kills" and WEEK_RE.match(parts[2]):
            if not STRENGTH_RANKING_KILLS_SHOT_RE.match(parts[3]):
                fail(f"{rel}: name must look like kills_01.jpg")
            continue
        if len(parts) != 4 or parts[1] != "klzn-rankings" or not WEEK_RE.match(parts[2]):
            fail(f"{rel}: screenshots go in screenshots/klzn-rankings/<Monday>/, screenshots/klzn-kills/<Monday>/, screenshots/klzn-members/<week>/, screenshots/klzn-joined/<date>/ or screenshots/klzn-trains/<YYYY-MM>/")
            continue
        m = SHOT_RE.match(parts[3])
        if not m:
            fail(f"{rel}: name must look like 2026-12-16_wed_daily-rank_01.jpg")
            continue
        import datetime
        day = datetime.date.fromisoformat(m.group(1))
        monday = datetime.date.fromisoformat(parts[2])
        if (day - monday).days != DAYS.index(m.group(2).capitalize()) or day.weekday() != DAYS.index(m.group(2).capitalize()):
            fail(f"{rel}: date, day and week folder do not agree")
    return alliance_train_shot_times


ALLIANCE_TRAIN_FILE = "trains/data/alliance-trains.csv"
ALLIANCE_TRAIN_HEADER = ["Arrival", "Conductor", "Player ID", "Note"]
ALLIANCE_TRAIN_ARRIVAL_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
# Trains arriving on or after this day must have the screenshot of their "train has departed" mail.
ALLIANCE_TRAIN_SCREENSHOTS_REQUIRED_FROM = "2026-12-18"


def check_alliance_trains(base_ref, alliance_train_shot_times, commander_ids_by_name, players):
    """trains/data/alliance-trains.csv: one row per Alliance Train, oldest first, read from the "train has departed" mail.

    Arrival is the arrival time shown in the mail. Past rows never change: the file only grows at the end.
    """
    import datetime
    path = ROOT / ALLIANCE_TRAIN_FILE
    label = ALLIANCE_TRAIN_FILE.split("/")[-1]
    base_bytes = None
    if base_ref:
        resolves = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{base_ref}^{{commit}}"], cwd=ROOT, capture_output=True).returncode == 0
        if not resolves:
            fail(f"base {base_ref} not found: cannot check that past trains are unchanged (fetch it first)")
        else:
            shown = subprocess.run(["git", "show", f"{base_ref}:{ALLIANCE_TRAIN_FILE}"], cwd=ROOT, capture_output=True)
            if shown.returncode == 0:
                base_bytes = shown.stdout
    if not path.exists():
        if base_bytes is not None:
            fail(f"{label} was removed since {base_ref}")
        if alliance_train_shot_times:
            fail(f"train screenshots exist but {ALLIANCE_TRAIN_FILE} is missing")
        return
    raw = path.read_bytes()
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != ALLIANCE_TRAIN_HEADER:
        fail(f"{label}: header must be {','.join(ALLIANCE_TRAIN_HEADER)}")
        return
    known_ids = set(players.get("players", {})) | set(players.get("merged", {}))
    arrivals = []
    for i, r in enumerate(rows[1:], start=2):
        if len(r) != 4:
            fail(f"{label} line {i}: expected 4 columns")
            continue
        arrival, conductor, pid, note = r
        if not ALLIANCE_TRAIN_ARRIVAL_RE.match(arrival):
            fail(f"{label} line {i}: arrival must look like 2026-12-18 03:03:58")
            continue
        try:
            datetime.datetime.strptime(arrival, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            fail(f"{label} line {i}: arrival must look like 2026-12-18 03:03:58")
            continue
        if not conductor or conductor != conductor.strip():
            fail(f"{label} line {i}: blank conductor or extra spaces")
        if pid:
            if not ID_RE.match(pid) or pid not in known_ids:
                fail(f"{label} line {i}: player ID {pid} is not in data/players.json")
            else:
                canonical = players.get("merged", {}).get(pid, pid)
                check_commander_name(commander_ids_by_name, conductor, canonical, f"{label} line {i}")
        elif not note.strip():
            fail(f"{label} line {i}: blank player ID needs a note saying why")
        arrivals.append(arrival)
    if arrivals != sorted(arrivals) or len(set(arrivals)) != len(arrivals):
        fail(f"{label}: trains must be oldest first, with no repeated arrival time")
    have = set(arrivals)
    for t in sorted(alliance_train_shot_times - have):
        fail(f"train screenshot for {t} matches no train in {label}")
    for t in arrivals:
        if t[:10] >= ALLIANCE_TRAIN_SCREENSHOTS_REQUIRED_FROM and t not in alliance_train_shot_times:
            fail(f"{label}: no screenshot for the train arriving {t}")
    if base_bytes is not None:
        old_lines = base_bytes.splitlines(keepends=True)
        if raw.splitlines(keepends=True)[: len(old_lines)] != old_lines:
            fail(f"{label}: past trains changed since {base_ref} (only new trains may be added at the end)")


STRENGTH_RANKING_KILLS_DIR = "kills/captures"
STRENGTH_RANKING_KILLS_HEADER = ["Rank", "Commander", "Kills"]


KILL_IDENTITIES_DIR = "kills/identities"


def check_kill_identities(week, rows, commander_ids_by_name, directory):
    # Rank identifies a row only within this particular weekly capture.
    rel = f"{KILL_IDENTITIES_DIR}/{week}.csv"
    path = ROOT / rel
    if not path.is_file():
        fail(f"{rel}: missing kill identities")
        return
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        if next(reader, None) != ["Rank", "Player ID"]:
            fail(f"{rel}: header must be Rank,Player ID")
            return
        identities = list(reader)
    if len(identities) != len(rows) or any(
        len(pair) != 2 or pair[0] != str(row[0]) for pair, row in zip(identities, rows)
    ):
        fail(f"{rel}: rows must match capture ranks in order, one player ID per rank")
        return
    seen = set()
    for (rank, name, _), (_, pid) in zip(rows, identities):
        canonical = directory.get("merged", {}).get(pid, pid)
        if not ID_RE.fullmatch(pid) or canonical not in directory.get("players", {}):
            fail(f"{rel} rank {rank}: unknown player ID {pid!r}")
            continue
        if canonical in seen:
            fail(f"{rel} rank {rank}: duplicate player ID {canonical}")
        seen.add(canonical)
        check_commander_name(commander_ids_by_name, name, canonical, f"{rel} rank {rank}")
    return {pid for _, pid in identities}


ALLIANCE_ROLES = "data/alliance-roles.json"


def check_alliance_roles(ids_by_week, base_ref):
    path = ROOT / ALLIANCE_ROLES
    if not ids_by_week and not path.exists():
        return
    def unique_roles(pairs):
        records = dict(pairs)
        if len(records) != len(pairs):
            raise ValueError("duplicate alliance role key")
        return records

    history = load_json(path, object_pairs_hook=unique_roles)
    if not isinstance(history, dict) or set(history) != set(ids_by_week):
        fail(f"{ALLIANCE_ROLES}: expected one set of alliance roles per weekly kill capture")
        return
    for week, roles in history.items():
        if not isinstance(roles, dict) or set(roles) != ids_by_week[week]:
            fail(f"{ALLIANCE_ROLES} {week}: player IDs must match the kill identities")
        elif not valid_alliance_roles(roles):
            fail(f"{ALLIANCE_ROLES} {week}: expected R1 through R5 and exactly one R5")
    if base_ref:
        previous = subprocess.run(["git", "show", f"{base_ref}:{ALLIANCE_ROLES}"], cwd=ROOT, capture_output=True)
        if previous.returncode == 0:
            for week, roles in json.loads(previous.stdout).items():
                if history.get(week) != roles:
                    fail(f"{ALLIANCE_ROLES} {week}: past alliance roles changed since {base_ref}")


def check_strength_ranking_kills(commander_ids_by_name, directory, base_ref=None):
    """kills/captures/<Monday>.csv: Alliance > Strength Ranking > Kills, read once a week after the week closes.

    <Monday> is the Week Of of the week that just closed. Rows are Rank,Commander,Kills exactly as the game showed them.
    Each capture needs its screenshots in screenshots/klzn-kills/<Monday>/, and each screenshot folder needs a capture.
    """
    import datetime
    folder = ROOT / STRENGTH_RANKING_KILLS_DIR
    captured_weeks = set()
    ids_by_week = {}
    for path in sorted(folder.glob("*")) if folder.exists() else []:
        rel = path.relative_to(ROOT)
        week = path.stem
        if path.suffix != ".csv" or not WEEK_RE.match(week):
            fail(f"{rel}: name must be the Monday of the week, like 2026-12-14.csv")
            continue
        try:
            is_monday = datetime.date.fromisoformat(week).weekday() == 0
        except ValueError:
            is_monday = False
        if not is_monday:
            fail(f"{rel}: name must be the Monday of the week, like 2026-12-14.csv")
            continue
        captured_weeks.add(week)
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            if next(reader, None) != STRENGTH_RANKING_KILLS_HEADER:
                fail(f"{rel}: header must be Rank,Commander,Kills")
                continue
            rows = []
            for i, r in enumerate(reader, start=2):
                try:
                    rank, name, kills = r
                    if not name.strip():
                        raise ValueError
                    rows.append((int(rank), name, int(kills)))
                except (ValueError, IndexError):
                    fail(f"{rel} line {i}: expected Rank,Commander,Kills with whole numbers")
        if not rows or [r[0] for r in rows] != list(range(1, len(rows) + 1)):
            fail(f"{rel}: ranks must run 1..N with no gaps or repeats")
        for (rank_a, _, kills_a), (rank_b, _, kills_b) in zip(rows, rows[1:]):
            if kills_b > kills_a:
                fail(f"{rel}: kills go up from rank {rank_a} to rank {rank_b}")
        seen = set()
        for _, name, _ in rows:
            if name in seen:
                fail(f"{rel}: {name} appears twice")
            seen.add(name)
        ids_by_week[week] = check_kill_identities(week, rows, commander_ids_by_name, directory)
        shots = ROOT / "screenshots" / "klzn-kills" / week
        if not (shots.exists() and any(p.is_file() for p in shots.iterdir())):
            fail(f"{rel}: no screenshots in screenshots/klzn-kills/{week}/")
    check_alliance_roles(ids_by_week, base_ref)
    stamps = ROOT / "kills/observations"
    for week in captured_weeks - LEGACY_KILLS:
        record = load_json(stamps / f"{week}.json", object_pairs_hook=unique_member_keys)
        try:
            if not isinstance(record, dict) or set(record) != {"observedAt"}:
                raise ValueError
            capture_time(week, record["observedAt"])
        except (ValueError, OverflowError):
            fail(f"kills/observations/{week}.json: invalid observedAt")
    for stamp in stamps.glob("*"):
        if stamp.name not in {f"{week}.json" for week in captured_weeks - LEGACY_KILLS}:
            fail(f"{stamp.relative_to(ROOT)}: unexpected capture time")
    for path in sorted((ROOT / KILL_IDENTITIES_DIR).glob("*")):
        if path.suffix != ".csv" or path.stem not in captured_weeks:
            fail(f"{path.relative_to(ROOT)} has no capture")
    shots_base = ROOT / "screenshots" / "klzn-kills"
    for shots in sorted(shots_base.iterdir()) if shots_base.exists() else []:
        if shots.is_dir() and shots.name not in captured_weeks:
            fail(f"screenshots/klzn-kills/{shots.name}/ has no capture in {STRENGTH_RANKING_KILLS_DIR}/")


PLAYER_NOTES_FILE = "docs/player-notes.csv"


def check_player_notes():
    """docs/player-notes.csv: Player ID,Note. Sean's notes about a commander (for example, an account that changed hands)."""
    for old_path in ("data/player-notes.csv", "docs/commander-notes.json"):
        if (ROOT / old_path).exists():
            fail(f"{old_path}: keep commander notes only in {PLAYER_NOTES_FILE}")
    path = ROOT / PLAYER_NOTES_FILE
    if not path.is_file():
        fail(f"{PLAYER_NOTES_FILE}: missing notes file")
        return
    players = (load_json(ROOT / "data" / "players.json") or {}).get("players", {})
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        if next(reader, None) != ["Player ID", "Note"]:
            fail(f"{PLAYER_NOTES_FILE}: header must be Player ID,Note")
            return
        for i, r in enumerate(reader, start=2):
            if len(r) != 2:
                fail(f"{PLAYER_NOTES_FILE} line {i}: expected 2 columns")
                continue
            if r[0] not in players:
                fail(f"{PLAYER_NOTES_FILE} line {i}: player ID {r[0]} is not in data/players.json")
            if not r[1].strip():
                fail(f"{PLAYER_NOTES_FILE} line {i}: note is blank")


MEMBERS_CAPTURE_DIR = "members/captures"
MEMBERS_IDS_DIR = "members/identities"
MEMBERS_SHOTS = "screenshots/klzn-members"
MEMBERS_SHOT_RE = re.compile(r"members_([0-9]{2,})\.(jpg|png)")


def unique_member_keys(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("duplicate Members key")
    return record


def check_alliance_members(names, directory):
    """Check one Members roster per week independently of kill rank or roster order."""
    weeks = set()
    for folder, suffix in ((MEMBERS_CAPTURE_DIR, ".csv"), (MEMBERS_IDS_DIR, ".json"), (MEMBERS_SHOTS, ""),
                           ("members/roles", ".json")):
        for path in (ROOT / folder).glob("*"):
            if (not WEEK_RE.fullmatch(path.stem) or path.suffix != suffix
                    or not (path.is_file() if suffix else path.is_dir())):
                fail(f"{path.relative_to(ROOT)}: expected a week key YYYY-MM-DD{suffix}")
                continue
            weeks.add(path.stem)

    for week in sorted(weeks):
        label = f"{MEMBERS_CAPTURE_DIR}/{week}.csv"
        if not (ROOT / STRENGTH_RANKING_KILLS_DIR / f"{week}.csv").is_file():
            fail(f"{label}: missing matching weekly Kills capture")
        shots = ROOT / MEMBERS_SHOTS / week
        numbers = sorted(int(match[1]) for p in shots.glob("*")
                         if p.is_file() and (match := MEMBERS_SHOT_RE.fullmatch(p.name)))
        if not numbers or numbers != list(range(1, len(numbers) + 1)):
            fail(f"{label}: expected consecutive Members screenshots from members_01")
        metadata = load_json(ROOT / MEMBERS_IDS_DIR / f"{week}.json", object_pairs_hook=unique_member_keys)
        key = "observedOn" if week == LEGACY_MEMBERS else "observedAt"
        if not isinstance(metadata, dict) or set(metadata) != {key, "memberCount", "playerIds"}:
            fail(f"{label}: expected {key}, memberCount and playerIds")
            continue
        try:
            if week == LEGACY_MEMBERS:
                if metadata[key] != "2026-12-30":
                    raise ValueError
            else:
                instant = capture_time(week, metadata[key])
                stamp = load_json(ROOT / "kills/observations" / f"{week}.json")
                if isinstance(stamp, dict) and instant == capture_time(week, stamp.get("observedAt")):
                    fail(f"{label}: verify capture order, identical Kills and Members timestamps")
        except (ValueError, OverflowError):
            fail(f"{label}: invalid {key} for week {week}")
            continue
        ids = metadata["playerIds"]
        count = metadata["memberCount"]
        if not isinstance(ids, dict) or type(count) is not int or count < 1 or len(ids) != count:
            fail(f"{label}: memberCount must match the playerIds mapping")
            continue
        roles = load_json(ROOT / "members/roles" / f"{week}.json", object_pairs_hook=unique_member_keys)
        if (not valid_alliance_roles(roles) or not all(isinstance(pid, str) for pid in ids.values())
                or set(roles) != set(ids.values())):
            fail(f"{label}: need one R1–R5 role per Members ID and exactly one R5")
        try:
            with (ROOT / label).open(encoding="utf-8", newline="") as f:
                reader = csv.reader(f, strict=True)
                if next(reader, None) != ["Commander", "Power", "HQ Level"]:
                    fail(f"{label}: expected Commander,Power,HQ Level")
                    continue
                rows = list(reader)
        except (OSError, UnicodeError, csv.Error) as exc:
            fail(f"{label}: unreadable capture ({exc})")
            continue
        seen = set()
        for i, row in enumerate(rows, 2):
            source = f"{label} line {i}"
            if len(row) != 3:
                fail(f"{source}: expected three fields")
                continue
            name, power, hq = row
            # The Members list shows power shortened to one decimal, such as 120.3M. Keep it as displayed.
            if power and not re.fullmatch(r"[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]{0,2}\.[0-9]M", power):
                fail(f"{source}: invalid commander power")
            if hq and not re.fullmatch(r"[1-9]|[12][0-9]|30", hq):
                fail(f"{source}: invalid HQ level")
            pid = ids.get(name)
            if not name.strip() or not isinstance(pid, str) or not ID_RE.fullmatch(pid):
                fail(f"{source}: missing commander or player ID")
                continue
            canonical = directory.get("merged", {}).get(pid, pid)
            if canonical not in directory.get("players", {}) or canonical in seen:
                fail(f"{source}: unknown or duplicate player ID {pid}")
            seen.add(canonical)
            check_commander_name(names, name, canonical, source)
        if len(rows) != count or len(seen) != count:
            fail(f"{label}: roster does not match memberCount")


JOINED_CAPTURE_DIR = "joined/captures"
JOINED_IDS_DIR = "joined/identities"
JOINED_SHOTS = "screenshots/klzn-joined"
JOINED_SHOT_RE = re.compile(r"joined_([0-9]{2,})\.(?:jpg|png)")
JOINED_DAYS_RE = re.compile(r"0|[1-9][0-9]{0,3}")


def joined_shot_number(name):
    """The number in joined_01 .. joined_99, joined_100, or None if the name is not in that form."""
    match = JOINED_SHOT_RE.fullmatch(name)
    return int(match[1]) if match and match[1] == f"{int(match[1]):02d}" else None


def check_joined_days(names, directory):
    """joined/captures/<date>.csv: "Joined N day(s) ago" from each member's Manage pop-up, keyed by Eastern date.

    Every member is accounted for once: captured, supplied by Sean (manualDaysAgo) or unavailable.
    """
    for source in ("estimate", "manual"):
        try:
            supplemental_join_readings(ROOT, directory, source)
        except (ValueError, OverflowError) as exc:
            fail(f"joined {source}: {exc}")
    days = set()
    for folder, suffix in ((JOINED_CAPTURE_DIR, ".csv"), (JOINED_IDS_DIR, ".json"), (JOINED_SHOTS, "")):
        for path in sorted((ROOT / folder).glob("*")):
            try:
                valid = bool(WEEK_RE.fullmatch(path.stem) and date.fromisoformat(path.stem))
            except ValueError:
                valid = False
            if not valid or path.suffix != suffix or not (path.is_file() if suffix else path.is_dir()):
                fail(f"{path.relative_to(ROOT)}: expected a capture date YYYY-MM-DD{suffix}")
                continue
            days.add(path.stem)
    for day in sorted(days):
        check_joined_days_capture(day, names, directory)


def check_joined_days_capture(day, names, directory):
    label = f"{JOINED_CAPTURE_DIR}/{day}.csv"
    ids_label = f"{JOINED_IDS_DIR}/{day}.json"
    try:
        with (ROOT / label).open(encoding="utf-8", newline="") as f:
            reader = csv.reader(f, strict=True)
            if next(reader, None) != ["Commander", "Joined Days Ago"]:
                fail(f"{label}: expected Commander,Joined Days Ago")
                return
            rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as exc:
        fail(f"{label}: unreadable capture ({exc})")
        return
    for i, row in enumerate(rows, 2):
        if len(row) != 2:
            fail(f"{label} line {i}: expected two fields")
        elif not JOINED_DAYS_RE.fullmatch(row[1]):
            fail(f"{label} line {i}: invalid Joined Days Ago {row[1]!r}, expected a whole number from 0")

    shots = ROOT / JOINED_SHOTS / day
    numbers = sorted(joined_shot_number(p.name) or 0 for p in shots.glob("*"))
    if not rows or numbers != list(range(1, len(rows) + 1)):
        fail(f"{label}: expected {len(rows)} screenshots, one per row in order from joined_01")

    metadata = load_json(ROOT / ids_label, object_pairs_hook=unique_member_keys)
    if not isinstance(metadata, dict) or set(metadata) != {
            "observedAt", "memberCount", "playerIds", "manualDaysAgo", "unavailable"}:
        fail(f"{ids_label}: expected observedAt, memberCount, playerIds, manualDaysAgo and unavailable")
        return
    try:
        joined_days_capture_time(day, metadata["observedAt"])
    except (ValueError, OverflowError):
        fail(f"{ids_label}: invalid observedAt for {day}")
    ids, manual, unavailable = (metadata[key] for key in ("playerIds", "manualDaysAgo", "unavailable"))
    if not isinstance(ids, dict) or not isinstance(manual, dict) or not isinstance(unavailable, list):
        fail(f"{ids_label}: playerIds and manualDaysAgo must be mappings and unavailable a list")
        return
    captured_names = [row[0] for row in rows if row]
    if len(set(captured_names)) != len(captured_names) or set(ids) != set(captured_names):
        fail(f"{ids_label}: playerIds must name exactly the captured commanders, each once")
    for pid, value in manual.items():
        if type(value) is not int or not JOINED_DAYS_RE.fullmatch(str(value)):
            fail(f"{ids_label}: manualDaysAgo for {pid} must be a whole number from 0")
    seen = set()
    for name, pid in [*ids.items(), *((None, pid) for pid in [*manual, *unavailable])]:
        canonical = directory.get("merged", {}).get(pid, pid) if isinstance(pid, str) else None
        if canonical not in directory.get("players", {}):
            fail(f"{ids_label}: unknown player ID {pid!r}")
            continue
        if canonical in seen:
            fail(f"{ids_label}: duplicate player ID {canonical}")
        seen.add(canonical)
        if name is not None:
            if not name or name != name.strip():
                fail(f"{label}: blank name or extra spaces in {name!r}")
            check_commander_name(names, name, canonical, ids_label)
    count = metadata["memberCount"]
    if type(count) is not int or count != len(ids) + len(manual) + len(unavailable):
        fail(f"{ids_label}: memberCount must equal captured, manual and unavailable commanders combined")


def must_lock(final_weeks):
    """Files that must be locked: every raw capture, every kill, Members and Joined ID mapping, every screenshot, and the week file of every finished week."""
    out = {str(p.relative_to(ROOT)) for p in (ROOT / "rankings" / "captures").glob("*/*.csv")}
    out |= {str(p.relative_to(ROOT)) for p in (ROOT / STRENGTH_RANKING_KILLS_DIR).glob("*.csv")}
    out |= {str(p.relative_to(ROOT)) for p in (ROOT / KILL_IDENTITIES_DIR).glob("*.csv")}
    out |= {str(p.relative_to(ROOT)) for p in (ROOT / MEMBERS_CAPTURE_DIR).glob("*.csv")}
    out |= {str(p.relative_to(ROOT)) for p in (ROOT / MEMBERS_IDS_DIR).glob("*.json")}
    out |= {str(p.relative_to(ROOT)) for p in (ROOT / JOINED_CAPTURE_DIR).glob("*.csv")}
    out |= {str(p.relative_to(ROOT)) for p in (ROOT / JOINED_IDS_DIR).glob("*.json")}
    for folder in ("members/roles", "kills/observations"):
        out |= {str(p.relative_to(ROOT)) for p in (ROOT / folder).glob("*.json")}
    for ext in ("*.jpg", "*.png"):
        out |= {str(p.relative_to(ROOT)) for p in (ROOT / "screenshots").rglob(ext)}
    out |= {f"rankings/data/weeks/{w}.json" for w in final_weeks}
    return out


def check_locks(final_weeks, base_ref):
    path = ROOT / "locks.json"
    locks = load_json(path)
    if locks is None:
        return
    files = locks.get("files", {})
    for rel, h in sorted(files.items()):
        if rel.startswith("rankings/data/weeks/") and Path(rel).stem not in final_weeks:
            fail(f"incomplete week cannot be locked: {rel}")
        p = ROOT / rel
        if not p.exists():
            fail(f"locked file is missing: {rel}")
        elif sha256(p) != h:
            fail(f"locked file was changed: {rel}")
    for rel in sorted(must_lock(final_weeks) - set(files)):
        fail(f"not locked yet: {rel} (run python3 tools/lock.py)")
    if base_ref:
        try:
            old = subprocess.run(["git", "show", f"{base_ref}:locks.json"], cwd=ROOT, capture_output=True, check=True).stdout
        except subprocess.CalledProcessError:
            print(f"note: no locks.json at {base_ref}, skipping history check")
            return
        old_files = json.load(io.BytesIO(old)).get("files", {})
        for rel, h in sorted(old_files.items()):
            if rel not in files:
                fail(f"lock removed since {base_ref}: {rel}")
            elif files[rel] != h:
                fail(f"lock changed since {base_ref}: {rel}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="git commit to compare locks.json against")
    args = ap.parse_args()
    final_weeks, names, directory = check_rankings()
    alliance_train_shot_times = check_screenshots()
    check_alliance_trains(args.base, alliance_train_shot_times, names, directory)
    check_strength_ranking_kills(names, directory, args.base)
    check_alliance_members(names, directory)
    check_joined_days(names, directory)
    check_player_notes()
    check_locks(final_weeks, args.base)
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for e in errors:
            print(" -", e)
        sys.exit(1)
    locks = json.loads((ROOT / "locks.json").read_text(encoding="utf-8"))["files"]
    print(f"OK: all checks passed. {len(locks)} locked files match their fingerprints. Finished weeks: {', '.join(sorted(final_weeks)) or 'none'}.")


if __name__ == "__main__":
    main()
