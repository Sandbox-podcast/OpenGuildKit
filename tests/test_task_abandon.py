"""task abandon: the person ends a task opened by mistake or no longer wanted, at their terminal; the record stays as
evidence, out of the active lists (issue #618)."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit import audit_log, project_mcp
from openguildkit.agent_workflow import AGENT_WORKFLOW
from openguildkit.cli import command_parser
from openguildkit.hosts import CLAUDE_APPROVAL_RULES, _codex_rules
from openguildkit.storage import read_json, write_json
from openguildkit.web_requests import Refused, check_request
from tests.support import CapturedCli
from tests.test_hosts import claude_denies, codex_forbids

REPO = Path(__file__).resolve().parents[1]
EXAMPLE = REPO / "examples" / "request-status"


class AbandonCase(CapturedCli, unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.init()

    def init(self, **extra):
        write_json(self.root / "profile.json", {**json.loads((EXAMPLE / "profile.json").read_text()), **extra})
        self.run_cli("init", "--answers", self.root / "profile.json")

    def task(self, task_id):
        return read_json(self.root / ".openguildkit" / "tasks" / f"{task_id}.json")

    def abandon(self, task_id, code=0, typed=None, reason="Opened by mistake"):
        return self.run_cli("task", "abandon", task_id, "--by", "Camille", "--reason", reason, code=code,
                            typed=task_id if typed is None else typed)

    def consult(self, task_id):
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", task_id)
        self.run_cli("task", "consult", task_id, "--answers", EXAMPLE / "answers.json")

    def review(self, task_id):
        self.consult(task_id)
        template = json.loads(self.run_cli("task", "template", task_id)[0])
        review = {"consultation_id": template["consultation_id"], **json.loads((EXAMPLE / "review.json").read_text())}
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", task_id, "--file", self.root / "review.json")

    def decide(self, task_id, *outcome):
        self.run_cli("task", "decide", task_id, *outcome, "--by", "Camille", "--reason", "Agreed", typed=task_id)


class AbandonTests(AbandonCase):
    def test_the_person_abandons_a_draft_at_a_terminal_and_the_record_stays(self):
        """Issue #618: a task opened by mistake stayed for ever; the person abandons it, and its record stays."""
        # OGK-TASK-152
        self.run_cli("task", "new", "Export the request status.", "--id", "typo")
        with patch("sys.stdin.isatty", return_value=False):
            _, error = self.run_cli("task", "abandon", "typo", "--by", "Camille", "--reason", "Opened by mistake",
                                    code=1)
        self.assertIn("in their own terminal", error)
        self.abandon("typo", code=1, typed="other")
        self.assertEqual(self.task("typo")["status"], "draft")
        output, error = self.abandon("typo")
        self.assertEqual(output, "abandoned\n")
        task = self.task("typo")
        self.assertEqual((task["status"], task["brief"]), ("abandoned", "Export the request status."))
        self.assertEqual({key: task["abandoned"][key] for key in ("by", "reason", "from")},
                         {"by": "Camille", "reason": "Opened by mistake", "from": "draft"})
        self.assertRegex(task["abandoned"]["at"], r"^\d{4}-\d\d-\d\dT")

    def test_a_task_in_consultation_or_sent_back_can_be_abandoned(self):
        """Issue #618: abandoning is open while no approval holds: draft, consulting and changes-requested."""
        self.consult("consulting")
        self.review("sent-back")
        self.decide("sent-back", "--request-changes")
        for task_id, status in (("consulting", "consulting"), ("sent-back", "changes-requested")):
            with self.subTest(status=status):
                self.assertEqual(self.abandon(task_id)[0], "abandoned\n")
                task = self.task(task_id)
                self.assertEqual((task["status"], task["abandoned"]["from"]), ("abandoned", status))
                self.assertIn("consultation", task)  # The record keeps what it held.
        self.assertEqual(self.task("sent-back")["decision"]["outcome"], "changes-requested")

    def test_a_reviewed_an_approved_a_closed_or_an_abandoned_task_is_refused(self):
        """Issue #618: an approval is withdrawn, not abandoned; a closed task is history; abandoning is done once."""
        # OGK-TASK-150, OGK-TASK-151
        self.review("reviewed")
        self.review("approved")
        self.decide("approved", "--approve")
        self.run_cli("task", "new", "Close the old portal.", "--id", "closed")
        closed = self.task("closed")
        write_json(self.root / ".openguildkit" / "tasks" / "closed.json", {**self.task("approved"), "id": "closed",
                   "status": "done", "completed_at": closed["created_at"],
                   "result": {"checks": [], "closing": {"open_points": []}}})
        self.run_cli("task", "new", "A mistake.", "--id", "gone")
        self.abandon("gone")
        refusals = {"reviewed": "request changes first (openguildkit task decide reviewed --request-changes",
                    "approved": "openguildkit task revoke approved --by INITIALS --reason TEXT",
                    "closed": "Task closed is closed (done)",
                    "gone": "Task gone was abandoned by Camille on"}
        for task_id, words in refusals.items():
            with self.subTest(task=task_id):
                status = self.task(task_id)["status"]
                _, error = self.abandon(task_id, code=1)
                self.assertIn(words, error)
                self.assertEqual(self.task(task_id)["status"], status)
        self.run_cli("task", "new", "Another mistake.", "--id", "blank")
        self.assertIn("say why with --reason", self.abandon("blank", code=1, reason=" ")[1])


    def test_task_list_leaves_an_abandoned_task_out_and_lists_it_with_status_abandoned(self):
        """Issue #618: an abandoned task leaves the active lists (task list, the MCP task_list) and stays listable."""
        self.run_cli("task", "new", "Export the request status.", "--id", "kept")
        self.run_cli("task", "new", "A mistake.", "--id", "gone")
        self.abandon("gone")
        self.assertEqual([row["id"] for row in json.loads(self.run_cli("task", "list", "--json")[0])], ["kept"])
        self.assertNotIn("gone", self.run_cli("task", "list")[0])
        row, = json.loads(self.run_cli("task", "list", "--status", "abandoned", "--json")[0])
        self.assertEqual((row["id"], row["status"], row["owner"], row["decided"]),
                         ("gone", "abandoned", "Camille", "abandoned by Camille"))
        self.assertIn("Opened by mistake", row["next"])
        listed = project_mcp._call(self.root.resolve() / ".openguildkit", "task_list", {})["structuredContent"]
        self.assertEqual([item["id"] for item in listed["tasks"]], ["kept"])


    def test_abandoning_is_an_event_of_the_audit_log_without_the_reason(self):
        """Issue #618: the person's act is logged as a withdrawal is: task.abandoned, the task and who."""
        self.run_cli("task", "new", "A mistake.", "--id", "gone")
        with patch.dict(os.environ, {audit_log.VARIABLE: "1"}):
            self.abandon("gone", reason="Private detail of the client")
        log = self.root / ".openguildkit" / "audit" / "audit.jsonl"
        event, = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual((event["event"], event["task"], event["by"]), ("task.abandoned", "gone", "Camille"))
        self.assertNotIn("Private detail", log.read_text(encoding="utf-8"))
        self.assertEqual(audit_log.verify(log), (1, None))


