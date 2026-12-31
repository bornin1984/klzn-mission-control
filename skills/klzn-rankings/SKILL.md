---
name: "klzn-rankings"
description: "Capture KLZN Killzone Daily Rank data from Last War (live game or screenshots via iPhone Mirroring), Alliance Train mail, weekly kills and the weekly Alliance Members roster, and publish it through the klzn-mission-control GitHub repo."
---

# KLZN rankings: capture and publish

Use this when Sean asks to capture, pull, grab or update Last War rankings, Daily Rank, KLZN or Killzone data, from the game or from screenshots.

Use your judgment to run independent work in parallel with sub-agents or other available tools when it saves time without increasing overall token use or compromising accuracy.

## Where everything lives

- Master copy of all code and data: GitHub repo `bornin1984/klzn-mission-control` (public), branch `main`.
- Live page: https://bornin1984.github.io/klzn-mission-control/rankings/ . It publishes itself from `main`, only when every check passes.
- The repo's `AGENTS.md` and `rankings/AGENTS.md` are the rules. Read both after cloning and follow them. They win over this skill if the two ever disagree.
- Retired, do not update: the Google Sheet "KLZN Daily Rank History" (frozen archive) and the Claude page https://claude.ai/artifact/1jLopLo7tVSH6XT9QA8JtF (now a "moved" notice).

Do not change the page code, layout or wording. Each capture only adds data. If something seems to need a design change, ask Sean first.

## Game rules that shape the data

- The game's week runs Monday to Saturday. Use `<week>` for the whole Alliance Duel week. It is the `week` key in `rankings/data/index.json`, formatted as its start date (`YYYY-MM-DD`). Look up win/save in `strategyByWeek` and the minimum in that week's entry. Never copy strategy into a capture or infer it from the score.
- **Daily** records use the scoring week and game day selected in Daily Rank. For example, Tuesday Dec 29 read Wednesday Dec 30 goes in `rankings/captures/2026-12-28/tue.csv`. Only `mon.csv` means Monday's scores.
- **Weekly** records use one file per week per dataset. Kills, HQ level and power share the same closed week (Steps 3C and 3D). Train mail stays event-based and uses its arrival timestamp.
- Each day resets at 9 PM ET. Monday to Friday stay viewable after their reset, so capture them any time after 9 PM ET that day. That data is final.
- Saturday cannot be captured after its 9 PM ET reset, and the game shows nothing on Sunday. Saturday is captured from screenshots Sean takes just before 9 PM ET.
- A day's list is the alliance view: Ranking > Daily Rank, the day's tab, with "Your Alliance" checked. Every row reads [KLZN] Killzone. The green row pinned at the bottom is Sean's own row (BongoClaus69). Skip it; he also appears in the list at his real rank.

## Step 1: Get the repo

1. Attach the repo with `add_repo` (owner `bornin1984`, repo `klzn-mission-control`, access `push`), then clone it as that tool's answer says. If already cloned, fetch origin/main without modifying the shared checkout.
2. Read `AGENTS.md`, `docs/git-workflow.md` and `rankings/AGENTS.md`. Create an isolated worktree and unique task branch from the latest origin/main.
3. Run `python3 tools/verify.py`. If it fails before you change anything, stop and tell Sean.
4. Back up this skill: compare the full text of this SKILL.md, as loaded, with `skills/klzn-rankings/SKILL.md` in the repo. If the repo copy is newer, follow it immediately and refresh the installed copy where supported. Preserve any unmerged local edits and never overwrite newer repo instructions with a stale local copy. For an approved update, update the repo copy, commit `Back up klzn-rankings skill`, and integrate through a separate task branch and PR following `docs/git-workflow.md` (see "Keeping this skill backed up" below).

**Resuming a local capture.** Compare saved files with the latest repo first. If the same evidence is already recorded, skip it. If it conflicts, preserve both and tell Sean. For complete local captures go directly to Step 4, then continue through Step 7. Collect only missing evidence on the phone.

