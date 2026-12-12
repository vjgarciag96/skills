#!/usr/bin/env python3
"""Record what sends deliveries back for repair and how long each stage takes, and report on both.

The ledger is JSON Lines at $DELIVERY_LEDGER, default ~/.agents/delivery-ledger.jsonl.
A line with no "kind" is a repair finding (`add`). A stage attempt is two lines,
"stage-begin" and "stage-end", for one repo, task, stage and round.
"""

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

LEDGER = Path(os.environ.get("DELIVERY_LEDGER", Path.home() / ".agents" / "delivery-ledger.jsonl"))
SEVERITIES = ("blocker", "should-fix")
PREVENTION = re.compile(r"^(none|lint|ci|repo-instructions|skill:[a-z0-9-]+)$")
TAG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RECURRING_COUNT = 3
RECURRING_TASKS = 2

STAGES = (
    "frame", "model", "implement", "gate",
    "review", "adversarial-review", "code-quality", "mutate", "manual-validation",
    "triage", "repair", "deliver", "merge-wait",
)
FLOWS = ("autonomous-implement", "guided-implement", "autonomous-delivery", "guided-delivery", "deliver")
OUTCOMES = ("pass", "fail", "findings", "blocked")


def read():
    if not LEDGER.exists():
        return []
    with LEDGER.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def append(entry):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a") as f:
        f.write(json.dumps(entry) + "\n")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def findings(entries):
    return [e for e in entries if "kind" not in e]


def attempts(entries):
    """Pair stage-begin and stage-end lines into attempts, in file order.

    An attempt is a dict with the begin's fields plus "end" (the end line or None).
    A stage-end with no open begin is ignored here; `stage end` refuses to write one.
    """
    done = []
    open_by_key = {}
    for e in entries:
        key = (e.get("repo"), e.get("task"), e.get("stage"), e.get("round"))
        if e.get("kind") == "stage-begin":
            open_by_key[key] = dict(e, end=None)
            done.append(open_by_key[key])
        elif e.get("kind") == "stage-end" and key in open_by_key:
            open_by_key.pop(key)["end"] = e
    return done


def minutes(attempt):
    begin = datetime.fromisoformat(attempt["at"])
    end = datetime.fromisoformat(attempt["end"]["at"])
    return (end - begin).total_seconds() / 60


def joined_findings(attempt, all_findings, severity=None):
    return [
        f for f in all_findings
        if (f["repo"], f["task"], f["round"], f["source"]) == (attempt["repo"], attempt["task"], attempt["round"], attempt["stage"])
        and (severity is None or f["severity"] == severity)
    ]


def add(args):
    if not TAG.match(args.cause):
        sys.exit(f"cause must be a kebab-case tag, got {args.cause!r}")
    if not PREVENTION.match(args.prevention):
        sys.exit(f"prevention must be none, lint, ci, repo-instructions or skill:<name>, got {args.prevention!r}")
    append({
        "at": now(),
        "repo": args.repo,
        "task": args.task,
        "round": args.round,
        "source": args.source,
        "severity": args.severity,
        "cause": args.cause,
        "summary": args.summary,
        "prevention": args.prevention,
    })
    print(f"logged {args.cause} to {LEDGER}")


def open_attempt(args):
    for a in attempts(read()):
        if a["end"] is None and (a["repo"], a["task"], a["stage"], a["round"]) == (args.repo, args.task, args.stage, args.round):
            return a
    return None


def stage_begin(args):
    if open_attempt(args) is not None:
        sys.exit(f"{args.stage} round {args.round} already begun for {args.repo} {args.task} and not ended")
    append({
        "kind": "stage-begin",
        "at": now(),
        "repo": args.repo,
        "task": args.task,
        "round": args.round,
        "flow": args.flow,
        "stage": args.stage,
    })
    print(f"began {args.stage} round {args.round} ({args.flow}) in {LEDGER}")


def stage_end(args):
    begun = open_attempt(args)
    if begun is None:
        sys.exit(f"{args.stage} round {args.round} has no open begin for {args.repo} {args.task}")
    append({
        "kind": "stage-end",
        "at": now(),
        "repo": args.repo,
        "task": args.task,
        "round": args.round,
        "flow": begun["flow"],
        "stage": args.stage,
        "outcome": args.outcome,
        "raised": args.raised,
        "accepted": args.accepted,
    })
    print(f"ended {args.stage} round {args.round} {args.outcome} in {LEDGER}")


def table(header, rows):
    rows = [header] + [[str(c) for c in r] for r in rows]
    widths = [max(len(r[i]) for r in rows) for i in range(len(header))]
    for r in rows:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())


def stages(args):
    entries = read()
    run = [a for a in attempts(entries) if (a["repo"], a["task"]) == (args.repo, args.task)]
    if not run:
        print(f"no stages logged for {args.repo} {args.task}")
        return
    fs = findings(entries)
    rows = []
    for a in run:
        if a["end"] is None:
            rows.append([a["stage"], a["round"], a["flow"], "unmeasured", "-", "-", "-", len(joined_findings(a, fs))])
        else:
            e = a["end"]
            rows.append([a["stage"], a["round"], a["flow"], f"{minutes(a):.1f}", e["outcome"], e["raised"], e["accepted"], len(joined_findings(a, fs))])
    print(f"Stages for {args.repo} {args.task}:")
    table(["stage", "round", "flow", "minutes", "outcome", "raised", "accepted", "repaired"], rows)


