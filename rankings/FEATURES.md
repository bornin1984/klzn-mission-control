# Alliance Rankings: feature list

Every feature here has an automated test with the same number in `tests/test_features.py` (`test_F01_...`, `test_F02_...`).
If you add or change a feature, update this list and its test in the same commit. A feature without a test does not count as done.

Run all tests: see "How to test" in the root `AGENTS.md`.

## Header and navigation

1. **F01** The header shows "[KLZN] Killzone".
2. **F02** The week picker lists every captured week, newest first, labeled with the full week ("Week of Dec 14–19"), followed by All time and Train History. Train History opens the train page in the selected language. Browser Back restores the rankings view.
3. **F03** With no link options, the page opens on the newest week.
4. **F04** Choosing a week or All time in the picker switches the view and updates the link (`#week-YYYY-MM-DD` or `#all-time`).
5. **F05** Links open a view directly: `#week-YYYY-MM-DD`, `#week-YYYY-MM-DD/by-day`, `#all-time`, each with optional `/ko`. An unknown week falls back to the newest week.
6. **F06** The language button switches between English and Korean. It reads "한국어" in English and "English" in Korean, and the link gains or loses `/ko`.
7. **F07** Korean uses the game's own Korean names for each day (레이더 훈련, 기지 건설, 테크 연구, 영웅 육성, 전면 준비, 적군 토벌).
8. **F08** "Days counted" shows each day with its Alliance Duel event, with the captured days marked: Mon/Drone, Tues/Bldg, Wed/Rsrch, Thur/Hero, Fri/Mob, Sat/Buster (Korean: 월/레이더, 화/건설, 수/연구, 목/영웅, 금/준비, 토/토벌). On a phone-width screen each label shows the day above the event. A faint rounded cream background surrounds today’s circle, weekday and event (Eastern time) only in the current week, independent of captures and game reset. It is hidden on All time.

## Summary

9. **F09** Omit the leader line for weeks with missing records. Otherwise the first line names the leader: "X leads the alliance with N over D days" while the week is in progress, "X led the alliance with N" for a finished week, "X leads all time with N over D VS days" on All time. Count each recorded Alliance Duel day once, including recorded days from partial weeks.
10. **F10** Weekly only. "N commanders missed minimums M times".
11. **F11** Weekly only. "N zero days, from M commanders".
12. **F12** Weekly only. From three recorded days onward, "A, B and C missed minimums every day": only commanders ranked every counted day who missed every day, never anyone off for IRL.
13. **F13** "X joined the alliance" and "Y left the alliance", by comparing player IDs with the previous recorded Alliance Duel roster, including across missing days and week boundaries. Report changes in the week first observed. The first ever capture establishes the baseline. Show each commander once per list under their latest observed name through that week. A commander can appear on both lists. Hidden on All time.
14. **F14** English summary uses "was off for IRL" for one commander and "were off for IRL" for multiple commanders in any week.
15. **F15** Weekly only. Best and worst day by how many hit the minimum. Use the By day event name followed by the weekday in parentheses (three letters in English). Ties name every tied day. If every day ties: "Drone Day (Mon) and Building Day (Tue) tied, …". Hide best, worst and tied days until the selected period has at least three recorded days.
16. **F16** All time shows the leader and the average daily counts (rounded to the nearest member) for save weeks then win weeks among current members meeting minimums and scoring zero over the latest four VS weeks, including partial weeks. Use each week’s minimum. Count only current members with recorded scores on each day and weight each qualifying day equally. Weekly summary order: leader, missed minimums, zero days, missed every day, joined, left, off for IRL, best day, worst day. Lines with nothing to report are left out.

## Key figures and podium

17. **F17** The four figures show alliance total, commanders ranked, who hit the minimum every day and who missed at least once. All time keeps historical contributions in the totals but uses the ranked roster for all commander counts.
18. **F18** The podium and leader line use only ranked commanders, ordered by total.

## Totals table

19. **F19** Columns: Rank, Name, Total, Joined, Zero days, Missed minimums, Current streak, Best streak. Weekly and All Time show the latest approximate alliance join date. Sort oldest first. While JayD2 (P015) has no date, show a dash on his profile and in both tables and sort him first for earliest, last for latest within his ranked group. Other unknown dates stay unranked at the end of each roster group.
20. **F20** Each commander's total, zero days and missed minimums equal the data.
21. **F21** Current and best streaks equal the data: consecutive days at or above the minimum, from Nov 30, 2026, Sundays and uncaptured dates skipped.
22. **F22** Rows start sorted by total, highest first, with ranks 1 to N. On All time only, rank the latest recorded roster by canonical ID. Keep former members searchable in gray rows with a dash for rank after all ranked members.
23. **F23** Clicking a column heading sorts by it. Clicking again reverses the order within each group. Assign consecutive ranks before filtering. Fewest missed minimums or zero days, highest total or longest streak earns #1. Name uses A–Z. Break ties by higher total, then alphabetically. Reversing a column reverses display order while preserving every commander’s rank. Rank restores or reverses points order. Shared links preserve the column and direction before any /ko suffix, e.g. #all-time/missed-desc. Default sorts keep the original short links.
24. **F24** Search filters by name, ignoring case. No match shows "No commander matches that name."
25. **F25** On weekly views only, `*` marks commanders with fewer days than most (joined or left mid-period), with a note explaining it.
26. **F26** `**` marks commanders off for IRL, with a note. The note shows only when someone is marked.
27. **F27** Week views show the name used that week. All time shows each player's current name.

