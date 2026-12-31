# Mission Control roadmap

These are ideas for discussion. Sean decides which ones to build and when.

Before building, ask who in KLZN would use the feature, what decision it would help them make and how they handle that today. Try the simplest way to meet the need with existing tools. If there’s no clear demand, leave the idea here.

## Revisit alliance trends after four full VS weeks in 2027

Once KLZN has recorded four complete Alliance Duel weeks starting in 2027, revisit whether trends would help officers make decisions. The holiday dip may skew December comparisons. Compare win weeks with win weeks and save weeks with save weeks when assessing the new data.

## Shipped · One link for asking assistants about KLZN

[Alliance data for AI](https://bornin1984.github.io/klzn-mission-control/ai/) serves as the public guide for an assistant. It includes rules, coverage, the current roster and links to full histories in smaller pages. Every publication rebuilds the static HTML and downloadable JSON and CSVs from verified records. Keep GitHub-only notes out of the exports.

## Resolved: stale scripts after publication

The Pages build now adds the release commit ID to local script URLs. The publication tests open rankings with an older shared module cached and check the script versions on rankings, commander profiles and train history. GitHub Pages can still cache the HTML itself for up to ten minutes.
