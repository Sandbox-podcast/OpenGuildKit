"""Replays the setup scenarios of the measurement helper `scripts/onboarding_replay.py` on test data (#667)."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tests.support import load_script

REPLAY = load_script(Path(__file__).resolve().parents[2] / "scripts" / "onboarding_replay.py")


class OnboardingReplayTests(unittest.TestCase):
    def replay(self, scenario, host):
        with tempfile.TemporaryDirectory(prefix="ogk-replay-test-") as folder:
            return REPLAY.RUNNERS[scenario](Path(folder).resolve(), host)

    def test_the_same_choices_give_the_same_plan_and_files_for_a_host(self):
        for host in ("claude-code", "opencode"):
            with self.subTest(host=host):
                result = self.replay("determinism", host)
                self.assertTrue(result["same_plan"] and result["same_files"], result)
                self.assertIn(".openguildkit/project.json", result["files_compared"])

    def test_the_express_path_reports_the_verified_harness_apart_from_the_first_request(self):
        result = self.replay("fresh-express", "claude-code")
        self.assertTrue(result["harness_verified"] and result["first_attempt_success"], result)
        self.assertTrue(result["first_request_recorded"])
        self.assertLess(result["script_seconds_to_verified_harness"], result["script_seconds_to_first_request"])
        self.assertEqual((result["questions_answered"], result["technical_decisions"]), (4, 1))

    def test_script_timing_starts_at_import_and_stops_at_each_reached_milestone(self):
        """Issue #667: an import is part of setup, a later probe is not part of verification."""
        with tempfile.TemporaryDirectory() as folder:
            session = REPLAY.Session(Path(folder))
            session.steps = [{"step": label, "seconds": seconds, "exit": 0}
                             for label, seconds in (("import", 3), ("answer name", 1), ("apply", 1),
                                                    ("connect", 2), ("verify", 3), ("probe", 4))]
            with patch.object(REPLAY, "first_request", return_value={"recorded": False}) as draft:
                report = REPLAY.outcome(session, {"deployment": {"check": {"passes": False}}}, "codex")
                self.assertIsNone(report["script_seconds_to_verified_harness"])
                self.assertIsNone(report["script_seconds_to_first_request"])
                self.assertFalse(report["first_request_recorded"])
                draft.assert_not_called()
                report = REPLAY.outcome(session, {"deployment": {"check": {"passes": True}}}, "codex")
                self.assertEqual(report["script_seconds_to_verified_harness"], 10)
                self.assertIsNone(report["script_seconds_to_first_request"])
                draft.assert_called_once_with(session)

    def test_a_weakened_plan_waits_for_a_terminal_and_a_changed_host_file_is_recovered(self):
        approval = self.replay("terminal-approval", "opencode")
        self.assertTrue(approval["needs_terminal"] and approval["terminal_command_given"], approval)
        self.assertEqual((approval["error_code"], approval["wrote_the_profile"]), ("OGK-ONBOARDING-025", False))
        recovery = self.replay("recoverable-error", "claude-code")
        self.assertEqual((recovery["error_code"], recovery["retry_exit"], recovery["verified_after_recovery"]),
                         ("OGK-ONBOARDING-028", 0, True))

    def test_no_connector_stays_disconnected_when_the_cli_is_already_installed(self):
        """Issue #667: a command on the operator's PATH masked a missing hook dependency."""
        with tempfile.TemporaryDirectory(prefix="ogk-replay-test-") as folder:
            root = Path(folder).resolve()
            installed = REPLAY.Session(root, "installed").environment["PATH"]
            with patch.dict(os.environ, {"PATH": installed}):
                result = REPLAY.no_connector(root, "codex")
            self.assertIs(result["verified"], False, result)

    def test_the_report_names_its_conditions_and_holds_no_repository_content(self):
        environment = REPLAY.environment_report()
        for key in ("commit", "os", "python", "node", "claude", "codex", "opencode", "client"):
            self.assertIn(key, environment)
        self.assertNotIn("Team instructions", str(self.replay("interrupted", "opencode")))


class ObservedSessionTests(unittest.TestCase):
    def record(self, inputs, seconds, scenario="fresh-express"):
        ticks = [1_000_000_000 + int(t * 1_000_000_000) for t in (0, *seconds)]
        with (patch("builtins.input", side_effect=inputs), patch.object(REPLAY.time, "monotonic_ns", side_effect=ticks),
              patch.object(REPLAY, "run", side_effect=AssertionError("unexpected simulation")),
              redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as output):
            self.assertEqual(REPLAY.main(["--observe", "--host", "codex", "--scenario", scenario]), 0)
        return json.loads(output.getvalue())

    def test_strict_targets_share_one_start_and_ignore_invalid_input(self):
        """Issue #667: a draft and script time cannot establish either participant target."""
        for verify, value, hit in ((119.5, 299.5, True), (120, 300, False)):
            with self.subTest(verify=verify, value=value):
                row = self.record(["private text", "1.2.3", "chrome", "144.0", "", "", "", "5", "6", "1",
                                   "first", "yes"], [verify, value])
                self.assertEqual(row["observed_seconds_to_verified_harness"], verify)
                self.assertEqual(row["observed_seconds_to_first_value"], value)
                self.assertIs(row["express_under_120s"], hit)
                self.assertIs(row["first_value_under_300s"], hit)
                self.assertTrue(row["first_attempt_success"] and row["setting_found_unaided"])
                self.assertIsNone(row["recovered_after_error"])
                self.assertEqual((row["questions_answered"], row["technical_decisions"]), (5, 1))
                self.assertNotIn("private text", str(row))
                self.assertEqual(row["environment"]["browser_version"], "144.0")

    def test_stops_have_no_invented_times_and_abandonment_is_not_failure(self):
        """Issue #667: an unobserved endpoint must not look like a record time or a failed check."""
        row = self.record(["unknown", "none", "", "abandoned", "2", "0", "unknown", "untested"], [17])
        self.assertEqual((row["outcome"], row["stopped_before"], row["elapsed_seconds"]),
                         ("abandoned", "verified_harness", 17))
        for field in ("observed_seconds_to_verified_harness", "observed_seconds_to_first_value",
                      "express_under_120s", "first_value_under_300s", "first_attempt_success", "setting_found_unaided"):
            self.assertIsNone(row[field], field)

    def test_first_value_can_be_blocked_after_setup_recovered(self):
        """Issue #667: preserve the first milestone and don't score non-Express setup against two minutes."""
        row = self.record(["2.0", "none", "", "", "blocked", "7", "3", "recovered", "no"], [30, 52], "recoverable-error")
        self.assertEqual((row["outcome"], row["stopped_before"], row["observed_seconds_to_verified_harness"]),
                         ("blocked", "first_value", 30))
        self.assertTrue(row["recovered_after_error"])
        self.assertIs(row["first_attempt_success"], False)
        self.assertIs(row["setting_found_unaided"], False)
        self.assertIsNone(row["express_under_120s"])
        self.assertIsNone(row["observed_seconds_to_first_value"])


if __name__ == "__main__":
    unittest.main()
