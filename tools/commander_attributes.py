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


def observation_instant(value):
    """Read an ISO 8601 observedAt with seconds and a UTC offset."""
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|[+-]\d\d:\d\d)", value):
        raise ValueError("invalid observedAt")
    if value[-1] != "Z" and (int(value[-5:-3]) > 23 or int(value[-2:]) > 59):
        raise ValueError("invalid timezone offset")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def capture_time(week, value):
    """Compare instants even when two devices report different offsets."""
    instant = observation_instant(value)
    close = datetime.fromisoformat(week + "T21:00:00").replace(tzinfo=EASTERN) + timedelta(days=5)
    if not close <= instant < close + timedelta(days=7):
        raise ValueError("observedAt outside capture window")
    return instant


def joined_days_capture_time(day, value):
    """Joined captures are keyed by the Eastern date of the pass, not by week."""
    instant = observation_instant(value)
    if instant.astimezone(EASTERN).date().isoformat() != day:
        raise ValueError("observedAt outside capture date")
    return instant


@dataclass(frozen=True)
class Reading:
    value: object
    week: str | None  # None for readings that do not belong to a weekly capture
    observed_at: str | None
    source: str = "screenshot"  # "manual" when Sean supplied the reading by hand

    @property
    def observed_on(self):
        if self.observed_at is None or len(self.observed_at) == 10:
            return self.observed_at
        instant = capture_time(self.week, self.observed_at) if self.week else observation_instant(self.observed_at)
        return instant.astimezone(EASTERN).date().isoformat()


def calculate_approximate_join_date(joined_days_ago):
    """Observation date minus the days shown. The game rounds to whole days, so this can be off by a day."""
    observed_on = date.fromisoformat(joined_days_ago.observed_on)
    return (observed_on - timedelta(days=joined_days_ago.value)).isoformat()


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
            for field, value in fields.items():
                self._record(pid, field, order, Reading(value, week, observed_at))

    def observe_joined_days(self, observed_at, captured, manual):
        """Record "Joined N days ago" by ID. This never affects roles or the latest roster."""
        instant = observation_instant(observed_at)
        order = (instant.astimezone(EASTERN).date(), 2, instant)
        for source, days_by_id in (("screenshot", captured), ("manual", manual)):
            for pid, days in days_by_id.items():
                self._record(pid, "joinedDaysAgo", order, Reading(days, None, observed_at, source))

    def _record(self, pid, field, order, reading):
        records = self.records.setdefault(self.merged.get(pid, pid), {})
        if reading.value in ("", None):
            return
        previous = records.get(field)
        if previous and previous[0] == order and previous[1].value != reading.value:
            raise ValueError(f"Conflicting {field} for {pid} at {reading.observed_at}")
        if not previous or order > previous[0]:
            records[field] = (order, reading)

    def get_latest_commander_attributes(self, commander_id):
        pid = self.merged.get(commander_id, commander_id)
        return {key: reading for key, (_, reading) in self.records.get(pid, {}).items()
                if key != "allianceRole" or pid in self.roster}


def supplemental_join_readings(root, directory, source):
    path = root / "joined" / {"estimate": "estimates.json", "manual": "manual.json"}[source]
    if not path.exists():
        return {}
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, dict):
        raise ValueError("expected readings keyed by commander ID")
    result = {}
    for pid, entry in entries.items():
        canonical = directory["merged"].get(pid, pid)
        if (canonical not in directory["players"] or canonical in result
                or not isinstance(entry, dict) or set(entry) != {"asOf", "daysAgo"}
                or not isinstance(entry["asOf"], str)
                or date.fromisoformat(entry["asOf"]).isoformat() != entry["asOf"]
                or type(entry["daysAgo"]) is not int or not 0 <= entry["daysAgo"] <= 9999):
            raise ValueError(f"invalid join reading for {pid}")
        reading = Reading(entry["daysAgo"], None, entry["asOf"], source)
        calculate_approximate_join_date(reading)
        result[canonical] = reading
    return result


def load_attributes(root, *, observations=None):
    def read(path):
        return json.loads((root / path).read_text(encoding="utf-8"))

    directory = read("data/players.json")
    index = CommanderAttributes(directory["merged"])
    # Estimates always lose to observations regardless of import order or date.
    for pid, reading in supplemental_join_readings(root, directory, "estimate").items():
        index._record(pid, "joinedDaysAgo", (date.min, 0, None), reading)
    # A dated supplemental reading loses to a timed capture on the same day.
    for pid, reading in supplemental_join_readings(root, directory, "manual").items():
        index._record(pid, "joinedDaysAgo", (date.fromisoformat(reading.observed_on), 1, None), reading)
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
    for path in (root / "joined/captures").glob("*.csv"):
        metadata = read(f"joined/identities/{path.stem}.json")
        joined_days_capture_time(path.stem, metadata["observedAt"])
        with path.open(encoding="utf-8", newline="") as f:
            captured = {metadata["playerIds"][row["Commander"]]: int(row["Joined Days Ago"])
                        for row in csv.DictReader(f)}
        index.observe_joined_days(metadata["observedAt"], captured, metadata["manualDaysAgo"])
    return index
