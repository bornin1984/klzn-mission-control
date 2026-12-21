# Weekly kill count: instructions

Read the root `AGENTS.md` first. This file covers only the weekly kill count. There is no page for it yet. Do not build one unless Sean asks.

## What it records

Each commander's kill count from Alliance > Strength Ranking > Kills, captured once per game week, after the week closes (Saturday 9 PM ET). Sean approved keeping it in this public repo on 2026-12-21.

## When to capture

At the start of any KLZN request, check the current time (ET) and the newest file in `captures/`. If nothing has been captured since the most recent Saturday 9 PM ET, capture it now, in addition to the request. Never capture before Saturday 9 PM ET for that week.

## Files

| Path | Format | Rules |
|---|---|---|
| `captures/<Monday>.csv` | `Rank,Commander,Kills`, UTF-8 | `<Monday>` is the Week Of of the week that just closed. Exactly as the game showed it. Locked once added |
| `../screenshots/klzn-kills/<Monday>/kills_NN.jpg` | The list as read, numbered 01, 02, … in the order taken | Required for every capture. Locked |

- Skip the green row pinned at the bottom (Sean's own row). He also appears in the list at his real rank.
- When a name is the same player as in earlier data, copy that spelling exactly (accents and spacing included).
- Match every name to a player ID the same way as rankings. Ask Sean about any new name and wait for his answer. New players are added to `../data/players.json`.
- `tools/verify.py` checks: the file name is a Monday, the header, ranks 1..N, kills never go up as rank goes down, no commander twice, and that captures and screenshot folders match.

## How to reach it on the phone (iPhone Mirroring)

Aim every tap at the center of the button.

1. From the main city screen, press Alliance.
2. Press Strength Ranking.
3. Near the top, press the Kills tab.
4. Scroll with slow drags that stay inside the list (a drag that starts on the pinned row at the bottom does nothing). Zoom after each drag. The list has ended when a drag shows the same last rank as before. The number of rows should match the alliance's member count.
