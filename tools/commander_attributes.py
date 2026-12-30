"""Resolve weekly commander observations before building the public site."""
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import json
import re
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
LEGACY_KILLS = {"2026-12-14", "2026-12-21"}
LEGACY_MEMBERS = "2026-12-21"


def valid_alliance_roles(roles):
    return (isinstance(roles, dict) and list(roles.values()).count("R5") == 1
            and all(role in ("R1", "R2", "R3", "R4", "R5") for role in roles.values()))


def capture_time(week, value):
    """Compare instants even when two devices report different offsets."""
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|[+-]\d\d:\d\d)", value):
        raise ValueError("invalid observedAt")
    if value[-1] != "Z" and (int(value[-5:-3]) > 23 or int(value[-2:]) > 59):
        raise ValueError("invalid timezone offset")
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    close = datetime.fromisoformat(week + "T21:00:00").replace(tzinfo=EASTERN) + timedelta(days=5)
    if not close <= instant < close + timedelta(days=7):
        raise ValueError("observedAt outside capture window")
    return instant


@dataclass(frozen=True)
class Reading:
    value: object
    week: str
    observed_at: str | None

    @property
    def observed_on(self):
        if self.observed_at is None or len(self.observed_at) == 10:
            return self.observed_at
        return capture_time(self.week, self.observed_at).astimezone(EASTERN).date().isoformat()


class CommanderAttributes:
    def __init__(self, merged):
        self.merged = merged
        self.records = {}
        self.roster = set()
        self.latest = self.roster_date = None

    def observe(self, week, observed_at, rows):
        # Only the original Kills weeks lack dates. The audited Dec 30 Members
        # pass followed both. Never assign invented times to these records.
        if observed_at is None and week in LEGACY_KILLS:
            order = (date.fromisoformat(week) + timedelta(days=5), 0, None)
        elif week == LEGACY_MEMBERS and observed_at == "2026-12-30":
            order = (date.fromisoformat(observed_at), 1, None)
        else:
            instant = capture_time(week, observed_at)
            order = (instant.astimezone(EASTERN).date(), 2, instant)
        roster = {self.merged.get(pid, pid) for pid in rows}
        if self.latest is None or order > self.latest:
            self.latest, self.roster = order, roster
            self.roster_date = order[0].isoformat() if observed_at else None
        elif order == self.latest and roster != self.roster:
            raise ValueError("Conflicting rosters at the same capture time")
        for pid, fields in rows.items():
            records = self.records.setdefault(self.merged.get(pid, pid), {})
            for field, value in fields.items():
                if value in ("", None):
                    continue
                previous = records.get(field)
                if previous and previous[0] == order and previous[1].value != value:
                    raise ValueError(f"Conflicting {field} for {pid} at {observed_at}")
                if not previous or order > previous[0]:
                    records[field] = (order, Reading(value, week, observed_at))

    def get_latest_commander_attributes(self, commander_id):
        pid = self.merged.get(commander_id, commander_id)
        return {key: reading for key, (_, reading) in self.records.get(pid, {}).items()
                if key != "allianceRole" or pid in self.roster}


def load_attributes(root, *, observations=None):
    def read(path):
        return json.loads((root / path).read_text(encoding="utf-8"))

    index = CommanderAttributes(read("data/players.json")["merged"])
    history = read("data/alliance-roles.json")
    for week, roles in history.items():
        when = None if week in LEGACY_KILLS else read(f"kills/observations/{week}.json")["observedAt"]
        with (root / f"kills/identities/{week}.csv").open(encoding="utf-8", newline="") as f:
            ids = {int(row["Rank"]): row["Player ID"] for row in csv.DictReader(f)}
        rows = {}
        if not valid_alliance_roles(roles) or set(roles) != set(ids.values()):
            raise ValueError(f"Invalid Kills roles for {week}")
        with (root / f"kills/captures/{week}.csv").open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                pid = ids[int(row["Rank"])]
                rows[pid] = {"allianceRole": roles[pid], "kills": int(row["Kills"])}
                if observations is not None:
                    observations.append(dict(source="Kills", week=week, observed=when,
                                             id=index.merged.get(pid, pid), name=row["Commander"],
                                             role=roles[pid], kills=int(row["Kills"]), killRank=int(row["Rank"])))
        index.observe(week, when, rows)
    for path in (root / "members/captures").glob("*.csv"):
        week = path.stem
        metadata = read(f"members/identities/{week}.json")
        roles = read(f"members/roles/{week}.json")
        if not valid_alliance_roles(roles) or set(roles) != set(metadata["playerIds"].values()):
            raise ValueError(f"Invalid Members roles for {week}")
        when = metadata["observedOn" if week == LEGACY_MEMBERS else "observedAt"]
        rows = {}
        with path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                pid = metadata["playerIds"][row["Commander"]]
                rows[pid] = {"allianceRole": roles[pid], "power": row["Power"], "hqLevel": row["HQ Level"]}
                if observations is not None:
                    observations.append(dict(source="Members", week=week, observed=when,
                                             id=index.merged.get(pid, pid), name=row["Commander"],
                                             role=roles[pid], power=row["Power"] or None, hq=row["HQ Level"] or None))
        index.observe(week, when, rows)
    return index
