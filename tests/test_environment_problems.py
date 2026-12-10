"""What kept a board from reviewing as its brief intends (issue #595), and how long ago a started pass began (#594).

A board's entry can carry `environment_problems`: `task submit` prints them, `task challenge` lists them before the
decision and `task retro` keeps them with the closed task. `task progress` says how long ago each started pass began.
"""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit.board_entries import validate_board_entry
from openguildkit.catalog import load_catalog
from openguildkit.consultation import consult
from openguildkit.project import validate_profile
from openguildkit.project_rules import resolved_profile
from openguildkit.retro import facts_of_record, facts_of_task, project_summary, render_project, render_task, task_retro
from openguildkit.storage import write_json
from tests.support import CapturedCli
from tests.test_retro import closed, entry, profile_and_catalog, record_of

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"
TASK = "request-status"
MISSING = "The brief names src/status.js, which does not exist in the project."
REFUSED = "npm test fails: the registry refuses the install."
# 2026-12-08 10:00:00 UTC, on the record clock that dates a pass.
EPOCH = 1_796_724_000


def example_entries() -> dict:
    return {item["id"]: item for item in json.loads((EXAMPLE / "review.json").read_text())["boards"]}


class EntryTests(unittest.TestCase):
    def setUp(self):
        catalog = load_catalog()
        profile = resolved_profile(validate_profile(json.loads((EXAMPLE / "profile.json").read_text()), catalog), catalog)
        task = {"id": TASK, "brief": (EXAMPLE / "brief.md").read_text(),
                "answers": json.loads((EXAMPLE / "answers.json").read_text())}
        self.consultation = consult(profile, catalog, task)
        self.entry = copy.deepcopy(example_entries()["security"])

    def test_issue_595_an_entry_keeps_the_problems_with_the_environment_its_board_reports(self):
        """Issue #595: a board that met a missing file or a failing command had nowhere to say so but its open
        questions."""
        self.entry["environment_problems"] = [MISSING, f"  {REFUSED}  "]
        validated = validate_board_entry(self.consultation, self.entry)
        self.assertEqual(validated["environment_problems"], [MISSING, REFUSED])

    def test_issue_595_an_entry_without_problems_reads_as_before(self):
        self.assertNotIn("environment_problems", validate_board_entry(self.consultation, self.entry))
        self.entry["environment_problems"] = []
        self.assertNotIn("environment_problems", validate_board_entry(self.consultation, self.entry))

    def test_issue_595_problems_that_are_not_a_list_of_sentences_are_refused_with_what_to_write(self):
        # OGK-BOARD-030
        for value in ("A missing file.", [MISSING] * 11):
            self.entry["environment_problems"] = value
            with self.assertRaisesRegex(ValueError, r"security\.environment_problems: got .*; expected a list of at "
                                                    r"most 10 sentences"):
                validate_board_entry(self.consultation, self.entry)
        self.entry["environment_problems"] = [MISSING, ""]
        with self.assertRaisesRegex(ValueError, r"security\.environment_problems\[2\]"):
            validate_board_entry(self.consultation, self.entry)


