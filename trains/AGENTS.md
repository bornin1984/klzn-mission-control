# Alliance Trains: instructions

Read the root `AGENTS.md` first. This file covers only the Alliance Train list. The public history page is intentionally linked only by the rankings footer emoji. Keep it out of menus and search indexes. Derive train totals and latest arrival dates from the CSV by canonical player ID. Show one row per conductor, latest arrival first. Link confirmed conductor names and their historical aliases to the same commander profile. Keep the chevron separate to expand individual train dates and aliases.

## What it records

Every KLZN Alliance Train: who the conductor was and when it ran. In Last War the Alliance Train is launched by a conductor and carries up to 20 passengers in 4 cars. KLZN can run more than one train on the same day, so never assume one per day.

The source is the in-game mail "[KLZN] <conductor>'s train has departed!". Its text says "expected to arrive in YYYY-MM-DD HH:MM:SS". That arrival time is shown in the phone's time zone (Sean's phone, Eastern Time). The day of the arrival time is the train's day. Only the day matters to Sean; the full time is kept so the same train is never recorded twice.

The game deletes mail after 30 days, so trains older than that can't be recovered. The list starts with the train arriving 2026-11-17.

## Files

| Path | Format | Rules |
|---|---|---|
| `data/alliance-trains.csv` | `Arrival,Conductor,Player ID,Note`, oldest first, one row per train | Only grows at the end. Never edit or remove a past row |
| `../screenshots/klzn-trains/<YYYY-MM>/<YYYY-MM-DD>_<HHMMSS>_train-departed.jpg` | The opened mail, named by its arrival time | Required for trains arriving on or after 2026-12-18. Locked |

- `Arrival`: exactly as in the mail, `YYYY-MM-DD HH:MM:SS`.
- `Conductor`: the name exactly as the mail shows it that day, even if the player has renamed since.
- A mail is frozen when it is sent, so it shows the conductor's name at that time. An older name in a mail is not a new player and not a new rename: match it to that player's ID from history. Never use a name from a mail to set a player's current name in `../data/players.json`. The current name comes from the latest Daily Rank list.
- `Player ID`: the same IDs as the rankings (`../data/players.json`). Match names the same way as rankings: a name used before takes that ID; for any new or changed name, ask Sean and wait for his answer.
- `Note`: required when Player ID is blank (for example a player who left before tracking began). Also used to record Sean's confirmation of a match that isn't in the rankings history.

## How to reach the train mail on the phone (iPhone Mirroring)

Aim every tap at the center of the button. The game's hit areas are small, and taps near an edge often miss or land on the map behind.

1. From Daily Rank: press the back arrow at the bottom left. Press the back arrow at the bottom left again. You are on the main city screen.
2. Press the Mail button on the right side, near the bottom (between Alliance and Inventory). Zoom in first to find its center.
3. Press the Event row.
4. Tap the search bar at the top. Type `train has departed` one key at a time (single-key presses). Typing the whole text at once comes out wrong. Press Search.
5. If you lose track of where you are, back out of the menus to the main city screen and start again at step 2.

## Adding new trains

1. Read the last Arrival in `data/alliance-trains.csv`.
2. In the search results, the list is newest first and each row shows only "Nh ago" or "Nd ago", which can't tell the day. Open each mail newer than the last recorded train, one at a time:
   - Tap the center of the row, wait until the mail has loaded, then zoom on the header to read the conductor and the arrival time.
   - Save that zoom as the screenshot.
   - Press the back arrow and look at the list again before the next tap. The list can shift, and a tap can open a different mail than intended. Always read the conductor from the opened mail, never from where you tapped.
3. Known game bug: sometimes every tap reopens the same mail. Back out of mail completely, return to Event, search again and continue.
4. Match each conductor to a player ID. Ask Sean about any name not seen before.
5. Append the new rows at the end, oldest first. Copy the screenshots. Run `python3 tools/lock.py`, then the checks in the root `AGENTS.md`, and ship through a pull request.
