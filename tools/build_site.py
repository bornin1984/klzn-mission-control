"""Assemble only the files intended for GitHub Pages."""
if __package__:
    from .commander_attributes import calculate_approximate_join_date, load_attributes
    from .agent_page import build_agent_page
else:
    from commander_attributes import calculate_approximate_join_date, load_attributes
    from agent_page import build_agent_page
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]


# Match local script literals in module imports and HTML script tags, including
# nested modules. Leave remote URLs, data files and external links untouched.
SCRIPT = re.compile(r"""(?P<quote>['"`])(?P<path>(?!//)[./\w-]+\.m?js)(?:\?[^'"`\s]*)?(?P=quote)""")
# A broader scan also catches unsupported local paths and unquoted src values.
REFERENCE = re.compile(r"""(?:['"`]|\bsrc\s*=\s*)(?!//|https?:)([^'"`<>\s]+?\.m?js(?:[?#][^'"`<>\s]*)?)(?=['"`\s>])""")


def version_scripts(site, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected a full Git commit ID")
    for path in site.rglob("*"):
        if path.suffix not in {".html", ".js", ".mjs"}:
            continue
        source = path.read_text(encoding="utf-8")
        output = SCRIPT.sub(r"\g<quote>\g<path>?v=" + revision + r"\g<quote>", source)
        if any(not url.endswith("?v=" + revision) for url in REFERENCE.findall(output)):
            raise ValueError(f"Unversioned script in {path}")
        if output != source:
            path.write_text(output, encoding="utf-8")


def publish_attributes(site):
    """Publish latest profile readings only. Raw capture files stay out of Pages."""
    observations = []
    index = load_attributes(ROOT, observations=observations)
    stats, roles = {}, {}
    for pid in index.records:
        readings = index.get_latest_commander_attributes(pid)
        if "allianceRole" in readings:
            roles[pid] = readings["allianceRole"].value
        dates = {field: readings[field].observed_on for field in ("power", "hqLevel") if field in readings}
        if dates:
            stats[pid] = {field: readings[field].value if field in dates else "" for field in ("power", "hqLevel")}
            stats[pid]["observedOn"] = max(dates.values())
            if len(set(dates.values())) > 1:
                stats[pid]["dates"] = dates
        if "kills" in readings:
            kills = readings["kills"]
            period = {"observedOn": kills.observed_on} if kills.observed_on else {"week": kills.week}
            stats.setdefault(pid, {})["kills"] = {"total": kills.value, **period}
        if "joinedDaysAgo" in readings:
            joined = readings["joinedDaysAgo"]
            stats.setdefault(pid, {})["joined"] = {
                "daysAgo": joined.value, "observedOn": joined.observed_on, "source": joined.source,
                "approximateJoinDate": calculate_approximate_join_date(joined)}
    (site / "data/member-stats.json").write_text(json.dumps(stats), encoding="utf-8")
    if roles and index.roster_date:
        badges = site / "data/alliance-roles.json"
        history = json.loads(badges.read_text())
        history["latestMembers"] = {"observedOn": index.roster_date, "roles": roles}
        badges.write_text(json.dumps(history))
    return observations


def build(site, revision):
    site.mkdir()
    for folder in ("shared", "rankings"):
        shutil.copytree(ROOT / folder, site / folder)
    for path in ("index.html", "data/players.json", "data/alliance-roles.json",
                 "trains/index.html", "trains/data/alliance-trains.csv"):
        (site / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, site / path)
    observations = publish_attributes(site)
    build_agent_page(site, revision, observations)
    version_scripts(site, revision)


if __name__ == "__main__":
    build(ROOT / "_site", sys.argv[1])
