"""Issue #779: Guide Master follows the existing CLI without deciding or executing checks."""

import json
import tempfile
import unittest
from pathlib import Path

from openguildkit.storage import read_json, write_json
from tests.support import run_cli

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"


class GuideTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.state = self.root / ".openguildkit"

    def cli(self, *args, **kwargs):
        return run_cli(self.root, *args, **kwargs)

    def start_project(self):
        setup = self.root / "profile.json"
        write_json(setup, {"name": "Portal", "personal_data": "no", "stack": ["Python"], "packs": []})
        self.cli("init", "--answers", setup)

    def snapshot(self):
        return {p.relative_to(self.root): (p.read_bytes(), p.stat().st_mtime_ns)
                for p in self.root.rglob("*") if p.is_file()}

    def guide(self, *args, status, actor, action):
        before = self.snapshot()
        result = self.cli("guide", *args, "--json")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(result.stderr, "")
        data = json.loads(result.stdout)
        self.assertEqual((data["role"], data["read_only"], data["status"]), ("guide-master", True, status))
        self.assertEqual((data["next"]["actor"], data["next"]["argv"]), (actor, action))
        return data

    def test_setup_overview_and_help_do_not_create_state(self):
        self.guide(status="setup", actor="person", action=["onboarding", "--json"])
        self.assertFalse(self.state.exists())
        self.start_project()
        self.guide(status="no-active-task", actor="person", action=["task", "list"])
        self.assertIn("Guide Master", self.cli("guide").stdout)

    def test_regular_task_uses_the_same_consultation_and_requires_a_person(self):
        self.start_project()
        self.cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", "status-export")
        overview = self.guide(status="select-task", actor="person", action=["task", "list"])
        self.assertEqual(overview["tasks"], [{"id": "status-export", "status": "draft"}])
        self.guide("status-export", status="draft", actor="guide", action=["task", "questions", "status-export"])
        self.cli("task", "consult", "status-export", "--answers", EXAMPLE / "answers.json")
        self.guide("status-export", status="consulting", actor="guide", action=["task", "progress", "status-export"])
        template = json.loads(self.cli("task", "template", "status-export").stdout)
        review = self.root / "review.json"
        write_json(review, {"consultation_id": template["consultation_id"], **read_json(EXAMPLE / "review.json")})
        self.cli("task", "review", "status-export", "--file", review)
        self.guide("status-export", status="reviewed", actor="person", action=["task", "challenge", "status-export"])
        # A software worker cannot approve. Simulate an actual person's terminal response separately.
        self.cli("task", "decide", "status-export", "--approve", "--by", "PM", "--reason", "Reviewed", expect=1)
        self.cli("task", "decide", "status-export", "--approve", "--by", "PM", "--reason", "Reviewed", typed="status-export")
        data = self.guide("status-export", status="approved", actor="guide", action=["task", "handoff", "status-export"])
        self.assertIsNone(data["task"]["approval_problem"])
        task_file = self.state / "tasks" / "status-export.json"
        task = read_json(task_file)
        task["decision"]["seal"] = "0" * 64
        write_json(task_file, task)
        invalid = self.guide("status-export", status="approved", actor="person", action=["task", "show", "status-export"])
        self.assertEqual(invalid["task"]["approval_problem"]["kind"], "invalid-seal")

    def test_dependencies_block_any_work_and_missing_tasks_get_existing_diagnostic(self):
        self.start_project()
        self.cli("task", "new", "Agree the fields to export", "--id", "scope")
        self.cli("task", "new", "Build the export", "--id", "export", "--after", "scope")
        waiting = self.guide("export", status="draft", actor="person", action=["task", "show", "export"])
        self.assertEqual(waiting["task"]["waiting_for"], [{"task": "scope", "status": "draft"}])
        missing = self.cli("guide", "missing", "--json", expect=1)
        self.assertIn("OGK-TASK-021", missing.stderr)
        self.assertNotIn("handoff", missing.stdout)

    def test_short_lane_does_not_send_the_reader_to_full_questionnaire(self):
        self.start_project()
        self.cli("profile", "set", "light-paths", "docs/**", "--by", "PM", "--reason", "Docs only", typed="docs/**")
        self.cli("task", "new", "Fix a typo in the guide", "--id", "typo", "--lane", "light", "--paths", "docs/guide.md")
        data = self.guide("typo", status="draft", actor="guide", action=["task", "show", "typo"])
        self.assertIn("short lane asks no questions", data["next"]["reason"])
