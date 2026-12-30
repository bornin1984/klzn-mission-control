---
name: "klzn-rankings"
description: "Use when Sean requests KLZN Last War rankings, Alliance Train, kills, commander power or HQ captures from iPhone Mirroring or screenshots, or a roster or cut-list review."
---

# KLZN rankings: capture and publish

Use this for Last War KLZN data captures and evidence-based roster reviews. For Power or HQ only, follow Steps 1, 2 (live game only), 5, 5D, 6 and 7. Check whether weekly kills are due first.

For a read-only roster review, use “When Sean asks for a roster or cut review” below. Do not start a capture or change the repo for a research-only request.

## Where everything lives

- Master copy of all code and data: GitHub repo `bornin1984/klzn-mission-control` (public), branch `main`.
- Live page: https://bornin1984.github.io/klzn-mission-control/rankings/ . It publishes itself from `main`, only when every check passes.
- The repo's `AGENTS.md` and `rankings/AGENTS.md` are the rules. Read both after cloning and follow them. They win over this skill if the two ever disagree.
- Retired, do not update: the Google Sheet "KLZN Daily Rank History" (frozen archive) and the Claude page https://claude.ai/artifact/1jLopLo7tVSH6XT9QA8JtF (now a "moved" notice).

Do not change the page code, layout or wording. Each capture only adds data. If something seems to need a design change, ask Sean first.

## Game rules that shape the data

- The game's week runs Monday to Saturday. Week Of is that Monday's date (`YYYY-MM-DD`).
- Each day resets at 9 PM ET. Monday to Friday stay viewable after their reset, so capture them any time after 9 PM ET that day. That data is final.
- Saturday cannot be captured after its 9 PM ET reset, and the game shows nothing on Sunday. Saturday is captured from screenshots Sean takes just before 9 PM ET.
- A day's list is the alliance view: Ranking > Daily Rank, the day's tab, with "Your Alliance" checked. Every row reads [KLZN] Killzone. The green row pinned at the bottom is Sean's own row (BongoClaus69). Skip it; he also appears in the list at his real rank.

## Step 1: Get the repo

1. Attach the repo with `add_repo` (owner `bornin1984`, repo `klzn-mission-control`, access `push`), then clone it as that tool's answer says. If already cloned, fetch origin/main without modifying the shared checkout.
2. Read `AGENTS.md`, `docs/git-workflow.md` and `rankings/AGENTS.md`. Create an isolated worktree and unique task branch from the latest origin/main.
3. Run `python3 tools/verify.py`. If it fails before you change anything, stop and tell Sean.
4. Back up this skill: compare the full text of this SKILL.md, as loaded, with `skills/klzn-rankings/SKILL.md` in the repo. If they differ, reconcile the versions first to preserve newer repo instructions. For an approved update, update the repo copy, commit `Back up klzn-rankings skill`, and integrate through a separate task branch and PR following `docs/git-workflow.md` (see "Keeping this skill backed up" below).

## Step 2: Connect to the phone

1. Load the computer-use skill. Resolve and request access to "iPhone Mirroring" (bundle `com.apple.ScreenContinuity`). Do not request access to "ChatGPT Computer Use".
2. Sean prefers background mode. Use the `app_` tools on the phone window (`app_list_windows` gives its window_id; pick the tall phone-shaped one, not "Welcome to iPhone Mirroring"). Its coordinate frame has been about 344×764.
3. If background drags are refused (for example the window is on another desktop), Sean is fine with you taking over the screen: call `request_full_control`, then `open_application` for iPhone Mirroring and take a full `screenshot` to read the real phone position. The first click after taking control may only focus the window; if nothing changes, click once on a neutral spot in the phone screen.
4. If a click lands on another app's invisible window (for example "ChatGPT Computer Use"), do not request access to that app. Ask Sean to quit it, then try again.
5. If the screen shows "iPhone in Use", Sean picked up the phone. Stop and ask him to lock it and click Connect.
6. When done with the phone, call `app_release` (and `release_full_control` if you took full control).

## Step 3A: Capture from the live game

