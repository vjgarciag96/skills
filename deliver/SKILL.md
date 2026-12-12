---
name: deliver
description: Push the current branch and open or update its pull request with a described title and body and an evidence section, then link the PR in T3. No draft, no auto-merge. Use when the user asks to open the PR, ship, or deliver a branch, after `autonomous-implement` or `guided-implement`, with or without reviews in between; `autonomous-delivery` runs it before enabling auto-merge.
---

Take the current branch from a local commit to an open pull request, and no further. The argument may name an existing PR (number or URL) to update; otherwise open a new one, or update the one already open for this branch. Never open it as a draft and never enable auto-merge; merging is the user's decision, or `autonomous-delivery`'s.

Log the whole run as one stage: `python3 ~/.agents/skills/scripts/ledger.py stage begin --repo <owner/repo> --task <task-slug> --flow deliver --stage deliver` first, and `stage end ... --stage deliver --outcome pass` (or `blocked`) before returning. When a delivery skill runs this one, it passes its own flow instead.

## Inputs

Work from `.work/<task-slug>/` when it is there: `agreement.md` supplies the scenarios evidence is gathered for, and `report.md` the checks that ran, the deviations and what is left open, for the description. Without those artifacts, work from the diff against the base branch and the commit messages alone, and say in the description that evidence scenarios come from the diff.

## Steps

1. **Push.** Push the branch to the remote, setting upstream. If the push is rejected because the remote head moved, inspect the new commits before retrying; never force-push over commits you did not write.
2. **Describe.** Write the title and description with the `describe` skill against the final diff of the branch. Record the head sha the PR is opened at.
3. **Evidence.** Run the `evidence` skill on that head and add its `## Evidence` section after the description body, or its "No visible change" line.
4. **Open or update.** `gh pr create` with the title and body, or `gh pr edit` on the named or existing PR, keeping an existing description's evidence section unless it was redone for this head. Use the repository's PR template when it has one. In T3, link the PR on the next call.
5. **Return** the PR URL and the head sha it describes, and anything evidence could not check.
