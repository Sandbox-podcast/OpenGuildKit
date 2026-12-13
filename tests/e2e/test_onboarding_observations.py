"""Run the observed-session summary through its script entry point."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"


def run_script(script, *args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], input=stdin,
                          capture_output=True, encoding="utf-8", cwd=REPO, check=False, timeout=20)


def fixture(*, verified=90, value=140, outcome="completed", stage=None, host="codex",
            scenario="fresh-express", browser="none", revision="1234567", os="Linux-fixture string not needed in a cohort"):
    return {
        "environment": {"client": "observed session", "host": host, "host_version": "1.2",
                        "browser": browser, "browser_version": "150.0", "commit": revision,
                        "os": os},
        "scenario": scenario, "outcome": outcome, "stopped_before": stage,
        "observed_seconds_to_verified_harness": verified, "observed_seconds_to_first_value": value,
        "elapsed_seconds": max(verified or 0, value or 0) + 10,
        "questions_answered": 4, "technical_decisions": 1,
        "first_attempt_success": True if verified is not None else None,
        "recovered_after_error": None, "setting_found_unaided": None,
        "express_under_120s": True, "first_value_under_300s": True,
    }


class ObservedOnboardingSummaryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def reports(self, *rows):
        paths = []
        for number, row in enumerate(rows):
            path = self.root / f"private-filename-{number}.json"
            path.write_text(json.dumps(row), encoding="utf-8")
            paths.append(path)
        return paths

    def summary(self, *rows):
        result = run_script("onboarding_observations.py", *self.reports(*rows))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("fixture string", result.stdout)
        self.assertNotIn("private-filename", result.stdout)
        return json.loads(result.stdout)

    def test_exact_thresholds_and_unreached_milestones_are_counted_separately(self):
        """Issue #667: simulated first drafts provided no denominator for observed first value."""
        report = self.summary(fixture(), fixture(verified=120, value=300),
                              fixture(verified=100, value=None, outcome="blocked", stage="first_value"),
                              fixture(verified=None, value=None, outcome="abandoned", stage="verified_harness"))
        self.assertEqual(report["sessions"], 4)
        (group,) = report["cohorts"]
        self.assertEqual(group["outcomes"], {"completed": 2, "blocked": 1, "abandoned": 1})
        self.assertEqual(group["stopped_before"]["first_value"], {"blocked": 1, "abandoned": 0})
        self.assertEqual(group["stopped_before"]["verified_harness"], {"blocked": 0, "abandoned": 1})
        self.assertEqual(group["verified_harness"]["median_seconds"], 100)
        self.assertEqual(group["first_value"]["median_seconds"], 220)
        self.assertEqual(group["verified_harness"]["target"],
                         {"strictly_under_seconds": 120, "cohort_sessions": 4, "met": 2, "missed": 1, "not_measured": 1})
        self.assertEqual(group["first_value"]["target"],
                         {"strictly_under_seconds": 300, "cohort_sessions": 4, "met": 1, "missed": 1, "not_measured": 2})
        self.assertEqual(group["first_attempt_success"], {"yes": 3, "no": 0, "not_measured": 1})
        self.assertEqual(group["questions_answered"], {"total": 16, "median": 4})

    def test_cohorts_do_not_mix_browser_host_scenario_platform_or_revision(self):
        """Issue #667: setup conditions must be visible when contrasting multiple runs."""
        rows = [fixture(), fixture(browser="chrome"), fixture(revision="abcdef1"),
                fixture(host="claude-code"), fixture(scenario="interrupted"), fixture(os="Windows-private-device")]
        groups = self.summary(*rows)["cohorts"]
        self.assertEqual(len(groups), 6)
        self.assertEqual({group["platform"] for group in groups}, {"linux", "windows"})
        (interrupted,) = [group for group in groups if group["scenario"] == "interrupted"]
        self.assertIsNone(interrupted["verified_harness"]["target"])
        self.assertEqual(interrupted["first_value"]["target"]["met"], 1)

    def test_rejects_mixed_invalid_and_duplicate_inputs_without_repeating_data(self):
        """Issue #667: only valid participant reports are allowed into observed totals."""
        rows = [{"environment": {"client": "automated simulation"}},
                fixture(verified=True), fixture(verified=float("nan")),
                {**fixture(), "elapsed_seconds": 10**400}, fixture(value=None),
                fixture(verified=99, value=60), {**fixture(), "stopped_before": ["private-marker"]},
                fixture(revision="private-marker")]
        for row in rows:
            with self.subTest(row=row):
                (path,) = self.reports(row)
                result = run_script("onboarding_observations.py", path)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("input 1:", result.stderr)
                self.assertNotIn("private-", result.stderr)
                self.assertEqual(result.stdout, "")
        (path,) = self.reports(fixture())
        result = run_script("onboarding_observations.py", path, path)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("input 2:", result.stderr)

    def test_attempt_verdicts_match_the_verified_milestone(self):
        """Issue #667: a blocked setup must not count as a first-time success or a recovery."""
        blocked = fixture(verified=None, value=None, outcome="blocked", stage="verified_harness")
        for row, allowed in ((fixture(), {(True, None), (False, True)}), (blocked, {(False, False), (None, None)})):
            for first in (True, False, None):
                for recovered in (True, False, None):
                    with self.subTest(outcome=row["outcome"], first=first, recovered=recovered):
                        paths = self.reports({**row, "first_attempt_success": first, "recovered_after_error": recovered})
                        result = run_script("onboarding_observations.py", *paths)
                        if (first, recovered) in allowed:
                            self.assertEqual(result.returncode, 0, result.stderr)
                        else:
                            self.assertEqual(result.returncode, 2, result.stderr)
                            self.assertIn("input 1:", result.stderr)
                            self.assertEqual(result.stdout, "")

    def test_script_accepts_a_report_from_observer_entry_point(self):
        """Issue #667: round trip the real observer format with synthetic terminal responses."""
        observed = run_script("onboarding_replay.py", "--observe", "--host", "codex",
                              "--scenario", "fresh-express", stdin="unknown\nchrome\nunknown\n\n\n\n4\n1\nfirst\nuntested\n")
        self.assertEqual(observed.returncode, 0, observed.stderr)
        (group,) = self.summary(json.loads(observed.stdout))["cohorts"]
        self.assertEqual(group["outcomes"]["completed"], 1)
        self.assertEqual((group["host_version"], group["browser_version"]), ("unknown", "unknown"))
        self.assertEqual(group["verified_harness"]["measured"], 1)
        self.assertEqual(group["first_value"]["measured"], 1)
        self.assertEqual(group["setting_found_unaided"]["not_measured"], 1)
