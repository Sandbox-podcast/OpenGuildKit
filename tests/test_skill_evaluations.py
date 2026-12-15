"""Run the offline skill comparison with two synthetic scenarios."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class SkillEvaluationTests(unittest.TestCase):
    def test_issue_736_distinguishes_missing_incomparable_and_unmeasured(self):
        """Issue #736: different checks and unmeasured values must not count as zero."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "compare_skill_evaluations.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cases, left, right = (root / f"{name}.json" for name in ("cases", "left", "right"))
            cases.write_text(json.dumps({"calculate": "total equals 12", "format": "header is present"}), encoding="utf-8")
            baseline = {"variant": "v1", "context": {"fixture": "synthetic-1"}, "trials": [
                {"scenario": "calculate", "check": "total equals 12", "verdict": "pass", "interventions": 0},
                {"scenario": "format", "check": "header is present", "verdict": "fail"},
            ]}
            candidate = {"variant": "v2", "context": baseline["context"], "trials": [
                {"scenario": "calculate", "check": "total equals 12", "verdict": None, "seconds": 2},
            ]}
            command = [sys.executable, str(script), str(cases), str(left), str(right)]
            left.write_text(json.dumps(baseline), encoding="utf-8")
            right.write_text(json.dumps(candidate), encoding="utf-8")
            output = subprocess.check_output(command)
            self.assertEqual(output, subprocess.check_output(command))
            compared, missing = json.loads(output)["scenarios"]
            self.assertEqual(compared["status"], "comparable")
            self.assertEqual(compared["trial_counts"], [1, 1])
            self.assertEqual(compared["first"]["verified_rate"], 1)
            self.assertEqual(compared["first"]["interventions"]["mean"], 0)
            self.assertIsNone(compared["second"]["verified_rate"])
            self.assertEqual(compared["second"]["interventions"]["unknown"], 1)
            self.assertEqual(missing["status"], "missing")
            self.assertIsNone(missing["second"])
            candidate["trials"].append({"scenario": "format", "check": "different", "verdict": "pass"})
            right.write_text(json.dumps(candidate), encoding="utf-8")
            self.assertEqual(json.loads(subprocess.check_output(command))["scenarios"][1]["status"], "different-check")

            left.write_text(json.dumps({**baseline, "context": {"resources": {"limit": 60}}}), encoding="utf-8")
            right.write_text(json.dumps({**candidate, "context": {"resources": {"limit": 60.0}}}), encoding="utf-8")
            self.assertEqual(json.loads(subprocess.check_output(command))["scenarios"][0]["status"], "comparable")

            left.write_text("[]", encoding="utf-8")
            rejected = subprocess.run(command, capture_output=True, check=False)
            self.assertEqual(rejected.returncode, 2)
            self.assertIn(b"report must be a JSON object", rejected.stderr)
            for first_ctx, second_ctx in (
                ({"fixture": False}, {"fixture": 0}), ({"limit": 60}, {"limit": 61}), ({}, {}),
            ):
                with self.subTest(first_ctx=first_ctx, second_ctx=second_ctx):
                    left.write_text(json.dumps({**baseline, "context": first_ctx}), encoding="utf-8")
                    right.write_text(json.dumps({**candidate, "context": second_ctx}), encoding="utf-8")
                    rejected = subprocess.run(command, capture_output=True, check=False)
                    self.assertEqual(rejected.returncode, 2)
                    self.assertIn(b"evaluation context", rejected.stderr)
                    self.assertEqual(rejected.stdout, b"")

            left.write_text(json.dumps(baseline), encoding="utf-8")
            ambiguous = json.dumps(candidate).replace('"fixture": "synthetic-1"', '"fixture": "other", "fixture": "synthetic-1"')
            right.write_text(ambiguous, encoding="utf-8")
            rejected = subprocess.run(command, capture_output=True, check=False)
            self.assertEqual(rejected.returncode, 2)
            self.assertIn(b"Duplicate JSON field", rejected.stderr)


    def test_strict_requires_complete_balanced_cohort(self):
        """Issue #774: unequal or missing observations cannot support strict comparison."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "compare_skill_evaluations.py"
        scenario = {"show-result": "status appears"}
        context = {"fixture": "synthetic-project", "repeats": 2}
        good = {"scenario": "show-result", "check": "status appears", "verdict": "pass"}
        failure = {**good, "verdict": "fail"}
        baseline = {"variant": "with-rule", "context": context, "trials": [good, failure]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cases, left, right = (root / f"{name}.json" for name in ("cases", "left", "right"))
            command = [sys.executable, str(script), str(cases), str(left), str(right)]
            left.write_text(json.dumps(baseline), encoding="utf-8")
            for declared, trial_rows, error in (
                (scenario, [failure, good], None),
                (scenario, [good], b"equal trial counts for show-result: 2 vs 1"),
                (scenario, [good, {**failure, "verdict": None}], b"known verdicts for show-result"),
                (scenario, [], b"show-result: missing"),
                (scenario, [good, {**good, "check": "something else"}], b"show-result: different-check"),
                (scenario, [good, failure, {**good, "scenario": "extra"}], b"undeclared scenarios: extra"),
                ({}, [], b"at least one declared scenario"),
            ):
                with self.subTest(declared=declared, trial_rows=trial_rows, error=error):
                    candidate = {"variant": "without-rule", "context": context, "trials": trial_rows}
                    cases.write_text(json.dumps(declared), encoding="utf-8")
                    right.write_text(json.dumps(candidate), encoding="utf-8")
                    default = subprocess.check_output(command)
                    strict = subprocess.run([*command, "--strict"], capture_output=True, check=False)
                    if error is None:
                        self.assertEqual(strict.returncode, 0)
                        self.assertEqual(strict.stdout, default)
                        self.assertEqual(json.loads(default)["scenarios"][0]["first"]["seconds"]["unknown"], 2)
                    else:
                        self.assertEqual(strict.returncode, 2)
                        self.assertEqual(strict.stdout, b"")
                        self.assertIn(error, strict.stderr)


    def test_many_scenarios_group_trials_in_one_pass(self):
        """Issue #776: comparing many scenarios must not rescan all trials for each scenario."""
        from scripts.compare_skill_evaluations import compare

        class CountedTrial(dict):
            reads = 0

            def __getitem__(self, key):
                if key == "scenario":
                    type(self).reads += 1
                return super().__getitem__(key)

        cases = {f"case-{n:02}": f"check-{n % 4}" for n in range(40)}
        context = {"fixture": "synthetic-2"}
        first = {"variant": "with-rule", "context": context, "trials": []}
        second = {"variant": "without-rule", "context": context, "trials": []}
        for name, check in reversed(tuple(cases.items())):
            for index in range(3):
                trial = {"scenario": name, "check": check, "seconds": index, "verdict": "pass" if index else "fail"}
                first["trials"].append(CountedTrial(trial))
                second["trials"].append(CountedTrial({**trial, "verdict": "pass"}))
        report = compare(cases, first, second, strict=True)
        self.assertEqual([row["scenario"] for row in report["scenarios"]], sorted(cases))
        self.assertTrue(all(row["trial_counts"] == [3, 3] for row in report["scenarios"]))
        self.assertTrue(all(row["first"]["verified"] == 2 and row["second"]["verified"] == 3 for row in report["scenarios"]))
        self.assertLessEqual(CountedTrial.reads, 3 * (len(first["trials"]) + len(second["trials"])))
