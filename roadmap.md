# Mission Control roadmap

These are ideas for discussion. Sean decides which ones to build and when.

Before building, ask who in KLZN would use the feature, what decision it would help them make and how they handle that today. Try the simplest way to meet the need with existing tools. If there’s no clear demand, leave the idea here.

## One link for asking ChatGPT about KLZN

Give teammates a stable URL they can paste into ChatGPT to ask questions about the alliance, such as “Who consistently scores more during win weeks than save weeks?” or “Which commanders have gone the longest without conducting the train?”

**First step.** Ask teammates for real questions and try answering them with the existing records. Would they use a self-service link again?

**Possible design for `/ai/`**

- A brief guide to Last War and KLZN’s rules, including win and save weeks, daily minimums, streaks and IRL exemptions.
- Tables readable without JavaScript, with downloadable CSVs for longer histories. Connect Alliance Duel scores, weekly metadata, kill counts and train records by permanent player ID so name changes preserve history.
- The latest capture date for each dataset, known gaps and an explanation of how missing days differ from zero scores and affect weekly comparisons.

Generate the page from verified public records when the site publishes. Reuse shared calculations and keep GitHub-only commander notes out of the page.

Before sharing the link, test it in a fresh chat against known results, including an incomplete week and a commander who changed names.

## Bug: rankings can fail to load for about 10 minutes after an update

**Status.** Open. Sean chose to record it here on 2026-12-29 and fix it later. Found while reviewing [PR 54](https://github.com/bornin1984/klzn-mission-control/pull/54). This is a defect, so the demand check above does not apply.

**What visitors see.** “Rankings could not be loaded. Refresh to try again.” The summary and table stay empty. Refreshing may not help until the browser's old copy of the script expires. It then clears by itself. No data is lost or changed.

**Root cause.** The pages and the scripts in `shared/` are separate files, and GitHub Pages lets browsers reuse each one for 10 minutes (`cache-control: max-age=600`). Pages import the scripts from addresses that never change, such as `../shared/alliance-duel.js`. After an update, a browser can combine a new page with an old script. If the page calls a function the old script lacks, loading stops.

**Example.** PR 54 moved `allianceRosterChangesForWeek` from `rankings/index.html` into `shared/alliance-duel.js`.

1. A visitor opens a commander profile just before the update. The browser saves the old script.
2. After the update, they open the rankings and get the new page with the old script.
3. The page calls `duel.allianceRosterChangesForWeek`, which the old script does not have.

**Evidence.** Calling that function on the script from before PR 54 fails with “allianceRosterChangesForWeek is not a function”. The live site sends the 10-minute cache setting for both files. The full sequence has not been reproduced in a browser, and no visitor has reported it.

**When it can return.** Any update where a page needs something new from a shared script. Rankings, commander profiles and train history all import shared scripts. `rankings/commander/profile.js` is also loaded from an address that never changes.

**Proposed fix.** When the site publishes, add the commit ID to every local script address in `_site/`, for example `alliance-duel.js?v=<commit>`. A new page then always requests its matching scripts. Cover the script imports in all three pages and the `profile.js` tag. Source files stay unchanged and pages still need no build step for local use.

**Done when**

- A browser test saves the old script, loads the new page and shows the rankings. It must fail before the fix.
- A check fails publication if any local script address in `_site/` has no version.
- All existing tests pass with no snapshot changes.
