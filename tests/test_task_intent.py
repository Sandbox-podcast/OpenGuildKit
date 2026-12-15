"""Regression tests for task intents and the legacy approval format (#637)."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from openguildkit.catalog import load_catalog
from openguildkit.decisions import check_decision_seal, decision_payload, seal
from openguildkit.errors import OgkError
from openguildkit.obligations import projection
from openguildkit.task_intent import (
    MAX_CRITERIA,
    MAX_SCOPE,
    MAX_TEXT,
    intent_of,
    new_intent,
    plan_proofs,
    require_planned_checks,
    revised_intent,
)
from openguildkit.tasks_closing import revise_task
from openguildkit.tasks_decide_cli import _intent_policy
from tests.support import CapturedCli, run_cli

BEFORE = Path(__file__).parent / "fixtures" / "upgrade" / "before-task-contract.json"
AT = "2026-12-10T12:00:00+00:00"
EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"


def legacy_task(task_id):
    snapshot = json.loads(BEFORE.read_text(encoding="utf-8"))
    return json.loads(snapshot["files"][f".openguildkit/tasks/{task_id}.json"])


class ContractTests(unittest.TestCase):
    def assert_code(self, code, function, *args):
        with self.assertRaises(OgkError) as error:
            function(*args)
        self.assertEqual(error.exception.code, code)

    def test_only_configured_checks_and_manual_observations_can_be_planned(self):
        """Issue #772: reject duplicate, ambiguous or executable input without rewriting the criteria."""
        criteria = new_intent(None, ["The search succeeds"], [], [])["criteria"]
        before = deepcopy(criteria)
        for choices in ([""], ["c1"], ["c1="], ["c1=command:0"], ["c1=command:01"], ["c1=command:2"],
                        ["c1=run tests"], ["c1=manual", "c1=command:1"], ["c2=manual"], ["c1=manual=other"]):
            with self.subTest(choices=choices):
                self.assert_code("OGK-CONTRACT-017", plan_proofs, criteria, choices, ["check"])
        self.assertEqual(criteria, before)

    def test_planned_check_number_cannot_silently_change_meaning(self):
        """Issue #772: changing checks before consultation or before consent requires a new plan."""
        task = legacy_task("approved-task")
        intent = task["intent"] = new_intent(None, ["The search succeeds"], [], [])
        commands = ["search tests", "format"]
        intent["criteria"] = plan_proofs(intent["criteria"], ["c1=command:1"], commands)
        self.assertNotIn(commands[0], json.dumps(intent))
        for scope, current in ((commands[::-1], commands[::-1]), (commands, commands[::-1]), ([], commands)):
            task["consultation"]["scope"]["checks"] = scope
            self.assert_code("OGK-CONTRACT-018", require_planned_checks, task, {"checks": current})
        task["consultation"]["scope"]["checks"] = commands
        require_planned_checks(task, {"checks": commands})
        task["answers"]["kind"] = "decision"
        self.assert_code("OGK-CONTRACT-018", require_planned_checks, task, {"checks": commands})
        before = deepcopy(intent)
        updated, _, changed = revised_intent(task, {"proof": ["c1=manual"]}, "CM", "Review by hand", AT)
        self.assertEqual((intent, changed), (before, ["criteria"]))
        self.assertEqual(updated["history"][0]["criteria"], before["criteria"])
        self.assertNotIn("command_sha256", updated["criteria"][0])
        require_planned_checks({**task, "intent": updated}, {"checks": commands})

    def test_legacy_seal_cannot_authorize_a_new_plan(self):
        """Issue #772: a pre-intent approval cannot cover an appended proof plan."""
        task = legacy_task("approved-task")
        task.update(schema_version=2, intent=new_intent(None, ["Decide whether to proceed"], [], []))
        task["intent"]["criteria"] = plan_proofs(task["intent"]["criteria"], ["c1=manual"], [])
        self.assert_code("OGK-DECISION-008", check_decision_seal, task)

    def test_decision_handoff_only_asks_for_an_observation(self):
        """Issue #772: a decision can ask for a human observation but never for implementation or a check."""
        from openguildkit.handoff import handoff

        task = legacy_task("approved-task")
        task["answers"]["kind"] = "decision"
        task.update(schema_version=2, intent=new_intent(None, ["Review the trade-off"], [], []))
        task["intent"]["criteria"] = plan_proofs(task["intent"]["criteria"], ["c1=manual"], [])
        output = handoff(task)
        self.assertIn("manual observation (declared only)", output)
        self.assertIn("Ask a person to confirm", output)
        self.assertNotIn("task verify", output)
        self.assertNotIn("Implement the approved scope", output)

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

    def test_issue_637_unanswered_facts_block_the_approval_policy(self):
        task = legacy_task("approved-task")
        task.update(schema_version=2, intent=new_intent(None, [], [], ["q:personal_data"]))
        self.assert_code("OGK-CONTRACT-013", _intent_policy, task, {}, load_catalog())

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


