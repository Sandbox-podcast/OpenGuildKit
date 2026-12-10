"""The boards' knowledge while the agent implements (issue #637, orientation 2 of RFC #599): task domains names the
boards whose domain the given or changed files enter, with what their specialists check, and the handoff says when to
run it. It writes nothing.
"""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from openguildkit.catalog import load_catalog
from openguildkit.storage import read_json, write_json
from openguildkit.tasks_domains import path_domains
from tests.support import CapturedCli

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"
TASK = "request-status"


class PathDomainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()

    def reasons(self, path: str, profile: dict | None = None) -> dict[str, str]:
        return {board_id: pairs[0][1] for board_id, pairs in path_domains([path], self.catalog, profile or {}).items()}

    def test_issue_637_a_path_enters_a_domain_by_a_trigger_or_an_abbreviation_of_one(self):
        """Issue #637: the security board's knowledge reached the agent only at the consultation, never when it
        touched authentication code."""
        self.assertEqual(self.reasons("src/auth/session.py"), {"security": '"auth" stands for authentication'})
        self.assertEqual(self.reasons("src/authz/policy.go")["security"], '"authz" stands for authorization')
        self.assertEqual(self.reasons("web/src/passwordReset.ts")["security"], 'names "password"')
        self.assertEqual(self.reasons("Dockerfile"), {"devops": '"dockerfile" stands for docker'})
        self.assertEqual(self.reasons("src/utils/strings.py"), {})

    def test_issue_637_a_test_or_documentation_file_enters_the_domain_of_its_board(self):
        self.assertEqual(self.reasons("web/src/Status.test.tsx"), {"qa": "a test file"})
        self.assertEqual(self.reasons("docs/howto.md"), {"developer-relations-and-docs": "a documentation file"})

    def test_issue_637_a_file_in_a_component_enters_the_domain_its_stack_names(self):
        profile = {"components": [{"id": "web", "path": "apps/web", "stack": ["React 18"]}]}
        self.assertEqual(self.reasons("apps/web/src/Card.tsx", profile)["frontend"],
                         "in component web, whose stack names react")
        self.assertNotIn("frontend", self.reasons("apps/api/main.py", profile))

    def test_issue_637_only_the_boards_the_profile_enables_are_named(self):
        self.assertEqual(self.reasons("src/auth/session.py", {"boards": ["engineering", "qa"]}), {})


class DomainsCommandTests(CapturedCli, unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_json(self.root / "profile.json", {**json.loads((EXAMPLE / "profile.json").read_text()), "checks": []})
        self.run_cli("init", "--answers", self.root / "profile.json")
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        self.run_cli("task", "consult", TASK, "--answers", EXAMPLE / "answers.json")

    def git(self, *arguments):
        subprocess.run(["git", "-C", str(self.root), *arguments], check=True, capture_output=True)

    def approve(self):
        template = json.loads(self.run_cli("task", "template", TASK)[0])
        # In the folder Git ignores, so that the review file is no change of the project.
        review = self.root / ".openguildkit" / "work" / "review.json"
        write_json(review, {"consultation_id": template["consultation_id"],
                            **json.loads((EXAMPLE / "review.json").read_text())})
        self.run_cli("task", "review", TASK, "--file", review)
        self.run_cli("task", "decide", TASK, "--approve", "--by", "CM", "--reason", "Agreed", typed=TASK)

    def test_issue_637_task_domains_prints_what_the_specialists_of_each_board_check(self):
        before = read_json(self.root / ".openguildkit" / "tasks" / f"{TASK}.json")
        printed, _ = self.run_cli("task", "domains", TASK, "--path", "src/auth/session.py", "app/api/webhooks.py",
                                  "src/utils/strings.py")
        self.assertIn("Files read: 3. Boards whose domain they enter: 3.", printed)
        self.assertIn("## security: Security and privacy (reviewed this task)", printed)
        self.assertIn('Entered by: src/auth/session.py ("auth" stands for authentication).', printed)
        self.assertIn("- Application security reviewer: Every entry point checks authorization on the server", printed)
        self.assertIn(f"Its pass, with the rules of its packs that concern the task: openguildkit task brief {TASK} "
                      "--board security.", printed)
        self.assertIn("## backend: Back-end development (did not review this task)", printed)
        self.assertIn("It did not review this task: apply what it checks, and if the change needs its review, stop and "
                      "tell the person", printed)
        self.assertIn("In no board's domain: src/utils/strings.py.", printed)
        self.assertEqual(read_json(self.root / ".openguildkit" / "tasks" / f"{TASK}.json"), before)

    def test_issue_637_task_domains_json_gives_each_board_its_files_and_lenses(self):
        report = json.loads(self.run_cli("task", "domains", TASK, "--path", "./src/auth/session.py", "--json")[0])
        self.assertEqual((report["task"], report["paths"], report["outside"]), (TASK, 1, []))
        (security,) = report["boards"]
        self.assertEqual((security["id"], security["reviewed"]), ("security", True))
        self.assertEqual(security["matched_paths"], [{"path": "src/auth/session.py",
                                                   "reason": '"auth" stands for authentication'}])
        self.assertTrue(all(lens["focus"] and lens["checks"] for lens in security["lenses"]))
        printed = self.run_cli("task", "domains", TASK, "--path", "README.txt")[0]
        self.assertEqual(printed, "Files read: 1. They enter no board's domain.\n")

    def test_issue_637_changed_reads_the_files_changed_since_the_approved_revision(self):
        # OGK-ROUTE-016
        error = self.run_cli("task", "domains", TASK, "--changed", code=1)[1]
        self.assertIn("--changed compares the files with the revision the person approved", error)
        self.assertIn(f"openguildkit task domains {TASK} --path PATH", error)
        self.git("init", "-q", "-b", "main")
        (self.root / "README.md").write_text("Portal\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.approve()
        self.assertEqual(self.run_cli("task", "domains", TASK, "--changed")[0],
                         f"No file changed since the approved revision of {TASK}.\n")
        login = self.root / "src" / "auth" / "login.py"
        login.parent.mkdir(parents=True)
        login.write_text("def login():\n    pass\n", encoding="utf-8")
        report = json.loads(self.run_cli("task", "domains", TASK, "--changed", "--json")[0])
        self.assertEqual([board["id"] for board in report["boards"]], ["security"])
        self.assertEqual(report["boards"][0]["matched_paths"][0]["path"], "src/auth/login.py")

    def test_issue_637_the_handoff_says_when_to_read_a_boards_knowledge(self):
        self.approve()
        handoff = self.run_cli("task", "handoff", TASK)[0]
        self.assertIn("## Boards' knowledge while you implement", handoff)
        self.assertIn(f"run openguildkit task domains {TASK} --path PATH, or --changed after", handoff)


if __name__ == "__main__":
    unittest.main()
