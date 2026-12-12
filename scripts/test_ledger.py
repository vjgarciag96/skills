"""Tests for ledger.py through its command line, against a temporary ledger."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LEDGER_PY = Path(__file__).with_name("ledger.py")
T0 = "2026-01-01T10:00:00+00:00"


def run(repo="o/r", task="t"):
    """The --repo/--task arguments that name one run on the command line."""
    return ("--repo", repo, "--task", task)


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
        return [json.loads(line) for line in self.ledger.read_text().splitlines()]


def begin(stage, at=T0, flow="autonomous-implement", repo="o/r", task="t", round=1):
    return {"kind": "stage-begin", "at": at, "repo": repo, "task": task, "round": round, "flow": flow, "stage": stage}


def end(stage, at, outcome="pass", raised=0, repo="o/r", task="t", round=1):
    return {"kind": "stage-end", "at": at, "repo": repo, "task": task, "round": round, "stage": stage,
            "outcome": outcome, "raised": raised}


def finding(source, severity="blocker", repo="o/r", task="t", round=1, cause="untested-guard", prevention="none", summary="a guard"):
    return {"at": T0, "repo": repo, "task": task, "round": round, "source": source,
            "severity": severity, "cause": cause, "summary": summary, "prevention": prevention}


ADD_FIELDS = ("--round", "1", "--source", "review", "--severity", "blocker", "--cause", "untested-guard",
              "--summary", "a guard", "--prevention", "none")


class Add(LedgerTest):
    def add(self, *overrides):
        """`add` with valid fields, the pairs in overrides replacing the defaults."""
        fields = dict(zip(ADD_FIELDS[::2], ADD_FIELDS[1::2]))
        fields.update(zip(overrides[::2], overrides[1::2]))
        return self.run_ledger("add", *run(), *[x for pair in fields.items() for x in pair])

    def test_appends_a_finding_line_with_no_kind(self):
        result = self.add()

        self.assertEqual(result.returncode, 0, result.stderr)
        line = self.lines()[0]
        self.assertEqual(
            {k: line[k] for k in ("repo", "task", "round", "source", "severity", "cause", "summary", "prevention")},
            {"repo": "o/r", "task": "t", "round": 1, "source": "review", "severity": "blocker",
             "cause": "untested-guard", "summary": "a guard", "prevention": "none"},
        )
        self.assertNotIn("kind", line, "a finding has no kind field")

    def test_accepts_ci_as_a_source(self):
        result = self.add("--source", "ci")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_a_source_that_is_not_a_stage_name_or_ci(self):
        result = self.add("--source", "reviewer")

        self.assertEqual(result.returncode, 1, "a source outside the stage names must be refused")
        self.assertIn("source", result.stderr)
        self.assertFalse(self.ledger.exists(), "nothing may be written for a refused add")

    def test_rejects_a_cause_that_is_not_a_kebab_case_tag(self):
        result = self.add("--cause", "Untested Guard")

        self.assertEqual(result.returncode, 1, "a cause outside kebab-case must be refused")
        self.assertIn("cause", result.stderr)

    def test_rejects_a_prevention_outside_the_fixed_forms(self):
        result = self.add("--prevention", "hope")

        self.assertEqual(result.returncode, 1, "an unknown prevention must be refused")
        self.assertIn("prevention", result.stderr)

    def test_accepts_a_skill_prevention(self):
        result = self.add("--prevention", "skill:model")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_a_severity_outside_the_fixed_list(self):
        result = self.add("--severity", "nit")

        self.assertNotEqual(result.returncode, 0, "an unknown severity must be refused")

    def test_rejects_a_round_below_one(self):
        result = self.add("--round", "0")

        self.assertEqual(result.returncode, 1, "round 0 must be refused")
        self.assertIn("--round", result.stderr)

    def test_rejects_a_blank_repo(self):
        result = self.run_ledger("add", *run(repo=" "), *ADD_FIELDS)

        self.assertEqual(result.returncode, 1, "a blank repo must be refused")
        self.assertIn("--repo", result.stderr)

    def test_does_not_append_past_an_unknown_kind(self):
        self.write_lines({"kind": "stage-pause", "at": T0, "repo": "o/r", "task": "t", "round": 1, "stage": "gate"})

        result = self.run_ledger("add", *run(), *ADD_FIELDS)

        self.assertEqual(result.returncode, 1, "an unknown kind must stop the command")
        self.assertEqual(len(self.lines()), 1, "nothing may be appended past a bad line")

    def test_rejects_an_empty_task(self):
        result = self.run_ledger("add", *run(task=" "), *ADD_FIELDS)

        self.assertEqual(result.returncode, 1, "a blank task must be refused")
        self.assertIn("--task", result.stderr)


class StageBegin(LedgerTest):
    def begin(self, *args):
        return self.run_ledger("stage", "begin", *run(), "--flow", "autonomous-implement", *args)

    def test_appends_a_begin_line_with_round_defaulting_to_one(self):
        result = self.begin("--stage", "gate")

        self.assertEqual(result.returncode, 0, result.stderr)
        line = self.lines()[0]
        self.assertEqual(
            {k: line[k] for k in ("kind", "repo", "task", "round", "flow", "stage")},
            {"kind": "stage-begin", "repo": "o/r", "task": "t", "round": 1, "flow": "autonomous-implement", "stage": "gate"},
        )

    def test_rejects_a_stage_outside_the_fixed_list(self):
        result = self.begin("--stage", "lunch")

        self.assertNotEqual(result.returncode, 0, "unknown stage must be refused")
        self.assertFalse(self.ledger.exists(), "nothing may be written for a refused begin")

    def test_rejects_a_flow_outside_the_fixed_list(self):
        result = self.run_ledger("stage", "begin", *run(), "--flow", "yolo", "--stage", "gate")

        self.assertNotEqual(result.returncode, 0, "unknown flow must be refused")

    def test_rejects_a_second_begin_while_the_first_is_open(self):
        self.write_lines(begin("gate"))

        result = self.begin("--stage", "gate")

        self.assertEqual(result.returncode, 1, "duplicate open begin must be refused")
        self.assertIn("not ended", result.stderr)
        self.assertEqual(len(self.lines()), 1, "refused begin must not be appended")

    def test_rejects_a_begin_for_a_round_that_already_ended(self):
        self.write_lines(begin("gate"), end("gate", "2026-01-01T10:05:00+00:00", "fail"))

        result = self.begin("--stage", "gate")

        self.assertEqual(result.returncode, 1, "a second attempt at the same round must be refused")
        self.assertIn("increment --round", result.stderr)
        self.assertEqual(len(self.lines()), 2, "refused begin must not be appended")

    def test_allows_the_next_round_once_the_previous_attempt_ended(self):
        self.write_lines(begin("gate"), end("gate", "2026-01-01T10:05:00+00:00", "fail"))

        result = self.begin("--stage", "gate", "--round", "2")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_allows_the_same_stage_open_in_another_round(self):
        self.write_lines(begin("review", round=1))

        result = self.run_ledger("stage", "begin", *run(), "--flow", "autonomous-delivery", "--stage", "review", "--round", "2")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_treats_repo_spellings_with_the_same_last_segment_as_one_run(self):
        self.write_lines(begin("gate", repo="o/r"))

        result = self.run_ledger("stage", "begin", *run(repo="r"), "--flow", "autonomous-implement", "--stage", "gate")

        self.assertEqual(result.returncode, 1, "an open attempt under the other repo spelling must block the begin")

    def test_rejects_a_round_below_one(self):
        result = self.begin("--stage", "gate", "--round", "0")

        self.assertEqual(result.returncode, 1, "round 0 must be refused")
        self.assertIn("--round", result.stderr)

    def test_rejects_an_empty_repo(self):
        result = self.run_ledger("stage", "begin", *run(repo=""), "--flow", "autonomous-implement", "--stage", "gate")

        self.assertEqual(result.returncode, 1, "an empty repo must be refused")
        self.assertIn("--repo", result.stderr)

    def test_rejects_an_empty_task(self):
        result = self.run_ledger("stage", "begin", *run(task=""), "--flow", "autonomous-implement", "--stage", "gate")

        self.assertEqual(result.returncode, 1, "an empty task must be refused")
        self.assertIn("--task", result.stderr)


class StageEnd(LedgerTest):
    def end(self, *args):
        return self.run_ledger("stage", "end", *run(), *args)

    def test_appends_an_end_line_without_a_flow_of_its_own(self):
        self.write_lines(begin("code-quality", flow="guided-delivery"))

        result = self.end("--stage", "code-quality", "--outcome", "findings", "--raised", "9")

        self.assertEqual(result.returncode, 0, result.stderr)
        line = self.lines()[1]
        self.assertEqual(
            {k: line[k] for k in ("kind", "repo", "task", "stage", "round", "outcome", "raised")},
            {"kind": "stage-end", "repo": "o/r", "task": "t", "stage": "code-quality", "round": 1, "outcome": "findings", "raised": 9},
        )
        self.assertNotIn("flow", line, "the flow lives on the begin line only")

    def test_raised_defaults_to_zero(self):
        self.write_lines(begin("gate"))

        self.end("--stage", "gate", "--outcome", "pass")

        self.assertEqual(self.lines()[1]["raised"], 0)

    def test_does_not_accept_an_accepted_count(self):
        self.write_lines(begin("gate"))

        result = self.end("--stage", "gate", "--outcome", "pass", "--accepted", "1")

        self.assertNotEqual(result.returncode, 0, "accepted is derived from add lines, not logged")

    def test_rejects_a_negative_raised_count(self):
        self.write_lines(begin("gate"))

        result = self.end("--stage", "gate", "--outcome", "pass", "--raised", "-1")

        self.assertEqual(result.returncode, 1, "a negative raised count must be refused")
        self.assertIn("--raised", result.stderr)
        self.assertEqual(len(self.lines()), 1, "refused end must not be appended")

    def test_rejects_a_round_below_one(self):
        self.write_lines(begin("gate"))

        result = self.end("--stage", "gate", "--outcome", "pass", "--round", "0")

        self.assertEqual(result.returncode, 1, "round 0 must be refused")
        self.assertIn("--round", result.stderr)

    def test_rejects_an_end_with_no_open_begin(self):
        result = self.end("--stage", "gate", "--outcome", "pass")

        self.assertEqual(result.returncode, 1, "end without begin must be refused")
        self.assertIn("no open begin", result.stderr)
        self.assertFalse(self.ledger.exists(), "nothing may be written for a refused end")

    def test_rejects_an_end_for_a_round_that_was_not_begun(self):
        self.write_lines(begin("gate", round=1))

        result = self.end("--stage", "gate", "--round", "2", "--outcome", "pass")

        self.assertNotEqual(result.returncode, 0, "end for an unopened round must be refused")

    def test_closes_the_begin_of_the_round_given_on_the_command_line(self):
        self.write_lines(begin("gate", round=2))

        result = self.end("--stage", "gate", "--round", "2", "--outcome", "pass")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.lines()[1]["round"], 2)

    def test_closes_a_begin_logged_under_the_other_repo_spelling(self):
        self.write_lines(begin("gate", repo="o/r"))

        result = self.run_ledger("stage", "end", *run(repo="r"), "--stage", "gate", "--outcome", "pass")

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_an_end_after_the_attempt_already_ended(self):
        self.write_lines(begin("gate"), end("gate", "2026-01-01T10:05:00+00:00"))

        result = self.end("--stage", "gate", "--outcome", "pass")

        self.assertNotEqual(result.returncode, 0, "second end must be refused")

    def test_rejects_an_outcome_outside_the_fixed_list(self):
        self.write_lines(begin("gate"))

        result = self.end("--stage", "gate", "--outcome", "meh")

        self.assertNotEqual(result.returncode, 0, "unknown outcome must be refused")

    def test_does_not_accept_a_flow_argument(self):
        self.write_lines(begin("gate"))

        result = self.end("--stage", "gate", "--outcome", "pass", "--flow", "deliver")

        self.assertNotEqual(result.returncode, 0, "end must not take --flow")


class Stages(LedgerTest):
    def test_prints_minutes_outcome_and_counts_for_a_measured_attempt(self):
        self.write_lines(begin("gate"), end("gate", "2026-01-01T10:04:30+00:00", "fail", raised=2))

        result = self.run_ledger("stages", *run())

        self.assertRegex(result.stdout, r"gate\s+1\s+autonomous-implement\s+4\.5\s+fail\s+2\s+0$")

    def test_reports_a_begin_without_end_as_unmeasured(self):
        self.write_lines(begin("implement"))

        result = self.run_ledger("stages", *run())

        self.assertRegex(result.stdout, r"implement\s+1\s+autonomous-implement\s+unmeasured")

    def test_derives_accepted_from_findings_joined_on_round_and_source(self):
        self.write_lines(
            begin("review", flow="autonomous-delivery"),
            end("review", "2026-01-01T10:10:00+00:00", "findings", raised=3),
            finding("review", round=1),
            finding("review", round=1, severity="should-fix"),
            finding("review", round=2),
            finding("adversarial-review", round=1),
            finding("review", round=1, task="other"),
        )

        result = self.run_ledger("stages", *run())

        self.assertRegex(result.stdout, r"review\s+1\s+autonomous-delivery\s+10\.0\s+findings\s+3\s+2$", result.stdout)

    def test_join_ignores_findings_from_another_repo(self):
        self.write_lines(
            begin("review", repo="o/r"), end("review", "2026-01-01T10:10:00+00:00", "findings", raised=1, repo="o/r"),
            finding("review", repo="o/other"),
        )

        result = self.run_ledger("stages", *run())

        self.assertRegex(result.stdout, r"review\s+1\s+autonomous-implement\s+10\.0\s+findings\s+1\s+0$", result.stdout)

    def test_join_matches_repo_spellings_by_their_last_segment(self):
        self.write_lines(
            begin("review", repo="vjgarciag96/skills"), end("review", "2026-01-01T10:10:00+00:00", "findings", raised=1, repo="vjgarciag96/skills"),
            finding("review", repo="skills"),
        )

        result = self.run_ledger("stages", *run(repo="skills"))

        self.assertRegex(result.stdout, r"review\s+1\s+autonomous-implement\s+10\.0\s+findings\s+1\s+1$", result.stdout)

    def test_pairs_an_end_with_the_begin_of_its_own_round(self):
        self.write_lines(begin("review", round=1), begin("review", round=2), end("review", "2026-01-01T10:05:00+00:00", round=1))

        result = self.run_ledger("stages", *run())

        self.assertRegex(result.stdout, r"review\s+1\s+autonomous-implement\s+5\.0")
        self.assertRegex(result.stdout, r"review\s+2\s+autonomous-implement\s+unmeasured")

    def test_shows_only_the_requested_task(self):
        self.write_lines(begin("gate", task="t"), begin("frame", task="other"))

        result = self.run_ledger("stages", *run())

        self.assertNotIn("frame", result.stdout, "another task's stage must not appear")

    def test_shows_only_the_requested_repo(self):
        self.write_lines(begin("gate", repo="o/r"), begin("frame", repo="o/x"))

        result = self.run_ledger("stages", *run())

        self.assertNotIn("frame", result.stdout, "another repo's stage must not appear")

    def test_says_so_when_the_run_has_no_stages(self):
        result = self.run_ledger("stages", *run())

        self.assertEqual(result.stdout.strip(), "no stages logged for o/r t")

    def test_survives_a_stage_end_with_no_begin(self):
        self.write_lines(end("gate", "2026-01-01T10:05:00+00:00"))

        result = self.run_ledger("stages", *run())

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "no stages logged for o/r t")

    def test_exits_naming_the_line_with_an_unknown_kind(self):
        self.write_lines(finding("review"), {"kind": "stage-pause", "at": T0, "repo": "o/r", "task": "t", "round": 1, "stage": "gate"})

        result = self.run_ledger("stages", *run())

        self.assertEqual(result.returncode, 1, "an unknown kind must stop the command")
        self.assertIn("line 2", result.stderr)


class Report(LedgerTest):
    def test_still_reports_findings_without_a_kind_field(self):
        self.write_lines(finding("review"), finding("gate", task="u"))

        result = self.run_ledger("report")

        self.assertIn("2 repair findings across 2 tasks", result.stdout)

    def test_counts_repo_spellings_with_the_same_last_segment_as_one_task(self):
        self.write_lines(finding("review", repo="vjgarciag96/skills"), finding("review", repo="skills"))

        result = self.run_ledger("report")

        self.assertIn("2 repair findings across 1 tasks", result.stdout)

    def test_says_no_repair_findings_when_only_stages_are_logged(self):
        self.write_lines(begin("gate"))

        result = self.run_ledger("report")

        self.assertTrue(result.stdout.startswith("no repair findings"), result.stdout)

    def test_prints_a_per_flow_per_stage_row_with_median_minutes_over_runs(self):
        self.write_lines(
            begin("gate", task="a"), end("gate", "2026-01-01T10:02:00+00:00", task="a"),
            begin("gate", task="b"), end("gate", "2026-01-01T10:10:00+00:00", task="b"),
            begin("gate", task="c"), end("gate", "2026-01-01T10:30:00+00:00", task="c"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+gate\s+3\s+10\.0\s+0\.0\s+0\.0\s+0\.0\s+0\s+0$")

    def test_sums_the_minutes_of_a_task_with_several_attempts_into_one_run(self):
        self.write_lines(
            begin("gate", round=1), end("gate", "2026-01-01T10:02:00+00:00", "fail", raised=1, round=1),
            begin("gate", round=2), end("gate", "2026-01-01T10:04:00+00:00", "pass", round=2),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+gate\s+1\s+6\.0\s+1\.0\s+0\.0\s+0\.0\s+0\s+0$")

    def test_averages_raised_and_derived_accepted_over_runs(self):
        self.write_lines(
            begin("code-quality", flow="autonomous-delivery", task="a"),
            end("code-quality", "2026-01-01T10:05:00+00:00", "findings", raised=9, task="a"),
            finding("code-quality", task="a"), finding("code-quality", task="a", severity="should-fix"),
            begin("code-quality", flow="autonomous-delivery", task="b"),
            end("code-quality", "2026-01-01T10:05:00+00:00", "findings", raised=1, task="b"),
            finding("code-quality", task="b", severity="should-fix"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-delivery\s+code-quality\s+2\s+5\.0\s+5\.0\s+1\.5\s+0\.5\s+0\s+0$")

    def test_derives_blockers_per_run_from_findings_with_matching_source_and_round(self):
        self.write_lines(
            begin("review", flow="autonomous-delivery"),
            end("review", "2026-01-01T10:05:00+00:00", "findings", raised=3),
            finding("review", round=1),
            finding("review", round=1),
            finding("review", round=1, severity="should-fix"),
            finding("review", round=2),
            finding("code-quality", round=1),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-delivery\s+review\s+1\s+5\.0\s+3\.0\s+3\.0\s+2\.0\s+0\s+0$")

    def test_counts_begins_without_end_as_unmeasured_and_not_as_runs(self):
        self.write_lines(
            begin("gate", task="a"), end("gate", "2026-01-01T10:02:00+00:00", task="a"),
            begin("gate", task="b"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+gate\s+1\s+2\.0\s+0\.0\s+0\.0\s+0\.0\s+0\s+1$")

    def test_counts_blocked_attempts_apart_and_not_as_runs(self):
        self.write_lines(
            begin("mutate", task="a"), end("mutate", "2026-01-01T10:02:00+00:00", "pass", task="a"),
            begin("mutate", task="b"), end("mutate", "2026-01-01T10:50:00+00:00", "blocked", raised=7, task="b"),
            finding("mutate", task="b"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+mutate\s+1\s+2\.0\s+0\.0\s+0\.0\s+0\.0\s+1\s+0$")

    def test_prints_a_row_for_a_stage_with_only_unmeasured_attempts(self):
        self.write_lines(begin("frame"))

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+frame\s+0\s+-\s+-\s+-\s+-\s+0\s+1$")

    def test_keeps_flows_apart_for_the_same_stage(self):
        self.write_lines(
            begin("gate", flow="guided-implement", task="a"), end("gate", "2026-01-01T10:01:00+00:00", task="a"),
            begin("gate", flow="autonomous-delivery", task="b"), end("gate", "2026-01-01T10:03:00+00:00", task="b"),
        )

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"guided-implement\s+gate\s+1\s+1\.0")
        self.assertRegex(result.stdout, r"autonomous-delivery\s+gate\s+1\s+3\.0")

    def test_orders_rows_by_flow_then_stage(self):
        self.write_lines(begin("gate", flow="guided-implement"), begin("gate", flow="autonomous-implement"), begin("frame", flow="autonomous-implement"))

        result = self.run_ledger("report")

        self.assertRegex(result.stdout, r"autonomous-implement\s+frame.*\nautonomous-implement\s+gate.*\nguided-implement\s+gate")

    def test_repo_filter_applies_to_stages(self):
        self.write_lines(
            begin("gate", repo="o/r"), end("gate", "2026-01-01T10:01:00+00:00", repo="o/r"),
            begin("frame", repo="o/x"), end("frame", "2026-01-01T10:01:00+00:00", repo="o/x"),
        )

        result = self.run_ledger("report", "--repo", "o/r")

        self.assertNotIn("frame", result.stdout, "another repo's stage must not appear")

    def test_repo_filter_applies_to_findings(self):
        self.write_lines(finding("review", repo="o/r"), finding("gate", repo="o/x"))

        result = self.run_ledger("report", "--repo", "o/r")

        self.assertIn("1 repair findings across 1 tasks", result.stdout)

    def test_repo_filter_matches_by_last_segment(self):
        self.write_lines(finding("review", repo="vjgarciag96/skills"))

        result = self.run_ledger("report", "--repo", "skills")

        self.assertIn("1 repair findings across 1 tasks", result.stdout)

    def test_omits_the_stage_table_when_no_stages_are_logged(self):
        self.write_lines(finding("review"))

        result = self.run_ledger("report")

        self.assertNotIn("By flow and stage", result.stdout)

    def test_survives_a_stage_end_with_no_begin(self):
        self.write_lines(finding("review"), end("gate", "2026-01-01T10:05:00+00:00"))

        result = self.run_ledger("report")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("By flow and stage", result.stdout, "an end with no begin is not an attempt")

    def test_says_the_ledger_is_empty_when_there_is_nothing(self):
        result = self.run_ledger("report")

        self.assertEqual(result.stdout.strip(), "ledger is empty")

    def test_exits_naming_the_line_with_an_unknown_kind(self):
        self.write_lines(finding("review"), finding("review"), {"kind": "stage-pause", "at": T0, "repo": "o/r", "task": "t", "round": 1, "stage": "gate"})

        result = self.run_ledger("report")

        self.assertEqual(result.returncode, 1, "an unknown kind must stop the command")
        self.assertIn("line 3", result.stderr)


class ReportFindings(LedgerTest):
    def test_flags_a_cause_recurring_in_three_findings_over_two_tasks(self):
        self.write_lines(
            finding("review", task="a", summary="first"), finding("review", task="a", summary="second"),
            finding("review", task="b", summary="third"),
        )

        result = self.run_ledger("report")

        self.assertIn("  - untested-guard: 3 findings, e.g. third", result.stdout)

    def test_does_not_flag_three_findings_in_one_task(self):
        self.write_lines(finding("review"), finding("review"), finding("review"))

        result = self.run_ledger("report")

        self.assertIn("Recurring causes, each needs a prevention proposal:\n   none", result.stdout)

    def test_does_not_flag_two_findings_over_two_tasks(self):
        self.write_lines(finding("review", task="a"), finding("review", task="b"))

        result = self.run_ledger("report")

        self.assertIn("Recurring causes, each needs a prevention proposal:\n   none", result.stdout)

    def test_counts_findings_and_tasks_apart_per_cause(self):
        self.write_lines(finding("review", task="a"), finding("review", task="a"), finding("review", task="b"))

        result = self.run_ledger("report")

        self.assertIn("   3  untested-guard  (2 tasks; prevention: none)", result.stdout)

    def test_lists_the_distinct_preventions_of_each_cause(self):
        self.write_lines(
            finding("review", cause="lint-not-run", prevention="lint"),
            finding("review", cause="lint-not-run", prevention="none"),
            finding("review", cause="lint-not-run", prevention="lint"),
            finding("review", cause="spec-gap", prevention="skill:frame"),
        )

        result = self.run_ledger("report")

        self.assertIn("   3  lint-not-run  (1 tasks; prevention: lint, none)\n   1  spec-gap  (1 tasks; prevention: skill:frame)", result.stdout)

    def test_most_repair_rounds_shows_the_highest_round_of_each_task(self):
        self.write_lines(finding("review", round=1), finding("review", round=3), finding("review", round=2), finding("review", task="u", round=2))

        result = self.run_ledger("report")

        self.assertIn("Most repair rounds:\n   3  r t\n   2  r u", result.stdout)


class Tags(LedgerTest):
    def test_ignores_stage_lines(self):
        self.write_lines(finding("review"), begin("gate"))

        result = self.run_ledger("tags")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "1  untested-guard")

    def test_counts_each_cause_and_lists_the_most_frequent_first(self):
        self.write_lines(finding("review", cause="spec-gap"), finding("review", cause="lint-not-run"), finding("gate", cause="lint-not-run"))

        result = self.run_ledger("tags")

        self.assertEqual(result.stdout, "   2  lint-not-run\n   1  spec-gap\n")


if __name__ == "__main__":
    unittest.main()
