# KLZN repo: instructions for any agent or person editing it

## How Mission Control works

Sean (`bornin1984`) maintains this public repository for [KLZN] Killzone in **Last War: Survival Game**. The repository is the source of truth for the code and records. The [live site](https://bornin1984.github.io/klzn-mission-control/rankings/) is a static GitHub Pages site. The browser reads the published files and calculates results when a page opens.

Sean plays as **BongoMan69**. Use his permanent commander ID `P033` when he asks about his own stats, even if his in-game name changes.

- **Commander identity.** The permanent player ID in [the player directory](data/players.json) connects records across tools. Resolve retired IDs through `merged`. Names can change. Keep the name shown in each original capture and use the canonical ID to combine history.
- **Alliance Duel.** Daily Rank captures in `rankings/captures/` supply the scores. The rankings page reads `rankings/data/weeks/` and the weekly minimums, IRL exceptions and declared Alliance Duel strategies in `rankings/data/index.json`. It calculates standings, streaks and roster changes.
- **Alliance Train.** The 🚂 in the rankings footer opens train history. The page groups [mail records](trains/data/alliance-trains.csv) by conductor ID to calculate totals and latest arrivals.
- **Strength Ranking kills.** Each weekly [capture](kills/captures/) has a [player ID file](kills/identities/) for the same week. The kill rank links the two rows within that week only. Use the player ID across weeks.
- **Alliance Members.** Daily Rank and train mail are collected daily. Collect Members power, HQ level and R1–R5 roles weekly alongside Kills. Read roles independently on both screens. Use the same closed week key as Kills even when catching up later. The week key is its start date in `rankings/data/index.json`, which owns minimums and win/save metadata. Record each pass’s actual screenshot time separately as ISO 8601 `observedAt` with seconds and UTC offset. Never substitute upload time or copy a badge between passes. See [capture instructions](skills/klzn-rankings/SKILL.md#step-6-write-the-data-into-the-repo).
- **Commander profiles.** The standalone page at `rankings/commander/?id=<player ID>` combines scores and trains for one commander. Link names from rankings and train history by canonical ID using `shared/profile-links.js`. Keep unconfirmed names as text. Keep derived numbers out of permanent storage.
- **One-link AI reference.** [KLZN alliance data](https://bornin1984.github.io/klzn-mission-control/ai/) is generated with the site using Node 22.12+ and Python. Keep the guide short enough for limited web readers. Include lookup instructions, recent gaps and the current roster there. Link to small static history pages with pagination. The guide, detail pages, JSON and CSVs share one set of tables. Never edit exports or ask capture agents to update them. Reuse the shared standings and profile calculations. Review metrics in `shared/duel-review.js` exclude observed joining or rejoining weeks and documented IRL weeks. Keep them separate from official scores. When adding an approved public dataset, include it in the build and its tests. Exclude notes and screenshot files.
- **Publication.** After a merge to `main`, [the workflow](.github/workflows/publish.yml) runs checks and copies selected files into `_site/`. The Pages builder in `tools/build_site.py` versions local scripts with the commit ID. Keep script imports as static relative paths and run `python3 -m unittest tests/test_publish.py` for publication changes. A failed check leaves the last successful site live. Files excluded from Pages are still public on GitHub. Keep private material out of this repository.

Record ideas Sean wants to revisit in the [project roadmap](roadmap.md). Wait for Sean to request implementation before building a roadmap item.

Only add a home page or new tools when Sean asks.

## Shared data architecture

- Use canonical player IDs to join independent histories. Keep the observed names, scoring rules and dates with their original evidence. Never join by display name or guess an identity.
- Every new commander dataset must save the confirmed player ID at ingestion. Store it in the record or, for unmodified game evidence, in a companion file keyed to the exact capture and row. Ask Sean before recording uncertain matches. Validate complete coverage, valid IDs and agreement with historical names in automated checks before merging. Lock immutable associations with their evidence.
- Keep one definition of each calculation in shared, presentation-independent functions. Reuse them across rankings, commander profiles and train history. Keep formatting, language, navigation and DOM updates in the pages. Keep independent test expectations separate from production code.
- Derive results from verified inputs in memory. Avoid saving a second copy of profiles, totals or streaks. A page should only need the datasets it uses. An unavailable source is different from a real zero.
- Before refactoring, run the ordinary checks and `python3 tests/compare_views.py save /tmp/klzn-before.json` on a clean baseline. Choose an unused path. The temporary file covers both languages, all ranking views, commander histories and expanded train records.
- Move one calculation at a time. Run `python3 tests/compare_views.py check /tmp/klzn-before.json` after each move and run the full suite before shipping. If captures advanced, compare old and new code against identical verified inputs in isolated worktrees. Never overwrite the baseline to get a pass.
- Stop on any difference. Trace it to evidence and the agreed rule. Correct a migration error and recheck. Bring an existing bug or ambiguous rule to Sean for a separate decision before proceeding. Never change source data to make results agree.
- Keep each migration independently reversible. Roll back through a scoped revert PR, preserving later captures and unrelated work.

## Commander notes

[Commander notes](docs/player-notes.csv) hold free-form context on GitHub only. Keep this file out of the Pages build and all website views. Notes have no effect on identity matching, scores, streaks or other calculations.

When Sean requests a note, append one CSV row to this file with the confirmed canonical player ID and a free-form note. Include a date in the note if known. Mention related IDs in the same text to avoid duplicating the note. Ask Sean if the identity is uncertain. The repository is public, so never include private information.

## Multi-agent Git workflow

Read and follow [Git workflow](docs/git-workflow.md) before making changes. Assume concurrent agents. Use an isolated worktree and unique task branch from fresh remote main. Commit only your task. Never push to main or touch another agent's work. Integrate through sequential pull requests.

**Sign your work.** End every commit message and PR description with `Agent-Session: <AI name> <chat start date> <4 random characters>`, e.g. `Agent-Session: Claude 2026-12-29 b41e`. Use one signature for the whole chat. Sub-agents add their role to the main chat's signature, e.g. `Claude 2026-12-29 b41e/reviewer`. Never include chat links or private details.

**Clear, simple edits ship automatically through the PR process. Brainstorming stays in preview until Sean asks to publish.** Keep iterating in the same preview. Infer intent from context and default to preview when uncertain.

## Start every session with Last War research

This project serves the [KLZN] Killzone alliance in **Last War: Survival Game**. Before working on the task, read this file and the relevant tool's `AGENTS.md`, then research relevant game rules using current sources. Reuse verified context during quick edits. Pure styling, non-game wording and repository maintenance need no fresh game research.

1. Start with a brief overview of how commanders, alliances and servers relate. Then look up the specific event or screen involved. Check the terms and rules that affect the task, including who is being compared, which points count and when the scoring period resets.
2. Prefer in-game rules, screenshots and official announcements. Cross-check community guides against those sources and check that the information applies to the relevant season, server and date. Use the original captures for historical results. Use Sean's instructions and the week's records for KLZN policies such as minimum points and IRL exceptions.
3. When a decision depends on a game rule, briefly cite the source in your explanation. If you cannot verify a rule or sources disagree, explain the uncertainty and ask Sean before making a change that depends on it.

## Engineering workflow for every agent

Use Superpowers by default. Start with `using-superpowers` and invoke the relevant skills before each phase. If a skill is unavailable, say so and follow the equivalent steps below. The same standards apply across tools and sessions.

**Routine work** includes simple copy and styling edits, documentation and daily captures that follow the existing procedure. Follow the relevant tool instructions, obtain any required player confirmations, review the diff and run the checks below. No design document is needed. If a capture requires a new rule, change to the file format or change in how identities are matched, treat that part as engineering work.

**Engineering work** includes changes to behavior, calculations, storage, verification or publishing. Address one problem at a time.

1. **Design and plan** (`brainstorming`, `writing-plans`). Explain the risk in plain language, identify the source of truth and agree on the intended outcome with Sean. For significant changes, get agreement on the design before implementation. Write a short plan with checks for success, what must stay unchanged and how to roll back.
2. **Diagnose and test** (`systematic-debugging`, `test-driven-development`). For bugs, reproduce the problem and establish the cause. For new behavior or a fix, write a test first and see it fail for the expected reason. For a refactor, establish a passing baseline and prove the same inputs still give the same results. Use temporary fixtures for invalid data. Keep locked evidence intact.
3. **Implement and review** (`requesting-code-review`, `receiving-code-review`). Make the smallest change that meets the plan. Review the diff against the requirements and check for unintended data changes. Get an independent review for significant changes before merging. Resolve findings against evidence and rerun affected tests. If independent review is unavailable, flag it as pending.

**Before every commit** use `verification-before-completion`. Use the checks in “How to test” for the actual diff. Inspect their output and stop on failure. After pushing, check GitHub Actions for the exact commit. Report what changed, what passed and anything still pending. Distinguish local results from successful publication.

## Use precise Last War terminology in code

When designing or renaming functions, variables, parameters, constants, types and data fields, use the verified in-game term whenever one exists. Check the relevant screen or rules first. Use the same term for the same concept across tools.

- Identify the subject, event, comparison group, time period and unit wherever needed to distinguish similar concepts. A clear enclosing name can supply context. Avoid bare names like `rank`, `points` or `getRank()` when several meanings are possible.
- Use `get` for reading a recorded value and `calculate` for deriving one. Give KLZN policies and calculated statistics names that make their origin clear.
- Check the name where it will be used. Could someone mistake it for another Last War concept without reading the implementation? If so, make it more specific.

For example, inside a module dedicated to Alliance Duel (VS), these names distinguish three meanings of “rank”.

| Name | Meaning |
|---|---|
| `commanderAllianceRole` | The commander's R1–R5 role in the alliance |
| `getCommanderDailyRankWithinAlliance()` | The position shown on Daily Rank with “Your Alliance” selected |
| `calculateCommanderWeeklyRankWithinAlliance()` | The standing KLZN calculates from the week's points |

Outside that module, keep the event visible at the call site, for example `allianceDuel.getCommanderDailyRankWithinAlliance()`. Preserve original capture headers and locked records.

## Layout

| Path | What it is |
|---|---|
| `index.html` | Sends visitors of the site root straight to `rankings/`. Not a page of its own |
| `data/players.json` | Shared player list for every tool: `{"merged":{}, "players":{"P001":"Current name"}}` |
| `data/alliance-roles.json` | Weekly R1–R5 observations by Monday and player ID from the Strength Ranking screenshots. Append each week with its kill capture. Use `shared/alliance-roles.js` for dated badges. |
| `shared/commanders.js` | Canonical ID and current name lookup for all pages. Use `commanderDirectory` when joining records and `getCommanderProfile(id, {directory, duel, trains})` to assemble a profile on demand |
| `shared/alliance-duel.js` | Daily scores keyed by canonical ID, day summaries, standings, minimum streaks and personal records. Use `duelStandings` for a period and `commanderHistory` for one player. Only six scored days qualify for a weekly record. Missing captures are skipped. A commander absent on a recorded day breaks their streak. |
| `docs/player-notes.csv` | Sean's notes about a commander: `Player ID,Note` (for example, an account that changed hands). Add a note only when Sean asks |
| `rankings/` | Alliance Rankings tool (Daily Rank points). See `rankings/AGENTS.md` |
| `rankings/commander/` | Linked commander profiles calculated from existing records. The separate compact mockup remains unlisted |
| `tools/commander_attributes.py` | Call `load_attributes(root).get_latest_commander_attributes(commander_id)` for current verified readings by canonical ID. Each field keeps its own observation time. Blank readings cannot erase known values. A current role requires presence on the latest complete roster. Keep historical weekly badges tied to their original Kills capture. Never sort by import time. |
| `kills/observations/<week>.json` | Locked Kills screenshot timestamp for new captures. Only the two original Kills weeks lack exact times. The Dec 30 Members pass is known to follow both. Preserve legacy precision. |
| `members/roles/<week>.json` | Locked map of every Members player ID to the R1–R5 role seen in the group headings, including one R5. Stop on missing evidence or ambiguous capture order. |
| `members/captures/<week>.csv` | Alliance Members evidence in roster order, Commander, Power and HQ Level. Locked |
| `members/identities/<week>.json` | Members screenshot timestamp (date only for the Dec 30 legacy capture), roster count and exact captured names mapped to permanent player IDs. Locked |
| `screenshots/klzn-members/<week>/` | Original roster and R5 screenshots in order. Locked. Raw Members files stay off Pages. The build generates `data/member-stats.json` with the latest power, HQ level and total kills per canonical ID and the date or week for each reading |
| `joined/captures/<date>.csv` | How many days ago each commander joined, as shown in Alliance > Members > Manage. Keyed by observation date (Eastern), not week. Locked. See `joined/AGENTS.md` |
| `joined/identities/<date>.json` | Timestamp, member count, confirmed player IDs, days Sean supplied by hand and commanders with no reading. Locked |
| `screenshots/klzn-joined/<date>/` | One pop-up screenshot per captured row, `joined_NN.jpg` in row order. Locked. Raw Joined files stay off Pages. The build adds the latest reading and calculated approximate join date to `data/member-stats.json` and the AI reference |
| `kills/` | Weekly kill count from Alliance > Strength Ranking > Kills. Show the latest cumulative count on commander profiles. Never sum weekly readings. See `kills/AGENTS.md` |
| `shared/alliance-trains.js` | One mail parser and history lookup for train totals and commander profiles. Keep the Eastern arrival date as recorded. |
| `trains/` | Alliance Train list (who conducted each train, and when). History page linked only through the rankings footer emoji. See `trains/AGENTS.md` |
| `screenshots/klzn-rankings/<Monday>/` | The phone screenshots each capture was read from, one subfolder per week. Name: `<game day>_<day>_daily-rank_NN.jpg` (or `.png` when taken as PNG), for example `2026-12-16_wed_daily-rank_01.jpg`, numbered in the order taken. Locked. Not published on the site |
| `screenshots/klzn-kills/<Monday>/` | The phone screenshots each weekly kill count was read from. Name: `kills_NN.jpg`, numbered in the order taken. Locked. Not published on the site |
| `screenshots/klzn-trains/<YYYY-MM>/` | The opened "train has departed" mail for each train, named by its arrival time, for example `2026-12-18_030358_train-departed.jpg`. Locked. Not published on the site |
| `locks.json` | SHA-256 fingerprints of data files that may never change |
| `tools/verify.py` | Data check. Must pass before any commit |
| `tools/lock.py` | Adds fingerprints for newly finished data. Only adds, never changes |
| `tests/test_verify.py` | Proves the data check catches tampering |
| `tests/test_pages.py` | Opens the pages in a browser and checks every number against the data, plus text snapshots |
| `tests/test_features.py` | One test per feature in `rankings/FEATURES.md` |
| `tests/snapshots/` | Saved text of every page view |
| `skills/` | Copies of the Claude skills that run the weekly capture |
| `docs/` | Git workflow, proof records and commander notes. Excluded from GitHub Pages |

## Rules that protect the data (never break these)

1. Never edit, delete, rename or reformat a file listed in `locks.json`. Never edit or remove an entry in `locks.json`. The checks compare against the previous commit and will fail.
2. Raw captures are evidence. A capture file holds exactly what the game showed. Never "fix" a capture. If a capture was wrong, stop and tell Sean.
   The screenshots in `screenshots/` are the original evidence behind each capture. Anyone checking a capture can compare it row by row with that day's screenshots. Never edit, re-compress, rename or delete a screenshot. Keep each one in the format it was taken in: phone mirroring captures are JPG, and Sean's own phone screenshots are PNG. Never convert between them.
3. Player IDs are permanent. Never reuse an ID or change which person an ID means. Renames and merges follow `rankings/AGENTS.md`.
4. Never force-push and never delete `main`. GitHub blocks both.
5. Data files are stored byte-for-byte (`.gitattributes`). Do not let an editor change line endings or re-indent JSON.
6. Ask Sean before any rename or new-player match. Wait for his answer before writing.

## How to test

Run from the repo root. Always run the first command before committing. Pick the level from the actual impact. When in doubt, use the full suite.

- **Quick** (wording, cosmetic CSS, documentation). Inspect the change and test the affected view on a phone-sized screen. Check both languages for copy. Run the relevant feature test, e.g. `python3 -m unittest tests.test_features.Features.test_F33_phone_layout` for phone layout. For documentation, check instructions and links instead. No design ceremony.
- **Routine capture**. Follow [Routine capture checks](#routine-capture-checks) for data-only updates.
- **Standard** (small behavior changes). Test affected features and snapshots and run the full suite locally.
- **Significant** (data model, calculations, identity, locks, tests or deployment). Follow the engineering workflow above and run all checks. A one-line logic change still counts.

The feature suite includes snapshots (F36) and integrity tests (F37), so the first and last commands together cover all four checks. The middle commands also work separately for focused feedback. GitHub runs integrity checks for every PR and merge. Documentation-only PRs outside the site can skip browsers. Merges always check and publish the combined site. All site changes require the full suite on GitHub. Run it locally for code changes. Routine data-only captures use the local checks below.

```
python3 tools/verify.py --base origin/main      # data: locks, captures, page data
python3 -m unittest tests/test_verify.py        # proves the data check catches tampering
python3 tests/test_pages.py                     # every view matches its saved text snapshot
python3 -m unittest tests/test_features.py tests/test_publish.py   # features and published build
```

### Routine capture checks

Use this path only for new Daily Rank, train, Kills, Members or Joined records under existing rules, including their screenshots, confirmed IDs and names, week metadata, generated locks and expected snapshots. Code, test, schema, identity rule or lock policy changes and historical corrections require the full local suite. Never bypass a failure by reclassifying a change.

1. Reconcile new records with the original screenshots, check coverage and commander IDs, and resolve discrepancies before locking. Preserve the tool-specific checks and confirmations.
2. Once all datasets are ready, run `python3 tools/lock.py` once, then `python3 tools/verify.py --base origin/main`. Review the data and lock diff. A check already run for the same inputs and base counts.
3. For new Daily Rank scores run `python3 tests/test_pages.py --update` once. Inspect `git diff -- tests/snapshots`. Only the captured week's and All Time views should change. Stop on unexpected changes, including any previously finished week. Without new scores run `python3 tests/test_pages.py` once without updating snapshots.
4. Push through a PR. Leave the full feature, publication and verifier unit suites to GitHub Actions. Do not split or repeat them locally for routine captures. Require the full green check on the exact PR head before merge and successful checks and publication on the merged commit. Investigate failures with focused tests. If the inputs or base change, recheck the combined changes.

### Test environment and rules

Use Node 22.12 or newer for publication tests. No npm install is needed. One-time setup for the browser tests: `pip install playwright` then `python3 -m playwright install chromium`.

Rules:
- `rankings/FEATURES.md` is the list of what the page must do. Each feature `Fnn` has a test `test_Fnn_...` in `tests/test_features.py`. A test checks that every feature in the list has a test.
- Adding or changing a feature: update `rankings/FEATURES.md` and its test in the same commit.
- Expected values in `tests/test_features.py` are worked out from the data files in Python. Never copy logic from the page into a test, and never change a test's expected numbers just to make it pass.
- If you change how a page looks or words things, `tests/test_pages.py` will report snapshot differences. If the change was intended, run `python3 tests/test_pages.py --update`, read the snapshot diff, and commit the updated snapshots with the change. Never update snapshots to hide a change in numbers.
- A failing test means stop and fix, or ask Sean. Never skip, delete or weaken a test to get a change through.

## How anyone can verify the data

- Run `python3 tools/verify.py`. It uses only the Python standard library.
- Or compare a capture with its screenshots: `rankings/captures/<Monday>/<day>.csv` against `screenshots/klzn-rankings/<Monday>/<game day>_<day>_daily-rank_*` (JPG or PNG).
- Or compare the train list with its mail screenshots: each row of `trains/data/alliance-trains.csv` from 2026-12-18 on has `screenshots/klzn-trains/<YYYY-MM>/<YYYY-MM-DD>_<HHMMSS>_train-departed.jpg`.
- Or check the fingerprints by hand: `sha256sum <file>` must equal its entry in `locks.json`.
- Or read the history: `git log -p -- rankings/captures rankings/data locks.json` shows every change ever made to the data, by whom and when.
- Every PR and merge shows its check results on GitHub under Actions.

## Style

- Sean reads on his phone. Keep pages fast, readable on mobile, and in plain language.
- Pages are single HTML files with no build step. Keep it that way unless Sean asks.
- Do not redesign a page unless Sean asks.
- Page footers carry "Made in Palm Coast 🌴" in italics.
