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
