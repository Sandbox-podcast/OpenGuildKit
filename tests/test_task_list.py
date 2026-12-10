import json
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from itertools import product
from pathlib import Path
from unittest.mock import patch

from openguildkit.errors import OgkError
from openguildkit.storage import write_json
from openguildkit.tasks import list_tasks
from tests.support import CapturedCli, run_cli

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"


class TaskListTests(CapturedCli, unittest.TestCase):
    cli_output = "stdout"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_json(self.root / "profile.json", json.loads((EXAMPLE / "profile.json").read_text()))
        self.run_cli("init", "--answers", self.root / "profile.json")

    def approved(self, task_id):
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", task_id)
        self.run_cli("task", "consult", task_id, "--answers", EXAMPLE / "answers.json")
        template = json.loads(self.run_cli("task", "template", task_id))
        review = {"consultation_id": template["consultation_id"], **json.loads((EXAMPLE / "review.json").read_text())}
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", task_id, "--file", self.root / "review.json")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=task_id):
            self.run_cli("task", "decide", task_id, "--approve", "--by", "Camille Martin", "--reason", "Agreed")

    def test_tasks_are_listed_by_status_owner_and_period_with_their_next_step(self):
        self.approved("request-status")
        self.run_cli("task", "new", "Show the request history.", "--id", "history")
        rows = {row["id"]: row for row in json.loads(self.run_cli("task", "list", "--json"))}
        self.assertEqual(rows["history"]["status"], "draft")
        self.assertIn("questionnaire", rows["history"]["next"])
        self.assertEqual(rows["request-status"]["owner"], "Camille Martin")
        self.assertIn("record the results", rows["request-status"]["next"])
        approved = json.loads(self.run_cli("task", "list", "--status", "approved", "--json"))
        self.assertEqual([row["id"] for row in approved], ["request-status"])
        self.assertEqual(json.loads(self.run_cli("task", "list", "--owner", "camille martin", "--json"))[0]["id"], "request-status")
        self.assertEqual(json.loads(self.run_cli("task", "list", "--since", "2999-01-01", "--json")), [])

    def test_a_period_that_is_not_a_date_is_refused_for_each_option(self):
        """Issue #380: any text was accepted, so --until listed everything and --since listed nothing."""
        self.run_cli("task", "new", "Show the request history.", "--id", "history")
        for option in ("--since", "--until"):
            for value in ("garbage", "2026-13-45", "2026-02-30", "20261125", ""):
                with self.subTest(option=option, value=value):
                    result = run_cli(self.root, "task", "list", option, value, expect=1)
                    self.assertEqual(result.stdout, "")
                    self.assertTrue(result.stderr.startswith(f"OpenGuildKit [OGK-TASK-006]: {option}: "), result.stderr)
                    self.assertIn("YYYY-MM-DD", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

    def test_period_options_accept_real_calendar_days(self):
        """Issue #380: task list accepted impossible calendar dates."""
        state = self.root / ".openguildkit"
        for year, month, day in product((1, 1900, 2000, 2024, 2026, 9999), (0, 1, 2, 4, 12, 13),
                                        (0, 1, 28, 29, 30, 31, 32)):
            text = f"{year:04}-{month:02}-{day:02}"
            try:
                date(year, month, day)
            except ValueError:
                valid = False
            else:
                valid = True
            for bound in ("since", "until"):
                with self.subTest(bound=bound, value=text):
                    if valid:
                        self.assertEqual(list_tasks(state, **{bound: text}), [])
                    else:
                        with self.assertRaisesRegex(OgkError, f"--{bound}: .* not a real date"):
                            list_tasks(state, **{bound: text})

    def test_the_period_bounds_are_inclusive_days(self):
        self.run_cli("task", "new", "Show the request history.", "--id", "history")
        created = json.loads(self.run_cli("task", "show", "history", "--json"))["created_at"][:10]
        day = date.fromisoformat(created)

        def listed(*period):
            return [row["id"] for row in json.loads(self.run_cli("task", "list", *period, "--json"))]

        self.assertEqual(listed("--since", created), ["history"])
        self.assertEqual(listed("--until", created), ["history"])
        self.assertEqual(listed("--since", created, "--until", created), ["history"])
        self.assertEqual(listed("--since", (day - timedelta(days=1)).isoformat()), ["history"])
        self.assertEqual(listed("--until", (day + timedelta(days=1)).isoformat()), ["history"])
        self.assertEqual(listed("--since", (day + timedelta(days=1)).isoformat()), [])
        self.assertEqual(listed("--until", (day - timedelta(days=1)).isoformat()), [])

    def test_a_follow_up_task_carries_the_previous_decision(self):
        self.approved("request-status")
        self.run_cli("task", "new", "Add request history to the portal.", "--id", "history", "--follows", "request-status")
        self.run_cli("task", "consult", "history", "--answers", EXAMPLE / "answers.json")
        record = json.loads(self.run_cli("task", "show", "history", "--json"))
        self.assertEqual(record["consultation"]["scope"]["follows"]["decision"]["by"], "Camille Martin")
        self.assertEqual(json.loads(self.run_cli("task", "list", "--json"))[0]["follows"], "request-status")
        self.run_cli("task", "new", "x", "--id", "orphan", "--follows", "history", code=1)

    def test_a_selected_record_is_shared_without_internal_reviews(self):
        self.approved("request-status")
        target = self.root / "shared" / "request-status.json"
        self.run_cli("task", "export", "request-status", "--output", target)
        shared = json.loads(target.read_text())
        self.assertEqual(shared["decision"]["by"], "Camille Martin")
        self.assertNotIn("review", shared)
        self.assertNotIn("open_questions", json.dumps(shared))

    def test_issue_574_a_linked_worktree_names_the_repository_folder_that_holds_the_tasks(self):
        """Issue #574: a task opened in the repository folder was unknown in a linked worktree, with no word why."""
        repository, worktree = self.root / "repository", self.root / "session"
        repository.mkdir()

        def git(*args):
            subprocess.run(["git", "-C", str(repository), "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
                           check=True, capture_output=True)

        git("init", "-q", "-b", "main")
        write_json(self.root / "enforce.json", {**json.loads((EXAMPLE / "profile.json").read_text()), "guard": "enforce"})
        run_cli(repository, "init", "--answers", self.root / "enforce.json")
        git("add", "-A")
        git("commit", "-q", "-m", "base")
        run_cli(repository, "task", "new", "--file", EXAMPLE / "brief.md", "--id", "request-status")
        git("worktree", "add", "-q", "-b", "session", str(worktree))
        folder = repository.resolve().as_posix()
        unknown = run_cli(worktree, "task", "show", "request-status", expect=1).stderr
        self.assertIn("linked Git worktree", unknown)
        self.assertIn(f"openguildkit --project {folder} before the subcommand", unknown)
        self.assertIn(f"the task records of the repository folder {folder} (1) are not visible here",
                      run_cli(worktree, "task", "list").stdout)
        edit = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Edit",
                           "tool_input": {"file_path": str(worktree / "app.py")}})
        self.assertIn(folder, run_cli(worktree, "guard", "--hook", "pre-edit", stdin=edit, expect=2).stderr)
        # The repository folder itself says nothing of a worktree.
        self.assertNotIn("worktree", run_cli(repository, "task", "list").stdout)
        self.assertNotIn("worktree", run_cli(repository, "guard", "--hook", "pre-edit", stdin=edit.replace(
            json.dumps(str(worktree))[1:-1], json.dumps(str(repository))[1:-1]), expect=2).stderr)


if __name__ == "__main__":
    unittest.main()
