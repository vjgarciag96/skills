# skills

Agent skills shared by Claude Code and Codex.

## Install on a new laptop

Clone the repo to `~/.agents/skills`:

```sh
git clone https://github.com/vjgarciag96/skills.git ~/.agents/skills
```

Link each skill into Claude Code and Codex:

```sh
for t in ~/.claude/skills ~/.codex/skills; do
  mkdir -p "$t"
  for s in ~/.agents/skills/*/SKILL.md; do
    d="${s%/SKILL.md}"
    ln -sfn "$d" "$t/$(basename "$d")"
  done
done
```

Run the loop again after pulling a new skill. Restart Claude Code or Codex to pick up changes.

## Flows

Two ways to take a task from a request to a PR. Both log every stage to the delivery ledger (`scripts/ledger.py`), so their costs compare. The guided flows ask you questions while framing and modelling; the autonomous ones never ask, and list the decisions they made for you under `Decisions made for you`, which `deliver` carries into the PR.

- **Light.** `guided-implement` (frame and model with you, then build) or `autonomous-implement` (all delegated) stops at a gated local branch and tells you what it did. You pick the reviews to run by hand (`review`, `adversarial-review`, `code-quality`, `mutate`), then `deliver` pushes the branch and opens the PR with its description and evidence. Nothing merges on its own.
- **Full.** `guided-delivery` or `autonomous-delivery` runs the matching implement flow, then the review tier the diff calls for, repair rounds, `deliver`, and auto-merge pinned to the reviewed head.
