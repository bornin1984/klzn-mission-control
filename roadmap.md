# Mission Control roadmap

Ideas for future discussion. Sean decides which ones to build and when.

## One link for asking ChatGPT about KLZN

Give teammates a stable URL they can paste into ChatGPT to ask questions about the alliance, such as “Who consistently scores more during win weeks than save weeks?” or “Which commanders have gone the longest without conducting the train?”

The proposed page at `/ai/` would include the following.

- A brief guide to Last War and KLZN’s rules, including win and save weeks, daily minimums, streaks and IRL exemptions.
- Tables readable without JavaScript, with downloadable CSVs for longer histories. Connect Alliance Duel scores, weekly metadata, kill counts and train records by permanent player ID so name changes preserve history.
- The latest capture date for each dataset, known gaps and an explanation of how missing days differ from zero scores and affect weekly comparisons.

Generate the page from verified public records when the site publishes. Reuse shared calculations and keep GitHub-only commander notes out of the page.

Before sharing the link, test it in a fresh chat against known results, including an incomplete week and a commander who changed names.