class ContractJourneyTests(CapturedCli, unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.run_cli("init", "--answers", EXAMPLE / "profile.json")

    def contract(self):
        return json.loads(self.run_cli("task", "obligations", "export", "--json")[0])

    def test_issue_637_intent_revisions_require_a_person_and_refresh_the_consultation(self):
        self.run_cli("task", "new", "Show customer request status", "--id", "export",
                     "--criterion", "Show only the customer's own requests", "--scope", "src/**",
                     "--invokes", "q:personal_data")
        route = ("task", "route", "export", "--answers", EXAMPLE / "answers.json")
        routing = json.loads(self.run_cli(*route, "--json")[0])["routing"]
        self.assertIn("Invoked by the task intent", " ".join(routing["security"]))
        # OGK-CONTRACT-014
        self.assertIn("intent requires", self.run_cli(*route, "--remove", "security", "--reason", "No", code=1)[1])
        self.run_cli("task", "consult", "export", "--answers", EXAMPLE / "answers.json")
        # OGK-CONTRACT-015
        self.assertIn("task revise", self.run_cli("task", "consult", "export", "--reuse-answers",
                                                "--brief", "Another goal", code=1)[1])
        revise = ("task", "revise", "export", "--goal", "Show customer request status and next step",
                  "--by", "CM", "--reason", "Include the next step")
        with patch("sys.stdin.isatty", return_value=False):
            self.assertIn("interactive terminal", self.run_cli(*revise, code=1)[1])
        self.assertEqual(self.contract()["intent"]["revision"], 1)
        self.run_cli(*revise, typed="export")
        self.assertIn("consult again", self.contract()["next"])
        # OGK-CONTRACT-016
        self.assertIn("predates", self.run_cli("task", "pass", "export", "security", code=1)[1])
        self.run_cli("task", "consult", "export", "--reuse-answers")
        self.assertNotIn("intent revision", self.contract()["next"])

    def test_issue_637_approval_exports_the_exact_intent_and_resolved_obligations(self):
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", "export", "--criterion", "Show the status")
        self.run_cli("task", "consult", "export", "--answers", EXAMPLE / "answers.json")
        template = json.loads(self.run_cli("task", "template", "export")[0])
        review = json.loads((EXAMPLE / "review.json").read_text(encoding="utf-8"))
        path = self.root / "review.json"
        path.write_text(json.dumps({**review, "consultation_id": template["consultation_id"]}), encoding="utf-8")
        self.run_cli("task", "review", "export", "--file", path)
        payload = json.loads(self.run_cli("task", "decision-payload", "export", "--by", "CM", "--reason", "Scope")[0])
        self.run_cli("task", "decide", "export", "--approve", "--by", "CM", "--reason", "Scope", typed="export")
        self.assertIn("criterion:c1", payload["policy"]["obligations"])
        self.assertEqual(payload["intent"]["criteria"], [{"id": "c1", "text": "Show the status"}])
        task = json.loads(self.run_cli("task", "show", "export", "--json")[0])
        self.assertEqual(check_decision_seal(task), payload)
        self.assertEqual(self.contract()["policy"]["source"], "sealed at approval")
        form = json.loads(self.run_cli("task", "result", "export", "--template")[0])
        self.assertEqual([item["criterion"] for item in form["criteria"]], ["c1"])
        self.run_cli("task", "revise", "export", "--add-criterion", "Show the next step",
                     "--by", "CM", "--reason", "Scope amended", typed="export")
        self.assertEqual(self.contract()["status"], "reviewed")
        self.assertEqual(self.contract()["renew"][0]["obligation"], "approval:person")

    def test_feature_audit_reuses_one_piece_of_evidence_across_angles_on_a_host_without_delegation(self):
        """Issue #624: one audit keeps shared evidence and all policy-selected review angles."""
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", "export",
                     "--criterion", "Show customer status securely")
        self.run_cli("task", "consult", "export", "--answers", EXAMPLE / "answers.json")
        template = json.loads(self.run_cli("task", "template", "export", "--audit")[0])
        review = json.loads((EXAMPLE / "review.json").read_text(encoding="utf-8"))
        evidence, angles = [], []
        for board in review["boards"]:
            positions = {}
            for index, item in enumerate(board.pop("evidence"), 1):
                if item not in evidence:
                    evidence.append(item)
                positions[index] = evidence.index(item) + 1
            for finding in board["challenge"]["specialists"]:
                finding["evidence_refs"] = [positions[ref] for ref in finding["evidence_refs"]]
            angles.append({**board, "skills": [board["id"] + " review"]})
        self.assertEqual({angle["id"] for angle in template["angles"]}, {angle["id"] for angle in angles})
        audit = {**template, "summary": review["summary"], "evidence": evidence, "angles": angles}
        path = self.root / "audit.json"
        invalid = (
            ({**audit, "angles": angles[1:]}, "Board reviews are missing"),
            ({**audit, "angles": [{**angles[0], "evidence": []}, *angles[1:]]}, "uses the shared evidence list"),  # OGK-AUDIT-014
            ({**audit, "angles": [{**angles[0], "skills": []}, *angles[1:]]}, "Name the skills used"),  # OGK-AUDIT-015
            ({**audit, "evidence": {}}, "An audit requires"),  # OGK-AUDIT-016
        )
        for candidate, code in invalid:
            with self.subTest(code=code):
                path.write_text(json.dumps(candidate), encoding="utf-8")
                _, error = self.run_cli("task", "review", "export", "--audit", path, code=1)
                self.assertIn(code, error)
                self.assertEqual(self.contract()["status"], "consulting")
        path.write_text(json.dumps(audit), encoding="utf-8")
        self.run_cli("task", "review", "export", "--audit", path)
        view = self.contract()["audit"]
        self.assertEqual(len(view["evidence"]), len(evidence))
        self.assertTrue(all(angle["reasons"] for angle in view["angles"]))
        self.assertEqual({item["id"] for item in view["angles"]}, {board["id"] for board in angles})
        text, _ = self.run_cli("task", "obligations", "export")
        self.assertIn("Feature audit", text)
        self.run_cli("task", "challenge", "export")