1. If needed, ask Sean to open Ranking > Daily Rank with "Your Alliance" checked.
2. Tap the day's tab. In the 344×764 frame the tabs sit at y 163: Mon x 41, Tue 93, Wed 145, Thu 197, Fri 249, Sat about 300. Wait about 1.5 s, then zoom on the list (first view: region [0,140,344,680], scale 0.5).
3. If the list shows "Loading", switch to another day's tab and back, then read the top rows again.
4. Scroll with one `app_batch` drag: from (170,600) up to (170,390) in 20-point steps, then hold at (170,390) for about 9 more steps. This moves about 4 rows. After each drag, zoom region [0,200,344,680] at scale 0.5. Screens overlap, so no row is skipped.
5. Record every row: rank, commander exactly as shown, points. Save to a local CSV after each batch. Each screenshot and zoom result names the file it was saved to ("Image source: …"). Keep a list of those files in the order taken, including the first full-window screenshot; they are saved to the repo in Step 6.
6. The list has ended when a drag shows the same last rank as before. The last ranks are often 0 points.

## Step 3B: Capture from screenshots

Saturday comes from Sean's screenshots. He may send them as images in the chat, or open them in Photos on the phone.

- Images in chat: read every row from them. If the images are available as files in the workspace, keep a list of them in order for Step 6.
- Photos on the phone: swipes do not work in Photos through iPhone Mirroring. Press the right arrow key for the next photo and left to go back (click the photo once first if the key does nothing). After each key press, wait 1 s and zoom on the list. Stop at the first photo that is not a Daily Rank list, then press left once. Check the date and time at the top of the viewer to confirm the day.

Either way, check each screenshot's first rank follows the previous one's last rank. If a rank is missing, look in the neighbouring screenshot or ask Sean.

## Step 4: Check the capture before writing anything

For each day:
- Ranks run 1..N with no gaps and no repeats.
- Points never go up as rank goes down.
- No commander appears twice.
- Copy each name exactly as it appears in earlier data when it is the same player, special characters included (for example DärkBïtchcräft, Hatüey, ROSIÉ, 붕어빵123, Jas0n79 with a zero). Zoom in closer if unsure. Never guess a value.

## Step 5: Match every name to a player ID, and confirm with Sean

1. Build the name-to-ID list from `data/players.json`, Duel week files, `strength/*/readings.csv`, train records and historical Kills captures paired with their same-week identity CSV by kill placement. Resolve retired IDs through `merged`. Reuse confirmed matches. Ask Sean about ambiguous names or account transfers.
2. List new names (never seen) and missing names (ranked earlier this week or on the last captured day, but not today).
3. If there are new names or missing names, stop before writing anything. For each new name, look for a likely match among the missing players (similar name, same avatar, similar points). Send Sean one short message: each new name with your best match and why, or "looks new"; and each missing name with what you think happened (renamed, left the alliance, or off for IRL). Wait for his answer, even when there are no new names.
4. A confirmed rename takes the old ID. A new player gets the highest P number plus 1, three digits.
5. If Sean says someone is off for IRL this week, record their ID in that week's `irl` list in `rankings/data/index.json`.
6. If Sean later says an already published new player was really a rename, follow "Late rename" in `rankings/AGENTS.md` (add to `merged`; never edit a week file).

## Step 5B: Check the Alliance Train mail

Every capture also updates the Alliance Train list. Do it while the phone is still connected, after the Daily Rank capture. Follow "How to reach the train mail" and "Adding new trains" in `trains/AGENTS.md`:
1. From Daily Rank: back arrow (bottom left), back arrow again, Mail (right side, near the bottom), Event, then search `train has departed` typed one key at a time. Aim every tap at the center of the button.
2. Open each mail newer than the last train in `trains/data/alliance-trains.csv`, one at a time, and read the conductor and arrival time from the opened mail. Keep the header zoom of each as its screenshot.
3. Match each conductor to a player ID; ask Sean about any name not seen before, together with the Daily Rank questions.

## Step 5C: Weekly kill count

The kill count is captured once per game week, after the week closes (Saturday 9 PM ET).

When to run it: at the start of any KLZN capture request, check the current time (ET) and the newest file in `kills/captures/`. If no kill count has been captured since the most recent Saturday 9 PM ET, capture it now, in addition to whatever Sean asked for. Example: asked at 9:05 PM Saturday, or 2 PM Sunday, or Monday morning, and no capture exists since that Saturday's close: run it. Otherwise skip it. Never capture before Saturday 9 PM ET for that week.

