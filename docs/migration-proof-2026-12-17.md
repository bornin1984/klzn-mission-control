# Migration proof: Claude page and Google Sheet to this repo (Dec 17, 2026)

On Dec 17, 2026 the rankings moved from the Claude shared page (https://claude.ai/artifact/1jLopLo7tVSH6XT9QA8JtF, version `1797453766-b0a0`) and the Google Sheet "KLZN Daily Rank History" to this repo. Data through Tuesday, Dec 15, 2026.

## 1. Data files are byte-for-byte the same as the live Claude page

SHA-256 of each file on the Claude page (from the artifact's own file list) and in this repo:

| File on Claude page | File in this repo | SHA-256 (same on both) |
|---|---|---|
| `data/index.json` | `rankings/data/index.json` | `48949082384e10d5e654450c6093db3a7b60854aa1c3f1bbad49b7a54936ec90` |
| `data/players.json` | `data/players.json` | `804b9bf96a0e56ae15a4ee44620057a6f9a4b459ccd833d2de68fc682c80e0dd` |
| `data/weeks/2026-11-30.json` | `rankings/data/weeks/2026-11-30.json` | `f897450a26ac27631147ffdda42262d60c2ae6806c727c7c6996affc383bbfe0` |
| `data/weeks/2026-12-07.json` | `rankings/data/weeks/2026-12-07.json` | `3df344fabc7be76a6821c7c2aa61a2b6ecf9856c7e65b520b6f3b128e4dce976` |
| `data/weeks/2026-12-14.json` | `rankings/data/weeks/2026-12-14.json` | `c1a66cee2d3f498f68bc452dede7425d9c30a7d3dcc2715312188ad730f04df2` |

The page code on Claude (`index.html`, SHA-256 `a8f12d5ef8eeb9b92beea10aee47aae0cc23007fa6b3ce4c4d640b25cdc4a033`) differs from `rankings/index.html` in one line only: the shared player list moved, so `fetch('data/players.json')` became `fetch('../data/players.json')`.

## 2. Every row matches the Google Sheet

All 1,374 rows of the sheet's History tab (Week Of, Day, Rank, Commander, Points, Player ID) were compared with all 1,374 rows in the week files. They are identical. No row is missing or extra on either side.

## 3. Every row matches the raw captures

All 14 captured days (6 + 6 + 2) in `rankings/captures/` equal the week files exactly, row for row (rank, name, points). `tools/verify.py` re-checks this on every change.

## 4. The new page shows exactly what the old page showed

Both pages were opened in a browser and the text of 14 views was compared: each week in Totals and By day, plus All time, in English and Korean. All 14 are identical. Those texts are saved in `tests/snapshots/`, and `tests/test_pages.py` checks them on every change.

## Three independent records agree

Raw captures, the Google Sheet and the Claude page all hold the same data, and so does this repo. From this point on, this repo is the only master copy. The Google Sheet is frozen as an archive and is no longer updated.

## 5. The live GitHub Pages site shows the same thing

After publishing, all 14 views were opened on https://bornin1984.github.io/klzn-mission-control/rankings/ in a normal browser. The SHA-256 of each view's text matched the saved snapshot for every one of the 14 views.
