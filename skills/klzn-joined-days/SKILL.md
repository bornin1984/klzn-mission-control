---
name: "klzn-joined-days"
description: "Read how long each KLZN Killzone member has been in the alliance (\"Joined N day(s) ago\") from Last War through iPhone Mirroring, and publish it to the klzn-mission-control GitHub repo. Use whenever Sean asks for joined days, join dates, tenure, how long someone has been in the alliance, or the Manage pop-up data."
---

# KLZN joined days: capture and publish

The number appears only in the pop-up behind each member's blue **Manage** button. The same pop-up can remove or demote a member, so this skill exists to read it safely. Sean allows Manage for this purpose only. Everywhere else the no-go rule in the `klzn-rankings` skill stands.

Run it only when Sean asks. It is not part of the weekly capture.

## Safety

- In the pop-up, never press **Remove**, **Promote/Demote** or **Chat**. Press nothing in it at all.
- Close it by tapping the empty header at (240,88). That tap is harmless when no pop-up is open.
- Never tap after a scroll without waiting 2 s and taking a fresh `app_screenshot`. The list bounces, and commanders move as they come online.
- If the pop-up looks different or a tap lands somewhere unexpected, stop. Close it with no changes, confirm the member is still in the same group, and tell Sean.

## Before starting

1. Follow Steps 1 and 2 of the `klzn-rankings` skill for the repo and the phone connection. Read `joined/AGENTS.md` for the file formats.
2. Two people have no Manage button: Sean (BongoMan69, P033) and the R5 (JayD2, P015). Ask Sean for his own number. Record the R5 as unavailable, never zero. If leadership changes, apply this to the current R5.

## Capture

Coordinates are for the 344×764 iPhone Mirroring frame. If the frame differs, work them out again from a screenshot.

1. Open **Alliance → Members**. Note the member total and each group's count. Expand a group by tapping its name at x about 130, never the arrow, which sits in the Manage column.
2. Take a fresh `app_screenshot`. Note the y of each fully visible Manage button (x 289, rows about 51.5 apart, usually five or six rows). The pop-up's Remove and Promote/Demote buttons sit left of x 220, so a tap at x 289 cannot land on them.
3. Send one `app_batch`. For each visible row:
   - click (289, row y)
   - zoom [15,295,330,445] at scale 0.1, only as a short delay
   - zoom [15,295,330,445] at scale 0.4, which is the screenshot to keep
   - click (240,88)
   - zoom twice at scale 0.1, only as a delay

   End the batch with one drag at x 150 from y 665 up to 377 in 25-point steps, held there for about 7 more steps. It moves about five rows.
4. Run `sleep 2`, then take a fresh `app_screenshot` before the next batch. The last member read should still be visible at the top. If not, scroll back.
5. Record the name and days from the pop-up itself, never from the row you aimed at, with the "Image source" file of the kept screenshot. Save after every batch.
6. If a kept zoom shows the list instead of a pop-up, read that member again. If the batch stops because Sean is typing, take a fresh screenshot, make sure no pop-up is open, and repeat the unfinished rows.
7. Continue through R4, R3, R2 and R1. Then call `app_release`.

## Check

- The names read, plus Sean and the R5, equal the member total, with no repeats. Each group's count matches too. Find anyone missed with "Search for Members".
- Compare every saved number with its screenshot once more. A contact sheet of all the crops makes this quick.
- Match names to player IDs as in Step 5 of `klzn-rankings`. The game shows some names with a double space (RAMSÉS II, Clover Trini). Use the repo's spelling. Ask Sean about any new or changed name before writing.

## Save and publish

1. Write the files described in `joined/AGENTS.md`, dated by the day of the reading in Eastern Time. Copy the kept screenshots unchanged, in the same order as the rows. Keep Sean's own number in its separate manual entry, since no screenshot backs it.
2. Follow the routine capture checks in the root `AGENTS.md`, then publish through a PR as in Step 6 of `klzn-rankings`.
3. Tell Sean the date, how many were read, anyone missing, and that it is live.
