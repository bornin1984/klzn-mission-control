"""Save once before a refactor, then check the same inputs and rendered results.

    python3 tests/compare_views.py save /tmp/klzn-before.json
    python3 tests/compare_views.py check /tmp/klzn-before.json

The baseline belongs outside the repo. Never update it to make a comparison pass.
"""
import argparse
import difflib
import hashlib
import json
import subprocess
from pathlib import Path

from test_features import D, Features, ROOT, VIEWS, h


def inputs():
    files = [ROOT / "data/players.json", ROOT / "trains/data/alliance-trains.csv",
             *sorted((ROOT / "rankings/data").rglob("*.json"))]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def capture():
    result, errors = {}, []
    Features.setUpClass()
    try:
        page = Features.browser.new_page(locale="en-US", timezone_id="America/New_York")
        page.clock.set_fixed_time(D.weeks[0] + "T16:00:00Z")
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("https://**/*", lambda route: route.abort())  # No external fonts needed.

        def record(key):
            # Include collapsed content, exact record scores, calendar labels and sort order.
            result[key] = page.evaluate("""() => {
              const body = document.body.cloneNode(true);
              body.querySelectorAll('script,style').forEach(node => node.remove());
              const route = location.pathname + location.search + location.hash;
              const values = [...document.querySelectorAll('select')].map(s => s.value);
              return [route, document.documentElement.lang, ...values, ...body.innerHTML.trim().split('\\n')];
            }""")

        for language in ("en", "ko"):
            suffix = "/ko" if language == "ko" else ""
            for view in VIEWS:
                for tab in ([""] if view == "all" else ["", "/by-day"]):
                    route = h(view) + tab + suffix
                    page.goto(Features.base + route)
                    page.wait_for_selector("#rows tr")
                    page.wait_for_function("""([view, daily, lang]) =>
                        document.querySelector('#view').value === view &&
                        document.querySelector('#segD').getAttribute('aria-pressed') === daily &&
                        document.documentElement.lang === lang""",
                        arg=[view, str(bool(tab)).lower(), language])
                    record(route)
            page.goto(Features.base + "../trains/" + ("#ko" if suffix else ""))
            page.wait_for_selector("tbody .name")
            page.eval_on_selector_all("tbody .name", "nodes => nodes.forEach(n => n.click())")
            if page.locator(".trips li").count() == 0:
                raise RuntimeError("Train history did not load")
            record("trains/" + language)
            page.goto(Features.base + "commander/" + ("#ko" if suffix else ""))
            page.wait_for_selector("#dayRecord")
            ids = sorted({r["id"] for r in D.H})
            for pid in ids:
                page.select_option("select", pid)
                if page.inner_text("h1") != D.current[pid]:
                    raise RuntimeError(f"Wrong profile for {pid}")
                record(f"commander/{pid}/{language}")
        if errors:
            raise RuntimeError(errors)
        page.close()
    finally:
        Features.tearDownClass()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["save", "check"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    if args.file.resolve().is_relative_to(ROOT):
        parser.error("Keep the temporary baseline outside the repo")
    before = inputs()
    if args.mode == "check":
        saved = json.loads(args.file.read_text(encoding="utf-8"))
        if saved["inputs"] != before:
            raise SystemExit("Inputs changed. Compare both revisions on the same verified data.")
    views = capture()
    if inputs() != before:
        raise SystemExit("Inputs changed during capture")
    if args.mode == "save":
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        with args.file.open("x", encoding="utf-8") as f:
            json.dump(dict(revision=revision, inputs=before, views=views), f, ensure_ascii=False)
        print(f"Saved {len(views)} views at {revision}")
        return
    expected = saved["views"]
    changed = [key for key in sorted(expected.keys() | views.keys()) if expected.get(key) != views.get(key)]
    if changed:
        for key in changed[:3]:
            diff = difflib.unified_diff(expected.get(key, []), views.get(key, []), fromfile=key, tofile=key)
            print("\n".join(diff)[:2000])
        raise SystemExit(f"{len(changed)} changed views. Stop and investigate.")
    print(f"All {len(views)} views match {saved['revision']}. Inputs unchanged.")


if __name__ == "__main__":
    main()