class AbandonedTaskTests(AbandonCase):
    def init(self, **extra):
        super().init(guard="enforce", **extra)

    def test_an_abandoned_task_covers_no_edit_and_takes_no_more_changes(self):
        """Issue #618: like a closed task, an abandoned one lets no edit through and no command changes it."""
        # OGK-TASK-153
        self.consult("gone")
        self.abandon("gone")
        edit = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Edit",
                           "tool_input": {"file_path": str(self.root / "app.py"), "new_string": "x"}})
        _, error = self.run_cli("guard", "--hook", "pre-edit", stdin=edit, code=2)
        self.assertIn("Edit refused for", error)
        before = self.task("gone")
        for command in (("consult", "gone", "--answers", EXAMPLE / "answers.json"), ("pass", "gone", "security"),
                        ("authorize", "gone", "--action", "public-research", "--target", "example.com", "--deny",
                         "--by", "Camille", "--reason", "No")):
            with self.subTest(action=command[0]):
                _, error = self.run_cli("task", *command, code=1)
                self.assertIn("Task gone was abandoned by Camille on", error)
                self.assertIn('open a new task: openguildkit task new "BRIEF"', error)
        self.assertEqual(self.task("gone"), before)
        self.assertIn("Abandoned by Camille", self.run_cli("task", "show", "gone")[0])


