"""Issue #559: scripts/demo.py builds the demo in one folder, sets the host and the guard, and says how to enter it."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tests.support import load_script, run_cli

REPO = Path(__file__).resolve().parents[1]


class DemoScriptTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="ogk-demo-script-")
        self.addCleanup(temporary.cleanup)
        self.demo = Path(temporary.name).resolve() / "demo"
        self.script = load_script(REPO / "scripts" / "demo.py")

    def build(self, *options: str) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(self.script.main([str(self.demo), "--no-install", "--no-web", *options]), 0)
        return out.getvalue()

    def profile(self) -> dict:
        return json.loads((self.demo / "portal" / ".openguildkit" / "project.json").read_text(encoding="utf-8"))

    def test_the_demo_builds_a_portal_with_six_tasks_and_no_environment(self):
        printed = self.build("--host", "other")
        self.assertFalse((self.demo / "venv").exists())
        tasks = run_cli(self.demo / "portal", "task", "list", "--json")
        self.assertEqual(len(json.loads(tasks.stdout)), 6)
        self.assertEqual(self.profile()["guard"], "observe")
        self.assertIn("python -m openguildkit task list", printed)
        self.assertIn("The tour, with what each command answers:", printed)

    def test_the_host_and_the_guard_are_set_and_the_tour_names_the_agent(self):
        printed = self.build("--host", "codex", "--guard", "enforce")
        self.assertEqual((self.profile()["host"], self.profile()["guard"]), ("codex", "enforce"))
        self.assertRegex(printed, r"\n  codex +your agent, in this folder")

    def test_issue_583_the_tour_keeps_a_space_between_a_long_command_and_what_it_does(self):
        """Issue #583: without the environment, the tour printed "python -m openguildkit task listwhat each task waits for"."""
        printed = self.build("--host", "claude-code")
        self.assertRegex(printed, r"python -m openguildkit task list +what each task waits for")
        self.assertRegex(printed, r"python -m openguildkit ui +the same project in your browser")
        self.assertRegex(printed, r"\n  claude +your agent, in this folder")

    def test_a_folder_that_is_not_empty_is_refused_and_left_alone(self):
        self.demo.mkdir()
        (self.demo / "mine.txt").write_text("keep", encoding="utf-8")
        with self.assertRaises(SystemExit) as refused:
            self.script.main([str(self.demo), "--no-install", "--no-web"])
        self.assertIn("is not empty", str(refused.exception))
        self.assertEqual([path.name for path in self.demo.iterdir()], ["mine.txt"])

    def test_the_tour_says_how_to_enter_the_environment_that_was_made(self):
        text = self.script.tour(self.demo, "claude-code", "observe", "The web interface is built.", True)
        self.assertIn(str(self.script.bin_folder(self.demo)), text)
        self.assertIn(f"cd {self.demo / 'portal'}", text)
        self.assertIn("docs", text)

    def test_the_page_names_the_options_of_the_script(self):
        page = (REPO / "docs" / "try-the-demo.md").read_text(encoding="utf-8")
        parser_help = self.script.__doc__
        for option in ("--host", "--guard", "--no-web", "--no-install"):
            with self.subTest(option=option):
                self.assertIn(option, parser_help)
                self.assertIn(f"`{option}", page)


if __name__ == "__main__":
    unittest.main()
