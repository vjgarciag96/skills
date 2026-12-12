---
name: guided-delivery
description: Frame and model a task together with the user in this conversation, then deliver it autonomously from implementation to an auto-merging PR. Use when the user wants to shape the agreement and design themselves and hand off the rest.
---

Run `guided-implement` with the user, then continue as the lead of `autonomous-delivery`. Opting into this skill authorizes the same delivery as `autonomous-delivery` (push a branch, open a PR, enable auto-merge) once the user approves the design, unless the repository instructions or the request limit it.

## With the user

Follow `guided-implement` under flow `guided-delivery`: frame and model in this conversation, then implement and gate autonomously. In its hand-off line, tell the user you are also reviewing and delivering, and will come back only for a product decision, a missing permission, or the merged PR. Skip its hand-back; the gated branch goes straight to review.

## Autonomously

Follow `autonomous-delivery` from its **Review and validate** step onward, under flow `guided-delivery`: review and validation, triage, re-review, the ledger and the lessons run file it writes, `deliver`, auto-merge and the watch. When you hand back the merged PR, tell the user in a line or two which causes this run logged in its lessons file.

The user stays the owner of the agreement and the sketch. When a change or a finding would reopen a decision in either, do not resolve it as lead: stop that work, bring the decision back to the user with your recommendation, update the artifact once they answer, and resume. Every other decision is the lead's, as in `autonomous-delivery`.
