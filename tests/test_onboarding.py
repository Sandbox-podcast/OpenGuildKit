"""The shared setup draft, its approval, and recoverable deployment failures (#622)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit.cli import command_parser
from openguildkit.onboarding_draft import DRAFT_FILE, deployment_pending, plan_answers
from openguildkit.web_requests import Refused, check_request
from tests.support import run_cli


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.draft = self.root / ".openguildkit" / "work" / DRAFT_FILE

    def cli(self, *args):
        return json.loads(run_cli(self.root, "onboarding", *args, "--json").stdout)

    def rejects(self, code, *args):
        result = run_cli(self.root, "onboarding", *args, "--json", expect=1)
        self.assertIn(code, result.stderr)

    def upload(self, value):
        path = self.root / "setup.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def save(self, **draft):
        return self.cli("--save", self.upload({"revision": 0, **draft}))

    def prepared(self):
        self.save(answers={"name": "Support portal", "personal_data": "no", "host": "opencode"})
        return self.cli("--preview")["confirm"]

    def test_issue_622_a_draft_survives_without_writing_configuration_and_refuses_a_stale_save(self):
        self.save(answers={"name": "Portal"}, step="q:sector", express=True)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / ".openguildkit" / "project.json").exists())
        self.assertIn(f"/{DRAFT_FILE}", self.draft.with_name(".gitignore").read_text(encoding="utf-8"))
        start = self.cli()
        self.assertEqual(start["next"]["key"], "q:sector")
        self.assertEqual(start["draft"]["answers"], {"name": "Portal"})
        new = self.cli("--answer", "sector", "--value", "general", "--revision", "1")
        self.assertEqual(new["next"]["key"], "q:personal_data")
        self.rejects("OGK-ONBOARDING-004", "--save", self.upload({"revision": 1, "step": "review"}))
        self.assertEqual(self.cli()["draft"], new["draft"])

    def test_issue_622_express_resumes_after_the_saved_step_instead_of_the_first_question(self):
        """Issue #622: turning express on after q:roles sent the agent back to q:name while the draft kept q:roles."""
        self.save(answers={"name": "Portal", "sector": "general"}, step="q:roles")
        express = self.cli("--answer", "express", "--value", "true", "--revision", "1")
        self.assertEqual(express["next"]["key"], "q:personal_data")
        self.assertEqual(express["draft"]["step"], "q:personal_data")

    def test_issue_622_a_saved_regulation_no_longer_proposed_resumes_after_the_regulations(self):
        """Issue #622: a draft saved on a regulation that the answers no longer propose resumed at the first question."""
        self.save(answers={"name": "Portal", "sector": "general", "personal_data": "yes"}, step="q:people_decisions")
        norm = self.cli("--answer", "people_decisions", "--value", "no", "--revision", "1")["next"]["key"]
        self.assertTrue(norm.startswith("norm:"))
        self.cli("--save", self.upload({"revision": 2, "answers": {"name": "Portal", "sector": "general", "personal_data": "no"},
                                        "step": norm}))
        self.assertEqual(self.cli()["next"]["key"], "q:patterns")

    def test_issue_622_an_existing_profile_is_named_instead_of_a_changed_plan(self):
        """Issue #622: apply after init answered "the setup changed since the preview", and preview gave the same plan."""
        approval = self.prepared()
        run_cli(self.root, "init", "--answers", self.upload({"personal_data": "no"}))
        self.rejects("OGK-ONBOARDING-020", "--apply", approval)
        self.rejects("OGK-ONBOARDING-020", "--preview")

    def test_issue_622_preview_binds_existing_files_and_apply_can_resume_after_writing_the_profile(self):
        agents = self.root / "AGENTS.md"
        agents.write_text("# Team's local conventions\n", encoding="utf-8")
        first = self.prepared()
        agents.write_text("# Revised local conventions\n", encoding="utf-8")
        self.rejects("OGK-ONBOARDING-014", "--apply", first)
        current = self.cli("--preview")["confirm"]
        with patch("openguildkit.onboarding_cli.write_lock", side_effect=OSError("test interruption")):
            run_cli(self.root, "onboarding", "--apply", current, "--json", expect=1)
        self.assertEqual(self.cli()["draft"]["deployment"]["phase"], "applying")
        self.rejects("OGK-ONBOARDING-013", "--apply", "another plan")
        installed = self.cli("--apply", current)
        self.assertEqual(installed["draft"]["deployment"]["phase"], "installed")
        self.assertTrue((self.root / ".openguildkit" / "catalog.lock.json").exists())
        self.assertTrue(agents.read_text(encoding="utf-8").startswith("# Revised local conventions\n"))
        self.assertEqual(self.cli("--apply", current), installed)
        self.rejects("OGK-ONBOARDING-003", "--save", self.upload({"revision": 1, "step": "q:host"}))

    def test_issue_622_resuming_an_interrupted_install_checks_the_profile(self):
        token = self.prepared()
        with patch("openguildkit.onboarding_cli.write_lock", side_effect=OSError("test interruption")):
            run_cli(self.root, "onboarding", "--apply", token, "--json", expect=1)
        profile = self.root / ".openguildkit" / "project.json"
        value = json.loads(profile.read_text(encoding="utf-8"))
        value["name"] = "Some other setup"
        profile.write_text(json.dumps(value), encoding="utf-8")
        self.rejects("OGK-ONBOARDING-015", "--apply", token)

    def test_issue_622_reopens_the_web_journey_on_either_side_of_the_profile_write(self):
        approval = self.prepared()
        with patch("openguildkit.onboarding_cli.initialize", side_effect=OSError("test interruption")):
            run_cli(self.root, "onboarding", "--apply", approval, "--json", expect=1)
        state = self.root / ".openguildkit"
        self.assertFalse((state / "project.json").exists())
        self.assertTrue(deployment_pending(state))
        recovered = self.cli()
        self.assertEqual(recovered["draft"]["deployment"]["approval"], approval)
        self.assertEqual(recovered["draft"]["deployment"]["phase"], "applying")
        self.cli("--apply", approval)
        with patch("openguildkit.webui.serve", return_value=0) as serve:
            run_cli(self.root, "init", "--web")
        serve.assert_called_once_with(self.root)

    def test_issue_622_codex_research_conflicts_are_visible_before_installation(self):
        self.save(answers={"personal_data": "no", "host": "codex"})
        settings = self.root / ".codex" / "config.toml"
        settings.parent.mkdir()
        settings.write_text('web_search = "live"\n', encoding="utf-8")
        preview = self.cli("--preview")
        self.assertIn('sets web_search = "live"', preview["host_issue"])
        self.rejects("OGK-HOST-007", "--apply", preview["confirm"])
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse(settings.with_name("hooks.json").exists())
        settings.write_text('web_search = "disabled"\n', encoding="utf-8")
        current = self.cli("--preview")
        self.assertIsNone(current["host_issue"])
        self.assertNotEqual(current["confirm"], preview["confirm"])

    def test_issue_622_browser_pattern_edits_keep_the_agent_choices_and_their_component_scope(self):
        scoped = {"id": "react-web", "components": ["dashboard"]}
        draft = self.save(answers={"patterns": [scoped, "an-old-pattern"]},
                          edits={"added": ["a-new-pattern"], "removed": ["an-old-pattern"]})["draft"]
        self.assertEqual(plan_answers(draft, {}, {})["patterns"], [scoped, "a-new-pattern"])

    def test_issue_622_norms_still_need_a_person_and_cannot_be_substituted_by_patterns(self):
        self.save(answers={"name": "Portal", "personal_data": "yes", "patterns": ["gdpr-personal-data"]})
        self.assertEqual(self.cli("--answer", "personal_data", "--value", "yes", "--revision", "1")["next"]["key"],
                         "q:people_decisions")
        self.rejects("OGK-ONBOARDING-024", "--preview")

    def test_issue_622_draft_rejects_bad_shapes_credentials_and_invalid_agent_answers(self):
        cases = [
            ("OGK-ONBOARDING-005", {"revision": 0, "express": "yes"}),
            ("OGK-ONBOARDING-006", {"revision": 0, "norms": {"unknown": "yes"}}),
            ("OGK-ONBOARDING-007", {"revision": 0, "edits": {"added": [42], "removed": []}}),
            ("OGK-ONBOARDING-008", {"revision": 0, "answers": {"name": "password=long-synthetic-password"}}),
            ("OGK-CORE-010", ["invalid"]),
        ]
        for code, value in cases:
            with self.subTest(code=code):
                self.rejects(code, "--save", self.upload(value))
        for code, rest in [
            ("OGK-ONBOARDING-009", ("--answer", "norm:made-up", "--value", "yes")),
            ("OGK-ONBOARDING-010", ("--answer", "norm:gdpr-personal-data", "--value", "later")),
            ("OGK-ONBOARDING-011", ("--answer", "unknown", "--value", "yes")),
            ("OGK-ONBOARDING-023", ("--answer", "name")),
        ]:
            with self.subTest(code=code):
                self.rejects(code, *rest, "--revision", "0")
        self.rejects("OGK-ONBOARDING-022", "--answer", "name", "--value", "Portal", "--revision", "5")
        self.assertFalse(self.draft.exists())

    def test_issue_622_unknown_draft_versions_and_paths_outside_the_project_are_refused(self):
        self.draft.parent.mkdir(parents=True)
        self.draft.write_text('{"schema_version": 100}', encoding="utf-8")
        self.rejects("OGK-ONBOARDING-002")
        self.draft.unlink()
        resolve = Path.resolve
        outside = self.root.parent / "outside.json"
        with patch.object(Path, "resolve", lambda path, **kwargs: outside if path == self.draft else resolve(path, **kwargs)):
            self.rejects("OGK-ONBOARDING-001")
        self.prepared()
        agents = self.root / "AGENTS.md"
        with patch.object(Path, "resolve", lambda path, **kwargs: outside if path == agents else resolve(path, **kwargs)):
            self.rejects("OGK-ONBOARDING-012", "--preview")

    def test_issue_622_import_shapes_and_profiles_already_installed_are_protected(self):
        for code, value in [("OGK-CORE-010", []), ("OGK-ONBOARDING-019", {"norms": []})]:
            with self.subTest(code=code):
                self.rejects(code, "--import", self.upload(value), "--revision", "0")
        run_cli(self.root, "init", "--answers", self.upload({"personal_data": "no"}))
        self.rejects("OGK-ONBOARDING-020", "--answer", "name", "--value", "Another name", "--revision", "0")

    def test_issue_622_a_reference_check_needs_the_installed_skill_and_cannot_run_from_the_web(self):
        self.rejects("OGK-ONBOARDING-017", "--probe")
        self.cli("--apply", self.prepared())
        self.cli("--connect")
        self.assertEqual(self.cli("--verify")["draft"]["deployment"]["phase"], "verified")
        skill = self.root / ".agents" / "skills" / "openguildkit" / "SKILL.md"
        skill.write_text("# Replaced skill", encoding="utf-8")
        self.rejects("OGK-ONBOARDING-016", "--probe")
        argv = ["onboarding", "--probe", "--json"]
        with self.assertRaises(Refused) as refused:
            check_request(command_parser().parse_args(argv), argv, self.root)
        self.assertEqual(refused.exception.code, "OGK-WEB-057")

    def test_issue_622_the_reference_check_rechecks_the_project_after_a_change(self):
        self.cli("--apply", self.prepared())
        self.cli("--connect")
        self.assertEqual(self.cli("--verify")["draft"]["deployment"]["phase"], "verified")
        (self.root / "AGENTS.md").write_text("# Changed after verification\n", encoding="utf-8")
        deployment = self.cli("--probe")["draft"]["deployment"]
        self.assertEqual(deployment["phase"], "connected")
        self.assertFalse(deployment["check"]["passes"])
        self.assertNotIn("probe", deployment)
