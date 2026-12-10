"""The profile changes after setup through openguildkit profile, with who, when and why, never by hand."""

import copy
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit.catalog import load_catalog
from openguildkit.profile_changes import check_proposal
from openguildkit.project import load_profile, validate_profile
from openguildkit.storage import write_json
from tests.support import run_cli

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"
TASK = "request-status"
DAY = {"SOURCE_DATE_EPOCH": "1795219200"}  # 2026-11-21


class ProfileCommandTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_json(self.root / "answers.json", {"name": "Ledger", "personal_data": "no", "stack": ["Python"]})
        self.run_cli("init", "--answers", self.root / "answers.json")

    def run_cli(self, *arguments, code=0):
        result = run_cli(self.root, *arguments, expect=code, env=DAY)
        return result.stdout, result.stderr

    def profile(self) -> dict:
        return json.loads((self.root / ".openguildkit" / "project.json").read_text(encoding="utf-8"))

    def agents(self) -> str:
        return (self.root / "AGENTS.md").read_text(encoding="utf-8")

    def test_a_second_init_fails_and_names_the_profile_command(self):
        _, error = self.run_cli("init", "--answers", self.root / "answers.json", code=1)
        self.assertIn("already initialized", error)
        self.assertIn("openguildkit profile", error)

    def test_adopt_records_who_when_and_why_and_rewrites_the_instructions(self):
        output, _ = self.run_cli("profile", "adopt", "gdpr-personal-data", "--by", "Camille Martin",
                                 "--reason", "The sign-up form stores emails")
        self.assertIn("Profile changed: adopt gdpr-personal-data, by Camille Martin on 2026-11-21", output)
        self.assertIn("gdpr-personal-data", self.profile()["patterns"])
        self.assertEqual(self.profile()["changes"][-1], {"change": "adopt gdpr-personal-data", "by": "Camille Martin",
                                                         "on": "2026-11-21", "reason": "The sign-up form stores emails"})
        self.assertIn("Adopted `gdpr-personal-data` by Camille Martin on 2026-11-21", self.agents())
        preview, _ = self.run_cli("preview")
        self.assertRegex(preview, r"gdpr-personal-data \(\d+ rules\)")
        self.assertIn("adopted by Camille Martin on 2026-11-21: The sign-up form stores emails", preview)
        self.run_cli("check")

    def test_declining_a_regulation_is_typed_at_a_terminal_and_shows_everywhere(self):
        self.run_cli("profile", "adopt", "gdpr-personal-data", "--by", "Camille", "--reason", "Emails")
        arguments = ("profile", "decline", "gdpr-personal-data", "--by", "Camille Martin", "--reason", "No personal data")
        with patch("sys.stdin.isatty", return_value=False):
            _, error = self.run_cli(*arguments, code=1)
        self.assertIn("weakens a protection", error)
        self.assertIn("gdpr-personal-data", self.profile()["patterns"])
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="gdpr-personal-data"):
            self.run_cli(*arguments)
        profile = self.profile()
        self.assertNotIn("gdpr-personal-data", profile.get("patterns", []))
        self.assertEqual(profile["declined"], [{"id": "gdpr-personal-data", "by": "Camille Martin", "on": "2026-11-21",
                                                "reason": "No personal data"}])
        self.assertIn("Declined `gdpr-personal-data` by Camille Martin on 2026-11-21: No personal data", self.agents())
        preview, _ = self.run_cli("preview")
        self.assertIn("Declined, not active: gdpr-personal-data by Camille Martin", preview)
        recommend, _ = self.run_cli("recommend")
        self.assertIn("gdpr-personal-data by Camille Martin on 2026-11-21: No personal data", recommend)
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        consultation, _ = self.run_cli("task", "consult", TASK, "--answers", EXAMPLE / "answers.json")
        self.assertIn("- Declined, not active: gdpr-personal-data by Camille Martin on 2026-11-21: No personal data.",
                      consultation)
        template = json.loads(self.run_cli("task", "template", TASK)[0])
        review = {"consultation_id": template["consultation_id"], **json.loads((EXAMPLE / "review.json").read_text())}
        review["boards"] = [entry for entry in review["boards"] if entry["id"] in {b["id"] for b in template["boards"]}]
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", TASK, "--file", self.root / "review.json")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=TASK):
            self.run_cli("task", "decide", TASK, "--approve", "--by", "Camille", "--reason", "Agreed")
        record = json.loads((self.root / self.run_cli("task", "export", TASK)[0].strip()).read_text(encoding="utf-8"))
        self.assertEqual(record["declined"], profile["declined"])
        self.run_cli("check")

    def test_lowering_the_guard_or_allowing_public_research_needs_a_terminal(self):
        for field, value in (("guard", "off"), ("research", "public-sources")):
            with self.subTest(field=field), patch("sys.stdin.isatty", return_value=False):
                _, error = self.run_cli("profile", "set", field, value, "--by", "Sam", "--reason", "Demo", code=1)
                self.assertIn("is the person's decision", error)
        output, _ = self.run_cli("profile", "set", "guard", "enforce", "--by", "Sam", "--reason", "Audit")
        self.assertIn("openguildkit host apply", output)
        self.assertEqual(self.profile()["guard"], "enforce")

    def test_every_weakening_needs_a_terminal_and_names_what_it_weakens(self):
        setup = [("add", "pack", "gdpr", "gdpr"), ("add", "pack", "llm-evaluations", "llm-evaluations"),
                 ("set", "personal-data", "yes", "yes"), ("set", "host", "claude-code", "claude-code")]
        for action, field, value, _ in setup:
            self.run_cli("profile", action, field, value, "--by", "Sam", "--reason", "Setup")
        cases = (
            (("remove", "pack", "gdpr"), "protective pack gdpr removed", "gdpr"),
            (("remove", "pack", "secure-sdlc"), "protective pack secure-sdlc removed", "secure-sdlc"),
            (("remove", "pack", "llm-evaluations"), "protective pack llm-evaluations removed", "llm-evaluations"),
            (("set", "personal-data", "no"), "personal data set to no", "no"),
            (("set", "host", "other"), "host claude-code -> other, whose settings enforce less", "other"),
        )
        for arguments, weakened, target in cases:
            with self.subTest(arguments=arguments):
                before = self.profile()
                with patch("sys.stdin.isatty", return_value=False):
                    _, error = self.run_cli("profile", *arguments, "--by", "Sam", "--reason", "Lighter", code=1)
                self.assertIn(weakened, error)
                self.assertEqual(self.profile(), before)
                with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=target):
                    self.run_cli("profile", *arguments, "--by", "Sam", "--reason", "Lighter")
        self.run_cli("profile", "remove", "pack", "python", "--by", "Sam", "--reason", "Not a protection")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="security legal"):
            self.run_cli("profile", "add", "board", "security", "legal", "--by", "Sam", "--reason", "Both")
        for board in ("security", "legal"):
            with self.subTest(board=board), patch("sys.stdin.isatty", return_value=False):
                _, error = self.run_cli("profile", "remove", "board", board, "--by", "Sam", "--reason", "x", code=1)
                self.assertIn(f"board {board} no longer advises", error)

    def test_lists_change_by_command_and_refuse_what_is_unknown_or_already_there(self):
        # OGK-PROFILE-011
        self.run_cli("profile", "add", "check", "python -m unittest", "--by", "Sam", "--reason", "Tests exist")
        self.run_cli("profile", "add", "tool", "Jira", "--by", "Sam", "--reason", "Tracker")
        self.run_cli("profile", "add", "role", "backend", "--by", "Sam", "--reason", "API team")
        self.run_cli("profile", "add", "pack", "api-design", "--by", "Sam", "--reason", "Public API")
        # From every board to the security board alone: legal stops advising, which the person types.
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="security"):
            _, error = self.run_cli("profile", "add", "board", "security", "--by", "Sam", "--reason", "Always")
        self.assertIn("board legal no longer advises", error)
        self.run_cli("profile", "add", "convention", "Branches are named feature/X", "--by", "Sam", "--reason", "Team")
        profile = self.profile()
        self.assertEqual(profile["checks"], ["python -m unittest"])
        self.assertEqual((profile["tools"], profile["roles"], profile["boards"]), (["Jira"], ["backend"], ["security"]))
        self.assertIn("api-design", profile["packs"])
        # A check command removed is a protection less: the person types it at a terminal.
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="python -m unittest"):
            self.run_cli("profile", "remove", "check", "python -m unittest", "--by", "Sam", "--reason", "Moved to CI")
        self.assertEqual(self.profile()["checks"], [])
        self.run_cli("profile", "set", "host", "codex", "--by", "Sam", "--reason", "Team moved")
        self.assertEqual(self.profile()["host"], "codex")
        # OGK-PROFILE-017
        for arguments, message in ((("add", "pack", "no-such-pack"), "Unknown pack"),
                                   (("add", "tool", "Jira"), "already in"),
                                   (("remove", "pack", "agent-workflow"), "required"),
                                   (("set", "guard", "strict"), "guard must be one of")):
            with self.subTest(arguments=arguments):
                _, error = self.run_cli("profile", *arguments, "--by", "Sam", "--reason", "x", code=1)
                self.assertIn(message, error)
        self.assertEqual(len(self.profile()["changes"]), 8)

    def test_a_change_names_the_tasks_it_touches_as_update_and_sync_do(self):
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        self.run_cli("task", "consult", TASK, "--answers", EXAMPLE / "answers.json")
        output, _ = self.run_cli("profile", "add", "pack", "api-design", "--by", "Sam", "--reason", "Public API")
        self.assertIn("Tasks consulted under the previous rules:", output)
        self.assertIn(f"  {TASK} (consulting): ", output)

    def approve_example_task(self):
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        self.run_cli("task", "consult", TASK, "--answers", EXAMPLE / "answers.json")
        template = json.loads(self.run_cli("task", "template", TASK)[0])
        review = {"consultation_id": template["consultation_id"], **json.loads((EXAMPLE / "review.json").read_text())}
        review["boards"] = [entry for entry in review["boards"] if entry["id"] in {b["id"] for b in template["boards"]}]
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", TASK, "--file", self.root / "review.json")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=TASK):
            self.run_cli("task", "decide", TASK, "--approve", "--by", "Camille", "--reason", "Agreed")
    def test_a_stale_approval_names_the_setting_that_changed(self):
        self.approve_example_task()
        # The guard and the tools change no rule, check or board of the task: the approval stands.
        self.run_cli("profile", "set", "guard", "enforce", "--by", "Sam", "--reason", "Audit")
        self.run_cli("profile", "add", "tool", "Jira", "--by", "Sam", "--reason", "Tracker")
        self.assertNotIn("earlier rules", self.run_cli("check")[1])
        self.run_cli("profile", "set", "personal-data", "yes", "--by", "Sam", "--reason", "Accounts")
        _, error = self.run_cli("check", code=1)
        self.assertIn("personal data", error)
        self.assertNotIn("guard observe -> enforce", error)
        self.assertNotIn("the boards or the project settings changed", error)

    def test_adding_a_pack_invalidates_an_approval(self):
        """Issue #567: a new pack must invalidate an approval made under the old rules."""
        self.approve_example_task()
        listed, _ = self.run_cli("task", "list")
        self.assertIn(f"{TASK} [approved", listed)
        self.assertNotIn("approval no longer holds", listed)
        self.run_cli("profile", "add", "pack", "api-design", "--by", "Sam", "--reason", "Public API")
        listed, _ = self.run_cli("task", "list")
        self.assertIn("approval no longer holds", listed)

    def typed(self, *arguments, confirm: str):
        """A profile command a person types at a terminal, confirming with the word asked."""
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=confirm):
            return self.run_cli("profile", *arguments)

    def test_signed_approvals_waivers_and_required_reviews_have_their_commands(self):
        # OGK-PROFILE-014, OGK-PROFILE-016
        signers = ("--signers", ".openguildkit/allowed_signers", "--approver", "camille@example.test")
        self.run_cli("profile", "add", "required-board", "security", "--by", "Sam", "--reason", "Audit")
        self.run_cli("profile", "add", "required-rule", "secure-sdlc", "--by", "Sam", "--reason", "Audit")
        self.run_cli("profile", "set", "ask-every-rule", "yes", "--by", "Sam", "--reason", "Audit")
        self.typed("set", "approval", "signed", *signers, "--by", "Camille", "--reason", "Guard enforced", confirm="signed")
        self.typed("set", "waivers", "allowed", "--allowed-by", "Camille Martin", "--max-days", "30", "--by", "Camille",
                   "--reason", "Pilot", confirm="allowed")
        profile = self.profile()
        self.assertEqual((profile["required_boards"], profile["required_rules"], profile["ask_every_rule"]),
                         (["security"], ["secure-sdlc"], True))
        self.assertEqual(profile["approval"], {"mode": "signed", "allowed_signers": ".openguildkit/allowed_signers",
                                               "approvers": ["camille@example.test"]})
        self.assertEqual(profile["waivers"], {"allowed_by": ["Camille Martin"], "max_days": 30})
        self.assertEqual([entry["change"] for entry in profile["changes"]], [
            "add required-board security", "add required-rule secure-sdlc", "set ask-every-rule yes",
            "set approval signed (signers .openguildkit/allowed_signers; approvers camille@example.test)",
            "set waivers allowed (by Camille Martin; up to 30 days)"])
        self.assertIn("Approvals must be signed by camille@example.test", self.agents())
        # Tightening needs no terminal: fewer waivers, then no waiver at all.
        self.run_cli("profile", "set", "waivers", "allowed", "--allowed-by", "Camille Martin", "--max-days", "10",
                     "--by", "Sam", "--reason", "Shorter")
        self.run_cli("profile", "set", "waivers", "none", "--by", "Sam", "--reason", "No waiver")
        self.assertNotIn("waivers", self.profile())
        for arguments, message in (
                (("set", "approval", "signed", "--signers", "keys"), "needs --signers PATH and at least one --approver"),
                (("set", "waivers", "allowed", "--max-days", "5"), "needs at least one --allowed-by NAME"),
                (("set", "guard", "enforce", "--approver", "Sam"), "--approver belongs to profile set approval signed"),
                (("set", "waivers", "none"), "waivers is already none"),
                (("add", "required-rule", "no-such-pack"), "Unknown required rule")):
            with self.subTest(arguments=arguments):
                _, error = self.run_cli("profile", *arguments, "--by", "Sam", "--reason", "x", code=1)
                self.assertIn(message, error)

    def test_changing_the_approval_mode_says_to_apply_the_host_settings(self):
        signers = ("--signers", ".openguildkit/allowed_signers", "--approver", "camille@example.test")
        output, _ = self.typed("set", "approval", "signed", *signers, "--by", "Camille", "--reason", "Audit",
                               confirm="signed")
        self.assertIn("Run openguildkit host apply, then openguildkit host check", output)
        output, _ = self.typed("set", "approval", "local", "--by", "Camille", "--reason", "Pilot over", confirm="local")
        self.assertIn("Run openguildkit host apply, then openguildkit host check", output)

    def test_each_protection_of_the_profile_is_lowered_only_at_a_terminal(self):
        signers = ("--signers", ".openguildkit/allowed_signers", "--approver", "camille@example.test")
        self.run_cli("profile", "add", "check", "python -m unittest", "--by", "Sam", "--reason", "Tests")
        self.run_cli("profile", "add", "required-board", "security", "--by", "Sam", "--reason", "Audit")
        self.run_cli("profile", "add", "required-rule", "secure-sdlc", "--by", "Sam", "--reason", "Audit")
        self.run_cli("profile", "set", "ask-every-rule", "yes", "--by", "Sam", "--reason", "Audit")
        self.typed("set", "approval", "signed", *signers, "--by", "Camille", "--reason", "Audit", confirm="signed")
        self.typed("set", "waivers", "allowed", "--allowed-by", "Camille", "--max-days", "30", "--by", "Camille",
                   "--reason", "Pilot", confirm="allowed")
        cases = (
            (("set", "approval", "local"), "signed approvals turned off", "local"),
            (("set", "approval", "signed", *signers, "--approver", "agent@example.test"),
             "approver agent@example.test added", "signed"),
            (("set", "approval", "signed", "--signers", "keys/signers", "--approver", "camille@example.test"),
             "allowed signers moved from .openguildkit/allowed_signers to keys/signers", "signed"),
            (("set", "waivers", "allowed", "--allowed-by", "Camille", "--allowed-by", "agent", "--max-days", "30"),
             "waivers widened: agent may waive", "allowed"),
            (("set", "waivers", "allowed", "--allowed-by", "Camille", "--max-days", "366"),
             "waivers widened: a waiver lasts up to 366 days instead of 30", "allowed"),
            (("remove", "required-rule", "secure-sdlc"), "required rule secure-sdlc removed", "secure-sdlc"),
            (("remove", "required-board", "security"), "required board security removed", "security"),
            (("remove", "check", "python -m unittest"), "check command python -m unittest removed", "python -m unittest"),
            (("set", "ask-every-rule", "no"), "every rule no longer asked", "no"),
        )
        for arguments, weakened, target in cases:
            with self.subTest(arguments=arguments):
                before = self.profile()
                with patch("sys.stdin.isatty", return_value=False):
                    _, error = self.run_cli("profile", *arguments, "--by", "agent", "--reason", "Faster", code=1)
                self.assertIn(weakened, error)
                self.assertIn("is the person's decision", error)
                self.assertEqual(self.profile(), before)
                with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="wrong"):
                    _, error = self.run_cli("profile", *arguments, "--by", "Camille", "--reason", "Agreed", code=1)
                self.assertIn("cancelled", error)
                self.assertEqual(self.profile(), before)
        self.typed("set", "approval", "local", "--by", "Camille", "--reason", "Pilot over", confirm="local")
        self.assertNotIn("approval", self.profile())
        # Signing turned on decides who approves without a terminal: a person sets it up.
        with patch("sys.stdin.isatty", return_value=False):
            _, error = self.run_cli("profile", "set", "approval", "signed", *signers, "--by", "agent", "--reason", "x",
                                    code=1)
        self.assertIn("signed approvals turned on: camille@example.test approve with a key listed in "
                      ".openguildkit/allowed_signers", error)

    def approved_task(self):
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        self.run_cli("task", "consult", TASK, "--answers", EXAMPLE / "answers.json")
        template = json.loads(self.run_cli("task", "template", TASK)[0])
        review = {"consultation_id": template["consultation_id"], **json.loads((EXAMPLE / "review.json").read_text())}
        review["boards"] = [entry for entry in review["boards"] if entry["id"] in {b["id"] for b in template["boards"]}]
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", TASK, "--file", self.root / "review.json")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=TASK):
            self.run_cli("task", "decide", TASK, "--approve", "--by", "Camille", "--reason", "Agreed")

    def test_the_approvals_a_change_voids_are_named_before_it_is_written(self):
        self.run_cli("profile", "add", "check", "python -m unittest", "--by", "Sam", "--reason", "Tests")
        self.approved_task()
        with patch("sys.stdin.isatty", return_value=False):
            _, error = self.run_cli("profile", "remove", "check", "python -m unittest", "--by", "agent", "--reason",
                                    "Slow", code=1)
        self.assertIn(f"It also voids the approval of {TASK}. Nothing was written.", error)
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="wrong"):
            _, prompt = self.run_cli("profile", "remove", "check", "python -m unittest", "--by", "Sam", "--reason",
                                     "Slow", code=1)
        self.assertIn(f"It also voids the approval of {TASK}. Type python -m unittest to confirm", prompt)
        output, _ = self.run_cli("profile", "add", "check", "python -m compileall -q .", "--by", "Sam", "--reason",
                                 "Syntax")
        announced = output.index(f"This change voids the approval of {TASK}")
        self.assertLess(announced, output.index("Profile changed: add check"))

    def test_a_neutral_change_does_not_announce_an_already_void_approval(self):
        """Issue #586: a profile change claims to void an approval that already stopped holding."""
        self.approved_task()
        self.run_cli("profile", "add", "check", "python -m compileall -q .", "--by", "Sam", "--reason", "Syntax")
        output, error = self.typed("set", "guard", "off", "--by", "Sam", "--reason", "Team practice", confirm="off")
        self.assertNotIn("voids the approval", output + error)

    def test_a_new_tool_or_convention_announces_no_voided_approval(self):
        self.approved_task()
        for words in (("add", "tool", "jira"), ("add", "convention", "Write commit messages in English.")):
            output, error = self.run_cli("profile", *words, "--by", "Sam", "--reason", "Team practice")
            self.assertNotIn("voids the approval", output + error)
        self.run_cli("task", "verify", TASK)

    def test_no_page_of_the_docs_asks_to_edit_the_profile_by_hand(self):
        """A change a profile command makes is documented with that command, not as an edit of project.json."""
        repo = Path(__file__).resolve().parents[1]
        pages = sorted([*(repo / "docs").glob("*.md"), *(repo / "web" / "docs").glob("*.md"), repo / "README.md",
                        repo / "README.en.md", repo / "CONTRIBUTING.md"])
        edit = re.compile(r"\b(edit|add|adds|remove|set)\b[^.]*`?\.openguildkit/project\.json", re.I)
        # A setting written as JSON for the reader to put in the profile: "with `"required_boards": [...]` in its
        # profile", "set `"ask_every_rule": true`". A sentence that only says what the profile holds is fine.
        snippet = r'`"(?:approval|waivers|required_boards|required_rules|ask_every_rule|checks|packs|tools|sector)"[^`]*`'
        key = re.compile(rf"\b(?:with|set) {snippet}|{snippet}\s+in (?:its|the) profile"
                         rf"|{snippet}\s+in `?\.openguildkit/project\.json")
        # No command reads a profile that names a sector the catalog lacks: that one is fixed by hand.
        by_hand_only = "no command can read a profile whose sector is unknown"
        found = []
        for page in pages:
            for sentence in re.split(r"(?<=[.!?])\s+|\n", page.read_text(encoding="utf-8")):
                asks = edit.search(sentence) or key.search(sentence)
                if asks and "openguildkit profile" not in sentence and by_hand_only not in sentence:
                    found.append(f"{page.relative_to(repo).as_posix()}: {sentence.strip()[:120]}")
        self.assertEqual(found, [])

    def test_a_new_condition_names_the_norm_it_brings(self):
        output, _ = self.run_cli("profile", "set", "personal-data", "yes", "--by", "Sam", "--reason", "Accounts")
        self.assertIn("Norm gdpr-personal-data now concerns the project", output)
        self.assertNotIn("gdpr-personal-data", self.profile().get("patterns", []))
        self.assertIn("No open task was consulted under the previous profile.", output)


