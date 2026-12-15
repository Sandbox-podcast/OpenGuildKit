"""The shared setup draft, its approval, and recoverable deployment failures (#622)."""

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit.catalog import load_catalog
from openguildkit.cli import command_parser
from openguildkit.onboarding_draft import (
    DRAFT_FILE,
    deployment_pending,
    first_blocked,
    new_onboarding_draft,
    onboarding_steps,
    plan_answers,
)
from openguildkit.ui_suggestions import suggestions_problem
from openguildkit.web_requests import Refused, check_request
from openguildkit.webui import read_prefs
from tests.support import run_cli

JOURNEYS = Path(__file__).resolve().parent / "fixtures" / "onboarding" / "journeys.json"
HOUSE_RULES = {"id": "house-rules", "title": "House rules", "version": "1.0.0", "description": "The team's own rules.",
               "sources": [], "rules": [{"id": "name-the-owner", "instruction": "Name the owner of each change.",
                                         "verification": "Read the brief for the owner."}]}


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

    def interrupted(self, step="initialize"):
        approval = self.prepared()
        with patch(f"openguildkit.onboarding_cli.{step}", side_effect=OSError("test interruption")):
            run_cli(self.root, "onboarding", "--apply", approval, "--json", expect=1)
        return approval

    def project_pack(self, **changes):
        target = self.root / ".openguildkit" / "catalog" / "packs" / "house-rules.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({**HOUSE_RULES, **changes}), encoding="utf-8")

    def test_issue_622_resuming_refuses_a_saved_profile_that_no_longer_matches_its_approval(self):
        """Issue #622: a resumed install wrote the profile saved in the draft without comparing it with its approval."""
        approval = self.interrupted()
        draft = json.loads(self.draft.read_text(encoding="utf-8"))
        draft["deployment"]["profile"]["guard"] = "off"
        self.draft.write_text(json.dumps(draft), encoding="utf-8")
        refused = run_cli(self.root, "onboarding", "--apply", approval, "--json", expect=1).stderr
        self.assertIn("OGK-ONBOARDING-026", refused)
        self.assertIn("openguildkit onboarding --abandon", refused)
        self.assertFalse((self.root / ".openguildkit" / "project.json").exists())

    def test_issue_622_resuming_checks_the_catalog_and_its_conflicts_again(self):
        """Issue #622: a resumed install trusted the conflicts and the rules checked at the first attempt."""
        self.project_pack()
        self.save(answers={"name": "Portal", "personal_data": "no", "host": "opencode", "packs": ["house-rules"]})
        approval = self.cli("--preview")["confirm"]
        with patch("openguildkit.onboarding_cli.initialize", side_effect=OSError("test interruption")):
            run_cli(self.root, "onboarding", "--apply", approval, "--json", expect=1)
        self.project_pack(conflicts_with=["secure-sdlc"])
        self.rejects("OGK-RULE-001", "--apply", approval)
        self.project_pack(version="1.0.1", rules=[*HOUSE_RULES["rules"], {**HOUSE_RULES["rules"][0], "id": "second-rule"}])
        self.rejects("OGK-ONBOARDING-027", "--apply", approval)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.project_pack()
        self.assertEqual(self.cli("--apply", approval)["draft"]["deployment"]["phase"], "installed")

    def test_issue_622_an_install_stuck_before_any_write_can_be_abandoned_and_not_after(self):
        """Issue #622: a draft stuck in applying had no way out but deleting the draft file by hand."""
        self.rejects("OGK-ONBOARDING-029", "--abandon")
        self.interrupted()
        abandoned = self.cli("--abandon")
        self.assertIsNone(abandoned["draft"]["deployment"])
        self.assertEqual(abandoned["next"]["key"], "review")
        approval = self.cli("--preview")["confirm"]
        with patch("openguildkit.onboarding_cli.write_lock", side_effect=OSError("test interruption")):
            run_cli(self.root, "onboarding", "--apply", approval, "--json", expect=1)
        refused = run_cli(self.root, "onboarding", "--abandon", "--json", expect=1).stderr
        self.assertIn("OGK-ONBOARDING-030", refused)
        self.assertIn(".openguildkit/project.json", refused)
        self.assertIn(f"openguildkit onboarding --apply {approval}", refused)
        self.cli("--apply", approval)
        self.rejects("OGK-ONBOARDING-031", "--abandon")

    def test_issue_622_connecting_refuses_host_settings_changed_since_the_preview(self):
        """Issue #622: --connect merged host settings that changed after the person approved the preview."""
        self.save(answers={"name": "Portal", "personal_data": "no", "host": "claude-code"})
        settings = self.root / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text('{"permissions": {"allow": []}}', encoding="utf-8")
        self.cli("--apply", self.cli("--preview")["confirm"])
        changed = '{"permissions": {"allow": ["Bash(rm:*)"]}}'
        settings.write_text(changed, encoding="utf-8")
        refused = run_cli(self.root, "onboarding", "--connect", "--json", expect=1).stderr
        self.assertIn("OGK-ONBOARDING-028", refused)
        self.assertIn(".claude/settings.json", refused)
        self.assertEqual(settings.read_text(encoding="utf-8"), changed)
        accepted = re.search(r"--connect ([0-9a-f]{12})", refused).group(1)
        self.assertEqual(self.cli("--connect", accepted)["draft"]["deployment"]["phase"], "connected")
        self.assertIn("Bash(rm:*)", settings.read_text(encoding="utf-8"))
        self.assertEqual(self.cli("--connect")["draft"]["deployment"]["phase"], "connected")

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

    def test_issue_771_a_stale_plan_cannot_install_after_another_draft_save(self):
        """Issue #771: an approval for an earlier plan cannot install a changed draft."""
        self.save(express=True, answers={"name": "Earlier", "personal_data": "no", "guard": "observe"})
        plan = self.cli("--preview")
        changed = self.cli("--answer", "name", "--value", "Newer", "--revision", "1")
        self.rejects("OGK-ONBOARDING-014", "--apply", plan["confirm"])
        self.assertEqual(self.cli()["draft"], changed["draft"])
        self.assertFalse((self.root / ".openguildkit" / "project.json").exists())

    def test_express_plan_names_the_effective_project_and_respects_the_pinned_floor(self):
        """Issue #663: setup must show the detected name and check the organization floor before writing."""
        (self.root / "package.json").write_text('{"name":"detected-portal"}', encoding="utf-8")
        self.save(express=True, answers={"personal_data": "no", "guard": "observe"})
        plan = self.cli("--preview")
        self.assertEqual(plan["name"], "detected-portal")
        policy = {"commit": "a" * 40, "minimum": {"guard": "observe"}, "packs": [], "frozen": None}
        with patch("openguildkit.org_policy.pinned", return_value=policy):
            reviewed = self.cli("--preview")
            self.assertEqual(reviewed["organization_policy"], policy["commit"])
            self.assertNotEqual(reviewed["confirm"], plan["confirm"])
            policy["minimum"]["guard"] = "enforce"
            self.rejects("OGK-ONBOARDING-035", "--preview")
            self.rejects("OGK-ONBOARDING-035", "--apply", reviewed["confirm"])
        self.assertFalse((self.root / ".openguildkit/project.json").exists())

    def test_interrupted_setup_rechecks_the_organization_policy(self):
        """Issue #663: a changed organization minimum must also apply when resuming an interrupted write."""
        approval = self.interrupted()
        policy = {"commit": "b" * 40, "minimum": {"guard": "enforce"}, "packs": [], "frozen": None}
        with patch("openguildkit.org_policy.pinned", return_value=policy):
            self.rejects("OGK-ONBOARDING-035", "--apply", approval)
        self.assertFalse((self.root / ".openguildkit/project.json").exists())

    def test_express_name_is_a_correction_not_an_extra_question(self):
        """Issue #663: Express asked for the name already detected from the manifest."""
        (self.root / "package.json").write_text('{"name":"detected-portal"}', encoding="utf-8")
        state = self.cli("--answer", "express", "--value", "true", "--revision", "0")
        self.assertEqual(state["next"]["key"], "q:sector")
        self.assertNotIn("name", state["draft"]["answers"])
        state = self.cli("--answer", "name", "--value", "New portal", "--revision", "1")
        self.assertEqual(state["next"]["key"], "q:sector")
        self.assertEqual(state["draft"]["answers"]["name"], "New portal")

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

    def test_issue_622_a_plan_that_weakens_a_protection_is_applied_by_the_person_at_a_terminal(self):
        """Issue #622: an agent could apply a setup with the guard off and public research on the conversation's word."""
        self.save(answers={"name": "Support portal", "personal_data": "no", "host": "opencode", "guard": "off",
                           "research": "public-sources"})
        preview = self.cli("--preview")
        self.assertTrue(preview["needs_terminal"])
        self.assertEqual(preview["weakens"], ["guard observe -> off", "research public-sources"])
        self.assertIn(f"onboarding --apply {preview['confirm']}", preview["terminal_command"])
        refused = run_cli(self.root, "onboarding", "--apply", preview["confirm"], "--json", expect=1)
        self.assertIn("OGK-ONBOARDING-025", refused.stderr)
        self.assertIn(f"onboarding --apply {preview['confirm']}", refused.stderr)
        self.assertIn("interactive terminal", refused.stderr)
        self.assertIsNone(self.cli()["draft"]["deployment"])
        argv = ["onboarding", "--apply", preview["confirm"], "--json"]
        with self.assertRaises(Refused) as web:
            check_request(command_parser().parse_args(["--project", str(self.root), *argv]), argv, self.root)
        self.assertEqual((web.exception.code, web.exception.reason), ("OGK-WEB-058", "setup-weakens-at-terminal"))
        self.assertIn(f"onboarding --apply {preview['confirm']}", web.exception.command)
        self.assertIn("OGK-CORE-013", run_cli(self.root, "onboarding", "--apply", preview["confirm"], "--json",
                                              typed="no", expect=1).stderr)
        self.assertFalse((self.root / ".openguildkit" / "project.json").exists())
        installed = json.loads(run_cli(self.root, "onboarding", "--apply", preview["confirm"], "--json",
                                       typed=preview["confirm"][:8]).stdout)
        self.assertEqual(installed["draft"]["deployment"]["phase"], "installed")

    def test_issue_622_an_interrupted_weakening_plan_needs_the_terminal_again(self):
        """Issue #622: retrying an interrupted setup must retain the terminal requirement."""
        self.save(answers={"name": "Portal", "personal_data": "no", "host": "opencode", "guard": "off"})
        approval = self.cli("--preview")["confirm"]
        argv = ["onboarding", "--apply", approval, "--json"]
        with patch("openguildkit.onboarding_cli.write_lock", side_effect=OSError("test interruption")):
            run_cli(self.root, *argv, typed=approval[:8], expect=1)
        self.assertEqual(self.cli()["draft"]["deployment"]["phase"], "applying")
        self.rejects("OGK-ONBOARDING-025", "--apply", approval)
        with self.assertRaises(Refused) as web:
            check_request(command_parser().parse_args(["--project", str(self.root), *argv]), argv, self.root)
        self.assertEqual(web.exception.reason, "setup-weakens-at-terminal")
        resumed = json.loads(run_cli(self.root, *argv, typed=approval[:8]).stdout)
        self.assertEqual(resumed["draft"]["deployment"]["phase"], "installed")

    def test_issue_622_a_declined_law_needs_the_terminal_and_a_protective_plan_does_not(self):
        """Issue #622: refusing a proposed law is a weakening the agent cannot apply on the conversation's word."""
        self.save(answers={"name": "Portal", "personal_data": "yes", "host": "opencode"},
                  norms={"gdpr-personal-data": {"answer": "no", "by": "LH", "reason": "No EU residents"}})
        preview = self.cli("--preview")
        self.assertIn("regulation gdpr-personal-data no longer active", preview["weakens"])
        self.rejects("OGK-ONBOARDING-025", "--apply", preview["confirm"])
        self.draft.unlink()
        approval = self.prepared()
        protective = self.cli("--preview")
        self.assertEqual((protective["weakens"], protective["needs_terminal"]), ([], False))
        argv = ["onboarding", "--apply", approval, "--json"]
        check_request(command_parser().parse_args(["--project", str(self.root), *argv]), argv, self.root)
        self.assertEqual(self.cli("--apply", approval)["draft"]["deployment"]["phase"], "installed")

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

    def test_issue_622_correcting_an_answer_returns_to_where_the_person_was(self):
        """Issue #622: correcting an earlier answer moved the cursor to the next question instead of back to the review."""
        self.save(answers={"name": "Portal", "personal_data": "no", "host": "opencode"}, step="review", express=True)
        self.assertEqual(self.cli("--answer", "name", "--value", "Renamed", "--revision", "1")["next"]["key"], "review")
        corrected = self.cli("--answer", "personal_data", "--value", "yes", "--revision", "2")
        self.assertEqual((corrected["next"]["key"], corrected["blocked"]), ("norm:gdpr-personal-data", "norm:gdpr-personal-data"))
        self.draft.unlink()
        self.save(answers={"name": "Portal"}, step="q:personal_data", express=True)
        self.assertEqual(self.cli("--answer", "name", "--value", "Renamed", "--revision", "1")["next"]["key"],
                         "q:personal_data")

    def test_issue_622_an_answer_outside_the_choices_is_refused_when_it_is_recorded(self):
        """Issue #622: --answer took any value for a choice, and the error only came at the preview."""
        for field, value in (("host", "cursorx"), ("guard", "strict"), ("personal_data", "maybe"),
                             ("boards", '["security", "nobody"]'), ("roles", "backend"), ("name", '["Portal"]'),
                             ("checks", '[{"command": "npm test"}]')):
            with self.subTest(field=field):
                self.rejects("OGK-ONBOARDING-032", "--answer", field, "--value", value, "--revision", "0")
        self.assertFalse(self.draft.exists())
        self.cli("--answer", "host", "--value", "opencode", "--revision", "0")
        self.assertEqual(self.cli("--answer", "personal_data", "--value", "unsure", "--revision", "1")["draft"]
                         ["answers"]["personal_data"], "unsure")

    def test_issue_622_the_page_and_the_cli_walk_the_same_steps_and_stop_at_the_same_answers(self):
        """Issue #622: nothing showed that the page and an agent ask the same steps and block on the same answers."""
        journeys = json.loads(JOURNEYS.read_text(encoding="utf-8"))
        catalog = load_catalog()
        for case in journeys["cases"]:
            with self.subTest(case=case["name"]):
                questions = [{**question, "default": case["detected_components"]}
                             if question["id"] == "components" and "detected_components" in case else question
                             for question in journeys["questions"]]
                draft = {**new_onboarding_draft(), "answers": case["answers"], "norms": case["norms"],
                         "express": case["express"], "topics": case.get("topics")}
                plan = {"matched": [{"id": norm} for norm in case["proposed"]]}
                self.assertEqual([step["key"] for step in onboarding_steps(draft, questions, plan, catalog)], case["steps"])
                self.assertEqual(first_blocked(draft, questions, plan, catalog), case["blocked"])

    def test_issue_764_uncertain_personal_data_retains_the_follow_up(self):
        """Issue #764: an alias for unsure hid the decisions question and discarded its answer from the plan."""
        journeys = json.loads(JOURNEYS.read_text(encoding="utf-8"))
        catalog = load_catalog()
        plan = {"matched": [{"id": "gdpr-personal-data"}]}
        for case in journeys["personal_data_answers"]:
            with self.subTest(value=case["input"]):
                answers = {"name": "Portal", "personal_data": case["input"], "people_decisions": "yes"}
                draft = {**new_onboarding_draft(), "answers": dict(answers), "express": True}
                steps = onboarding_steps(draft, journeys["questions"], plan, catalog)
                asks = case["choice"] != "no"
                self.assertEqual("q:people_decisions" in [step["key"] for step in steps], asks)
                self.assertEqual(first_blocked(draft, journeys["questions"], plan, catalog), "norm:gdpr-personal-data")
                self.assertEqual(plan_answers(draft, plan, catalog).get("people_decisions"), "yes" if asks else None)
                self.assertEqual(draft["answers"], answers)

    def test_issue_622_a_personalised_setup_asks_only_the_essential_questions_and_the_chosen_topics(self):
        """Issue #622: the complete path asked every optional question; the person can now choose the themes to set."""
        start = self.cli()
        self.assertEqual([topic["id"] for topic in start["topics"]],
                         ["projet", "equipe", "regles", "conseil", "agent", "habitudes"])
        self.assertEqual(next(topic for topic in start["topics"] if topic["id"] == "agent")["questions"], ["guard"])
        for value in ('["donnees"]', '"regles"', '["regles", "regles"]'):
            with self.subTest(value=value):
                self.rejects("OGK-ONBOARDING-034", "--answer", "topics", "--value", value, "--revision", "0")
        chosen = self.cli("--answer", "topics", "--value", '["regles", "agent"]', "--revision", "0")
        self.assertEqual((chosen["draft"]["topics"], chosen["draft"]["express"], chosen["next"]["key"]),
                         (["regles", "agent"], False, "q:name"))
        self.assertNotIn("topics", chosen)
        revision = chosen["draft"]["revision"]
        for field, value in (("name", "Portal"), ("sector", "general"), ("personal_data", "no")):
            answered = self.cli("--answer", field, "--value", value, "--revision", str(revision))
            revision = answered["draft"]["revision"]
        self.assertEqual(answered["next"]["key"], "q:patterns")
        express = self.cli("--answer", "express", "--value", "true", "--revision", str(revision))
        self.assertEqual(express["next"]["key"], "q:host")
        self.assertEqual(express["draft"]["topics"], ["regles", "agent"])

    def test_issue_622_a_draft_saved_before_the_topics_existed_still_asks_every_chapter(self):
        """Issue #622: a draft saved by an earlier release has no topics and resumes on the complete path."""
        self.save(answers={"name": "Portal", "personal_data": "no"}, step="q:roles")
        saved = json.loads(self.draft.read_text(encoding="utf-8"))
        del saved["topics"]
        self.draft.write_text(json.dumps(saved), encoding="utf-8")
        resumed = self.cli()
        self.assertEqual((resumed["next"]["key"], resumed["draft"]["topics"]), ("q:roles", None))

    def test_issue_622_the_first_steps_after_setup_outlive_the_launch_of_the_page(self):
        """Issue #622: the Royaume's first steps came back at each launch, the team share done or the list hidden."""
        prefs = self.root / ".openguildkit" / "work" / "ui-prefs.json"
        prefs.parent.mkdir(parents=True, exist_ok=True)
        for kept, read in (("shared", {"first_steps": "shared"}), ("hidden", {"first_steps": "hidden"}), ("done", {})):
            prefs.write_text(json.dumps({"first_steps": kept}), encoding="utf-8")
            self.assertEqual(read_prefs(self.root), read)

    def test_issue_666_the_answers_to_a_recommendation_outlive_the_page_and_keep_a_closed_shape(self):
        """Issue #666: « Plus tard » and « Ne plus me le proposer » must outlive the session, and nothing else is kept."""
        for kept in ({}, {"tool:jira": "dismissed"}, {"tool:jira": "later:2", "tool:notion": "dismissed"}):
            self.assertIsNone(suggestions_problem(kept))
        refused = ["dismissed", {"tool:jira": "snoozed"}, {"tool:jira": 3}, {"": "dismissed"}, {"x" * 81: "dismissed"},
                   {"tool:jira": "later:12345"}, {"a\nb": "dismissed"}, {f"tool:{n}": "dismissed" for n in range(41)}]
        self.assertTrue(all(suggestions_problem(bad) for bad in refused))
        prefs = self.root / ".openguildkit" / "work" / "ui-prefs.json"
        prefs.parent.mkdir(parents=True, exist_ok=True)
        for kept, read in (({"tool:jira": "later:1"}, {"suggestions": {"tool:jira": "later:1"}}), ({"tool:jira": "forever"}, {})):
            prefs.write_text(json.dumps({"suggestions": kept}), encoding="utf-8")
            self.assertEqual(read_prefs(self.root), read)

    def test_issue_758_malformed_patterns_leave_the_saved_draft_unchanged(self):
        """Issue #758: an incomplete scoped pattern raised KeyError instead of a choice error."""
        self.save(answers={"name": "Support portal"}, step="q:patterns")
        saved = self.draft.read_bytes()
        scoped = {"id": "react-web", "components": ["dashboard"]}
        invalid = [{}, {"components": ["dashboard"]}, {"id": "react-web"}, {**scoped, "extra": True},
                   {**scoped, "id": None}, {**scoped, "id": ["react-web"]}, {**scoped, "id": "unknown-pattern"}]
        invalid.extend({**scoped, "components": scope} for scope in (None, "dashboard", [None], [""], ["a\nb"]))
        for malformed in invalid:
            with self.subTest(pattern=malformed):
                self.rejects("OGK-ONBOARDING-032", "--answer", "patterns", "--value",
                             json.dumps(["react-web", malformed]), "--revision", "1")
                self.assertEqual(self.draft.read_bytes(), saved)
        result = self.cli("--answer", "patterns", "--value", json.dumps([scoped]), "--revision", "1")
        self.assertEqual(result["draft"]["answers"]["patterns"], [scoped])
        self.assertEqual(result["draft"]["revision"], 2)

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
        self.rejects("OGK-ONBOARDING-016", "--probe", self.probe_value())
        argv = ["onboarding", "--probe", "--json"]
        with self.assertRaises(Refused) as refused:
            check_request(command_parser().parse_args(argv), argv, self.root)
        self.assertEqual(refused.exception.code, "OGK-WEB-057")

    def probe_value(self):
        text = (self.root / ".agents" / "skills" / "openguildkit" / "references" / "reference-check.md").read_text(
            encoding="utf-8")
        return re.search(r"onboarding --probe (\S+) --json", text).group(1)

    def test_issue_622_the_reference_check_takes_the_value_only_the_installed_skill_gives_and_names_its_host(self):
        """Issue #622: the reference check passed without any sign that the host had read the installed skill."""
        self.cli("--apply", self.prepared())
        self.cli("--connect")
        self.cli("--verify")
        self.rejects("OGK-ONBOARDING-033", "--probe")
        self.rejects("OGK-ONBOARDING-033", "--probe", "made-up")
        markers = {name: "" for name in ("AI_AGENT", "CLAUDECODE", "GEMINI_CLI", "OPENCODE", "CODEX_SANDBOX", "CODEX_THREAD_ID")}
        with patch.dict("os.environ", markers):
            probe = self.cli("--probe", self.probe_value())["draft"]["deployment"]["probe"]
        self.assertEqual((probe["host"], probe["host_source"], probe["passes"]), ("opencode", "profile", True))
        with patch.dict("os.environ", {**markers, "AI_AGENT": "opencode_1-19-6_agent"}):
            probe = self.cli("--probe", self.probe_value())["draft"]["deployment"]["probe"]
        self.assertEqual((probe["host"], probe["host_source"], probe["agent_version"]), ("opencode", "environment", "1.19.6"))

    def test_issue_622_the_preview_names_the_planned_controls_and_what_waits_for_a_person(self):
        """Issue #622: the controls and the person's own steps (Codex trust, openguildkit off the PATH) came after --connect."""
        self.save(answers={"name": "Portal", "personal_data": "no", "host": "codex"})
        with patch("shutil.which", return_value=None):
            preview = self.cli("--preview")
        controls = {control["id"]: control for control in preview["controls"]}
        self.assertEqual((controls["board"]["status"], controls["board"]["relies_on"]), ("missing", "host"))
        self.assertEqual((controls["approval"]["status"], controls["approval"]["relies_on"]), ("enforced", "host"))
        self.assertEqual(controls["external-actions"]["relies_on"], "person")
        self.assertEqual([action["id"] for action in preview["human_actions"]], ["path", "codex-trust", "new-session", "ci"])
        with patch("shutil.which", return_value="/usr/local/bin/openguildkit"):
            preview = self.cli("--preview")
        self.assertNotIn("path", [action["id"] for action in preview["human_actions"]])
        self.assertFalse((self.root / ".codex").exists())

    def test_issue_622_existing_rules_tools_and_settings_name_their_file_and_key(self):
        """Issue #622: the setup listed the paths it found, not the rules, tools and settings they hold."""
        (self.root / "AGENTS.md").write_text("# Team\n\n## Build\n\nRun make.\n\n## Review\n\nTwo approvals.\n",
                                             encoding="utf-8")
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "settings.json").write_text(
            '{"permissions": {"deny": ["Bash(rm:*)"]}, "hooks": {"PreToolUse": []}}', encoding="utf-8")
        (self.root / ".codex").mkdir()
        (self.root / ".codex" / "config.toml").write_text('web_search = "live"\n[sandbox_workspace_write]\nnetwork_access = false\n',
                                                         encoding="utf-8")
        (self.root / "package.json").write_text('{"scripts": {"test": "vitest run"}, "dependencies": {"@sentry/node": "8"}}',
                                                encoding="utf-8")
        found = {(item["kind"], item["path"]): item["keys"] for item in self.cli()["provenance"]}
        self.assertEqual(found[("instructions", "AGENTS.md")], ["Build", "Review"])
        self.assertEqual(found[("settings", ".claude/settings.json")], ["permissions.deny", "hooks.PreToolUse"])
        self.assertEqual(found[("settings", ".codex/config.toml")], ["web_search", "sandbox_workspace_write.network_access"])
        self.assertEqual(found[("check", "package.json")], ["scripts.test"])
        self.assertEqual(found[("tool", "package.json")], ["dependencies.@sentry/node"])
        self.assertEqual(found[("host", ".claude")], ["claude-code"])

    def test_issue_622_a_failed_check_is_recorded_finding_by_finding(self):
        """Issue #622: the end of the setup showed the result of check as one message."""
        self.cli("--apply", self.prepared())
        self.cli("--connect")
        (self.root / "AGENTS.md").write_text("# Changed after installation\n", encoding="utf-8")
        check = self.cli("--verify")["draft"]["deployment"]["check"]
        self.assertFalse(check["passes"])
        self.assertTrue(check["findings"])
        self.assertTrue(all({"code", "level", "message"} <= set(item) for item in check["findings"]))
        self.assertIn("AGENTS.md", [item["path"] for item in check["findings"]])
        self.assertEqual(check["message"], check["findings"][0]["message"])

    def test_issue_622_the_reference_check_rechecks_the_project_after_a_change(self):
        self.cli("--apply", self.prepared())
        self.cli("--connect")
        self.assertEqual(self.cli("--verify")["draft"]["deployment"]["phase"], "verified")
        (self.root / "AGENTS.md").write_text("# Changed after verification\n", encoding="utf-8")
        deployment = self.cli("--probe", self.probe_value())["draft"]["deployment"]
        self.assertEqual(deployment["phase"], "connected")
        self.assertFalse(deployment["check"]["passes"])
        self.assertNotIn("probe", deployment)
