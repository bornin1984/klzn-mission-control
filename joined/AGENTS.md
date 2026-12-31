# Joined days ago: instructions

Read the root `AGENTS.md` first. This file covers only how long each commander has been in the alliance.

## What it records

Alliance > Members > Manage opens a pop-up with the commander's name and "Joined N day(s) ago". A capture is one complete pass over the roster, keyed by its Eastern observation date rather than a week. It says nothing about roles and never changes the latest roster.

## Files

| Path | Format | Rules |
|---|---|---|
| `captures/<YYYY-MM-DD>.csv` | `Commander,Joined Days Ago`, UTF-8 | One row per pop-up read, exact name and whole number as shown. Locked |
| `identities/<YYYY-MM-DD>.json` | See below | Locked |
| `../screenshots/klzn-joined/<YYYY-MM-DD>/joined_NN.jpg` | `joined_01` to `joined_99`, then `joined_100` | One per captured row, in row order. Keep the original format (JPG or PNG). Locked |

```json
{
  "observedAt": "2027-02-01T10:00:00-05:00",
  "memberCount": 4,
  "playerIds": {"Nova": "P013", "Moon": "P002"},
  "manualDaysAgo": {"P033": 123},
  "unavailable": ["P015"]
}
```

The numbers above only show the format.

- `observedAt` is the actual time of the first pop-up screenshot, with seconds and UTC offset. Its Eastern date must equal the file name.
- `playerIds` maps every captured name to its confirmed active player ID. Ask Sean about uncertain matches.
- `manualDaysAgo` holds numbers Sean supplied by hand, by player ID, as of the observation date. His own account has no Manage button. Never put these in the capture CSV. Published data marks them `manual`.
- `unavailable` lists members with no reading, such as the R5. Unknown is never zero.
- Always include both keys, even when empty. Captured, manual and unavailable commanders must add up to `memberCount`, each once.

## Calculated join date

The build subtracts the days from the observation date. The result is approximate because the game shows whole days. Never save it in a source file. The latest reading for each commander wins and keeps its own observation date. An unavailable reading does not erase an earlier known one.

## Readings supplied after capture

For a reading supplied after the roster files were locked, use `joined/manual.json` keyed by commander ID with `asOf` (Eastern date) and `daysAgo`. A timed roster reading on the same or a later day takes precedence. Sean supplied P033’s Manage screenshot showing 258 days on Dec 31, 2026.

## Provisional estimates

Keep owner-approved estimates separate from locked captures in `joined/estimates.json`, keyed by commander ID with `asOf` (YYYY-MM-DD) and `daysAgo` (whole days). Publish them as `estimate` only when no screenshot or manual reading exists for that ID. Never infer a roster change from an estimated date or keep accounts linked because their dates match.

## Adding a capture

Finish all files, including the manual readings, before running `python3 tools/lock.py`. Locked files cannot be edited later. Then run `python3 tools/verify.py --base origin/main`.