class ProposalCheckTests(unittest.TestCase):
    """check_proposal says what a profile command would write, without writing it: the retrospective only proposes
    commands it knows the profile accepts (issue #423)."""

    def setUp(self):
        self.catalog = load_catalog()
        answers = json.loads((EXAMPLE / "profile.json").read_text(encoding="utf-8"))
        self.answers = {**answers, "boards": ["product", "qa", "security", "legal"]}
        self.profile = validate_profile(self.answers, self.catalog)

    def test_it_gives_the_profile_the_command_would_write_and_what_it_weakens(self):
        updated, weakens = check_proposal(self.profile, self.catalog, "remove", "check", "npm test")
        self.assertNotIn("npm test", updated["checks"])
        self.assertEqual(weakens, ["check command npm test removed"])
        updated, weakens = check_proposal(self.profile, self.catalog, "add", "required-rule", "python/follow-python-style")
        self.assertEqual((updated["required_rules"], weakens), (["python/follow-python-style"], []))
        updated, weakens = check_proposal(self.profile, self.catalog, "decline", None, "python-fastapi-postgresql")
        self.assertEqual([item["id"] for item in updated["declined"]], ["python-fastapi-postgresql"])
        self.assertNotIn("python-fastapi-postgresql", updated["patterns"])
        self.assertEqual(weakens, [])
        self.assertEqual(check_proposal(self.profile, self.catalog, "remove", "board", "security")[1],
                         ["board security no longer advises"])

    def test_it_refuses_what_the_command_refuses(self):
        # OGK-PROFILE-001, OGK-PROFILE-012, OGK-PROFILE-013, OGK-PROJECT-022
        for arguments, message in ((("remove", "check", "make"), "not in the profile's checks"),
                                   (("add", "required-rule", "python/no-such-rule"), "Unknown required rule"),
                                   (("decline", None, "no-such-pattern"), "Unknown pattern"),
                                   (("remove", "board", "design"), "not in the profile's boards"),
                                   (("remove", "pack", "agent-workflow"), "cannot be removed")):
            with self.subTest(arguments), self.assertRaisesRegex(ValueError, message):
                check_proposal(self.profile, self.catalog, *arguments)

    def test_it_writes_nothing_and_leaves_the_profile_it_was_given_alone(self):
        before = copy.deepcopy(self.profile)
        check_proposal(self.profile, self.catalog, "remove", "check", "npm test")
        check_proposal(self.profile, self.catalog, "decline", None, "python-fastapi-postgresql")
        self.assertEqual(self.profile, before)

    def test_it_gives_the_profile_the_real_command_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            root.mkdir()
            write_json(root / "answers.json", self.answers)
            run_cli(root, "init", "--answers", root / "answers.json")
            for action, field, value in (("remove", "check", "npm test"), ("add", "required-rule", "python/follow-python-style"),
                                         ("decline", None, "python-fastapi-postgresql"), ("remove", "board", "qa")):
                with self.subTest(action=action, value=value):
                    saved = load_profile(root / ".openguildkit", self.catalog)
                    expected, _ = check_proposal(saved, self.catalog, action, field, value)
                    trial = Path(folder) / f"trial-{action}-{value.replace('/', '-').replace(' ', '-')}"
                    shutil.copytree(root, trial)
                    words = ["profile", action, *([field] if field else []), value, "--by", "CM", "--reason", "Trial"]
                    run_cli(trial, *words, typed=value)
                    written = json.loads((trial / ".openguildkit" / "project.json").read_text(encoding="utf-8"))
                    # The who and why of a decline are the person's: the check holds placeholders.
                    anonymous = lambda profile: {
                        key: [{"id": item["id"], "on": item["on"]} for item in value] if key == "declined" else value
                        for key, value in profile.items() if key != "changes"}
                    self.assertEqual(anonymous(written), anonymous(expected))