def tags(_):
    for cause, n in Counter(e["cause"] for e in findings(read())).most_common():
        print(f"{n:4}  {cause}")


def report_findings(entries):
    by_cause = defaultdict(list)
    for e in entries:
        by_cause[e["cause"]].append(e)
    rounds = defaultdict(int)
    for e in entries:
        key = (e["repo"], e["task"])
        rounds[key] = max(rounds[key], e["round"])

    print(f"{len(entries)} repair findings across {len(rounds)} tasks\n")
    print("By source:")
    for source, n in Counter(e["source"] for e in entries).most_common():
        print(f"{n:4}  {source}")
    print("\nBy cause:")
    for cause, es in sorted(by_cause.items(), key=lambda kv: -len(kv[1])):
        tasks = {(e["repo"], e["task"]) for e in es}
        preventions = sorted({e["prevention"] for e in es})
        print(f"{len(es):4}  {cause}  ({len(tasks)} tasks; prevention: {', '.join(preventions)})")
    print("\nMost repair rounds:")
    for (repo, task), n in sorted(rounds.items(), key=lambda kv: -kv[1])[:5]:
        print(f"{n:4}  {repo} {task}")

    recurring = [
        (cause, es) for cause, es in by_cause.items()
        if len(es) >= RECURRING_COUNT and len({(e["repo"], e["task"]) for e in es}) >= RECURRING_TASKS
    ]
    print("\nRecurring causes, each needs a prevention proposal:")
    if not recurring:
        print("   none")
    for cause, es in recurring:
        print(f"  - {cause}: {len(es)} findings, e.g. {es[-1]['summary']}")


def report_stages(all_attempts, all_findings):
    by_flow_stage = defaultdict(list)
    for a in all_attempts:
        by_flow_stage[(a["flow"], a["stage"])].append(a)

    print("\nBy flow and stage (runs are tasks with a measured attempt; per-run figures are over those):")
    rows = []
    for flow in FLOWS:
        for stage in STAGES:
            group = by_flow_stage.get((flow, stage))
            if not group:
                continue
            measured = [a for a in group if a["end"] is not None]
            runs = {(a["repo"], a["task"]) for a in measured}
            unmeasured = len(group) - len(measured)
            if not runs:
                rows.append([flow, stage, 0, "-", "-", "-", "-", unmeasured])
                continue
            n = len(runs)
            raised = sum(a["end"]["raised"] for a in measured)
            accepted = sum(a["end"]["accepted"] for a in measured)
            blockers = sum(len(joined_findings(a, all_findings, "blocker")) for a in measured)
            rows.append([
                flow, stage, n,
                f"{median(minutes(a) for a in measured):.1f}",
                f"{raised / n:.1f}", f"{accepted / n:.1f}", f"{blockers / n:.1f}",
                unmeasured,
            ])
    table(["flow", "stage", "runs", "median min", "raised/run", "accepted/run", "blockers/run", "unmeasured"], rows)


def report(args):
    entries = read()
    if args.repo:
        entries = [e for e in entries if e["repo"] == args.repo]
    if not entries:
        print("ledger is empty")
        return
    fs = findings(entries)
    if fs:
        report_findings(fs)
    else:
        print("no repair findings")
    all_attempts = attempts(entries)
    if all_attempts:
        report_stages(all_attempts, fs)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(required=True)

    p = sub.add_parser("add", help="log one finding that started a repair cycle")
    p.add_argument("--repo", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--round", required=True, type=int)
    p.add_argument("--source", required=True, help="reviewer, gate, or ci")
    p.add_argument("--severity", required=True, choices=SEVERITIES)
    p.add_argument("--cause", required=True, help="kebab-case root cause tag")
    p.add_argument("--summary", required=True)
    p.add_argument("--prevention", required=True)
    p.set_defaults(run=add)

    p = sub.add_parser("stage", help="mark the begin or end of a stage attempt")
    stage_sub = p.add_subparsers(required=True)
    b = stage_sub.add_parser("begin", help="open a stage attempt")
    b.add_argument("--repo", required=True)
    b.add_argument("--task", required=True)
    b.add_argument("--flow", required=True, choices=FLOWS)
    b.add_argument("--stage", required=True, choices=STAGES)
    b.add_argument("--round", type=int, default=1)
    b.set_defaults(run=stage_begin)
    e = stage_sub.add_parser("end", help="close the open attempt of a stage; the flow comes from its begin")
    e.add_argument("--repo", required=True)
    e.add_argument("--task", required=True)
    e.add_argument("--stage", required=True, choices=STAGES)
    e.add_argument("--round", type=int, default=1)
    e.add_argument("--outcome", required=True, choices=OUTCOMES)
    e.add_argument("--raised", type=int, default=0, help="findings the stage raised")
    e.add_argument("--accepted", type=int, default=0, help="findings the lead accepted for repair")
    e.set_defaults(run=stage_end)

    p = sub.add_parser("stages", help="print one run's stage table")
    p.add_argument("--repo", required=True)
    p.add_argument("--task", required=True)
    p.set_defaults(run=stages)

    p = sub.add_parser("tags", help="list cause tags already in use")
    p.set_defaults(run=tags)

    p = sub.add_parser("report", help="summarize causes, flag recurring ones, and compare stages across flows")
    p.add_argument("--repo")
    p.set_defaults(run=report)

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
