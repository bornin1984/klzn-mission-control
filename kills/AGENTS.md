# Weekly kill count: instructions

Read the root `AGENTS.md` first. This file covers only the weekly kill count. Commander profiles show the latest verified cumulative kill count and its observation date or legacy reporting week. Keep the original captures off Pages.

## What it records

Each commander's kill count from Alliance > Strength Ranking > Kills, captured once per game week, after the week closes (Saturday 9 PM ET). Sean approved keeping it in this public repo on 2026-12-21.

## When to capture

At the start of any KLZN request, check the current time (ET) and the newest file in `captures/`. If nothing has been captured since the most recent Saturday 9 PM ET, capture it now, in addition to the request. Never capture before Saturday 9 PM ET for that week.

## Files

| Path | Format | Rules |
|---|---|---|
| `captures/<Monday>.csv` | `Rank,Commander,Kills`, UTF-8 | `<Monday>` is the Week Of of the week that just closed. Exactly as the game showed it. Locked once added |
| `observations/<Monday>.json` | Example `{"observedAt":"2027-01-03T10:00:00-05:00"}` | Record the actual time of the first Kills screenshot with seconds and offset. Required for new weeks. Locked. Never use the Members time, processing time or week start. |
| `identities/<Monday>.csv` | `Rank,Player ID`, UTF-8 | One row per kill rank in capture order, using the confirmed active player ID. Locked |
| `../data/alliance-roles.json` | Monday → player ID → alliance role (`R1` through `R5`) | Append one snapshot per capture. Earlier weeks are protected by the base comparison |
| `../screenshots/klzn-kills/<Monday>/kills_NN.jpg` | The list as read, numbered 01, 02, … in the order taken | Required for every capture. Locked |

- Skip the green row pinned at the bottom (Sean's own row). He also appears in the list at his real rank.
- When a name is the same player as in earlier data, copy that spelling exactly (accents and spacing included).
- Match every name to a player ID the same way as rankings. Ask Sean about any new name and wait for his answer. New players are added to `../data/players.json`.
- Use the Monday and Strength Ranking kill rank only to locate the matching raw row. Resolve retired IDs through `merged` for history. Never rewrite locked rows after renames or merges.
- Read each R1–R5 alliance role badge beside the name, separate from the numeric kill placement. Use that row’s confirmed player ID. Zoom and compare overlapping screenshots. If unclear, ask Sean for evidence before saving. Never infer a role from a prior week or copy it from Members. Record the Members pass independently, even if both passes are minutes apart. Preserve prior observations on promotion, demotion or rename.
- Run `python3 tools/lock.py` with both CSV files, capture timestamp, alliance roles and screenshots, then `python3 tools/verify.py --base origin/main`. The checks require complete rank coverage, distinct valid IDs and agreement with current and historical names.
- `tools/verify.py` also checks the file name is a Monday, the header, ranks 1..N, kills never go up as rank goes down, no commander twice, and that captures and screenshot folders match.

## How to reach it on the phone (iPhone Mirroring)

Aim every tap at the center of the button.

1. From the main city screen, press Alliance.
2. Press Strength Ranking.
3. Near the top, press the Kills tab.
4. Scroll with slow drags that stay inside the list (a drag that starts on the pinned row at the bottom does nothing). Zoom after each drag. The list has ended when a drag shows the same last rank as before. The number of rows should match the alliance's member count.