## Step 2: Connect to the phone

**No-go zone: the blue Manage button (Alliance → Members).** Never tap it. It opens a box with Remove and Promote/Demote, and nothing in this skill needs it. The only exception is reading joined days when Sean asks for them, following the `klzn-joined-days` skill (`skills/klzn-joined-days/SKILL.md` in the repo).
- Expand or collapse R4, R3, R2 and R1 by tapping the group's name on the left of its heading (x about 130 in the 344×764 frame). Avoid the arrow on the right: it sits in the same column as the Manage buttons.
- The list bounces back after a scroll, most of all at the end. Before every tap on this screen, wait 2 s, take a fresh `app_screenshot` and aim from that one. Never tap in the same batch as a scroll.
- Start scroll drags at x about 150, away from the buttons.
- If a Manage box opens anyway, press only the X at its top right. Never press Remove, Promote/Demote or Chat. Take a screenshot to confirm the box is closed and the commander is still listed in the same group, then tell Sean.

1. Load the computer-use skill. Resolve and request access to "iPhone Mirroring" (bundle `com.apple.ScreenContinuity`). Do not request access to "ChatGPT Computer Use".
2. Sean prefers background mode. Use the `app_` tools on the phone window (`app_list_windows` gives its window_id; pick the tall phone-shaped one, not "Welcome to iPhone Mirroring"). Its coordinate frame has been about 344×764.
3. If background drags are refused (for example the window is on another desktop), Sean is fine with you taking over the screen: call `request_full_control`, then `open_application` for iPhone Mirroring and take a full `screenshot` to read the real phone position. The first click after taking control may only focus the window; if nothing changes, click once on a neutral spot in the phone screen.
4. If a click lands on another app's invisible window (for example "ChatGPT Computer Use"), do not request access to that app. Ask Sean to quit it, then try again.
5. If the screen shows "iPhone in Use", Sean picked up the phone. Stop and ask him to lock it and click Connect.

## Step 3: Capture data

### Step 3A: Daily Rank

#### Capture from the live game

1. If needed, ask Sean to open Ranking > Daily Rank with "Your Alliance" checked.
2. Tap the day's tab. In the 344×764 frame the tabs sit at y 163: Mon x 41, Tue 93, Wed 145, Thu 197, Fri 249, Sat about 300. Wait about 1.5 s, then zoom on the list (first view: region [0,140,344,680], scale 0.5).
3. If the list shows "Loading", switch to another day's tab and back, then read the top rows again.
4. Scroll with one `app_batch` drag: from (170,600) up to (170,390) in 20-point steps, then hold at (170,390) for about 9 more steps. This moves about 4 rows. After each drag, zoom region [0,200,344,680] at scale 0.5. Screens overlap, so no row is skipped.
5. Record every row: rank, commander exactly as shown, points. Save to a local CSV after each batch. Each screenshot and zoom result names the file it was saved to ("Image source: …"). Keep a list of those files in the order taken, including the first full-window screenshot; they are saved to the repo in Step 6.
6. The list has ended when a drag shows the same last rank as before. The last ranks are often 0 points.

#### Capture from screenshots

Saturday comes from Sean's screenshots. He may send them as images in the chat, or open them in Photos on the phone.

- Images in chat: read every row from them. If the images are available as files in the workspace, keep a list of them in order for Step 6.
- Photos on the phone: swipes do not work in Photos through iPhone Mirroring. Press the right arrow key for the next photo and left to go back (click the photo once first if the key does nothing). After each key press, wait 1 s and zoom on the list. Stop at the first photo that is not a Daily Rank list, then press left once. Check the date and time at the top of the viewer to confirm the day.

Either way, check each screenshot's first rank follows the previous one's last rank. If a rank is missing, look in the neighbouring screenshot or ask Sean.

### Step 3B: Check the Alliance Train mail

