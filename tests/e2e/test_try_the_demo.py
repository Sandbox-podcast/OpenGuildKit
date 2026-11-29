"""Issue #559: docs/try-the-demo.md replayed. The demo script builds the portal; each step of the tour is run, and each
answer the page quotes is checked against the CLI's real answer and against the page itself.

The person's acts are played the way the CLI's own tests play them: a terminal that answers with the task ID. The
installation (a virtual environment and `pip`) is not replayed: an `openguildkit` launcher on the PATH stands in for it.
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit.cli import main
from tests.support import load_script, openguildkit_on_path, run_cli

REPO = Path(__file__).resolve().parents[2]
PAGE = (REPO / "docs" / "try-the-demo.md").read_text(encoding="utf-8")
TASK = "request-export"
BUTTON = "src/components/Button.css"


def edit_hook(portal: Path) -> str:
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Edit", "cwd": str(portal),
                       "tool_input": {"file_path": str(portal / BUTTON)}})


class TryTheDemoTests(unittest.TestCase):
    def person(self, *arguments: str, typed: str = TASK) -> tuple[int, str]:
        """A command typed at a terminal that answers with the task ID: its exit code and its output, prompt included."""
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
                patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=typed):
            code = main(["--project", str(self.portal), *arguments])
        return code, stdout.getvalue() + stderr.getvalue()

    def quoted(self, text: str, answer: str) -> None:
        """The answer holds the text, and the page quotes that text."""
        self.assertIn(text, answer)
        self.assertIn(text, PAGE)

    def test_the_tour_gives_the_answers_the_page_quotes(self):
        temporary = tempfile.TemporaryDirectory(prefix="ogk-demo-")
        self.addCleanup(temporary.cleanup)
        demo = load_script(REPO / "scripts" / "demo.py")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(demo.main([str(Path(temporary.name) / "demo"), "--no-install", "--no-web",
                                        "--host", "claude-code", "--guard", "observe"]), 0)
        self.portal = portal = Path(temporary.name).resolve() / "demo" / "portal"
        openguildkit_on_path(self)
        run_cli(portal, "host", "apply")  # What the script does after installing the environment.

        listing = run_cli(portal, "task", "list").stdout
        self.quoted("request-export [reviewed] Let customers export their requests as a CSV file.", listing)
        self.quoted("next: Resolve blockers security:1.", listing)
        self.assertEqual(len([line for line in listing.splitlines() if not line.startswith(" ")]), 6)

        summary = run_cli(portal, "task", "show", TASK).stdout
        self.assertEqual(len(summary.strip().splitlines()), 5)
        self.quoted("all of it: openguildkit task show request-export --full", summary)
        self.assertEqual(json.loads(run_cli(portal, "task", "show", TASK, "--full").stdout)["id"], TASK)

        self.quoted("security:1 [open] The export could include requests of other accounts in the same company.",
                    run_cli(portal, "task", "blockers", TASK).stdout)

        decide = ("task", "decide", TASK, "--approve", "--by", "AM", "--reason", "Try it")
        refused = run_cli(portal, *decide, expect=1, stdin="").stderr
        self.quoted("Resolve each blocker before approving: security:1. Clear it with evidence (task clear), waive it if "
                    "the project allows (task waive), or request changes.", refused)

        code, answer = self.person("task", "clear", TASK, "security:1", "--by", "AM", "--evidence",
                                   ".sample/request-export-evidence.md", "--supports",
                                   "Each account exported only its own requests")
        self.assertEqual(code, 0, answer)
        self.quoted("Type request-export to clear security:1 with .sample/request-export-evidence.md:", answer)
        self.quoted("cleared", answer)

        self.quoted("Approval requires a person at an interactive terminal.",
                    run_cli(portal, *decide, expect=1, stdin="").stderr)

        code, answer = self.person("task", "decide", TASK, "--approve", "--by", "AM", "--reason", "Scope agreed")
        self.assertEqual(code, 0, answer)
        self.quoted("3 proceed, 2 revise, 1 insufficient-evidence, 1 block", answer)
        self.quoted("Approving goes against their advice", answer)
        self.quoted("Type request-export to approve the reviewed scope:", answer)
        self.assertIn("approved", answer.splitlines())

        handoff = run_cli(portal, "task", "handoff", TASK).stdout
        self.assertIn("# Approved task handoff", handoff)
        self.assertIn("## Human approval", handoff)

        guard = run_cli(portal, "guard").stdout
        self.assertIn("request-export", guard)
        self.assertIn("request-history", guard)
        self.quoted("does not compare the edited files with a task's scope", guard)

        self.quoted("OpenGuildKit instructions match the project profile.", run_cli(portal, "check").stdout)
        self.quoted("[partial] The agent cannot run the approval command", run_cli(portal, "host", "check").stdout)

        covered = run_cli(portal, "guard", "--hook", "pre-edit", subprocess_mode=True, stdin=edit_hook(portal)).stdout
        self.quoted("approved work in progress: request-export (", covered)
        self.assertIn("request-history (", covered)

        for task in ("request-history", "request-export"):
            code, answer = self.person("task", "revoke", task, "--by", "AM", "--reason", "Try the guard", typed=task)
            self.assertEqual(code, 0, answer)
            self.assertIn(f"The guard no longer counts {task}.", answer)
        self.assertIn("The guard no longer counts request-history.", PAGE)
        reminder = run_cli(portal, "guard", "--hook", "prompt", subprocess_mode=True,
                           stdin=json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "hi", "cwd": str(portal)})).stdout
        self.quoted("no approved task covers new work in this project. If this request changes the project, open a task "
                    "first (openguildkit task new BRIEF), consult the boards and wait for the person's approval before "
                    "editing files.", reminder)
        flagged = run_cli(portal, "guard", "--hook", "pre-edit", subprocess_mode=True, stdin=edit_hook(portal)).stdout
        self.quoted(f"Edit flagged, not blocked (guard: observe): {BUTTON}", flagged)

        run_cli(portal, "profile", "set", "guard", "enforce", "--by", "AM", "--reason", "Try enforce")
        run_cli(portal, "host", "apply")
        refused_edit = run_cli(portal, "guard", "--hook", "pre-edit", subprocess_mode=True, stdin=edit_hook(portal),
                               expect=2)
        self.quoted(f"Edit refused for: {BUTTON}", refused_edit.stdout + refused_edit.stderr)


if __name__ == "__main__":
    unittest.main()
