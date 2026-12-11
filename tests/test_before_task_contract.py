"""A project written before the task contract (#623, in #637) reads and verifies the same with this code.

tests/fixtures/upgrade/before-task-contract.json holds its profile and the check script it runs, an approved task and
its exported record, an open draft and an abandoned task, made by the code of commit 03a7b56. CI reads the profile and
the old record on a Git branch; each task reads its contract without being rewritten, and the draft takes an intent
from the person.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from openguildkit.decisions import check_decision_seal, seal
from tests.support import registry_days_on_the_real_clock, run_cli

BEFORE = json.loads((Path(__file__).parent / "fixtures" / "upgrade" / "before-task-contract.json")
                    .read_text(encoding="utf-8"))
RECORD = ".openguildkit/decisions/approved-task.json"
IDENTITY = {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.org", "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.org"}


class BeforeTheTaskContractTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        for name, content in BEFORE["files"].items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content.encode("utf-8"))
        registry_days_on_the_real_clock(self)
        for target, value in (("openguildkit.clock.real_now", datetime.fromisoformat(BEFORE["now"])),
                              ("openguildkit.lock.package_version", json.loads(BEFORE["files"][
                                  ".openguildkit/catalog.lock.json"])["generated_by"].partition(" ")[2])):
            patcher = patch(target, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def cli(self, *arguments, code=0, typed=None):
        return run_cli(self.root, *arguments, expect=code, typed=typed)

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, timeout=60,
                                env={**os.environ, **IDENTITY}, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def branch_with_the_record(self, *work):
        """main holds the project without the record; a branch adds the files given, then the old record."""
        record = self.root / RECORD
        record.unlink()
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "The project before the task contract")
        self.git("checkout", "-q", "-b", "feature")
        for relative in work:
            (self.root / relative).parent.mkdir(parents=True, exist_ok=True)
            (self.root / relative).write_text("STATUS = 'open'\n", encoding="utf-8", newline="\n")
        record.write_bytes(BEFORE["files"][RECORD].encode("utf-8"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "The record")

    def ci(self, code=0):
        return json.loads(self.cli("guard", "--ci", "--base", "main", "--json", code=code).stdout)

    def test_issue_623_ci_reads_the_profile_and_verifies_an_approval_sealed_before_the_contract(self):
        """Issue #623: CI verifies a record approved before the contract by the old seal, byte for byte."""
        self.branch_with_the_record()
        result = self.ci()
        self.assertEqual((result["mode"], result["decisions"], result["problems"]), ("enforce", ["approved-task"], []))
        self.cli("check")
        self.cli("task", "export", "approved-task")
        self.assertEqual((self.root / RECORD).read_text(encoding="utf-8"), BEFORE["files"][RECORD])
        self.assertNotIn("policy", json.loads(BEFORE["files"][RECORD])["decision"]["payload"])

    def test_issue_623_ci_says_why_an_old_record_covers_no_changed_file(self):
        """Issue #623: an approval given outside Git lists no files, and CI names that cause."""
        self.branch_with_the_record("src/status.py")
        problems = self.ci(code=1)["problems"]
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("src/status.py", problems[0])
        self.assertIn("The record of approved-task lists no files", problems[0])

    def test_issue_623_open_tasks_read_their_contract_without_being_rewritten(self):
        """Issue #623: each task of the old code reads as an intent of schema 1, and its record stays as it was."""
        tasks = self.root / ".openguildkit" / "tasks"
        before = {path.name: path.read_bytes() for path in tasks.glob("*.json")}
        approved = json.loads(self.cli("task", "obligations", "approved-task", "--json").stdout)
        self.assertEqual((approved["intent"]["schema_version"], approved["intent"]["criteria"]), (1, []))
        self.assertEqual(approved["policy"]["source"], "computed from the current profile and catalog")
        statuses = {item["id"]: item["status"] for item in approved["obligations"]}
        self.assertEqual(statuses["approval:person"], "satisfied")
        self.assertEqual(statuses["check:command:1"], "pending")
        self.assertEqual(approved["remaining"], [oid for oid, status in statuses.items() if status != "satisfied"])
        self.assertIn("Remaining: check:command:1", self.cli("task", "obligations", "approved-task").stdout)
        draft = json.loads(self.cli("task", "obligations", "open-draft", "--json").stdout)
        self.assertIn("task consult open-draft", draft["next"])
        self.assertEqual({path.name: path.read_bytes() for path in tasks.glob("*.json")}, before)

        # The person gives the old draft its first criterion: the task takes the intent, and keeps its brief.
        self.cli("task", "revise", "open-draft", "--add-criterion", "The page says status", "--by", "CM",
                 "--reason", "Name the result", typed="open-draft")
        task = json.loads((tasks / "open-draft.json").read_text(encoding="utf-8"))
        self.assertEqual((task["schema_version"], task["brief"]), (2, json.loads(before["open-draft.json"])["brief"]))
        self.assertEqual(task["intent"]["criteria"], [{"id": "c1", "text": "The page says status"}])

    @unittest.skipUnless(shutil.which("python"), "the fixture's check script runs python")
    def test_issue_623_the_profile_script_satisfies_the_check_of_an_old_approval(self):
        """Issue #623: the check script of the old profile satisfies its obligation; the decision is unchanged."""
        sealed = json.loads(BEFORE["files"][".openguildkit/tasks/approved-task.json"])["decision"]
        self.assertIn("command:1: passed", self.cli("task", "verify", "approved-task").stdout)
        contract = json.loads(self.cli("task", "obligations", "approved-task", "--json").stdout)
        self.assertEqual(next(item for item in contract["obligations"] if item["id"] == "check:command:1")["status"],
                         "satisfied")
        task = json.loads(self.cli("task", "show", "approved-task", "--json").stdout)
        self.assertEqual(task["decision"], sealed)
        self.assertEqual(seal(check_decision_seal(task)), sealed["seal"])


if __name__ == "__main__":
    unittest.main()
