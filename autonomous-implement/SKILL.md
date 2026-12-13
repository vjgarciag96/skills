---
name: autonomous-implement
description: Frame, model, implement and gate a task through delegated child agents, stopping at a committed local branch with a report and a stage table. Never asks the user a question. Nothing is pushed, no PR is opened, no reviewer runs. Use when the user wants the work built without shaping the agreement and design themselves, and wants to decide by hand what reviews to run and when to open the PR; `autonomous-delivery` runs this as its first step.
---

Own the run as lead. Dispatch each stage to a child agent and decide whether its output is ready for the next stage. Repository instructions and the initiating request determine the scope of work. The run ends at the gate: the work is committed on a local branch, `report.md` is written, and nothing is pushed, no PR is opened, and no reviewer is dispatched. The user decides what happens next from the hand-back.

## Never ask

The run asks the user nothing, from its start to its hand-back. No question tool, no question in a message, no turn ended waiting for an answer, from the lead or from any child it dispatches; children bring their questions to the lead, never to the user. Every decision the run meets is the lead's to make:

- **Decide.** Take the option that is easiest to reverse and closest to what the repository already does, and keep going. Record each decision a user might have wanted a say in, with its reason, under a `## Decisions made for you` section of `agreement.md`, so the user can reverse it after the fact.
- **Stop with a report.** When the run cannot go on at all, because a permission or credential is missing, a required validation cannot run, the gate keeps failing, or a blocker finding is still open after the repair rounds, finish what can be finished, end the stage as `blocked`, and hand back with where it stopped and why. A report states what is needed; it does not ask.

Besides a stop with a report, the run ends early only at a limit the user put in the request or the repository instructions; at that limit it hands back, it does not wait for an answer.

## Dispatch

Give each child its role, relevant skill, repository and checkout, base and candidate commit where applicable, input artifacts, scope, and expected output. Resolve skill paths from the installed skills or from this skill's siblings in the shared checkout. Ask for artifact locations, decisions or findings, and validation evidence in the return. Tell every child that its questions and approval checkpoints come to the lead, never to the user, whatever its own skill says; children return to the lead at each of them and at stage completion. The lead owns onward dispatch. Use the host's supported subagent and wait mechanisms. If the host cannot resume a child, dispatch a fresh one with the latest draft, decisions, and the lead's answer or approval. If delegation is unavailable, report the blocked stage.

Keep accepted artifacts under `.work/<task-slug>/` outside commits. For a child in an isolated checkout, pass the accepted artifacts or their contents explicitly and collect its outputs before continuing. Keep one writer per checkout. Integrate an implementation child's commits into the delivery branch before running the gate. Run concurrent stages against the same committed revision, using separate checkouts for jobs that change sources, build state, or fixtures when they would interfere.

## Log every stage

The ledger at `~/.agents/delivery-ledger.jsonl` measures what each stage costs and finds, across every flow. The lead wraps every stage, including the gate, in a begin and an end:

```sh
python3 ~/.agents/skills/scripts/ledger.py stage begin --repo <owner/repo> --task <task-slug> --flow autonomous-implement --stage <stage> [--round N]
python3 ~/.agents/skills/scripts/ledger.py stage end   --repo <owner/repo> --task <task-slug> --stage <stage> --outcome <pass|fail|findings|blocked> [--raised N] [--round N]
```

Stage names here are `frame`, `model`, `implement` and `gate`. Begin right before dispatching or starting the stage and end as soon as its result is in hand. A round is attempted once: a stage that fails and is repeated gets `--round` incremented on both its begin and its end. Use the flow you were invoked as: `guided-implement` when `guided-implement` is running this skill, `autonomous-delivery` or `guided-delivery` when a delivery skill is. A begin with no end shows up as unmeasured, so end a stage even when it blocks.

Every finding that starts a repair cycle, and every gate failure, is logged too:

```sh
python3 ~/.agents/skills/scripts/ledger.py add --repo <owner/repo> --task <task-slug> --round N --source <stage> --severity <blocker|should-fix> --cause <tag> --summary "<one line>" --prevention <none|lint|ci|repo-instructions|skill:<name>>
```

`--source` is the name of the stage that raised the finding (`gate` here, a reviewer's stage name in the delivery flows) or `ci` for a failure CI reported. The ledger derives each stage's accepted findings from these lines, so log a finding under the same round as the stage that raised it. The cause is a kebab-case tag naming the root cause (for example `untested-guard`, `spec-gap-empty-state`, `lint-not-run`); reuse an existing tag when the cause matches, `ledger.py tags` lists them. The prevention is what would have stopped it earlier.

## Frame, model, and implement

1. **Frame.** Dispatch `frame` with the original request and relevant issue context. In this run, the lead is the framing counterpart. The child returns each round of questions with its recommendations, then returns a proposed agreement for confirmation. The lead answers its questions from the request, repository conventions, and available evidence, recording each decision under `## Decisions made for you` as **Never ask** says. Confirm the agreement only once the goal, scope, and observable acceptance criteria are clear. Have the child produce `agreement.md` after confirmation.
2. **Model.** Dispatch `model` with the accepted agreement. The child returns the design, tradeoffs, and questions to the lead. Review it against the agreement and compatibility with existing callers. Return objections or confirm it, then collect the approved `sketch.md`. Keep both stages' issue publishing steps local unless external posting has been authorized for the lead.
3. **Implement.** Dispatch `implement` with the approved artifacts. The child owns local edits, tests, commits where the skill calls for them, and `report.md`. The lead checks that the report covers acceptance criteria and reconciles material design deviations. If a change invalidates the agreement or sketch, send the affected decision back to the corresponding stage before building further.

These role assignments apply within this workflow. An independent invocation of a stage follows that stage's normal interaction rules. Within this workflow, **Never ask** governs every decision and every blocked stage.

## Gate

Once the implementation is integrated, the lead runs the repository's deterministic checks itself on the candidate commit: what CI runs for formatting, lint, typecheck, build, and tests. A failure goes straight back to the implementation child with the output, and is logged as a finding with source `gate`, as **Log every stage** says. After two gate failures on the same cause, stop and hand back with the failure output instead of sending a third repair. No reviewer, and no PR, sees a revision that CI would reject.

## Hand back

Stop after the gate passes. Return to the user:

1. **The change.** The branch, its commits, and a few lines on what was built, taken from `report.md`, with any sketch deviation and anything left open, and the `## Decisions made for you` section from `agreement.md`.
2. **The gate.** The commands run and their result.
3. **This run's stages.** The output of `python3 ~/.agents/skills/scripts/ledger.py stages --repo <owner/repo> --task <task-slug>`.
4. **What is available next**, as commands the user can run by hand: `/review`, `/adversarial-review`, `/code-quality`, `/mutate` for the reviews they want, and `/deliver` to push the branch and open the PR. Recommend which, from the size and kind of the change, in one line. Do not run any of them.