## By day table

28. **F28** One row per day, Monday to Saturday. Missing captures say "Missing". Pending days say "Not counted yet".
29. **F29** Each day shows its event name and date, Alliance total, Hit minimum ("X of Y"), Missed, Zeros and Top commander, all equal to the data.
30. **F30** Hit minimum shows ▲/▼ with the change in share (percentage points) versus the same day last week, Zeros shows ▲/▼ with the change in count. Better is green, worse is red, no change is "–". Hovering shows last week's value. No markers on the first week.
31. **F31** The Totals / By day switch updates the link (`/by-day`), hides search in By day, and is hidden on All time.

## Layout

32. **F32** The top bar (alliance name, picker, language button) stays at the top while scrolling, and the table headings stay just below it.
33. **F33** On a phone-width screen the page does not scroll sideways, and the alliance name, picker and language button share one row.

## Footer

34. **F34** The footer has the streak definition, then the source note, then "Made in Palm Coast 🌴" in italics. The 🚂 beside the credit is the only link to Alliance Train history.

## Quality

35. **F35** No script errors on any view.
36. **F36** Every view, in English and Korean, matches its saved text snapshot (`tests/test_pages.py`).
37. **F37** Data integrity: locks, captures and page data all check out (`tools/verify.py`, `tests/test_verify.py`).

38. **F38** An incomplete week displays its recorded day count and names the unavailable Alliance Duel events in English and Korean. Only six captured days qualify for full-week comparisons and a week lock. Keep daily results and partial sums, compare rosters across gaps as in F13, and count streaks across recorded days only. A Saturday capture, Saturday reset (9 PM Eastern) or a later week closes the week.

39. **F39** Commander names in the summary, Totals, By day and train history open the matching live profile by canonical player ID in the selected language. Keep podium names and unmatched conductors as plain text. Use the train chevron for dates. The back arrow returns to the previous view with filters, sort and scroll preserved, or to rankings for a direct visit.

40. **F40** The executive summary shows the declared Win week or Save week beside Days counted in English and Korean. In profile consistency rows, show W for Win and S for Save beside the date. Hover or tap the week for the full label. Hide the label on All time and when no plan was declared. A scheduled strategy alone never creates a rankings week.

41. **F41** Show the commander’s R1–R5 alliance role beside their name on profiles and in the Totals table. Use the latest complete roster by observation time across Kills and Members for profiles, the newest rankings week and All time. For older weeks use only that week’s observation. Put the compact outlined badge before any asterisks and allow it to wrap within the name cell on phones. Omit unknown badges. Show the actual date for current observations when known and the observation week for historical badges in the accessible label and tooltip. Keep badges out of summary sentences and the podium.

42. **F42** The consistency legend spells out Met minimums, Missed minimums, Zero points and Data not recorded. Commander consistency distinguishes a commander absent from a captured roster (beige dash), a missing capture (gray question mark), and pending results (empty outline). Tapping the current open day shows In progress until the 9 PM Eastern reset, then Not counted yet until that day is captured. A day counts as missing once a later day is captured or the week closes, matching “Missing” in F28. Only actual scores count toward consistency.

43. **F43** Commander profiles show the latest observed power and HQ level for the canonical player ID. Keep the displayed precision, mark unknown readings with an em dash and show the actual roster observation date in italics. A blank reading preserves the previous verified value. If the readings have different dates, mark the older field with its own date. Omit the readings if neither has been observed. Show Joined independently when an approximate alliance join date is available. Display it as plain text.

44. **F44** Commander profiles show the latest verified cumulative Strength Ranking kills beside current streak. Show the actual observation date when known, otherwise the reporting week. Keep zero visible and omit the metric when no reading exists.

45. **F45** The public `/ai/` reference starts with a compact static guide, coverage, rules, source directory and current roster. Link to generated commander, VS week, daily rank, train and observation pages. Paginate long histories and keep the guide independent of archive length. Current roster reviews skip weeks of observed joins, rejoins and documented leave. Show recorded and eligible days side by side. Official misses, zeros, streaks and VS rank match the unfiltered all-time records. Offer the same data as JSON and CSV.
46. **F46** All Time adds sortable Avg VS after Joined. Average daily VS points use all recorded scores for each commander, including zeros, rounded to the nearest point. Current profiles show tappable alliance standings for Power, Kills, Total VS and Avg VS with values and ranked counts. Exclude missing readings per metric and preserve the existing VS tie rules.
