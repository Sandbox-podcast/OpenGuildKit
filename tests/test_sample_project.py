"""web/scripts/sample-project.py reads its options before it creates a project."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.support import load_script, run_cli, subprocess_environment

SCRIPT = Path(__file__).resolve().parents[1] / "web" / "scripts" / "sample-project.py"


class SampleProjectOptionsTests(unittest.TestCase):
    def run_script(self, *arguments: str) -> tuple[subprocess.CompletedProcess, list[str]]:
        """Run the script in an empty folder; return its result and what it left in the folder."""
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, str(SCRIPT), *arguments], cwd=folder, capture_output=True,
                                    text=True, encoding="utf-8", env=subprocess_environment(), timeout=120)
            return result, sorted(path.name for path in Path(folder).iterdir())

    def test_help_prints_the_usage_and_creates_nothing(self):
        result, created = self.run_script("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage:", result.stdout)
        self.assertIn("--gdpr", result.stdout)
        self.assertEqual(created, [])

    def test_an_argument_that_starts_with_a_dash_is_refused_with_the_usage(self):
        for argument in ("-v", "--gpdr"):
            with self.subTest(argument=argument):
                result, created = self.run_script(argument)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("usage:", result.stderr)
                self.assertEqual(created, [])


class SampleProjectApprovalTests(unittest.TestCase):
    def test_the_fixture_person_is_a_terminal_where_the_console_check_says_no(self):
        """Issue #559: run outside a console on Windows (a pipe or NUL on standard input), the script's approvals were
        refused with OGK-TASK-070 and the demo could not be built; the fixture person now answers for the console too."""
        sample = load_script(SCRIPT)
        with tempfile.TemporaryDirectory() as folder, patch("openguildkit.terminal.console", return_value=False):
            root = Path(folder) / "portal"
            root.mkdir()
            sample.build(root)
            status = run_cli(root, "task", "show", "request-status", "--json").stdout
            self.assertIn('"status": "done', status)


if __name__ == "__main__":
    unittest.main()