class ProfileExportTests(unittest.TestCase):
    """profile export writes the answers that set up a second repository like the first (issue #444)."""

    KEY = "AK" + "IA" + "IOSFODNN7EXAMPLE"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.first = Path(temporary.name) / "ledger"
        self.second = Path(temporary.name) / "billing"
        self.first.mkdir()
        self.second.mkdir()

    def cli(self, root, *arguments, code=0, typed=None):
        result = run_cli(root, *arguments, expect=code, env=DAY, typed=typed)
        return result.stdout, result.stderr

    def profile(self, root) -> dict:
        return json.loads((root / ".openguildkit" / "project.json").read_text(encoding="utf-8"))

    def set_up_first(self, **answers):
        write_json(self.first / "answers.json", {
            "name": "Ledger", "personal_data": "yes", "stack": ["Python"], "roles": ["backend"],
            "norms": {"gdpr-personal-data": {"answer": "no", "by": "Camille Martin", "reason": "Pseudonymised data"}},
            "boards": ["security", "engineering", "legal"], "guard": "enforce", "packs": ["api-design"],
            "conventions": ["Name branches feature/ID.", f"Deploy with the key {self.KEY} from the vault."],
            **answers})
        self.cli(self.first, "init", "--answers", self.first / "answers.json")

    def export(self):
        output, notes = self.cli(self.first, "profile", "export")
        (self.second / "answers.json").write_text(output, encoding="utf-8")
        return json.loads(output), notes

    def test_the_exported_answers_set_up_another_repository_with_the_same_rules(self):
        self.set_up_first()
        self.cli(self.first, "profile", "add", "required-board", "security", "--by", "Camille Martin",
                 "--reason", "Every change gets a security review")
        self.cli(self.first, "profile", "set", "waivers", "allowed", "--allowed-by", "Camille Martin", "--max-days",
                 "30", "--by", "Camille Martin", "--reason", "Pilot", typed="allowed")
        self.cli(self.first, "profile", "set", "approval", "signed", "--signers", ".openguildkit/allowed_signers",
                 "--approver", "Camille Martin", "--by", "Camille Martin", "--reason", "Enforce", typed="signed")
        first = self.profile(self.first)
        answers, notes = self.export()

        self.assertEqual(answers["norms"], {"gdpr-personal-data": "yes"})
        self.assertNotIn("name", answers)
        self.assertIn("Left aside:", notes)
        self.assertIn("people's names", notes)
        self.assertIn("the signers file", notes)
        self.assertIn("openguildkit profile decline gdpr-personal-data --by INITIALS --reason WHY", notes)
        self.assertIn("openguildkit profile set approval signed", notes)
        self.assertIn("openguildkit profile set waivers allowed", notes)
        # Issue #622: init --answers lost the source of the team profile; the onboarding records it.
        self.assertIn("openguildkit onboarding --import answers.json --revision 0", notes)

        self.cli(self.second, "init", "--answers", self.second / "answers.json")
        second = self.profile(self.second)
        for field in ("sector", "stack", "roles", "packs", "boards", "required_boards", "guard", "research",
                      "personal_data"):
            self.assertEqual(second.get(field), first.get(field), field)
        self.assertEqual(second["name"], "billing")
        self.assertEqual(second["patterns"][0], "gdpr-personal-data")
        self.assertEqual(second["patterns"][1:], first["patterns"])
        self.assertEqual(second["conventions"][0], "Name branches feature/ID.")
        for field in ("approval", "waivers", "changes", "declined"):
            self.assertNotIn(field, second)

    def test_the_export_names_no_person_and_no_secret(self):
        self.set_up_first()
        self.cli(self.first, "profile", "set", "waivers", "allowed", "--allowed-by", "Camille Martin", "--max-days",
                 "30", "--by", "Camille Martin", "--reason", "Pilot", typed="allowed")
        output, notes = self.cli(self.first, "profile", "export")
        self.assertIn("Camille Martin", json.dumps(self.profile(self.first)))
        for private in ("Camille", "Pseudonymised", "Pilot", self.KEY, "allowed_signers", "Ledger"):
            self.assertNotIn(private, output)
            self.assertNotIn(private, notes)
        self.assertNotIn('"changes"', output)
        self.assertIn("Deploy with the key", output)

    def test_a_lowered_guard_and_public_research_are_typed_again_at_a_terminal(self):
        self.set_up_first(guard="off", research="public-sources")
        answers, notes = self.export()
        self.assertNotIn("guard", answers)
        self.assertNotIn("research", answers)
        self.assertIn("openguildkit profile set guard off --by INITIALS --reason WHY", notes)
        self.assertIn("openguildkit profile set research public-sources --by INITIALS --reason WHY", notes)
        self.cli(self.second, "init", "--answers", self.second / "answers.json")
        self.assertEqual((self.profile(self.second)["guard"], self.profile(self.second)["research"]),
                         ("observe", "local-only"))
        self.cli(self.second, "profile", "set", "guard", "off", "--by", "CM", "--reason", "Pilot", code=1)

    def test_export_needs_a_project(self):
        _, error = self.cli(self.second, "profile", "export", code=1)
        self.assertIn("openguildkit init", error)


