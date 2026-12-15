"""Replays the setup scenarios of the measurement helper `scripts/onboarding_replay.py` on test data (#667)."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from itertools import product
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
                deployment = {"check": {"passes": True}, "host_check_passed": True}
                report = REPLAY.outcome(session, {"deployment": deployment}, "codex")
                self.assertEqual(report["script_seconds_to_verified_harness"], 10)
                self.assertIsNone(report["script_seconds_to_first_request"])
                draft.assert_called_once_with(session)

    def test_a_weakened_plan_waits_for_a_terminal_and_a_changed_host_file_is_recovered(self):
        approval = self.replay("terminal-approval", "opencode")
        self.assertTrue(approval["needs_terminal"] and approval["terminal_command_given"], approval)
        self.assertEqual((approval["error_code"], approval["wrote_the_profile"]), ("OGK-ONBOARDING-025", False))
        self.assertIsNone(approval["script_seconds_to_verified_harness"])
        self.assertIsNone(approval["script_seconds_to_first_request"])
        self.assertTrue(REPLAY.expected_result("terminal-approval", approval))
        self.assertFalse(REPLAY.expected_result("terminal-approval", {**approval, "wrote_the_profile": True}))
        recovery = self.replay("recoverable-error", "claude-code")
        self.assertEqual((recovery["error_code"], recovery["retry_exit"], recovery["verified_after_recovery"]),
                         ("OGK-ONBOARDING-028", 0, True))
        self.assertFalse(recovery["first_attempt_success"])
        self.assertTrue(REPLAY.expected_result("recoverable-error", recovery))
        self.assertLess(recovery["retry_seconds"], recovery["script_seconds_to_verified_harness"])
        self.assertLess(recovery["script_seconds_to_verified_harness"], recovery["script_seconds_to_first_request"])

    def test_an_unrelated_refusal_does_not_authorise_a_retry(self):
        """Issue #667: a command hint alone was mistaken for a refusal naming the fixture file."""
        with (tempfile.TemporaryDirectory() as folder, patch.object(REPLAY.Session, "answer_all"),
              patch.object(REPLAY.Session, "onboarding") as command):
            command.side_effect = [
                {"payload": {"confirm": "plan"}}, {},
                {"step": {"error": "OGK-ONBOARDING-028"}, "exit": 1,
                 "stderr": "different.toml changed. Run --connect 000000000000"},
            ]
            row = REPLAY.recoverable_error(Path(folder), "codex")
            self.assertFalse(row["refusal_names_the_file"])
            self.assertFalse(REPLAY.expected_result("recoverable-error", row))
            self.assertIsNone(row["retry_exit"])
            self.assertIsNone(row["retry_seconds"])
            self.assertEqual(command.call_count, 3)

    def test_setup_needs_the_host_check_as_well_as_the_project_check(self):
        """Issue #667: a passing project check alone did not establish a working harness."""
        with tempfile.TemporaryDirectory() as folder:
            session = REPLAY.Session(Path(folder))
            for host_verdict in (False, None):
                deployment = {"check": {"passes": True}, "host_check_passed": host_verdict}
                response = {"exit": 0, "payload": {"draft": {"deployment": deployment}}}
                with (patch.object(session, "onboarding", return_value=response) as command,
                      patch.object(REPLAY, "first_request") as draft):
                    row = REPLAY.outcome(session, session.verify("codex"), "codex")
                    self.assertFalse(row["harness_verified"])
                    self.assertIsNone(row["script_seconds_to_verified_harness"])
                    self.assertIsNone(row["script_seconds_to_first_request"])
                    command.assert_called_once_with("verify", "--verify")
                    draft.assert_not_called()

    def test_no_connector_stays_disconnected_when_the_cli_is_already_installed(self):
        """Issue #667: a command on the operator's PATH masked a missing hook dependency."""
        with tempfile.TemporaryDirectory(prefix="ogk-replay-test-") as folder:
            root = Path(folder).resolve()
            installed = REPLAY.Session(root, "installed").environment["PATH"]
            with patch.dict(os.environ, {"PATH": installed}):
                result = REPLAY.no_connector(root, "codex")
            self.assertIs(result["verified"], False, result)
            self.assertIsNone(result["script_seconds_to_verified_harness"])
            self.assertIsNone(result["script_seconds_to_first_request"])
            self.assertTrue(REPLAY.expected_result("no-connector", result))
            for key in ("only_missing_cli", "project_check_expected", "host_check_expected"):
                self.assertFalse(REPLAY.expected_result("no-connector", {**result, key: False}))

    def test_no_connector_rejects_an_independent_project_error(self):
        from openguildkit.hosts import OFF_PATH

        missing_cli = {"code": "host-settings-missing", "level": "error", "message": OFF_PATH}
        unrelated = {"code": "catalog-lock-stale", "level": "error", "message": "Stale catalog lock"}
        original = REPLAY.Session.verify

        def verify(session, host):
            result = original(session, host)
            result["deployment"]["check"]["findings"].append(unrelated)
            return result

        for findings in ([], [unrelated], [{**missing_cli, "message": "Host config missing. " + OFF_PATH}],
                         [missing_cli, unrelated]):
            with self.subTest(findings=findings):
                self.assertFalse(REPLAY.no_connector_project_check(
                    {"passes": False, "findings": findings}, expects_missing_cli=True))
        self.assertTrue(REPLAY.no_connector_project_check(
            {"passes": False, "findings": [missing_cli]}, expects_missing_cli=True))
        with patch.object(REPLAY.Session, "verify", verify):
            row = self.replay("no-connector", "codex")
        self.assertTrue(row["only_missing_cli"])
        self.assertFalse(REPLAY.expected_result("no-connector", row))

    def test_replay_exit_distinguishes_a_missing_draft_from_a_skipped_fixture(self):
        """Issue #667: a broken journey used to exit zero unless determinism also failed."""
        def run(scenario, row):
            with (patch.dict(REPLAY.RUNNERS, {scenario: lambda _root, _host: row.copy()}),
                  patch.object(REPLAY, "environment_report", return_value={}),
                  redirect_stdout(io.StringIO()) as output):
                code = REPLAY.main(["--scenario", scenario, "--host", row["host"]])
            return code, json.loads(output.getvalue())["results"][scenario][0]["matches_expectation"]

        self.assertEqual(run("recoverable-error", {"host": "opencode", "applicable": False}), (0, None))
        self.assertEqual(run("recoverable-error", {"host": "codex", "applicable": False}), (1, False))
        fresh = {"host": "codex", "first_attempt_success": True, "first_request_recorded": True}
        self.assertEqual(run("fresh-express", fresh), (0, True))
        self.assertEqual(run("fresh-express", {**fresh, "first_request_recorded": False}), (1, False))
        self.assertEqual(run("team-profile", {**fresh, "source_recorded": True, "same_plan_as_source": False}),
                         (1, False))
        self.assertEqual(run("interrupted", {**fresh, "draft_kept_by_a_new_process": True, "resumed_at": "review"}),
                         (1, False))
        self.assertEqual(run("expert-personalised", {**fresh, "existing_detected": ["AGENTS.md"],
                                                   "test_script_detected": False}), (1, False))
        repeat = {"host": "codex", "both_verified": True, "same_plan": True, "same_files": True, "files_compared": []}
        self.assertEqual(run("determinism", repeat), (1, False))

    def test_issue_765_replaying_a_scenario_keeps_every_attempt_in_order(self):
        """Issue #765: a later successful replay hid the first failure and returned exit zero."""
        def recovery(_root, host):
            if host == "opencode":
                return {"host": host, "applicable": False}
            return {"host": host, "first_connect_exit": 1, "error_code": "OGK-ONBOARDING-028",
                    "refusal_names_the_file": True, "retry_exit": 0, "verified_after_recovery": True,
                    "first_attempt_success": False, "first_request_recorded": next(outcomes)}

        scenario = "recoverable-error"
        with patch.dict(REPLAY.RUNNERS, {scenario: recovery}), patch.object(REPLAY, "environment_report", return_value={}):
            for first, last in product((False, True), repeat=2):
                outcomes = iter((first, last))
                with self.subTest(first=first, last=last), redirect_stdout(io.StringIO()) as output:
                    code = REPLAY.main(["--scenario", scenario, "--scenario", scenario, "--host", "codex", "--host", "opencode"])
                    rows = json.loads(output.getvalue())["results"][scenario]
                    self.assertEqual(code, int(not (first and last)))
                    self.assertEqual([row["host"] for row in rows], ["codex", "opencode"] * 2)
                    self.assertEqual([row["matches_expectation"] for row in rows], [first, None, last, None])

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
