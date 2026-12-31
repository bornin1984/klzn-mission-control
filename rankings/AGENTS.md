# Alliance Rankings: instructions

Read the root `AGENTS.md` first. This file covers only the rankings tool.

Live page: https://bornin1984.github.io/klzn-mission-control/rankings/

## Game rules behind the data

- The game's week runs Monday to Saturday. A week is named by its Monday date (`YYYY-MM-DD`).
- Each day resets at 9 PM ET. Monday to Friday stay viewable after the reset, so they are captured after 9 PM ET and are final.
- Saturday cannot be seen after its reset, and the game shows nothing on Sunday. Saturday is captured from screenshots Sean takes just before 9 PM ET.
- Each player must score at least the week's minimum every day (`min` in `data/index.json`). Below it, including 0, counts as a missed minimum.
- Source in game: Ranking > Daily Rank, the day's tab, "Your Alliance" checked. The green row pinned at the bottom is Sean's own row: skip it.

## Files

| Path | Format | Rules |
|---|---|---|
| `captures/<Monday>/<day>.csv` | `Rank,Commander,Points`, one row per commander, names exactly as shown in game | Locked as soon as it is added. Day file names: `mon.csv` .. `sat.csv` |
| `data/weeks/<Monday>.json` | `{"week":"<Monday>","rows":[["Mon",1,"Name",52921495,"P001"], ...]}`, Mon..Sat order, rank order | Must equal the captures exactly (day, rank, name, points). Locked once all six days are in |
| `data/index.json` | `{"weeks":[{"week":"<Monday>","min":3600000,"irl":["P009"]}], "strategyByWeek":{"<Monday>":"win"}}`, oldest first | `irl` (optional) lists player IDs off for real-life reasons that week |
| `../data/players.json` | `{"merged":{"P120":"P045"},"players":{"P001":"Current name"}}` | Every ID in any week file must be here. `merged` maps a duplicate ID to the real one, so locked week files never need editing |
| `index.html` | The page | Do not change unless Sean asks |

## Missing captures

Keep every available day, even after Saturday. A missing capture is unknown for the whole alliance. Never fill it with zeros. Only weeks with all six distinct days qualify for full-week totals, averages, records or comparisons. Keep partial sums visible as recorded data. Daily and all-time calculations use every recorded day. Skip missing dates for streaks. A real missed minimum or missing commander on a captured date still breaks a streak.

After Saturday's 9 PM Eastern reset or a later week, a partial week is incomplete. A Saturday capture also closes the week. If evidence turns up later, insert the missing day in order and run the usual lock and verification steps. Review any resulting snapshot differences for that week, later streaks and comparisons, and All time. Never edit existing locked records.

## Adding a captured day

1. Write the capture CSV to `captures/<Monday>/<day>.csv` exactly as read from the game. Save every screenshot you read it from to `../screenshots/klzn-rankings/<Monday>/<game day>_<day>_daily-rank_NN.jpg` (01, 02, … in the order taken). Keep the format as taken: `.jpg` for phone-mirroring captures, `.png` for Sean's own screenshots. Never convert. Days captured before Dec 16, 2026 have no screenshots.
2. Match every name to a player ID. Same name as before means same ID. For every new name, ask Sean whether it is a rename of a missing player or a new player, and wait for his answer. A new player gets the next number (highest `P` number plus 1, three digits).
3. Add that day's rows to `data/weeks/<Monday>.json` (create it for a new week), with the IDs.
4. New week: add `{"week":"<Monday>","min":<minimum>}` to the end of `data/index.json`. Keep `irl` entries as Sean gives them. Preserve the top-level `strategyByWeek` map. Record only Sean’s declared `win` or `save` strategy by Monday date, even before that week starts. Omit unknown strategies. Never infer strategy from points or add an entry to `weeks` before the first capture.
5. Set each ID's current name in `../data/players.json` to the name shown on the latest captured day.
6. Finish any other datasets in this capture before locking.
7. Follow the root [routine capture checks](../AGENTS.md#routine-capture-checks) once for the combined update. Review the current week and All Time snapshot changes against the new scores.
8. Commit with a message like `Week of 2026-12-14: Wed` on your task branch. Follow the [Git workflow](../docs/git-workflow.md) through PR, merge and verified publication.

## Late rename found after a week is locked

Do not edit any week file. Add `"<new ID>":"<old ID>"` to `merged` in `../data/players.json`, set the old ID's current name, remove the new ID from `players`. Ask Sean first.

## What the page shows (keep working)

The full numbered list, each with its test, is `FEATURES.md` in this folder. Summary:

- Header "[KLZN] Killzone", a week picker (each week labeled Mon–Sat, plus All time), and a Korean/English toggle using the game's Korean terms.
- All time summary shows the all-time leader and average daily counts (rounded to the nearest member) for save weeks then win weeks among current members over the last four VS weeks. Weight recorded days equally, including days from partial weeks.
- Weekly summary lines: leader (present tense mid-week, past tense for a finished week), missed minimums, zero days, who missed every day (not counting IRL), joined, left, off for IRL, best and worst day (ties name all tied days). Only show who missed every day and the best, worst or tied days after at least three days are recorded in the selected period.
- Totals view: Rank, Name, Total, Zero days, Missed minimums, Current streak, Best streak. `*` joined or left during the week; `**` off for IRL.
- By day view: one row per day with Alliance total, Hit minimum (X of Y with change in share versus the same day last week), Missed, Zeros (change in count versus last week), Top commander.
- Week views show the name used that week. All time shows current names.
- Links can open a view directly: `#week-YYYY-MM-DD`, `#week-YYYY-MM-DD/by-day`, `#all-time`, each with optional `/ko`.