class ToolListTests(unittest.TestCase):
    """The tools of the profile are changed by `features enable` and by `profile add tool`: one spelling for each."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_json(self.root / "answers.json", {"name": "Ledger", "personal_data": "no", "stack": ["Python"]})
        run_cli(self.root, "init", "--answers", self.root / "answers.json")

    def tools(self) -> list[str]:
        return json.loads((self.root / ".openguildkit" / "project.json").read_text(encoding="utf-8")).get("tools", [])

    def change(self, *arguments, code=0):
        return run_cli(self.root, *arguments, "--by", "CM", "--reason", "Tracker", expect=code, env=DAY)

    def test_profile_remove_tool_takes_out_what_features_enable_wrote(self):
        """Issue #526: `features enable jira` wrote "Jira" and `profile remove tool jira` refused it."""
        self.change("features", "enable", "jira")
        self.assertEqual(self.tools(), ["Jira"])
        self.change("profile", "remove", "tool", "jira")
        self.assertEqual(self.tools(), [])

    def test_profile_add_tool_does_not_add_the_tool_a_feature_already_wrote(self):
        """Issue #526: `profile add tool jira` after `features enable jira` gave two entries, "Jira" and "jira"."""
        self.change("features", "enable", "jira")
        refused = self.change("profile", "add", "tool", "jira", code=1)
        # OGK-PROFILE-010
        self.assertIn("jira is already in the profile's tools", refused.stderr)
        self.assertEqual(self.tools(), ["Jira"])

    def test_the_other_order_writes_the_title_and_features_agree(self):
        """Issue #526: `profile add tool jira` wrote "jira", which `features disable jira` then did not know as on."""
        self.change("profile", "add", "tool", "jira")
        self.assertEqual(self.tools(), ["Jira"])
        self.assertIn("already on", self.change("features", "enable", "jira", code=1).stderr)
        self.change("features", "disable", "jira")
        self.assertEqual(self.tools(), [])

    def test_a_tool_the_registry_does_not_know_is_written_as_typed(self):
        self.change("profile", "add", "tool", "Our wiki")
        self.assertEqual(self.tools(), ["Our wiki"])
        self.assertIn("already in", self.change("profile", "add", "tool", "Our wiki", code=1).stderr)
        self.change("profile", "remove", "tool", "Our wiki")
        self.assertEqual(self.tools(), [])


if __name__ == "__main__":
    unittest.main()
