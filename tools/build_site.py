"""Assemble only the files intended for GitHub Pages."""
import csv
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


def latest_member_readings():
    """Publish just the last observed roster row per commander, including its actual date."""
    merged = json.loads((ROOT / "data/players.json").read_text(encoding="utf-8"))["merged"]
    readings = {}
    for path in sorted((ROOT / "members/captures").glob("*.csv")):
        identity_file = ROOT / "members/identities" / f"{path.stem}.json"
        metadata = json.loads(identity_file.read_text(encoding="utf-8"))
        with path.open(encoding="utf-8", newline="") as capture:
            rows = csv.reader(capture)
            next(rows)  # Verified Commander, Power, HQ Level header
            for name, power, hq_level in rows:
                player_id = metadata["playerIds"][name]
                readings[merged.get(player_id, player_id)] = {
                    "power": power, "hqLevel": hq_level, "observedOn": metadata["observedOn"]
                }
    return readings


def build(site, revision):
    site.mkdir()
    for folder in ("shared", "rankings"):
        shutil.copytree(ROOT / folder, site / folder)
    for path in ("index.html", "data/players.json", "data/alliance-roles.json",
                 "trains/index.html", "trains/data/alliance-trains.csv"):
        (site / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, site / path)
    (site / "data/member-stats.json").write_text(json.dumps(latest_member_readings()), encoding="utf-8")
    # A later Members pass can update current badges without rewriting the Kills snapshot.
    badges = site / "data/alliance-roles.json"
    history = json.loads(badges.read_text())
    week = max(history, default="")
    roster = ROOT / "members/roles" / f"{week}.json"
    if roster.exists():
        metadata = json.loads((ROOT / "members/identities" / roster.name).read_text())
        roles = json.loads(roster.read_text())
        if set(roles) != set(metadata["playerIds"].values()) or any(
                role not in ("R1", "R2", "R3", "R4", "R5") for role in roles.values()):
            raise ValueError("Invalid Members roles for " + week)
        history["latestMembers"] = {"observedOn": metadata["observedOn"], "roles": roles}
        badges.write_text(json.dumps(history))
    version_scripts(site, revision)


if __name__ == "__main__":
    build(ROOT / "_site", sys.argv[1])
