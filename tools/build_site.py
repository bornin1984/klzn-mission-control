"""Assemble only the files intended for GitHub Pages."""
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


def build(site, revision):
    site.mkdir()
    for folder in ("shared", "rankings"):
        shutil.copytree(ROOT / folder, site / folder)
    for path in ("index.html", "data/players.json", "data/alliance-roles.json",
                 "trains/index.html", "trains/data/alliance-trains.csv"):
        (site / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, site / path)
    version_scripts(site, revision)


if __name__ == "__main__":
    build(ROOT / "_site", sys.argv[1])