How to reach it on the phone (aim every tap at the center of the button):
1. From the main city screen, press Alliance.
2. Press the button that says Strength Ranking.
3. Near the top, press the tab that says Kills.
4. Read the list the same way as Daily Rank (Step 3A, steps 4 to 6): rank, commander exactly as shown, kill count. Keep every screenshot in order.

Check it the same way as Step 4 (ranks 1..N, no gaps, no repeats, counts never go up as rank goes down, no commander twice). Match names to player IDs as in Step 5, and ask Sean about new names together with any other questions.

## Step 5D: Commander power and Headquarters (HQ) level

Check both fields on each weekly kill run, and whenever Sean asks for a strength capture. On a roster review alone, read existing evidence first. Keep the time-sensitive Daily Rank and kill captures first. If the connection or time runs out, report gaps and resume with the missing commanders next time.

**First check one screen.** The saved Kills images show the Power tab only. Neither the contents of that tab nor a roster-wide HQ source has been verified. Before scrolling, confirm which fields the game actually exposes and whether the values are exact. If neither field is available, report that and stop this step. Do not open the entire roster one profile at a time to find out.

1. **Commander power.** In Alliance > Strength Ranking, select Power. If it shows exact total commander power, capture the whole KLZN list with overlapping screens. Skip the pinned duplicate and check ranks 1..N, descending power and the roster count. Resolve discrepancies against the screenshots. A commander’s placement on Power can differ from Kills. Never join by rank or row position. Use total commander power only. Exclude squad power and numeric placement.
2. **HQ level.** Look for an explicit HQ or Headquarters level beside the commander in a roster or profile. Prefer a full roster view if available. Otherwise inspect one profile to check availability. If individual lookups are the only option, report the extra work before expanding to the whole roster. Prioritize commanders under review and new arrivals. A generic “Lv.” in train mail, alliance role, VIP level or avatar badge alone cannot establish HQ. If the source is unclear, ask Sean for one labeled example before applying it across the roster.
3. **Evidence.** For each field require the commander name and exact value on the same screen. Confirm IDs and renames as in Step 5, including new names found only on Power. Zoom, reread and compare overlapping rows. For a rounded value like 12.3M, look for the full number. If unavailable, omit that reading. Never estimate, fill gaps with zero, copy last week forward or infer HQ from power. Do not capture chat, notifications or private account details for the public repo.

### Save only verified observations

Use the **actual observation date in Eastern time**, even if the kill file is labeled with the previous Monday. Use the screenshot date for supplied evidence. Ask if unknown. Store in GitHub only, outside the published site.

- Save original, unmodified evidence under `strength/YYYY-MM-DD/` as `power_01.jpg`, `hq_01.png`, etc. Preserve JPG or PNG format. Reuse one file for every row it supports.
- In that folder create UTF-8 `readings.csv`. Write one row per player and supporting screenshot. Use the confirmed active player ID, exact visible name, whole numbers without separators, and the screenshot filename. A single screenshot can support both columns. Otherwise use separate rows, leaving the other field blank. Record each field at most once per commander per date. Omit rows without a verified value.
- Before locking, reconcile coverage separately for each field against the observed roster. Check all discrepancies, including roster changes. Submit the day's batch together. Never alter a locked batch. If a later session finds more evidence for a locked date, flag it for reconciliation. Do not create empty files or block unrelated captures for unavailable fields.

Example with fictional values from two screens:

```csv
Player ID,Commander,Power,HQ Level,Screenshot
P999,Example,71234567,,power_01.jpg
P999,Example,,30,hq_01.png
```

## When Sean asks for a roster or cut review

Use the latest recorded roster and resolve each source through the canonical player ID. For each commander check Power, HQ level and Kills alongside Alliance Duel consistency. Give the latest verified value and date **separately for each field** as of the review cutoff. Mark unavailable or stale evidence clearly. Compare growth only between two dated readings of the same metric for the same ID. Explain when missing evidence makes a recommendation less certain. Do not penalize missing values or assume that higher power or HQ alone proves participation.

