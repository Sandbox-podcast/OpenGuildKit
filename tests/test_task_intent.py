"""Regression tests for task intents and the legacy approval format (#637)."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from openguildkit.catalog import load_catalog
from openguildkit.decisions import check_decision_seal, decision_payload, seal
from openguildkit.errors import OgkError
from openguildkit.obligations import projection
from openguildkit.task_intent import MAX_CRITERIA, MAX_SCOPE, MAX_TEXT, intent_of, new_intent, revised_intent
from openguildkit.tasks_closing import revise_task
from tests.support import run_cli

BEFORE = Path(__file__).parent / "fixtures" / "upgrade" / "before-task-contract.json"
AT = "2026-12-10T12:00:00+00:00"


def legacy_task(task_id):
    snapshot = json.loads(BEFORE.read_text(encoding="utf-8"))
    return json.loads(snapshot["files"][f".openguildkit/tasks/{task_id}.json"])


class ContractTests(unittest.TestCase):
    def assert_code(self, code, function, *args):
        with self.assertRaises(OgkError) as error:
            function(*args)
        self.assertEqual(error.exception.code, code)

    def test_existing_tasks_keep_their_brief_and_approval_seal(self):
        task = legacy_task("approved-task")
        original = deepcopy(task)
        view = intent_of(task)
        self.assertEqual((view["schema_version"], view["goal"], view["criteria"]), (1, task["brief"], []))
        self.assertEqual(seal(check_decision_seal(task)), original["decision"]["seal"])
        self.assertEqual(task, original)

    def test_cli_reads_local_task_obligations_without_changing_the_record(self):
        files = json.loads(BEFORE.read_text(encoding="utf-8"))["files"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, content in files.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content.encode("utf-8"))
            path = root / ".openguildkit/tasks/open-draft.json"
            task = legacy_task("open-draft")
            task.update(schema_version=2, intent=new_intent("Give clients the export", ["A CSV is downloadable"], [], []))
            raw = json.dumps(task).encode("utf-8")
            path.write_bytes(raw)

            report = json.loads(run_cli(root, "task", "obligations", "open-draft", "--json").stdout)
            self.assertEqual(report["intent"]["criteria"][0]["id"], "c1")
            criterion = next(item for item in report["obligations"] if item["id"] == "criterion:c1")
            self.assertEqual(criterion["status"], "pending")
            self.assertEqual(criterion["reason"], "A CSV is downloadable")
            self.assertIn("A CSV is downloadable", run_cli(root, "task", "obligations", "open-draft").stdout)
            self.assertEqual(path.read_bytes(), raw)

            abandoned = json.loads(run_cli(root, "task", "obligations", "abandoned-task", "--json").stdout)
            self.assertEqual(abandoned["outcome"]["state"], "abandoned")
            self.assertTrue(abandoned["outcome"]["terminal"])
            self.assertFalse(abandoned["outcome"]["success"])
            self.assertIsNone(abandoned["next"])

    def test_projection_does_not_change_the_intent_bound_to_an_approval(self):
        task = legacy_task("open-draft")
        task.update(schema_version=2, intent=new_intent(None, ["A CSV is downloadable"], [], []))
        profile = json.loads(json.loads(BEFORE.read_text(encoding="utf-8"))["files"][".openguildkit/project.json"])
        original = deepcopy(task)
        view = projection(task, profile, load_catalog())
        self.assertIn("status", view["intent"]["criteria"][0])
        self.assertEqual(task, original)

    def test_dropped_criterion_ids_do_not_return(self):
        task = legacy_task("open-draft")
        task.update(schema_version=2, intent=new_intent(None, ["First", "Second"], [], []))
        revised = revise_task(task, {"drop": ["c2"], "add": ["Third"]}, "Lou", "Updated result")
        latest = revise_task(revised, {"drop": ["c3"], "add": ["Fourth"]}, "Lou", "Updated result again")
        self.assertEqual([item["id"] for item in latest["intent"]["criteria"]], ["c1", "c4"])
        self.assertEqual([item["id"] for item in task["intent"]["criteria"]], ["c1", "c2"])

    def test_new_seal_covers_the_intent_and_policy(self):
        task = legacy_task("approved-task")
        task.update(schema_version=2, intent=new_intent(None, ["Delivered"], [], []))
        policy = {"profile_fingerprint": task["profile_fingerprint"], "catalog_version": "catalog",
                  "obligations": ["criterion:c1"]}
        decision = task["decision"]
        payload = decision_payload(task, decision["by"], decision["reason"], decision.get("base_revision"),
                                   version=4, policy=policy)
        decision.update(policy=policy, seal=seal(payload))
        self.assertEqual(check_decision_seal(task), payload)
        changed = deepcopy(task)
        changed["decision"]["policy"]["obligations"] = []
        self.assert_code("OGK-DECISION-008", check_decision_seal, changed)

    def test_new_intent_validates_criteria_scope_and_referenced_facts(self):
        cases = [
            ("OGK-CONTRACT-001", [" "], [], []),
            ("OGK-CONTRACT-002", ["x" * (MAX_TEXT + 1)], [], []),
            ("OGK-CONTRACT-003", [], ["../elsewhere"], []),
            ("OGK-CONTRACT-004", [], ["src"] * (MAX_SCOPE + 1), []),
            ("OGK-CONTRACT-005", [], [], ["q:unknown"]),
            ("OGK-CONTRACT-006", ["Criterion"] * (MAX_CRITERIA + 1), [], []),
        ]
        for code, criteria, scope, invokes in cases:
            with self.subTest(code=code):
                self.assert_code(code, new_intent, None, criteria, scope, invokes)

    def test_revision_requires_a_real_change_and_a_revisable_task(self):
        task = legacy_task("open-draft")
        self.assert_code("OGK-CONTRACT-007", revised_intent, task, {"drop": ["c1"]}, "Lou", "Reason", AT)
        self.assert_code("OGK-CONTRACT-008", revised_intent, task, {}, "Lou", "Reason", AT)
        self.assert_code("OGK-CONTRACT-009", revised_intent, task, {"add": ["Item"] * (MAX_CRITERIA + 1)},
                         "Lou", "Reason", AT)
        self.assert_code("OGK-CONTRACT-010", revise_task, legacy_task("abandoned-task"), {}, "Lou", "Reason")
        self.assert_code("OGK-CONTRACT-011", revise_task, {**task, "lane": "light"},
                         {"invokes": ["q:personal_data"]}, "Lou", "Reason")
        self.assert_code("OGK-CONTRACT-012", revise_task, task, {"add": ["Criterion"]}, "", "Reason")