class WaitingTests(AbandonCase):
    def test_a_task_that_waits_for_an_abandoned_one_is_said_blocked_with_the_way_out(self):
        """Issue #618: a task that waits (--after) for an abandoned task waited for ever without a word; task list, its
        --ready form and task show say it is blocked and give the command that gets it out."""
        self.run_cli("task", "new", "Define the API schema.", "--id", "api-schema")
        self.run_cli("task", "new", "Show the status page.", "--id", "portal", "--after", "api-schema")
        self.abandon("api-schema")
        way_out = "openguildkit task abandon portal --by INITIALS --reason TEXT"
        row, = json.loads(self.run_cli("task", "list", "--json")[0])
        self.assertEqual(row["waiting_for"], [{"task": "api-schema", "status": "abandoned"}])
        self.assertIn("api-schema, abandoned", row["blocked"])
        self.assertIn(way_out, row["blocked"])
        self.assertIn("blocked: ", self.run_cli("task", "list")[0])
        output, error = self.run_cli("task", "list", "--ready")
        self.assertNotIn("portal [", output)
        self.assertIn("portal", error)
        self.assertIn(way_out, error)
        shown = self.run_cli("task", "show", "portal")[0]
        self.assertIn("api-schema, abandoned", shown)
        self.assertIn(way_out, shown)


class PageTests(unittest.TestCase):
    def test_the_page_leaves_abandoning_to_the_person_at_a_terminal(self):
        """Issue #618: the page gives the command to type, as for a withdrawal; it never abandons a task itself."""
        argv = ["task", "abandon", "typo", "--by", "Camille", "--reason", "Opened by mistake"]
        with self.assertRaises(Refused) as refused:
            check_request(command_parser().parse_args(argv), argv, Path("/project"))
        self.assertEqual(refused.exception.reason, "abandon-at-terminal")
        self.assertIn("Abandoning a task needs the person at a terminal", str(refused.exception))
        self.assertIn("task abandon typo --by Camille", refused.exception.command)


class AgentRuleTests(unittest.TestCase):
    def test_abandoning_is_denied_to_the_agent_and_named_as_the_persons_act(self):
        """Issue #618: like task revoke, task abandon is in the deny rules host apply writes and in the agent's
        instructions, as the person's act."""
        for command in ("openguildkit task abandon t --by Camille --reason x",
                        "python3 -m openguildkit --project . task abandon t --by Camille --reason x"):
            self.assertTrue(claude_denies(command, CLAUDE_APPROVAL_RULES), command)
            self.assertTrue(codex_forbids(command, _codex_rules()), command)
        self.assertTrue(claude_denies("/srv/venv/bin/openguildkit task abandon t --by C --reason x", CLAUDE_APPROVAL_RULES))
        skills = [REPO / "integrations" / "skills" / "openguildkit" / "SKILL.md",
                  REPO / "src" / "openguildkit" / "agent_files" / "skills" / "openguildkit" / "SKILL.md"]
        for text in (AGENT_WORKFLOW, *(path.read_text(encoding="utf-8") for path in skills)):
            self.assertIn("openguildkit task abandon ID --by INITIALS --reason WHY", " ".join(text.split()))


if __name__ == "__main__":
    unittest.main()
