# skills autonomous-never-asks, 2026-12-13

PR: https://github.com/vjgarciag96/skills/pull/7. Repair rounds: 1.

## removed-escape-without-replacement
Removing "escalate it to the user" from the post-review fallback left the lead two options, fix or accept, so a review blocker it could not fix would have been accepted and auto-merged. The old line was the only exit for that case and the new rule's "stop with a report" was not wired to it. Modelling would have caught it by listing every place the removed behaviour was the exit and naming its replacement for each. Found by review and code quality.

## rule-not-reaching-children
The never-ask rule lived in the lead's skill and only the frame child was told its questions go to the lead; the model child's own skill still tells it to ask the user and wait. A rule meant for every child belongs in the dispatch brief every child receives, which modelling should have placed there. Found by review.

## spec-gap-late-decisions
Decisions recorded after the PR opened, during repairs on wake, or on the existing-PR path with no agreement file, had no route into the PR description. Framing would have caught it by asking where a decision made at each stage ends up. Found by review.

## stale-cross-skill-wording
The guided hand-off lines and the evidence-before-merge stop still promised coming back for any product decision or waiting for approval, contradicting the new rule. Implementation would have caught it with a grep for "user", "ask" and "wait" across every skill the flows compose, not only the two edited ones. Found by review and code quality.

## two-sources-of-truth
The guided flows' precedence over never-ask was stated in three files. Found by code quality.

## self-contradiction
"The only limits that stop the run" sat right under a bullet that also stops the run. Found by code quality.

## name-collision
"Blockers" meant blocked stages in one sentence while meaning a finding severity everywhere else. Found by code quality.