For cut reviews exclude the entire week of each observed join or rejoin and approved IRL weeks from performance counts. Compare consecutive recorded rosters across gaps. The first roster is a baseline. An earlier join date is unknown. Skip uncaptured days and days off the roster. Count a recorded zero as one missed minimum. Honor Sean's explicit exceptions. Keep these analysis rules separate from the website's historical scores.

## Step 6: Write the data into the repo

Follow "Adding a captured day" in `rankings/AGENTS.md`. In short:
1. Write `rankings/captures/<Monday>/<day>.csv` (`Rank,Commander,Points`, UTF-8, exactly as read).
   Copy every screenshot from the list, unchanged, to `screenshots/klzn-rankings/<Monday>/<game day>_<day>_daily-rank_NN.jpg` (for example `2026-12-16_wed_daily-rank_01.jpg`), numbered 01, 02, … in the order taken. Keep each file in the format it was taken in (`.jpg` from phone mirroring, `.png` from Sean's own screenshots); never convert or re-compress.
2. Add that day's rows to `rankings/data/weeks/<Monday>.json` with IDs, Mon..Sat order, one row per line. New week: create the file and add `{"week":"<Monday>","min":<minimum>}` to `rankings/data/index.json` (minimum carries over from the last week unless Sean set a new one). Preserve `strategyByWeek` in that file, including upcoming Mondays. Only enter `win` or `save` when Sean specifies the plan.
3. Set current names in `data/players.json`.
   Add any new trains to the end of `trains/data/alliance-trains.csv` (oldest first) and copy their screenshots to `screenshots/klzn-trains/<YYYY-MM>/<YYYY-MM-DD>_<HHMMSS>_train-departed.jpg`.
   If a kill count was captured, write `kills/captures/<Monday>.csv` (`Rank,Commander,Kills`, UTF-8, exactly as read; Monday is the Week Of of the week that just closed) and copy its screenshots to `screenshots/klzn-kills/<Monday>/kills_NN.jpg`, numbered in the order taken. Write `kills/identities/<Monday>.csv` with header `Rank,Player ID` and one confirmed active ID per Strength Ranking kill rank in capture order. Read the R1–R5 badge next to each name and append the Monday’s player ID to alliance role mapping in `data/alliance-roles.json`. Verify every badge against the screenshots and preserve prior weeks. Commit the roles, both CSVs and the screenshots together. Follow `kills/AGENTS.md`.
   Include Step 5D readings and their screenshots in the same verification and lock pass. For a strength-only capture skip unrelated file edits and snapshot rewrites.
4. `python3 tools/lock.py`
5. `python3 tools/verify.py --base origin/main` and `python3 -m unittest tests/test_verify.py` must pass.
6. `python3 tests/test_pages.py --update`, then `git diff --stat tests/snapshots`: only the current week's and All time snapshots may change. If a finished week's snapshot changed, stop and tell Sean.
7. `python3 -m unittest tests/test_features.py` must pass.
8. Commit (`Week of <Monday>: <days>`) on your task branch and integrate through a PR following `docs/git-workflow.md`.
9. Wait for the GitHub Actions run for the merged commit (`gh api repos/bornin1984/klzn-mission-control/actions/runs`) to finish with `success`. If it fails, read why, fix it through a new task branch and PR. Never force-push.

## Step 7: Report to Sean

Keep it short:
- Which days you captured, how many commanders each.
- New players and renames as Sean confirmed them, and missing names.
- New Alliance Trains: conductor and day for each, or that there were none.
- Kill count: captured for the week of <Monday> (how many commanders), or not due yet.
- Power and HQ when due: date, verified count out of roster size for each, missing or unclear readings and any follow-up needed.
- That the page is updated, with the link https://bornin1984.github.io/klzn-mission-control/rankings/ , or that the publish failed and why.
- Anything you could not read or had to skip.

Do not add analysis he did not ask for.

## Keeping this skill backed up

The backup copy of this skill lives in the repo at `skills/klzn-rankings/SKILL.md`. Whenever this skill is changed (by Sean, or by a proposal he saves), put the new full text there in the same session: replace the file with the exact new SKILL.md, commit `Back up klzn-rankings skill`, and integrate through a separate task branch and PR following `docs/git-workflow.md`. Step 1.4 catches any change made outside a session.