Every Daily Rank capture also updates the Alliance Train list. Skip this step for a Members-only catch-up. Do it while the phone is still connected, after the Daily Rank capture. Follow "How to reach the train mail" and "Adding new trains" in `trains/AGENTS.md`:
1. From Daily Rank: back arrow (bottom left), back arrow again, Mail (right side, near the bottom), Event, then search `train has departed` typed one key at a time. Aim every tap at the center of the button.
2. Open each mail newer than the last train in `trains/data/alliance-trains.csv`, one at a time, and read the conductor and arrival time from the opened mail. Keep the header zoom of each as its screenshot.

### Step 3C: Weekly kill count

For each weekly pass (Kills and Members), record the actual time of its first screenshot separately, including seconds and UTC offset. Use ISO 8601, for example `2027-01-03T10:00:00-05:00`. Use original capture times when resuming. Never substitute the week key, file upload or processing time. If times are unknown, identical or outside the window from Saturday 9 PM ET inclusive to the following Saturday 9 PM ET exclusive, preserve the images and resolve this with Sean before locking.

The kill count is captured once per game week, after the week closes (Saturday 9 PM ET).

When to run it: at the start of any KLZN request, identify the week that closed most recently at Saturday 9 PM ET. Check for `kills/captures/<week>.csv` by week key. Ignore file modification times. If that capture is missing, capture it now, in addition to whatever Sean asked for. Example: asked at 9:05 PM Saturday, or 2 PM Sunday, or Monday morning, and no capture exists since that Saturday's close: run it. Otherwise skip only the kill count. Check Step 3D separately even when Kills is already done. Never capture before Saturday 9 PM ET for that week.

How to reach it on the phone (aim every tap at the center of the button):
1. From the main city screen, press Alliance.
2. Press the button that says Strength Ranking.
3. Near the top, press the tab that says Kills.
4. Read the list the same way as Daily Rank (Step 3A, steps 4 to 6): rank, commander exactly as shown, kill count. Read every R1–R5 badge next to the name independently of Members or earlier captures. Keep every screenshot in order.

### Step 3D: Weekly Alliance Members roster

Once a week, in the same session as the weekly Kills capture, also open **Alliance → Members**. If Kills was already captured but Members was missed, do the Members pass only. Use the exact week key of the Kills capture from Step 3C. Skip Members if its verified capture already exists for that week. Record the Members pass’s own timestamp as `observedAt`. Never backdate readings or substitute the Daily Rank week. If resuming from local files, use the original collection cycle even if the calendar has advanced.

1. Note the alliance member count. Expand any collapsed role groups and scroll through the entire Members list. Take overlapping screenshots in order. Keep group headings visible when needed to identify alliance roles.
2. Read each commander's exact name, power and HQ level (the separate 1–30 number) from the roster. Record every R1–R5 role directly from the Members group headings and leader entry. Do this even if Kills was just recorded. Never copy roles between sources. Report differences and roster changes to Sean. Preserve existing role history and never force the two rosters to match.
3. **R5 exception.** Tap Jay's icon (JayD2, P015) to see his power. Capture the profile and read his HQ level if visible. Count him once. If leadership changes, check the current R5 instead. Everyone else should be covered by the roster screenshots.

When done with the phone, call `app_release` (and `release_full_control` if you took full control).

## Step 4: Check the captures before writing anything

For each day:
- Ranks run 1..N with no gaps and no repeats.
- Points never go up as rank goes down.
- No commander appears twice.
- Copy each name exactly as it appears in earlier data when it is the same player, special characters included (for example DärkBïtchcräft, Hatüey, ROSIÉ, 붕어빵123, Jas0n79 with a zero). Zoom in closer if unsure. Never guess a value.

**Weekly kills.** Check the list the same way (ranks 1..N, no gaps, no repeats, counts never go up as rank goes down, no commander twice).

