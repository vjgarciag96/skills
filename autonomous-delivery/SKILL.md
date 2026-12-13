---
name: autonomous-delivery
description: Orchestrate an implementation or PR repair through delegated framing, design, implementation, review, validation, and delivery to an auto-merging PR, without asking the user anything. Use when the user, repository instructions, or an authorized automation opts into autonomous delivery.
---

Own the delivery as lead. Dispatch each stage to a child agent and decide whether its output is ready for the next stage. Keep PR operations and merge decisions with the lead. Repository instructions and the initiating request determine the scope of work. Opting into autonomous delivery authorizes the lead to push a branch, open a PR, and enable auto-merge on it, unless the repository instructions or the request limit that (for example "draft only", "no merge", or "local only").

## Build

Run `autonomous-implement` as its lead, under flow `autonomous-delivery`: its dispatch rules, which govern every child this skill dispatches, then frame, model, implement and gate with its stage logging. Its **Never ask** rule holds for this whole run, through review, delivery and the merge wait. Skip its hand-back; the gated candidate commit on the delivery branch is the input to the reviews below.

## Review and validate

Log each review stage, triage, repair and merge wait in the ledger like the build stages, with `python3 ~/.agents/skills/scripts/ledger.py stage begin` and `stage end`: stage names `review`, `adversarial-review`, `code-quality`, `mutate`, `manual-validation`, `triage`, `repair`, `merge-wait`, the repair round as `--round`, and on each reviewer's end `--raised` with the number of findings it returned. End a reviewer's stage as soon as its findings are in hand, before triage; the findings the lead then sends to repair are logged with `add` under that reviewer's stage name, which is how the ledger derives its accepted count.

**Size the review.** Choose the tier from the diff:

- **Light**, when the change adds no new logic: styles, copy, docs, assets, or config values. Dispatch `review` and manual validation, and run `code-quality` as one pass covering all six dimensions in a single context. Skip `adversarial-review` and `mutate`.
- **Full**, otherwise. Dispatch independent children for `review`, `adversarial-review`, `mutate`, and manual validation. Code quality is a separate track. The lead dispatches the six `code-quality` specialist dimensions directly in fresh contexts, in batches within the host's concurrency limit. Give each specialist the diff, its dimension, and the skill's reporting rubric. Apply the skill's aggregation rules to their returns. The `mutate` child owns mutation testing for the run. Record it as unavailable when the project has no mutation command.

Give test strength one owner per run: `mutate` when the project has a mutation command, otherwise the `code-quality` test-quality specialist. Tell the other reviewers to report a weak or missing test only when it hides a bug they proved.

The manual-validation child exercises the changed behavior through its normal entry point using the agreement's scenarios and the repository's tooling. Collect the command or environment, expected and observed behavior, and any scenario the child could not exercise. Use those results alongside the repository's prescribed tests and CI.

**Triage.** Triage findings against the acceptance criteria and evidence. Only blockers and should-fix findings start a repair cycle. The lead fixes nits inline when cheap, or drops them. Resolve small fixes as required by the host's orchestration rules. Send substantial confirmed fixes or missing tests to an implementation child. Pass the lead's curated findings as that run's repair input, superseding older review and mutation reports in the checkout. A finding that reopens an agreement or sketch decision goes to `frame` or `model`, not to `implement`.

**Re-review.** After a repair, run the gate again, as `autonomous-implement` describes it. Then re-dispatch only the checks whose findings were repaired, against the repair delta, with the earlier findings to confirm. A re-review raises new findings only for blockers in the delta. After two repair rounds, the lead decides each open finding itself: fix it, accept a should-fix with a reason recorded under `## Decisions made for you` in `agreement.md`, or, for a blocker it cannot fix, stop with a report as **Never ask** says: nothing is delivered or merged. If the same blocker recurs without a new diagnosis or viable fix, record the evidence and stop with a report the same way.

## Learn from repair cycles

Every finding that starts a repair cycle, and every gate failure, goes in the delivery ledger with `ledger.py add`, as `autonomous-implement`'s **Log every stage** section describes: the source is the reviewer's stage name, `gate` or `ci`, under the repair round it was found in.

Before returning, write this run's lessons file, `lessons/runs/<date>-<repo>-<task>.md` in the skills checkout (next to this skill's folder), in the format `lessons/SKILL.md` gives. It has one section per cause this run logged: what went wrong, the root cause, and what would have caught it earlier, with the lint rule, check or skill line that would stop it. Write it once. Never edit another run's file or `lessons/SUMMARY.md`; the `lessons` skill folds runs into the summary. Run `ledger.py report` and, in the return, name the causes this run logged and any the report flags as recurring. The run file is the only file outside the task you may write: propose skill or tooling changes there, and make none of them.

## Deliver and resume

For an existing PR, start from its current head and recover the acceptance criteria from its issue, description, and repository context into `.work/<task-slug>/agreement.md`, which also holds the decisions made in the run. Use framing or modelling for decisions still open. Keep CI-only repairs scoped to the failure and use the relevant review and validation stages. Automated intake checks only work items within its configured scope.

Delivery ends at a merged PR, not at a reviewed branch. Once review and validation cover the candidate commit:

1. Run `deliver` on the reviewed head, under flow `autonomous-delivery`, with the task's `.work/` artifacts as its input and naming the existing PR when there is one; have the description record the reviewed commit and validation evidence. When the request asks to see evidence before merging, stop here and hand back the PR.
2. Enable auto-merge pinned to the reviewed head: `gh pr merge <pr> --auto --squash --match-head-commit <sha>`. Squash by default. Use `--rebase` instead when every commit on the branch is clean and meaningful on its own, and the repository allows it. Use the repository's prescribed method when it has one. If the repository does not allow auto-merge, merge directly with the same expected head once the required checks pass. If the request or repository limits delivery to a draft or an unmerged PR, stop after step 1 and say so.
3. Watch the PR until it merges, following the host's watch instructions, as the `merge-wait` stage.

On wake, read the current head, checks, and review state. If the head moved, inspect the new commits, confirm the scope still applies, and base any repair on the new head. Delegate diagnosis of failures or review feedback as needed, fix and revalidate the affected behavior, push the repair, run `deliver` on the PR again so its description, decisions and evidence match the new head, and re-enable auto-merge pinned to the new head; in T3, link the PR again on the call after each pushed repair. Log the CI failure or review comment in the ledger like any other repair cycle, and give the `repair` and `merge-wait` stages after a wake, and their findings, the next repair round. If the push is rejected because the head moved again, inspect the new head before retrying.

Merge only with the workflow's review and validation covering the current head and repository-required checks and reviews satisfied. Verify the merge and any post-merge checks required by the repository or request. Return the PR, its merge state, evidence, the `## Decisions made for you` section, ledger proposals, and any blocked validation or follow-up.
