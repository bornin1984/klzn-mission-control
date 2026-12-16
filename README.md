# KLZN Killzone Rankings

Backup and history for the KLZN alliance's Daily Rank tracking in Last War.

This repo is a copy. Nothing here runs live:
- The shared page lives at https://claude.ai/artifact/1jLopLo7tVSH6XT9QA8JtF
- The source of truth for points is the Google Sheet "KLZN Daily Rank History"

## Folders

- `page/` – the shared page (`index.html`) and its data files, exactly as published.
  - `data/weeks/YYYY-MM-DD.json` – one file per week (Monday date). Rows are `[day, rank, name, points, player ID]`.
  - `data/players.json` – current name for each player ID.
  - `data/index.json` – list of weeks, daily minimum, and who is off for IRL.
- `captures/YYYY-MM-DD/` – raw capture files for each day, as read from the game (rank, commander, points).
- `skill/SKILL.md` – the weekly capture steps.

## Rules

- A week is final once its Saturday is captured. Never change a final week's file.
- Each update adds a new version here, so any mistake can be rolled back.
