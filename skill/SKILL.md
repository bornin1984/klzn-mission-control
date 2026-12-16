---
name: "klzn-rankings"
description: "Capture KLZN Killzone Daily Rank data from Last War (live game or screenshots via iPhone Mirroring), add it to the KLZN Google Sheet, and update the shared rankings page."
---

# KLZN rankings: capture and update

Use this when Sean asks to capture, pull, grab or update Last War rankings, Daily Rank, KLZN or Killzone data, from the game or from screenshots.

The sheet and the page are finished designs. Do not change their layout, formulas, tabs or page code. Each update only adds rows to the sheet and replaces data files on the page. If something seems to need a design change, ask Sean first.

## Fixed locations

- Google Sheet "KLZN Daily Rank History": spreadsheet id `1AolUA_rLtLKPg3m21HyFJRpaquY1CGyxxT3eZnLhrlk`
  - `History` (sheetId 8001): the only tab you write rows to. Columns A–F: Week Of, Day, Rank, Commander (the name shown that day), Points, Player ID. Columns G–K (Day #, Minimum, Hit, Zero, Missed) are formulas. Never write to G–K.
  - `Players` (sheetId 8005): formula tab listing each Player ID with its current name, past names, first and last week. Read it; never edit it.
  - `Weeks` (sheetId 8002): Week Of (Monday date) and Minimum per day. Add a row only when Sean changes the minimum. Weeks without a row carry the last minimum forward.
  - `Week`, `All Time`, `Week by Week`: formula tabs that total by Player ID. `Week` shows each player's name as it was that week; `All Time` shows current names. Read them to check results. Never edit them.
- Shared page "KLZN Alliance Rankings": artifact slug `05e971e7-fd71-49a9-9d4d-f8e149e4b408`, link https://claude.ai/artifact/1jLopLo7tVSH6XT9QA8JtF. It is shared publicly.
  - `index.html`: page code. Never change it.
  - `data/index.json`: `{"weeks":[{"week":"YYYY-MM-DD","min":3600000}, ...]}`, one entry per captured week, oldest first.
  - `data/weeks/YYYY-MM-DD.json`: `{"week":"YYYY-MM-DD","rows":[["Mon",1,"Name",52921495,"P001"], ...]}`, one file per week, every day captured so far for that week. Each row carries the name shown that day and the Player ID. Once a week's Saturday is captured, that week's file is final: never change it again.
  - `data/players.json`: `{"merged":{},"players":{"P001":"Current name", ...}}`. `players` maps every ID to its current name, used by All time. `merged` maps an ID that turned out to be an existing player to that player's ID (for example `{"P120":"P045"}`), so past week files never need editing.

## Game rules that shape the data

- The game's week runs Monday to Saturday. Week Of is that Monday's date.
- Each day resets at 9 PM ET. Monday to Friday stay viewable after their reset, so capture them any time after 9 PM ET that day. That data is final.
- Saturday cannot be captured after its 9 PM ET reset, and the game shows nothing on Sunday. Saturday is captured from screenshots Sean takes just before 9 PM ET. Treat that as Saturday's data.
- A day's list is the alliance view: Ranking > Daily Rank, the day's tab, with "Your Alliance" checked. Every row reads [KLZN] Killzone. The green row pinned at the bottom is Sean's own row (BongoMan69). Skip it; he also appears in the list at his real rank.

## Step 1: Connect to the phone

1. Load the computer-use skill. Resolve and request access to "iPhone Mirroring" (bundle `com.apple.ScreenContinuity`).
2. Take an `app_screenshot` of the phone window (`app_list_windows` gives the window_id; pick the tall phone-shaped one, not "Welcome to iPhone Mirroring") to see what is on screen.
3. Scrolling and paging need full-screen control. Background drags are refused when the window is on another desktop. Sean wants you to take over the screen for this task, so call `request_full_control`, then `open_application` for iPhone Mirroring and take a full `screenshot` to get coordinates. The phone window usually sits at the left edge, about x 0–330 and y 30–760 in a 1389×868 frame. Always read the real position from the screenshot.
4. If a click lands on another app's invisible window (for example "ChatGPT Computer Use"), do not request access to that app. Release full control and ask Sean to quit it, then try again.
5. If the screen shows "iPhone in Use", Sean picked up the phone. Stop, release control, and ask him to lock the phone and click Connect.
6. The first click after taking control may only focus the window. If nothing changes, click once on a neutral spot in the phone screen, then continue.

## Step 2A: Capture from the live game

1. If needed, ask Sean to open Ranking > Daily Rank with "Your Alliance" checked, or navigate there yourself.
2. Tap the day's tab (Mon, Tues., Wed., Thur., Fri.). The tabs sit in one row near the top of the list; with the phone at the left edge they were at about y 190 and x 40, 90, 140, 190, 240. Wait about 1.5 s, then zoom on the list.
3. Scroll with a press, hold and drag. A plain scroll-wheel scroll does nothing. In one `computer_batch`: `mouse_move` to the lower part of the list (about x 165, y 600), `left_mouse_down`, wait 0.3 s, `mouse_move` upward in steps (540, 480, 420, 360, 300, 250), wait 0.3 s, `left_mouse_up`, wait 1 s, then `zoom` on the list area (about [0, 220, 330, 690], scale 0.6). Each swipe moves about 5 rows, and the screenshots overlap, so no row is skipped. Put 5 to 10 swipes in one batch.
4. Record every row as you go: rank, commander exactly as shown, points. Save to a local CSV after each batch so nothing is lost.
5. The list has ended when a swipe shows the same last rank as before. The last ranks are often 0 points.
6. Repeat for each day needed.

## Step 2B: Capture from screenshots in Photos

1. Sean opens the first ranking screenshot in Photos on the phone.
2. Swipes and scroll gestures do not work in Photos through iPhone Mirroring. Press the right arrow key to go to the next photo and the left arrow key to go back. If the first key press does nothing, click once on the photo to focus the window.
3. After each key press, wait 1 s and zoom on the list. Put several key presses with their zooms in one `computer_batch`.
4. Screenshots can overlap or skip a row. Check that each screenshot's first rank follows the previous screenshot's last rank. If a rank is missing, look for it in a neighbouring screenshot before going on.
5. Stop at the first photo that is not a Daily Rank list, then press left once to leave the phone on the last ranking screenshot.
6. Check the date and time shown at the top of the photo viewer to confirm which day the screenshots belong to.

When done with the phone, call `release_full_control`.

## Step 3: Check the capture before writing anything

For each day:
- Ranks run 1..N with no gaps and no repeats.
- Points never go up as rank goes down.
- No commander appears twice.
- Compare names with the same week's earlier days and with History. List new names and missing names for Sean. A missing name usually means the player left; a new one usually means they joined.
- Copy each name exactly as it appears in History when it is the same player, special characters included (for example DärkBïtchcräft, Hatüey, ROSIÉ, 붕어빵123, Jas0n79 with a zero). A name that differs only by your misreading must not create a new player. Zoom in closer if unsure.

Fix any failure by looking at the screen again. Never guess a value.

## Step 3B: Match every name to a Player ID, and confirm renames with Sean

Players have no permanent in-game ID, so the sheet gives each one a Player ID (P001, P002, ...). Totals, streaks and the new-player asterisk all follow the ID, so a wrong match corrupts history. Never decide a rename yourself.

1. Build the name-to-ID list from History (`get_values` on `History!D:F`, or the `Players` tab). A name that matches exactly a name used before takes that ID.
2. Make two lists for the day: new names (not in History) and missing names (IDs ranked on the previous captured day, or earlier this week, that are not in today's list).
3. If there are no new names, go on. Report the missing names in the final report only.
4. If there are new names, stop before writing anything to the sheet or the page. For each new name, look for a likely match among the missing players:
   - a similar name (for example "Dark Abstabs" becoming "abstabs"),
   - the same or a similar profile picture (zoom in on the avatar),
   - similar points and rank.
5. Send Sean one short message listing each new name with your best match and why, or "looks new" if none fits, and ask him to answer each one: same person as which name, or new. Example: "abstabs is new; Dark Abstabs is missing. Same avatar, similar points. Same person?" Wait for his answer. Do not guess, and do not write anything until he answers.
6. Apply his answers: a confirmed rename takes the old player's ID. A new player gets the next ID: the highest P number in History plus 1, written with three digits (P100, P101, ...).
7. If Sean later says an already written new player was really a rename of someone else: in the sheet, change that player's Player ID in History column F to the old ID (leave the names as they were). On the page, add `"<new ID>":"<old ID>"` to `merged` in `data/players.json`, set the old ID's current name, and remove the new ID from `players`. Never edit past week files.

## Step 4: Add the rows to the sheet

1. Read `History!A:A` with `get_values` to find the last filled row.
2. Check that this week and day are not already in History. If they are (a recapture), overwrite those exact rows instead of adding new ones, and keep the row count the same; if the new list is longer or shorter, ask Sean first.
3. Write the new rows with `update_values` to `History!A{next}:F{last}`, one row per commander: `["YYYY-MM-DD", "Mon", rank, "Commander", points, "P001"]`. The Player ID comes from Step 3B. Rank and points are numbers. Week Of is the Monday date as text in YYYY-MM-DD form; the sheet turns it into a date. A name that could be read as a number, date or formula (only digits, contains a slash date, or starts with = + - @) must start with an apostrophe, for example `"'2024"`.
4. If Sean set a new minimum, add `[Monday date, minimum]` to the next row of `Weeks`.
5. Verify: read `'Week by Week'!A1:G3`, the top of `Week!A4:H10`, and for any rename or new player its row in `Players`. Check that Days Captured and Commanders match what you captured, and that nothing shows an error (#N/A, #REF!, #VALUE!).

## Step 5: Update the shared page

1. Build `data/weeks/<Monday date>.json` holding every day captured so far for that week, in Mon→Sat order and rank order: `{"week":"2026-12-07","rows":[["Mon",1,"Name",points,"P001"], ...]}`. Use the name shown that day and the Player ID from Step 3B. Take earlier days of the same week from the page's current file for that week (`read_file` with the slug and path), from History (`get_values` on that week's rows; points come back with commas, so strip them), or from your own capture files. Write one row per line.
2. Read the current `data/index.json` with `read_file` (slug and path). If this is a new week, add `{"week":"<Monday date>","min":<that week's minimum>}` to the end of `data/index.json`. The minimum is the one the sheet's `Week` tab shows for that week (B2). Keep earlier entries unchanged. For a week already listed, change only its min if Sean changed it.
3. Read the current `data/players.json` with `read_file`. For every ID in this capture, set `players[id]` to the name shown on the latest captured day. Add new IDs. Keep `merged` as it is unless Sean confirmed a late rename (Step 3B, item 7).
4. Call `get_artifact` on the slug to get the current version, then `publish_files` with slug, `base_version`, `mode: "patch"`, `shared_live` set to the `read` value `get_artifact` returns (it has been `public`), `artifact_title` set to the current title ("KLZN Alliance Rankings"), and only the changed data files (`data/weeks/<week>.json` and `data/players.json`, plus `data/index.json` if it changed). Never send `index.html`, and never resend a finished week's file.
5. Check the published page if you can (a local copy of the page with the same data files, served over http, should show no script errors). At least confirm the week file parses as JSON and its row count matches the sheet.

## Step 6: Report to Sean

Keep it short:
- Which days you captured, how many commanders each.
- New players and renames as Sean confirmed them, and missing names compared with earlier days.
- That the sheet and page are updated, with the page link. If viewers still see the old version, he can move the shared version forward in the page's Share menu.
- Anything you could not read or had to skip.

Do not add analysis he did not ask for.