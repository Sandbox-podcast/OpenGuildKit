"""Run the OpenSpec preview and draft import on a temporary local project."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import run_cli

SPEC = """## ADDED Requirements
### Requirement: Show a total
The report SHALL show the total.
#### Scenario: Two rows
- **WHEN** a report contains two rows
- **THEN** it shows their sum
#### Scenario: Unfinished
- **WHEN** an input is absent
"""


class OpenSpecImportTests(unittest.TestCase):
    def test_issue_737_never_inherits_a_requirement_into_an_unsupported_section(self):
        """Issue #737: headings that end a requirement must also end its scenario."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "import_openspec_task.py"
        case = SPEC.split("#### Scenario: Unfinished")[0] + (
            "## Notes\n#### Scenario: Outside the supported section\n"
            "- WHEN a report arrives\n- THEN it is listed\n"
            "## Requirements\n### Requirement: New requirement\n"
            "#### Scenario: Valid again\n- WHEN a report arrives\n- THEN it is listed\n"
            "### Unrelated subheading\n#### Scenario: No requirement\n"
            "- WHEN a report arrives\n- THEN it is listed\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            spec = Path(folder) / "spec.md"
            spec.write_text(case, encoding="utf-8")
            report = json.loads(subprocess.check_output([sys.executable, str(script), folder]))
        self.assertEqual([row["scenario"] for row in report["criteria"]], ["Two rows", "Valid again"])
        self.assertEqual([row["scenario"] for row in report["clarify"]],
                         ["Outside the supported section", "No requirement"])

    def test_issue_737_nested_heading_cannot_hide_steps(self):
        """Issue #737: extra headings within a scenario must not hide remaining steps."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "import_openspec_task.py"
        case = SPEC.replace("#### Scenario: Unfinished", "##### More checks\n- AND totals use integers\n#### Scenario: Unfinished")
        with tempfile.TemporaryDirectory() as folder:
            spec = Path(folder) / "spec.md"
            spec.write_text(case, encoding="utf-8")
            report = json.loads(subprocess.check_output([sys.executable, str(script), folder]))
        self.assertEqual(report["criteria"], [])
        self.assertEqual({row["scenario"] for row in report["clarify"]}, {"Two rows", "Unfinished"})

    def test_issue_737_links_only_read_sources_inside_the_directory(self):
        """Issue #737: inward links count toward the revision and outward links remain visible."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "import_openspec_task.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            specs = root / "specs"
            specs.mkdir()
            source = specs / "source.md"
            source.write_text(SPEC, encoding="utf-8")
            link = specs / "spec.md"
            try:
                link.symlink_to(source)
            except OSError as error:
                self.skipTest(f"Cannot create a symlink: {error}")
            command = [sys.executable, str(script), str(specs)]
            first = json.loads(subprocess.check_output(command))
            self.assertEqual(len(first["criteria"]), 1)
            source.write_text(SPEC.replace("their sum", "the average"), encoding="utf-8")
            self.assertNotEqual(json.loads(subprocess.check_output(command))["source_revision"], first["source_revision"])
            link.unlink()
            outside = root / "outside.md"
            outside.write_text(SPEC, encoding="utf-8")
            link.symlink_to(outside)
            excluded = json.loads(subprocess.check_output(command))
            self.assertEqual(excluded["excluded_sources"], ["spec.md"])
            self.assertEqual(excluded["clarify"][0]["file"], "spec.md")
            refused = subprocess.run([*command, "--confirm", excluded["source_revision"]], capture_output=True, check=False)
            self.assertEqual(refused.returncode, 2)
            self.assertIn(b"Restore every excluded specification", refused.stderr)

    def test_issue_737_lists_malformed_scenario_headers_and_step_order(self):
        """Issue #737: malformed scenarios in an otherwise valid file remain visible."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "import_openspec_task.py"
        malformed = """### Scenario: Too shallow
- WHEN a report arrives
- THEN it is listed
##### Scenario: Too deep
- WHEN a report arrives
- THEN it is listed
#### Scenario: Reversed
- THEN it is listed
- WHEN a report arrives
"""
        with tempfile.TemporaryDirectory() as folder:
            spec = Path(folder) / "spec.md"
            spec.write_text(SPEC + malformed, encoding="utf-8")
            result = json.loads(subprocess.check_output([sys.executable, str(script), folder]))
        self.assertEqual(len(result["criteria"]), 1)
        self.assertEqual({row["scenario"]: row["line"] for row in result["clarify"]},
                         {"Unfinished": 7, "Too shallow": 9, "Too deep": 12, "Reversed": 15})

    def test_issue_737_previews_without_writing_and_protects_existing_tasks(self):
        """Issue #737: repeated imports must not duplicate or silently replace acceptance criteria."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "import_openspec_task.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            specs = root / "specs"
            specs.mkdir()
            spec = specs / "spec.md"
            spec.write_text(SPEC, encoding="utf-8")
            cmd = [sys.executable, str(script), str(specs), "--project", str(root)]
            plan = json.loads(subprocess.check_output(cmd))
            self.assertEqual(len(plan["criteria"]), 1)
            self.assertEqual(len(plan["clarify"]), 1)
            self.assertEqual(plan["criteria"][0]["id"], "c1")
            self.assertFalse((root / ".openguildkit").exists())
            self.assertEqual(spec.read_text(encoding="utf-8"), SPEC)

            profile = root / "answers.json"
            profile.write_text('{"name":"Synthetic","personal_data":"no","host":"other"}', encoding="utf-8")
            run_cli(root, "init", "--answers", profile)
            args = [*cmd, "--id", "spec-total", "--goal", "Show the total", "--confirm"]
            self.assertEqual(json.loads(subprocess.check_output([*args, plan["source_revision"]]))["status"], "draft")
            record = root / ".openguildkit/tasks/spec-total.json"
            saved = record.read_bytes()
            self.assertEqual(json.loads(saved)["intent"]["criteria"][0]["text"], plan["criteria"][0]["text"])
            envelope = {**os.environ, "OPENGUILDKIT_JSON_ENVELOPE": "1"}
            repeated = subprocess.check_output([*args, plan["source_revision"]], env=envelope)
            self.assertEqual(json.loads(repeated)["status"], "already-imported")
            spec.write_text(SPEC.replace("shows their sum", "shows the average"), encoding="utf-8")
            revision = json.loads(subprocess.check_output(cmd))["source_revision"]
            refused = subprocess.run([*args, revision], capture_output=True, check=False)
            self.assertEqual(refused.returncode, 2)
            self.assertIn(b"revise the task explicitly", refused.stderr)
            self.assertEqual(record.read_bytes(), saved)

    def test_issue_737_never_imports_fenced_markdown_examples(self):
        """Issue #737: headings and steps inside documentation samples are not criteria."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "import_openspec_task.py"
        with tempfile.TemporaryDirectory() as folder:
            spec = Path(folder) / "spec.md"
            for fence in ("~~~", chr(96) * 4):
                example = SPEC.replace("Scenario: Two rows", "Scenario: Example only")
                spec.write_text(f"{fence}markdown\n{example}{fence}\n{SPEC}", encoding="utf-8")
                with self.subTest(fence=fence):
                    plan = json.loads(subprocess.check_output([sys.executable, str(script), folder]))
                    self.assertEqual([row["scenario"] for row in plan["criteria"]], ["Two rows"])
                    self.assertGreater(plan["criteria"][0]["line"], len(example.splitlines()))
                    self.assertEqual([row["scenario"] for row in plan["clarify"]], ["Unfinished"])