**Both weekly passes.** Verify complete role coverage against each pass’s own screenshots and exactly one R5 per roster. Recheck uncertain group boundaries using overlaps. For an unreadable role, get clearer evidence or ask Sean before locking. Preserve verified differences between passes. The latest complete roster supplies current roles. The newest verified reading of each other field wins, regardless of import order.

**Alliance Members.** Compare unique commanders against the member count and check overlaps. Keep missing readings unknown. Report any unreadable or abbreviated values exactly as shown. Do not guess a full number.

## Step 5: Match every name to a player ID, and confirm with Sean

1. Build the name-to-ID list from `rankings/data/weeks/*.json`, `data/players.json` and prior `members/identities/*.json` playerIds. Resolve merged IDs. A name used before takes that ID.
2. List new names (never seen) and missing names (ranked earlier this week or on the last captured day, but not today).
   - Match each conductor to a player ID; ask Sean about any name not seen before, together with the Daily Rank questions.
   - For Members, match by confirmed player ID. The order can differ from Kills.
   - Match Kills names to player IDs, and ask Sean about new names together with any other questions.
3. If there are new names or missing names, stop before writing anything. For each new name, look for a likely match among the missing players (similar name, same avatar, similar points). Send Sean one short message: each new name with your best match and why, or "looks new"; and each missing name with what you think happened (renamed, left the alliance, or off for IRL). Wait for his answer, even when there are no new names.
4. A confirmed rename takes the old ID. A new player gets the highest P number plus 1, three digits.
5. If Sean says someone is off for IRL this week, record their ID in that week's `irl` list in `rankings/data/index.json`.
6. If Sean later says an already published new player was really a rename, follow "Late rename" in `rankings/AGENTS.md` (add to `merged`; never edit a week file).

## Step 6: Write the data into the repo

Write only the datasets captured. For a Members-only run, skip Daily Rank, trains and Kills writes and continue with checks 4–9 after saving Members. For every dataset, including Members alone, register any newly confirmed IDs and confirmed current names in `data/players.json` before locking. Never roll a current name back to an older observation. Never overwrite a locked file.

**Weekly Alliance Members** (use the week identified in Step 3D):
- Write `members/captures/<week>.csv` in UTF-8 with header `Commander,Power,HQ Level`. One row per member in roster order including R5 once. Preserve exact names and quote fields containing commas. Record power exactly as displayed. Members shortens it to one decimal, such as `120.3M`. Never expand it to a full number. Keep missing or unreadable numbers blank and tell Sean. Never substitute zero.
- Write `members/identities/<week>.json` with the actual Members screenshot timestamp, the count shown in Members and a mapping from exact captured names to confirmed active IDs. Example for a two-person roster: `{"observedAt":"2027-01-03T10:05:00-05:00","memberCount":2,"playerIds":{"Nova":"P001","Moon":"P002"}}`. Use the real roster and timestamp. Never match by Kills order.
- Write `members/roles/<week>.json` with one role per confirmed Members ID, for example `{"P001":"R5","P002":"R1"}`. Never change Kills role history to match.
- Copy all original roster and R5 screenshots unchanged into `screenshots/klzn-members/<week>/` as `members_01.jpg`, `members_02.jpg`, … in capture order. Keep PNG originals as PNG. Compare the readings to the images before locking.
- Commit the Members CSV, identities, roles, all screenshots and the new locks together. Keep raw Members files out of Pages. The site build automatically displays the latest power, HQ level and observation date on commander profiles. Never maintain a second copy. Keep local originals until the merged files are confirmed.

**Daily Rank, trains and Kills** (only when captured):

