# skills lighter-delivery, 2026-12-12

PR: https://github.com/vjgarciag96/skills/pull/6. Repair rounds: 2.

## join-key-unconstrained
The new stage table derived "findings accepted" by joining `add` lines to stage attempts on the finding's source, but `--source` was free text and the skills told the lead to name "the reviewer", so the real ledger's `reviewer` and `code-quality:test-quality` never joined and every row read zero. The sketch named the join without naming the key's vocabulary. Modelling would have caught it by making every join key a closed list on both sides. Found by review, adversarial review, code quality and manual validation at once.

## contradictory-instructions
Reviewers' stage ends were told to carry `--accepted`, but acceptance is decided in triage, a later stage, so a lead could either hold the reviewer stage open through triage or always log zero. The count was already derivable from the `add` lines, so the flag was removed. Modelling would have caught it by asking, for each logged number, which stage knows it at the moment it is logged. Found by adversarial review.

## missing-invariant
A stage could be begun again at a round that had already ended, which double-counted its findings in the join; the duplicate-begin guard only looked at open attempts. The sketch said "two open attempts are never allowed" and the code took "open" literally. Modelling would have caught it by stating the invariant as "one attempt per round". Found by adversarial review.

## missing-validation
Negative `--raised`, round zero and blank repo or task were stored and summed. Tests would have caught it with one rejecting case per numeric or identity flag. Found by adversarial review.

## unit-mismatch
The table counted runs per task but took the median of minutes per attempt, so a short second-round re-review halved a stage's figure. Modelling would have caught it by naming the unit of every column in the sketch. Found by adversarial review and manual validation.

## unnormalised-key
The ledger already held both `owner/repo` and `repo` spellings for the same repository, so joins and the `--repo` filter missed half the data. Framing would have caught it by checking the existing data's shape before designing a key over it. Found by adversarial review and manual validation.

## untested-guard
The join compared repo, task, round and source, but every fixture used one repo, so dropping repo stayed green; the repo filter on `stages`, the integer type of `--round`, the unmeasured-only row and the stray stage-end tolerance were likewise unproven. In the second round, the `add` command turned out to skip the malformed-line check every reader ran, because it never read the file and no test asserted a refused write. A check that every command of a CLI shares needs one test per command. The moved `add` validators and the recurring-cause logic had never had tests at all. Tests would have caught all of these by inverting each guard once while writing it. Found by code quality (test quality).

## one-valued-fixture
The only fixture for a blocked stage attempt had zero findings raised and none logged, so summing the per-run columns over every ended attempt instead of the measured ones stayed green. A fixture that must be excluded needs values that would show if it were included. Found by code quality (test quality) in the re-review.

## duplicated-test-fixture
A begin timestamp literal was copied 32 times and the repo-and-task argument pair 19 times across one new test file. Tests would have caught it by extracting a constant at the second copy. Found by code quality.

## duplicated-instruction
The `ledger.py add` recipe was spelled out in two skills, the ownership rule was restated in `guided-delivery` after `guided-implement` already gave it, and both `describe` and `deliver` said to open the PR. The implementation moved text into new skills without deleting the originals' echoes. Implementing a "described once" rule needs a grep for each moved step before the commit. Found by code quality and review.

## instruction-dropped-in-move
Moving the push step into `deliver` dropped the line telling T3 leads to link the PR after a repair push, which happens outside `deliver`. Implementing a move of prose needs a before-and-after check of every sentence, as review did here. Found by review.

## write-only-field
Stage-end lines copied the flow from the begin, which no reader used. Implementing from a sketch that said "an end may not change the flow" produced a stored field instead of the absence of a flag. Found by code quality.

## spec-gap-no-artifacts
`deliver` without `.work/` artifacts had no task slug for the ledger and no base branch for the PR. Modelling would have caught it by walking the "no artifacts" path the sketch named. Found by manual validation and review.