class CommandTests(CapturedCli, unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_json(self.root / "profile.json", {**json.loads((EXAMPLE / "profile.json").read_text()), "checks": []})
        self.run_cli("init", "--answers", self.root / "profile.json")
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        self.run_cli("task", "consult", TASK, "--answers", EXAMPLE / "answers.json")
        self.boards = json.loads(self.run_cli("task", "show", TASK, "--json")[0])["consultation"]["boards"]

    def test_issue_594_progress_says_how_long_ago_a_started_pass_began(self):
        """Issue #594: an agent running passes in parallel could not tell a pass still under way from a lost one."""
        board = self.boards[0]
        with patch.dict(os.environ, {"SOURCE_DATE_EPOCH": str(EPOCH)}):
            self.run_cli("task", "pass", TASK, board, "--mode", "subagent")
        with patch.dict(os.environ, {"SOURCE_DATE_EPOCH": str(EPOCH + 12 * 60 + 30)}):
            text = self.run_cli("task", "progress", TASK)[0]
            items = json.loads(self.run_cli("task", "progress", TASK, "--json")[0])
        with patch.dict(os.environ, {"SOURCE_DATE_EPOCH": str(EPOCH + 2 * 3600 + 5 * 60)}):
            later = self.run_cli("task", "progress", TASK)[0]
        self.assertIn(f"{board}: started (mode subagent, attempts 1, started 12 min ago)", text)
        self.assertIn(f"{board}: started (mode subagent, attempts 1, started 2 h 05 min ago)", later)
        started = next(item for item in items if item["board"] == board)
        self.assertEqual(started["started_at"], "2026-12-08T10:00:00+00:00")
        self.assertNotIn("started_at", next(item for item in items if item["board"] == self.boards[1]))

    def test_issue_595_submit_prints_the_problems_and_the_decision_brief_lists_them(self):
        board = "security" if "security" in self.boards else self.boards[0]
        self.run_cli("task", "pass", TASK, board)
        submitted = {**copy.deepcopy(example_entries()[board]), "environment_problems": [MISSING]}
        write_json(self.root / "entry.json", submitted)
        printed, note = self.run_cli("task", "submit", TASK, "--file", self.root / "entry.json")
        self.assertEqual(printed.strip(), "done")
        self.assertIn(f"Problem with the environment, kept for the person: {MISSING}", note)

        template = json.loads(self.run_cli("task", "template", TASK)[0])
        review = {"consultation_id": template["consultation_id"], **json.loads((EXAMPLE / "review.json").read_text())}
        review["boards"] = [item for item in review["boards"] if item["id"] in self.boards]
        next(item for item in review["boards"] if item["id"] == board)["environment_problems"] = [MISSING, REFUSED]
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", TASK, "--file", self.root / "review.json")
        brief = self.run_cli("task", "challenge", TASK)[0]
        self.assertIn("Problems with the environment the boards reported (2)", brief)
        self.assertIn(f"Environment, {board}: {REFUSED}", brief)

    def test_progress_shows_environment_problems_before_and_after_the_review(self):
        """Issue #637: council progress keeps environment problems visible while the other passes are open."""
        board = self.boards[0]
        self.run_cli("task", "pass", TASK, board)
        submitted = {**copy.deepcopy(example_entries()[board]), "environment_problems": [MISSING]}
        write_json(self.root / "entry.json", submitted)
        self.run_cli("task", "submit", TASK, "--file", self.root / "entry.json")
        progress = json.loads(self.run_cli("task", "progress", TASK, "--json")[0])
        self.assertEqual(next(item for item in progress if item["board"] == board)["environment_problems"], [MISSING])
        self.assertIn(f"Environment: {MISSING}", self.run_cli("task", "progress", TASK)[0])
        self.assertNotIn("environment_problems", next(item for item in progress if item["status"] == "missing"))

        template = json.loads(self.run_cli("task", "template", TASK)[0])
        review = {"consultation_id": template["consultation_id"], **json.loads((EXAMPLE / "review.json").read_text())}
        review["boards"] = [item for item in review["boards"] if item["id"] in self.boards]
        next(item for item in review["boards"] if item["id"] == board)["environment_problems"] = [REFUSED]
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", TASK, "--file", self.root / "review.json")
        progress = json.loads(self.run_cli("task", "progress", TASK, "--json")[0])
        completed = next(item for item in progress if item["board"] == board)
        self.assertEqual(completed["in"], "review")
        self.assertEqual(completed["environment_problems"], [REFUSED])

    def test_task_environment_reports_are_visible_before_closing_and_omit_causes_from_inventory(self):
        """Issue #629: an agent can name an environment problem even before a task reaches implementation."""
        token = "gh" + "p_" + ("Zy" * 18)
        report = ("task", "report-environment", TASK, "--phase", "implementation", "--kind", "access-refused",
                  "--cause", f"The test service refused the request using {token}")
        self.run_cli(*report)
        self.run_cli(*report)
        task = json.loads(self.run_cli("task", "show", TASK, "--json")[0])
        self.assertEqual(task["status"], "consulting")
        self.assertEqual(len(task["environment_problems"]), 1)
        incident = task["environment_problems"][0]
        self.assertEqual((incident["phase"], incident["kind"], incident["status"]),
                         ("implementation", "access-refused", "consulting"))
        self.assertIn("The test service refused the request", incident["cause"])
        self.assertNotIn(token, incident["cause"])
        write_json(self.root / "team.json", {"guard": "observe", "inventory_owners": ["CM"]})
        output = self.run_cli("projects", self.root, "--team-profile", self.root / "team.json", "--as", "CM", "--json")[0]
        incidents = json.loads(output)["projects"][0]["environment_incidents"]
        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0]["current_status"], "consulting")
        self.assertEqual(incidents[0]["kind"], "access-refused")
        self.assertIn(f"task show {TASK} --full", incidents[0]["diagnostic"])
        self.assertNotIn("cause", incidents[0])
        self.assertNotIn(token, output)
        _, error = self.run_cli("task", "report-environment", TASK, "--phase", "framing",
                                "--kind", "unavailable-tool", "--cause", " ", code=1)
        self.assertIn("OGK-ENVIRONMENT-001", error)

    def test_issue_595_the_pass_says_when_to_report_a_problem_with_the_environment(self):
        brief = self.run_cli("task", "pass", TASK, self.boards[0])[0]
        self.assertIn('add "environment_problems": one sentence for each', brief)


class RetroTests(unittest.TestCase):
    def task(self, task_id="t1", problems=(MISSING,)):
        task = closed(task_id, boards={"security": "revise", "qa": "proceed"})
        task["review"]["boards"][0]["environment_problems"] = list(problems)
        return task

    def test_issue_595_the_retrospective_of_a_task_lists_what_its_boards_reported(self):
        retro = task_retro(facts_of_task(self.task()))
        self.assertEqual(retro["environment_problems"], [{"board": "security", "problem": MISSING}])
        lines = render_task(retro)
        self.assertIn("Problems with the environment the boards reported (1):", lines)
        self.assertIn(f"  security: {MISSING}", lines)

    def test_issue_595_the_project_retrospective_names_the_tasks_with_problems(self):
        profile, catalog = profile_and_catalog()
        facts = [facts_of_task(self.task("t1")), facts_of_task(self.task("t2", problems=())),
                 facts_of_task(self.task("t3", problems=(REFUSED,)))]
        summary = project_summary(facts, 2, profile, catalog, {})
        self.assertEqual(summary["environment"], ["t1", "t3"])
        line = next(line for line in render_project(summary) if line.startswith("Boards reported problems"))
        self.assertIn("in 2 closed tasks (t1, t3)", line)

    def test_issue_595_an_exported_record_does_not_carry_them_and_a_task_without_them_says_nothing(self):
        self.assertIsNone(facts_of_record(record_of(self.task()))["environment"])
        lines = render_task(task_retro(facts_of_task(closed("t4", boards={"qa": "proceed"}))))
        self.assertFalse(any("environment" in line for line in lines))
        self.assertEqual(entry("qa")["id"], "qa")


if __name__ == "__main__":
    unittest.main()