Follow "Adding a captured day" in `rankings/AGENTS.md`. In short:
1. Write `rankings/captures/<week>/<day>.csv` (`Rank,Commander,Points`, UTF-8, exactly as read).
   Copy every screenshot from the list, unchanged, to `screenshots/klzn-rankings/<week>/<game day>_<day>_daily-rank_NN.jpg` (for example `2026-12-16_wed_daily-rank_01.jpg`), numbered 01, 02, … in the order taken. Keep each file in the format it was taken in (`.jpg` from phone mirroring, `.png` from Sean's own screenshots); never convert or re-compress.
2. Add that day's rows to `rankings/data/weeks/<week>.json` with IDs, Mon..Sat order, one row per line. New week: create the file and add `{"week":"<week>","min":<minimum>}` to `rankings/data/index.json` (minimum carries over from the last week unless Sean set a new one). Preserve `strategyByWeek` in that file, including upcoming Mondays. Only enter `win` or `save` when Sean specifies the plan.
3. Include new train and Kills records when due.
   Add any new trains to the end of `trains/data/alliance-trains.csv` (oldest first) and copy their screenshots to `screenshots/klzn-trains/<YYYY-MM>/<YYYY-MM-DD>_<HHMMSS>_train-departed.jpg`.
   If a kill count was captured, write `kills/captures/<week>.csv` (`Rank,Commander,Kills`, UTF-8, exactly as read; use the week that just closed) and copy its screenshots to `screenshots/klzn-kills/<week>/kills_NN.jpg`, numbered in the order taken. Write `kills/identities/<week>.csv` with header `Rank,Player ID` and one confirmed active ID per Strength Ranking kill rank in capture order. Save the Kills timestamp in `kills/observations/<week>.json`, for example `{"observedAt":"2027-01-03T10:00:00-05:00"}`. Append the closed week’s player ID to alliance role mapping in `data/alliance-roles.json`. Verify every badge against the screenshots and preserve prior weeks. Commit the timestamp, roles, both CSVs and the screenshots together. Follow `kills/AGENTS.md`.

**For every capture, including Members alone:**

4. Follow [Routine capture checks](../../AGENTS.md#routine-capture-checks) in the root AGENTS.md once for all datasets together. Reconcile the saved rows with the screenshots and confirmed IDs, then run `python3 tools/lock.py` once.
5. Run `python3 tools/verify.py --base origin/main` and review the data and lock diff.
6. With new Daily Rank scores run `python3 tests/test_pages.py --update` and inspect `git diff -- tests/snapshots`. Only the captured week and All Time should change. Stop on any unexpected change or change to a previously finished week. Otherwise, for captures without new scores run `python3 tests/test_pages.py` once without updating snapshots.
7. For routine data-only captures, leave the full feature, publication and verifier unit suites to GitHub Actions. Do not run or shard them locally. If the change falls outside the routine scope, follow the full local test policy in AGENTS.md.
8. Commit the combined capture on your task branch, identifying each dataset and its week. Follow `docs/git-workflow.md` through a PR. Require the full GitHub check to pass on the exact PR head before merging. Investigate any failure.
9. Wait for the GitHub Actions run for the merged commit (`gh api repos/bornin1984/klzn-mission-control/actions/runs`) to finish with `success`. If it fails, read why, fix it through a new task branch and PR. Never force-push.

## Step 7: Report to Sean

Keep it short:
- Which days you captured, how many commanders each.
- New players and renames as Sean confirmed them, and missing names.
- New Alliance Trains: conductor and day for each, or that there were none.
- Alliance Members when due: date, roster count, power and HQ level coverage, R5 result and any missing or conflicting roles.
- Kill count: captured for the week of <week> (how many commanders), or not due yet.
- For Members, report the saved week, observation date and merged PR. Verify a published profile against the readings. For site changes, confirm the page is updated, with the link https://bornin1984.github.io/klzn-mission-control/rankings/ , or that the publish failed and why.
- Anything you could not read or had to skip.

Do not add analysis he did not ask for.

## Keeping this skill backed up

The backup copy of this skill lives in the repo at `skills/klzn-rankings/SKILL.md`. Whenever this skill is changed (by Sean, or by a proposal he saves), put the new full text there in the same session: replace the file with the exact new SKILL.md, commit `Back up klzn-rankings skill`, and integrate through a separate task branch and PR following `docs/git-workflow.md`. Step 1.4 catches any change made outside a session.