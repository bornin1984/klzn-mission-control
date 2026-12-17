# KLZN repo: instructions for any agent or person editing it

Read this whole file before changing anything. Then read the AGENTS.md inside the tool folder you are working in (for example `rankings/AGENTS.md`).

## What this is

The Alliance Rankings tool for the [KLZN] Killzone alliance in the game Last War. The owner is Sean (GitHub `bornin1984`). The repo is named for KLZN Mission Control, a future collection of alliance tools. That is a roadmap item: do not build a home page or other tools unless Sean asks.

- This repo is the only master copy of every tool's code and data. Never edit a copy somewhere else and expect it to show up here.
- The live page is published from this repo by GitHub Pages: https://bornin1984.github.io/klzn-mission-control/rankings/
- Publishing is automatic. Every push to `main` runs the checks in `.github/workflows/publish.yml`. The site is published only if every check passes. If a check fails, the live site stays on the last good version.

## Layout

| Path | What it is |
|---|---|
| `index.html` | Sends visitors of the site root straight to `rankings/`. Not a page of its own |
| `data/players.json` | Shared player list for every tool: `{"merged":{}, "players":{"P001":"Current name"}}` |
| `rankings/` | Alliance Rankings tool (Daily Rank points). See `rankings/AGENTS.md` |
| `screenshots/klzn-rankings/<Monday>/` | The phone screenshots each capture was read from, one subfolder per week. Name: `<game day>_<day>_daily-rank_NN.jpg`, for example `2026-12-16_wed_daily-rank_01.jpg`, numbered in the order taken. Locked. Not published on the site |
| `locks.json` | SHA-256 fingerprints of data files that may never change |
| `tools/verify.py` | Data check. Must pass before any commit |
| `tools/lock.py` | Adds fingerprints for newly finished data. Only adds, never changes |
| `tests/test_verify.py` | Proves the data check catches tampering |
| `tests/test_pages.py` | Opens the pages in a browser and checks every number against the data, plus text snapshots |
| `tests/test_features.py` | One test per feature in `rankings/FEATURES.md` |
| `tests/snapshots/` | Saved text of every page view |
| `skills/` | Copies of the Claude skills that run the weekly capture |
| `docs/` | Proof records (for example the migration proof) |

This repo and its site are public: everything here can be read by anyone. Only tools meant to be public go here. Right now that is only `rankings/`. A tool that must stay private (for example train history and schedule, if Sean wants it private) must not be added here; it needs its own private home. Ask Sean before adding any tool.

## Rules that protect the data (never break these)

1. Never edit, delete, rename or reformat a file listed in `locks.json`. Never edit or remove an entry in `locks.json`. The checks compare against the previous commit and will fail.
2. Raw captures are evidence. A capture file holds exactly what the game showed. Never "fix" a capture. If a capture was wrong, stop and tell Sean.
   The screenshots in `screenshots/` are the original evidence behind each capture. Anyone checking a capture can compare it row by row with that day's screenshots. Never edit, re-compress, rename or delete a screenshot. Keep them as JPG, as taken.
3. Player IDs are permanent. Never reuse an ID or change which person an ID means. Renames and merges follow `rankings/AGENTS.md`.
4. Never force-push and never delete `main`. GitHub blocks both.
5. Data files are stored byte-for-byte (`.gitattributes`). Do not let an editor change line endings or re-indent JSON.
6. Ask Sean before any rename or new-player match. Wait for his answer before writing.

## How to test (before every commit)

Run these from the repo root. All four must pass. GitHub runs the same four on every push and publishes only if they pass.

```
python3 tools/verify.py --base origin/main      # data: locks, captures, page data
python3 -m unittest tests/test_verify.py        # proves the data check catches tampering
python3 tests/test_pages.py                     # every view matches its saved text snapshot
python3 -m unittest tests/test_features.py      # one test per feature in rankings/FEATURES.md
```

One-time setup for the browser tests: `pip install playwright` then `python3 -m playwright install chromium`.

Rules:
- `rankings/FEATURES.md` is the list of what the page must do. Each feature `Fnn` has a test `test_Fnn_...` in `tests/test_features.py`. A test checks that every feature in the list has a test.
- Adding or changing a feature: update `rankings/FEATURES.md` and its test in the same commit.
- Expected values in `tests/test_features.py` are worked out from the data files in Python. Never copy logic from the page into a test, and never change a test's expected numbers just to make it pass.
- If you change how a page looks or words things, `tests/test_pages.py` will report snapshot differences. If the change was intended, run `python3 tests/test_pages.py --update`, read the snapshot diff, and commit the updated snapshots with the change. Never update snapshots to hide a change in numbers.
- A failing test means stop and fix, or ask Sean. Never skip, delete or weaken a test to get a change through.

## How anyone can verify the data

- Run `python3 tools/verify.py`. It uses only the Python standard library.
- Or compare a capture with its screenshots: `rankings/captures/<Monday>/<day>.csv` against `screenshots/klzn-rankings/<Monday>/<game day>_<day>_daily-rank_*.jpg`.
- Or check the fingerprints by hand: `sha256sum <file>` must equal its entry in `locks.json`.
- Or read the history: `git log -p -- rankings/captures rankings/data locks.json` shows every change ever made to the data, by whom and when.
- Every push shows its check results on GitHub under Actions.

## Style

- Sean reads on his phone. Keep pages fast, readable on mobile, and in plain language.
- Pages are single HTML files with no build step. Keep it that way unless Sean asks.
- Do not redesign a page unless Sean asks.
- Page footers carry "Made in Palm Coast 🌴" in italics.
