"""The boards the agent suggests at the routing (issue #637, orientation 1 of RFC #599): the agent records a board the
routing did not select, or two boards that read the same files, with its reason; the suggestion changes no board, and
the person adds the board with --add, as for any change of the boards, or dismisses it.
"""

import json
import tempfile
import unittest
from pathlib import Path

from openguildkit.storage import read_json, write_json
from openguildkit.tasks_record import task_record_problem
from tests.support import CapturedCli

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"
TASK = "request-status"
WHY = "The status comes from the requests table behind the FastAPI endpoint."
SHARED = "Both read app/api/requests.py, where the status query lives."


class SuggestionCase(CapturedCli, unittest.TestCase):
    """The request status example: product, engineering, qa, design, marketing, security and legal are selected, and
    backend is enabled but not selected."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_json(self.root / "profile.json", {**json.loads((EXAMPLE / "profile.json").read_text()), "checks": []})
        self.run_cli("init", "--answers", self.root / "profile.json")
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        self.answers = EXAMPLE / "answers.json"

    def route(self, *options, code=0):
        return self.run_cli("task", "route", TASK, "--answers", self.answers, *options, code=code)

    def record(self) -> dict:
        return read_json(self.root / ".openguildkit" / "tasks" / f"{TASK}.json")

    def suggestions(self, *options) -> list[dict]:
        return json.loads(self.route("--json", *options)[0])["suggestions"]


class SuggestTests(SuggestionCase):
    def test_issue_637_the_agent_suggests_a_board_with_its_reason_and_the_selection_does_not_change(self):
        """Issue #637: the agent could only take the routing's boards or ask the person in the conversation, which
        left no record of its reason."""
        before = json.loads(self.route("--json")[0])["routing"]
        printed, _ = self.route("--suggest", "backend", "--reason", WHY)
        self.assertIn(f"  backend, pending: {WHY} Add: --add backend --reason TEXT.", printed)
        self.assertIn("a suggestion changes no board, only the person adds or dismisses it", printed)
        self.assertIn(f"Dismiss: openguildkit task route {TASK} --answers FILE --dismiss BOARD --reason TEXT.", printed)
        selected = json.loads(self.route("--json")[0])
        self.assertEqual(selected["routing"], before)
        self.assertNotIn("backend", selected["routing"])
        (item,) = selected["suggestions"]
        self.assertEqual((item["boards"], item["reason"], item["state"], item["to_add"]),
                         (["backend"], WHY, "pending", ["backend"]))
        self.assertEqual(self.record()["board_suggestions"][0]["boards"], ["backend"])
        self.assertIsNone(task_record_problem(self.record()))

    def test_issue_637_two_boards_that_read_the_same_files_are_suggested_together(self):
        self.route("--suggest", "security+backend", "--reason", SHARED)
        (item,) = self.suggestions()
        self.assertEqual((item["boards"], item["to_add"]), (["security", "backend"], ["backend"]))
        self.assertIn(f"  security+backend, two boards that read the same files, pending: {SHARED} Add: --add backend "
                      "--reason TEXT.", self.route()[0])

    def test_issue_637_the_person_adds_a_suggested_board_with_add_and_it_reads_as_added(self):
        self.route("--suggest", "backend", "--reason", WHY)
        self.assertEqual(self.suggestions("--add", "backend", "--reason", "Agreed")[0]["state"], "added")
        self.assertIn("Suggested boards waiting for the person: backend", self.run_cli("task", "show", TASK)[0])
        self.run_cli("task", "consult", TASK, "--answers", self.answers, "--add", "backend", "--reason", "Agreed")
        self.assertIn("backend", self.record()["consultation"]["boards"])
        self.assertNotIn("Suggested boards", self.run_cli("task", "show", TASK)[0])
        self.assertNotIn("Suggested boards", self.run_cli("task", "progress", TASK)[0])
        self.assertEqual(self.suggestions()[0]["state"], "added")

    def test_issue_637_a_suggestion_left_pending_at_the_consultation_waits_in_progress_and_show(self):
        self.route("--suggest", "backend", "--reason", WHY)
        self.run_cli("task", "consult", TASK, "--answers", self.answers)
        self.assertNotIn("backend", self.record()["consultation"]["boards"])
        line = f"Suggested boards waiting for the person: backend (openguildkit task route {TASK} gives the reasons)."
        self.assertIn(line, self.run_cli("task", "progress", TASK)[0])
        self.assertIn(f"  {line}", self.run_cli("task", "show", TASK)[0])
        self.assertEqual(self.suggestions()[0]["state"], "pending")

    def test_issue_637_a_suggestion_during_the_consultation_leaves_it_as_it_was(self):
        self.run_cli("task", "consult", TASK, "--answers", self.answers)
        consultation = self.record()["consultation"]
        self.run_cli("task", "route", TASK, "--suggest", "backend", "--reason", WHY)
        self.assertEqual(self.record()["consultation"], consultation)
        self.assertEqual(self.record()["status"], "consulting")

    def test_issue_637_the_person_dismisses_a_suggestion_with_a_reason(self):
        self.route("--suggest", "backend", "--reason", WHY)
        printed, _ = self.route("--dismiss", "backend", "--reason", "The endpoint is unchanged.")
        self.assertIn(f"  backend, dismissed (The endpoint is unchanged.): {WHY}", printed)
        self.assertNotIn("Dismiss:", printed)
        (item,) = self.suggestions()
        self.assertEqual((item["state"], item["dismissed"]["reason"]), ("dismissed", "The endpoint is unchanged."))
        self.assertNotIn("Suggested boards", self.run_cli("task", "show", TASK)[0])
        # Dismissed, it can be suggested again with a new reason.
        self.route("--suggest", "backend", "--reason", "The endpoint now changes too.")
        self.assertEqual([item["state"] for item in self.suggestions()], ["dismissed", "pending"])


class RefusalTests(SuggestionCase):
    def test_issue_637_a_suggestion_needs_its_reason_and_a_command_of_its_own(self):
        # OGK-ROUTE-009
        self.assertIn("Give the --reason of the suggestion", self.route("--suggest", "backend", code=1)[1])
        self.assertIn("Give the --reason of the dismissal", self.route("--dismiss", "backend", code=1)[1])
        # OGK-ROUTE-008
        error = self.route("--suggest", "backend", "--add", "finance", "--reason", WHY, code=1)[1]
        self.assertIn("OGK-ROUTE-008", error)
        self.assertNotIn("board_suggestions", self.record())

    def test_issue_637_a_suggestion_names_one_or_two_enabled_boards_not_all_selected(self):
        # OGK-ROUTE-011
        for value in ("backend+security+qa", "backend+backend", "+backend"):
            with self.subTest(value=value):
                self.assertIn("name one board, or two boards that read the same files",
                              self.route("--suggest", value, "--reason", WHY, code=1)[1])
        # OGK-ROUTE-012
        self.assertIn("Board 'nope' is not enabled", self.route("--suggest", "nope", "--reason", WHY, code=1)[1])
        # OGK-ROUTE-013
        self.assertIn("Board security is already selected", self.route("--suggest", "security", "--reason", WHY, code=1)[1])
        error = self.route("--suggest", "security+qa", "--reason", SHARED, code=1)[1]
        self.assertIn("security and qa both review this task already", error)
        self.assertIn(f"openguildkit task pass {TASK} BOARD --mode sequential", error)
        self.assertNotIn("board_suggestions", self.record())

    def test_issue_637_a_pending_suggestion_is_not_recorded_twice_and_a_dismissal_names_a_pending_one(self):
        self.route("--suggest", "backend", "--reason", WHY)
        # OGK-ROUTE-014
        self.assertIn("backend is already suggested", self.route("--suggest", "backend", "--reason", WHY, code=1)[1])
        # OGK-ROUTE-015
        error = self.route("--dismiss", "finance", "--reason", "No.", code=1)[1]
        self.assertIn("No pending suggestion names finance. Pending: backend.", error)

    def test_issue_637_an_approved_task_keeps_its_boards(self):
        # OGK-ROUTE-010
        self.run_cli("task", "consult", TASK, "--answers", self.answers)
        template = json.loads(self.run_cli("task", "template", TASK)[0])
        write_json(self.root / "review.json", {"consultation_id": template["consultation_id"],
                                               **json.loads((EXAMPLE / "review.json").read_text())})
        self.run_cli("task", "review", TASK, "--file", self.root / "review.json")
        payload = self.run_cli("task", "decision-payload", TASK, "--by", "CM", "--reason", "Agreed")[0]
        # Suggested while the review waits for the decision, the board changes nothing the person signs.
        self.run_cli("task", "route", TASK, "--suggest", "backend", "--reason", WHY)
        self.assertEqual(self.run_cli("task", "decision-payload", TASK, "--by", "CM", "--reason", "Agreed")[0], payload)
        self.run_cli("task", "decide", TASK, "--approve", "--by", "CM", "--reason", "Agreed", typed=TASK)
        error = self.run_cli("task", "route", TASK, "--suggest", "finance", "--reason", WHY, code=1)[1]
        self.assertIn(f"Task {TASK} is approved: its boards no longer change", error)
        self.assertIn(f'openguildkit task new "BRIEF" --follows {TASK}', error)

    def test_issue_637_a_damaged_suggestion_is_named_when_the_task_is_read(self):
        self.route("--suggest", "backend", "--reason", WHY)
        record = self.record()
        record["board_suggestions"][0]["boards"] = "backend"
        self.assertEqual(task_record_problem(record), "board_suggestions[0].boards must be a list")


if __name__ == "__main__":
    unittest.main()
