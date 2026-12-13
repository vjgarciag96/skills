---
name: guided-implement
description: Frame and model a task together with the user in this conversation, then implement and gate it autonomously, stopping at a committed local branch with a report and a stage table. Nothing is pushed, no PR is opened, no reviewer runs. Use when the user wants to shape the agreement and design themselves and then decide by hand what reviews to run and when to open the PR; `guided-delivery` runs this as its first step.
---

Run the first two stages with the user, then run the rest as the lead of `autonomous-implement`. Log every stage under the flow you were invoked as; standalone, that is `guided-implement`. Like that skill, this one ends at the gate: committed on a local branch, nothing pushed, no PR, no reviewers.

## With the user

Run these stages yourself in this conversation. Do not delegate them, and do not answer questions on the user's behalf. Log each with the `stage begin` and `stage end` commands `autonomous-implement` gives.

1. **Frame.** Follow the `frame` skill with the user as the counterpart: prepare quietly, interrogate in rounds with your recommendations, push back, then summarise and confirm. Write `.work/<task-slug>/agreement.md` once the user confirms, and offer to post it as an issue as that skill says.
2. **Model.** Follow the `model` skill with the confirmed agreement as input and the user as reviewer. Write `.work/<task-slug>/sketch.md` once the user agrees, posting it to the issue if there is one. Ignore that skill's instruction to stop after the sketch.
3. **Hand off.** Tell the user in one or two lines that you are now building and gating this autonomously, and that you will come back with the result, for a change that would reopen the agreement or sketch, or with a report if the run blocks. Their approval of the sketch is the go-ahead; do not ask again.

## Autonomously

Follow `autonomous-implement` from its **Implement** step onward, with the accepted `agreement.md` and `sketch.md` as the approved artifacts: its dispatch rules, implement, gate, stage logging, and the same hand-back.

The user stays the owner of the agreement and the sketch. When a change would reopen a decision in either, do not resolve it as lead: stop that work, bring the decision back to the user with your recommendation, update the artifact once they answer, and resume. This rule takes precedence over `autonomous-implement`'s **Never ask**. Every other decision is the lead's, as in `autonomous-implement`.
