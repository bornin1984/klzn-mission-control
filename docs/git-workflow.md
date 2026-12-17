# Multi-agent Git workflow

Assume other agents are working concurrently. Develop in parallel and integrate one pull request at a time.

## Decide whether to publish

- **Clear edit.** “Remove this sentence” or “make the picker narrower” means ship the requested change through a pull request once checks pass. Handle the merge and publication without another approval round.
- **Exploration.** “What if…”, “show me”, “try a few versions” and brainstorming mean preview only. If intent is unclear, default to preview. Stay in preview for follow-ups like “a little smaller” until Sean clearly asks to ship. Keep unrelated production requests separate.
- **Preview loop.** Keep one task worktree and refresh the same temporary preview after each edit. Serve only the site's files. Share the environment's temporary preview link when available, otherwise show a phone-width screenshot. Never publish a draft to Pages. No push, new PR, snapshot rewrite or full suite per experiment. On approval, ship the chosen version as one change.

## Isolate each task

Fetch the latest remote main. Use a unique branch and a separate worktree outside the shared checkout. For example, substitute a fresh suffix and unused path below.

```sh
git fetch origin main
git worktree add --no-track -b agent/picker-a72f ../klzn-picker-a72f origin/main
cd ../klzn-picker-a72f
git status --short --branch
```

Never share a task directory or branch. Never discard, stash, reset, clean or overwrite another agent's work. Stage only your changes with explicit paths or selected hunks. Never use `git add .` or `git add -A`. Inspect `git diff --cached` and run `git diff --cached --check`.

## Integrate

1. Follow the [test policy](../AGENTS.md#how-to-test). Fetch before pushing. If main advanced, merge the latest origin/main into your branch and retest the combined result. Coordinate conflicts involving another agent's decisions. Never force-push. Investigate rejected pushes before retrying.
2. For shared data, compare with the latest main even after a clean merge. Recheck newly allocated IDs against active and retired IDs, confirmed matches, captures, screenshots and locks. Two agents may independently allocate the same ID. Resolve collisions before locking or merging. Stop on ambiguous identities or conflicting locked evidence. Never regenerate fingerprints to hide changes.
3. Push only your own branch and open one PR targeting main. Never push directly to main. Use the merge queue if enabled. Otherwise integrate sequentially, checking that main is still the tested base, the PR head is unchanged and the latest `check` job passed. If either branch moves, resync and recheck. Merge the verified head only. Require independent review for significant work.
4. Before the next merge, verify the merged commit's Actions result and publication for site changes. If a shipped change needs reversal, revert only that change through a fresh PR. Preserve locked data.

Repository administrators can enforce these rules on main by requiring a PR and the GitHub Actions `check` status with the branch up to date. Keep force pushes and deletion blocked. Routine work needs no mandatory human approval.

To enable this in GitHub, download [the ruleset JSON](klzn-main-rules.json). Under Settings → Rules → Rulesets → New ruleset, import it, review the target (`main`) and save. This is separate from the existing history protection. Verify both rulesets are active.
