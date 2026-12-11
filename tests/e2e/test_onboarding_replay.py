"""Replays the setup scenarios of the measurement helper `scripts/onboarding_replay.py` on test data (#667)."""

import tempfile
import unittest
from pathlib import Path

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
        self.assertEqual((result["questions_answered"], result["technical_decisions"]), (5, 1))

    def test_a_weakened_plan_waits_for_a_terminal_and_a_changed_host_file_is_recovered(self):
        approval = self.replay("terminal-approval", "opencode")
        self.assertTrue(approval["needs_terminal"] and approval["terminal_command_given"], approval)
        self.assertEqual((approval["error_code"], approval["wrote_the_profile"]), ("OGK-ONBOARDING-025", False))
        recovery = self.replay("recoverable-error", "claude-code")
        self.assertEqual((recovery["error_code"], recovery["retry_exit"], recovery["verified_after_recovery"]),
                         ("OGK-ONBOARDING-028", 0, True))

    def test_the_report_names_its_conditions_and_holds_no_repository_content(self):
        environment = REPLAY.environment_report()
        for key in ("commit", "os", "python", "node", "claude", "codex", "opencode", "client"):
            self.assertIn(key, environment)
        self.assertNotIn("Team instructions", str(self.replay("interrupted", "opencode")))


if __name__ == "__main__":
    unittest.main()
