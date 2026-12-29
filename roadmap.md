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

## Resolved: stale scripts after publication

The Pages build now adds the release commit ID to local script URLs. The publication tests open rankings with an older shared module cached and check the script versions on rankings, commander profiles and train history. GitHub Pages can still cache the HTML itself for up to ten minutes.
