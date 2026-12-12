"""Tests for ledger.py through its command line, against a temporary ledger."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LEDGER_PY = Path(__file__).with_name("ledger.py")


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.ledger = Path(self.dir.name) / "ledger.jsonl"

    def run_ledger(self, *args):
        return subprocess.run(
            [sys.executable, "-I", str(LEDGER_PY), *args],
            env={**os.environ, "DELIVERY_LEDGER": str(self.ledger)},
            capture_output=True, text=True,
        )

    def write_lines(self, *entries):
        with self.ledger.open("w") as f:
            for e in entries:
                f.write(json.dumps(e) + "\n")

    def lines(self):
        return [json.loads(l) for l in self.ledger.read_text().splitlines()]


def begin(stage, at, flow="autonomous-implement", repo="o/r", task="t", round=1):
    return {"kind": "stage-begin", "at": at, "repo": repo, "task": task, "round": round, "flow": flow, "stage": stage}


def end(stage, at, outcome="pass", raised=0, accepted=0, flow="autonomous-implement", repo="o/r", task="t", round=1):
    return {"kind": "stage-end", "at": at, "repo": repo, "task": task, "round": round, "flow": flow, "stage": stage,
            "outcome": outcome, "raised": raised, "accepted": accepted}


def finding(source, severity="blocker", repo="o/r", task="t", round=1):
    return {"at": "2026-01-01T10:00:00+00:00", "repo": repo, "task": task, "round": round, "source": source,
            "severity": severity, "cause": "untested-guard", "summary": "a guard", "prevention": "none"}


class StageBegin(LedgerTest):
    def test_appends_a_begin_line_with_round_defaulting_to_one(self):
        result = self.run_ledger("stage", "begin", "--repo", "o/r", "--task", "t", "--flow", "autonomous-implement", "--stage", "gate")

        self.assertEqual(result.returncode, 0, result.stderr)
        line = self.lines()[0]
        self.assertEqual(
            {k: line[k] for k in ("kind", "repo", "task", "round", "flow", "stage")},
            {"kind": "stage-begin", "repo": "o/r", "task": "t", "round": 1, "flow": "autonomous-implement", "stage": "gate"},
        )

    def test_rejects_a_stage_outside_the_fixed_list(self):
        result = self.run_ledger("stage", "begin", "--repo", "o/r", "--task", "t", "--flow", "deliver", "--stage", "lunch")

        self.assertNotEqual(result.returncode, 0, "unknown stage must be refused")
        self.assertFalse(self.ledger.exists(), "nothing may be written for a refused begin")

    def test_rejects_a_flow_outside_the_fixed_list(self):
        result = self.run_ledger("stage", "begin", "--repo", "o/r", "--task", "t", "--flow", "yolo", "--stage", "gate")

        self.assertNotEqual(result.returncode, 0, "unknown flow must be refused")

    def test_rejects_a_second_begin_while_the_first_is_open(self):
        self.write_lines(begin("gate", "2026-01-01T10:00:00+00:00"))

        result = self.run_ledger("stage", "begin", "--repo", "o/r", "--task", "t", "--flow", "autonomous-implement", "--stage", "gate")

        self.assertNotEqual(result.returncode, 0, "duplicate open begin must be refused")
        self.assertEqual(len(self.lines()), 1, "refused begin must not be appended")

    def test_allows_a_new_begin_once_the_previous_attempt_ended(self):
        self.write_lines(begin("gate", "2026-01-01T10:00:00+00:00"), end("gate", "2026-01-01T10:05:00+00:00", "fail"))

        result = self.run_ledger("stage", "begin", "--repo", "o/r", "--task", "t", "--flow", "autonomous-implement", "--stage", "gate")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_allows_the_same_stage_open_in_another_round(self):
        self.write_lines(begin("review", "2026-01-01T10:00:00+00:00", round=1))

        result = self.run_ledger("stage", "begin", "--repo", "o/r", "--task", "t", "--flow", "autonomous-delivery", "--stage", "review", "--round", "2")

        self.assertEqual(result.returncode, 0, result.stderr)


class StageEnd(LedgerTest):
    def test_appends_an_end_line_inheriting_the_flow_from_the_begin(self):
        self.write_lines(begin("code-quality", "2026-01-01T10:00:00+00:00", flow="guided-delivery"))

        result = self.run_ledger("stage", "end", "--repo", "o/r", "--task", "t", "--stage", "code-quality",
                                 "--outcome", "findings", "--raised", "9", "--accepted", "4")

        self.assertEqual(result.returncode, 0, result.stderr)
        line = self.lines()[1]
        self.assertEqual(
            {k: line[k] for k in ("kind", "flow", "stage", "round", "outcome", "raised", "accepted")},
            {"kind": "stage-end", "flow": "guided-delivery", "stage": "code-quality", "round": 1, "outcome": "findings", "raised": 9, "accepted": 4},
        )

    def test_counts_default_to_zero(self):
        self.write_lines(begin("gate", "2026-01-01T10:00:00+00:00"))

        self.run_ledger("stage", "end", "--repo", "o/r", "--task", "t", "--stage", "gate", "--outcome", "pass")

        line = self.lines()[1]
        self.assertEqual((line["raised"], line["accepted"]), (0, 0))

    def test_rejects_an_end_with_no_open_begin(self):
        result = self.run_ledger("stage", "end", "--repo", "o/r", "--task", "t", "--stage", "gate", "--outcome", "pass")

        self.assertNotEqual(result.returncode, 0, "end without begin must be refused")
        self.assertIn("no open begin", result.stderr)
        self.assertFalse(self.ledger.exists(), "nothing may be written for a refused end")

    def test_rejects_an_end_for_a_round_that_was_not_begun(self):
        self.write_lines(begin("gate", "2026-01-01T10:00:00+00:00", round=1))

        result = self.run_ledger("stage", "end", "--repo", "o/r", "--task", "t", "--stage", "gate", "--round", "2", "--outcome", "pass")

        self.assertNotEqual(result.returncode, 0, "end for an unopened round must be refused")

    def test_rejects_an_end_after_the_attempt_already_ended(self):
        self.write_lines(begin("gate", "2026-01-01T10:00:00+00:00"), end("gate", "2026-01-01T10:05:00+00:00"))

        result = self.run_ledger("stage", "end", "--repo", "o/r", "--task", "t", "--stage", "gate", "--outcome", "pass")

        self.assertNotEqual(result.returncode, 0, "second end must be refused")

    def test_rejects_an_outcome_outside_the_fixed_list(self):
        self.write_lines(begin("gate", "2026-01-01T10:00:00+00:00"))

        result = self.run_ledger("stage", "end", "--repo", "o/r", "--task", "t", "--stage", "gate", "--outcome", "meh")

        self.assertNotEqual(result.returncode, 0, "unknown outcome must be refused")

    def test_does_not_accept_a_flow_argument(self):
        self.write_lines(begin("gate", "2026-01-01T10:00:00+00:00"))

        result = self.run_ledger("stage", "end", "--repo", "o/r", "--task", "t", "--stage", "gate", "--outcome", "pass", "--flow", "deliver")

        self.assertNotEqual(result.returncode, 0, "end must not take --flow")


class Stages(LedgerTest):
    def test_prints_minutes_outcome_and_counts_for_a_measured_attempt(self):
        self.write_lines(
            begin("gate", "2026-01-01T10:00:00+00:00"),
            end("gate", "2026-01-01T10:04:30+00:00", "fail", raised=2, accepted=1),
        )

        result = self.run_ledger("stages", "--repo", "o/r", "--task", "t")

        self.assertRegex(result.stdout, r"gate\s+1\s+autonomous-implement\s+4\.5\s+fail\s+2\s+1\s+0")

    def test_reports_a_begin_without_end_as_unmeasured(self):
        self.write_lines(begin("implement", "2026-01-01T10:00:00+00:00"))

        result = self.run_ledger("stages", "--repo", "o/r", "--task", "t")

        self.assertRegex(result.stdout, r"implement\s+1\s+autonomous-implement\s+unmeasured")

    def test_counts_repaired_findings_joined_on_round_and_source(self):
        self.write_lines(
            begin("review", "2026-01-01T10:00:00+00:00", flow="autonomous-delivery"),
            end("review", "2026-01-01T10:10:00+00:00", "findings", raised=3, accepted=2, flow="autonomous-delivery"),
            finding("review", round=1),
            finding("review", round=1, severity="should-fix"),
            finding("review", round=2),
            finding("adversarial-review", round=1),
            finding("review", round=1, task="other"),
        )

        result = self.run_ledger("stages", "--repo", "o/r", "--task", "t")

        self.assertRegex(result.stdout, r"review\s+1\s+autonomous-delivery\s+10\.0\s+findings\s+3\s+2\s+2$", result.stdout)

    def test_pairs_an_end_with_the_begin_of_its_own_round(self):
        self.write_lines(
            begin("review", "2026-01-01T10:00:00+00:00", round=1),
            begin("review", "2026-01-01T10:00:00+00:00", round=2),
            end("review", "2026-01-01T10:05:00+00:00", round=1),
        )

        result = self.run_ledger("stages", "--repo", "o/r", "--task", "t")

        self.assertRegex(result.stdout, r"review\s+1\s+autonomous-implement\s+5\.0")
        self.assertRegex(result.stdout, r"review\s+2\s+autonomous-implement\s+unmeasured")

    def test_shows_only_the_requested_run(self):
        self.write_lines(
            begin("gate", "2026-01-01T10:00:00+00:00", task="t"),
            begin("frame", "2026-01-01T10:00:00+00:00", task="other"),
        )

        result = self.run_ledger("stages", "--repo", "o/r", "--task", "t")

        self.assertNotIn("frame", result.stdout, "another run's stage must not appear")

    def test_says_so_when_the_run_has_no_stages(self):
        result = self.run_ledger("stages", "--repo", "o/r", "--task", "t")

        self.assertEqual(result.stdout.strip(), "no stages logged for o/r t")


class Report(LedgerTest):
    def test_still_reports_findings_without_a_kind_field(self):
        self.write_lines(finding("review"), finding("gate", task="u"))

        result = self.run_ledger("report")

        self.assertIn("2 repair findings across 2 tasks", result.stdout)

    def test_prints_a_per_flow_per_stage_row_with_median_minutes_over_measured_attempts(self):
        self.write_lines(
            begin("gate", "2026-01-01T10:00:00+00:00", task="a"), end("gate", "2026-01-01T10:02:00+00:00", task="a"),
            begin("gate", "2026-01-01T10:00:00+00:00", task="b"), end("gate", "2026-01-01T10:10:00+00:00", task="b"),
            begin("gate", "2026-01-01T10:00:00+00:00", task="c"), end("gate", "2026-01-01T10:30:00+00:00", task="c"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+gate\s+3\s+10\.0\s+0\.0\s+0\.0\s+0\.0\s+0")

    def test_counts_a_task_with_several_attempts_of_a_stage_as_one_run(self):
        self.write_lines(
            begin("gate", "2026-01-01T10:00:00+00:00", round=1), end("gate", "2026-01-01T10:02:00+00:00", "fail", raised=1, round=1),
            begin("gate", "2026-01-01T10:00:00+00:00", round=2), end("gate", "2026-01-01T10:04:00+00:00", "pass", round=2),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+gate\s+1\s+3\.0\s+1\.0\s+0\.0\s+0\.0\s+0")

    def test_averages_raised_and_accepted_over_runs(self):
        self.write_lines(
            begin("code-quality", "2026-01-01T10:00:00+00:00", flow="autonomous-delivery", task="a"),
            end("code-quality", "2026-01-01T10:05:00+00:00", "findings", raised=9, accepted=4, flow="autonomous-delivery", task="a"),
            begin("code-quality", "2026-01-01T10:00:00+00:00", flow="autonomous-delivery", task="b"),
            end("code-quality", "2026-01-01T10:05:00+00:00", "findings", raised=1, accepted=1, flow="autonomous-delivery", task="b"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-delivery\s+code-quality\s+2\s+5\.0\s+5\.0\s+2\.5\s+0\.0\s+0")

    def test_derives_blockers_per_run_from_findings_with_matching_source_and_round(self):
        self.write_lines(
            begin("review", "2026-01-01T10:00:00+00:00", flow="autonomous-delivery"),
            end("review", "2026-01-01T10:05:00+00:00", "findings", raised=3, accepted=3, flow="autonomous-delivery"),
            finding("review", round=1),
            finding("review", round=1),
            finding("review", round=1, severity="should-fix"),
            finding("review", round=2),
            finding("code-quality", round=1),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-delivery\s+review\s+1\s+5\.0\s+3\.0\s+3\.0\s+2\.0\s+0")

    def test_counts_begins_without_end_as_unmeasured_and_not_as_runs(self):
        self.write_lines(
            begin("gate", "2026-01-01T10:00:00+00:00", task="a"), end("gate", "2026-01-01T10:02:00+00:00", task="a"),
            begin("gate", "2026-01-01T10:00:00+00:00", task="b"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+gate\s+1\s+2\.0\s+0\.0\s+0\.0\s+0\.0\s+1")

    def test_keeps_flows_apart_for_the_same_stage(self):
        self.write_lines(
            begin("gate", "2026-01-01T10:00:00+00:00", flow="guided-implement", task="a"),
            end("gate", "2026-01-01T10:01:00+00:00", flow="guided-implement", task="a"),
            begin("gate", "2026-01-01T10:00:00+00:00", flow="autonomous-delivery", task="b"),
            end("gate", "2026-01-01T10:03:00+00:00", flow="autonomous-delivery", task="b"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"guided-implement\s+gate\s+1\s+1\.0")
        self.assertRegex(result.stdout, r"autonomous-delivery\s+gate\s+1\s+3\.0")

    def test_repo_filter_applies_to_stages(self):
        self.write_lines(
            begin("gate", "2026-01-01T10:00:00+00:00", repo="o/r"), end("gate", "2026-01-01T10:01:00+00:00", repo="o/r"),
            begin("frame", "2026-01-01T10:00:00+00:00", repo="o/x"), end("frame", "2026-01-01T10:01:00+00:00", repo="o/x"),
        )

        result = self.run_ledger("report", "--repo", "o/r")

        self.assertNotIn("frame", result.stdout, "another repo's stage must not appear")

    def test_omits_the_stage_table_when_no_stages_are_logged(self):
        self.write_lines(finding("review"))

        result = self.run_ledger("report")

        self.assertNotIn("By flow and stage", result.stdout)

    def test_says_the_ledger_is_empty_when_there_is_nothing(self):
        result = self.run_ledger("report")

        self.assertEqual(result.stdout.strip(), "ledger is empty")


class Tags(LedgerTest):
    def test_ignores_stage_lines(self):
        self.write_lines(finding("review"), begin("gate", "2026-01-01T10:00:00+00:00"))

        result = self.run_ledger("tags")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "1  untested-guard")


if __name__ == "__main__":
    unittest.main()
