"""The routine and the sensitive journey of a task contract (#623, in #637), from the request to the record CI reads.

A routine change covered by the policy reaches its final check with only the obligations that apply to it. A feature
with customer data takes the review and the human approval its profile fixes. In both, the harness enforces the orders
that carry a guarantee (the approval before a protected write and before the checks) and leaves the agent the order
of the rest. Resuming shows what remains and why a step is blocked; a revision of the intent that changes what the
approval covered shows the decision to give again.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import CapturedCli, run_cli

CHECK = f'"{sys.executable}" -c "print(1)"'
EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"
ENFORCED = {(item["before"], item["after"]) for item in [
    {"before": "approval:person", "after": "protected write"},
    {"before": "approval:person", "after": "check:*, rules:*, criterion:*"}]}


class JourneyCase(CapturedCli, unittest.TestCase):
    profile: dict = {}

    def assert_awaiting_proof(self, state, status):
        """Issue #637: a declared criterion stayed satisfied even with missing, failed or stale proof."""
        contract = self.contract("export")
        criterion = next(item for item in contract["obligations"] if item["id"] == "criterion:c1")
        self.assertEqual(criterion["status"], status)
        self.assertIn("criterion:c1", contract["remaining"])
        self.assertIn(f"command:1 proof is {state}", criterion["detail"])
        self.assertEqual(contract["intent"]["criteria"][0]["status"], criterion["detail"])

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.write("profile.json", json.dumps({"name": "Support portal", "stack": ["Python"], "guard": "enforce",
                                               "checks": [CHECK], **self.profile}))
        self.run_cli("init", "--answers", self.root / "profile.json")
        self.write("notes.md", "Each support request belongs to the account that opened it.\n")

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def git(self, *args):
        identity = {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.org", "GIT_COMMITTER_NAME": "Test",
                    "GIT_COMMITTER_EMAIL": "test@example.org"}
        result = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, timeout=60,
                                env={**os.environ, **identity}, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def on_a_branch(self):
        self.write(".gitignore", "profile.json\n.openguildkit/work/\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.git("checkout", "-q", "-b", "feature")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def contract(self, task_id):
        return json.loads(self.run_cli("task", "obligations", task_id, "--json")[0])

    def edit_allowed(self, relative):
        """The host's edit hook on one file: refused (exit 2) while no approved task covers the work."""
        event = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(self.root / relative)}})
        return run_cli(self.root, "guard", "--hook", "pre-edit", stdin=event, expect=None).returncode == 0

    def run_passes(self, task_id, order):
        """Each board's pass in the order given: the agent chooses it."""
        boards = {entry["id"]: entry for entry in json.loads(self.run_cli("task", "template", task_id)[0])["boards"]}
        for board_id in order:
            entry = boards[board_id]
            entry.update(recommendation="Show each customer their own requests only.", open_questions=[],
                         evidence=[{"source": "project-file", "ref": "notes.md",
                                    "supports": "Requests belong to accounts."}])
            for lens in entry["challenge"]["specialists"]:
                lens.update(finding="Requests are linked to accounts.", basis="observed", evidence_refs=[1])
            entry["challenge"].update(verdict="proceed", confidence="medium", alternative="Change nothing.",
                                      failure_mode="A customer reads another customer's request.",
                                      verification="Test with two synthetic accounts.")
            self.run_cli("task", "pass", task_id, board_id)
            self.run_cli("task", "submit", task_id, "--file", self.write(".openguildkit/work/entry.json",
                                                                         json.dumps(entry)))
        self.run_cli("task", "review", task_id, "--summary", "The boards agree on a read-only, per-account change.")

    def report(self, task_id, criteria=None):
        """The result from its template: the criteria given, each rule and pack answered by its owner, and each named
        evidence the project's docs/records.md."""
        form = json.loads(self.run_cli("task", "result", task_id, "--template")[0])
        answered = {"status": "not-applicable", "reason": "Synthetic journey.", "owner": "CM"}
        checks = [{"check": item["check"], **({"status": "passed", "evidence": "docs/records.md", "owner": "CM"}
                                               if "evidence_name" in item else answered)} for item in form["checks"]]
        result = {"revision": self.git("rev-parse", "HEAD"), "checks": checks,
                  "packs": [{"pack": item["pack"], **answered} for item in form.get("packs", [])],
                  **({"criteria": criteria} if criteria else {})}
        path = self.write(".openguildkit/work/result.json", json.dumps(result))
        return self.run_cli("task", "result", task_id, "--file", path)


class CsvEvidenceTests(JourneyCase):
    profile = {"personal_data": "no", "packs": [], "checks": [f'"{sys.executable}" tests/check_csv.py']}

    def _csv_task(self):
        self.run_cli("profile", "set", "light-paths", "docs/**", "--by", "CM", "--reason", "Export example",
                     typed="docs/**")
        self.write("tests/button.py", "raise AssertionError('The button test must not run')\n")
        self.write("tests/check_csv.py", "import csv\nwith open('docs/export.csv') as f:\n"
                   "    rows = list(csv.reader(f))\nraise SystemExit(rows != [['id'], ['42']])\n")
        self.on_a_branch()
        self.run_cli("task", "new", "Document a CSV export", "--id", "csv", "--lane", "light",
                     "--paths", "docs/**", "--criterion", "The download works", "--criterion", "The button is visible",
                     "--criterion", "The CSV includes row 42", "--proof", "c3=command:1")
        self.run_cli("task", "consult", "csv")
        self.run_passes("csv", ["developer-relations-and-docs"])
        self.run_cli("task", "decide", "csv", "--approve", "--by", "CM", "--reason", "Fixture", typed="csv")
        self.write("docs/export.csv", "id\n")
        self.commit("Export missing a record")
        self.report("csv", [{"criterion": "c1", "status": "met", "evidence": "Declared downloaded."},
                            {"criterion": "c2", "status": "met", "evidence": "Test located only.",
                             "verified_by": "tests/button.py"},
                            {"criterion": "c3", "status": "met", "evidence": "Check the CSV rows.",
                             "verified_by": "command:1"}])

    def _read_evidence(self):
        record = self.root / ".openguildkit/tasks/csv.json"
        before = record.read_bytes()
        view = self.contract("csv")
        self.assertEqual(before, record.read_bytes())
        self.assertEqual(view["task"], "csv")
        return [row["verification"] for row in view["intent"]["criteria"]]

    def test_csv_distinguishes_claim_test_and_run(self):
        """Issue #818: a located test is not a recorded execution and a claim cannot mask a failed check."""
        self._csv_task()
        manual, button, rows = self._read_evidence()
        self.assertEqual([manual["kind"], button["kind"], rows["kind"]], ["declaration", "identified", "identified"])
        self.assertEqual(button["source"], "tests/button.py")
        self.assertIsNone(button["verdict"])
        self.assertIsNone(rows["verdict"])
        self.run_cli("task", "verify", "csv", code=1)
        failed = self._read_evidence()[2]
        self.assertEqual((failed["kind"], failed["claim"], failed["verdict"]), ("execution", "met", "failed"))
        self.assertEqual(failed["revision"], self.git("rev-parse", "HEAD"))
        self.assertEqual(failed["environment"]["platform"], sys.platform)
        self.assertEqual(failed["author"], "task verify")
        self.assertTrue(failed["at"])
        self.assertIsNone(failed["doubles"])
        self.assertTrue(failed["limits"])
        self.assertNotIn("tests/check_csv.py", json.dumps(failed))
        self.assertNotIn("Check the CSV rows.", json.dumps(failed))
        self.write("docs/export.csv", "id\n42\n")
        self.commit("Include the missing row")
        self.assertEqual(self._read_evidence()[2]["status"], "stale")
        self.run_cli("task", "verify", "csv")
        current = self._read_evidence()[2]
        self.assertEqual((current["verdict"], current["status"]), ("passed", "passed"))
        self.assertEqual(current["artifact"]["kind"], "check-log")
        self.assertEqual(current["artifact"]["sha256"], self.contract("csv")["criterion_proofs"][0]["sha256"])
        self.assertEqual(self._read_evidence()[2], current)
        self.run_cli("task", "verify", "csv")
        self.assertEqual(self._read_evidence()[2], current)
        (self.root / current["artifact"]["ref"]).unlink()
        self.assertEqual(self._read_evidence()[2]["status"], "stale")
        self.assertIn("criterion:c3", self.contract("csv")["remaining"])


    def test_legacy_record_and_mismatched_reference(self):
        """Issue #818: do not infer an old platform from the reader or trust another check's journal."""
        self._csv_task()
        self.write("docs/export.csv", "id\n42\n")
        self.commit("Include the missing row")
        self.run_cli("task", "verify", "csv")
        path = self.root / ".openguildkit/tasks/csv.json"
        task = json.loads(path.read_bytes())
        check = next(item for item in task["result"]["checks"] if item["check"] == "command:1")
        check.pop("observation")
        self.write(".openguildkit/tasks/csv.json", json.dumps(task))
        legacy = self._read_evidence()[2]
        self.assertEqual((legacy["kind"], legacy["status"]), ("execution", "passed"))
        self.assertIsNone(legacy["at"])
        self.assertIsNone(legacy["environment"])

        # Even a byte-identical copy is not the log for this task.
        other = ".openguildkit/tasks/other-checks/command-1.log"
        self.write(other, (self.root / check["evidence"]).read_text(encoding="utf-8"))
        check["evidence"] = other
        self.write(".openguildkit/tasks/csv.json", json.dumps(task))
        mismatch = self._read_evidence()[2]
        self.assertEqual((mismatch["kind"], mismatch["status"]), ("identified", "stale"))
        self.assertIsNone(mismatch["verdict"])
        self.assertIn("criterion:c3", self.contract("csv")["remaining"])
        self.assertIn("proof is stale", self.run_cli("task", "complete", "csv", code=1)[1])


class RoutineJourneyTests(JourneyCase):
    profile = {"personal_data": "no", "packs": []}

    def _plan_guide(self):
        self.write("manual", "Not evidence")
        self.run_cli("profile", "set", "light-paths", "docs/**", "--by", "CM", "--reason", "Docs fixes",
                     typed="docs/**")
        self.on_a_branch()
        self.run_cli("task", "new", "Document the example output", "--id", "guide", "--lane", "light",
                     "--paths", "docs/**", "--criterion", "The example prints 1", "--criterion", "Legible at 320px",
                     "--proof", "c1=command:1", "--proof", "c2=manual")
        self.run_cli("task", "consult", "guide")
        self.run_passes("guide", ["developer-relations-and-docs"])
        _, prompt = self.run_cli("task", "decide", "guide", "--approve", "--by", "CM", "--reason", "Docs",
                                 typed="guide")
        self.assertIn(f"c1: The example prints 1 - command:1: {CHECK}", prompt)
        self.assertIn("c2: Legible at 320px - manual observation (declared only)", prompt)

    def test_preselected_evidence_is_not_an_observation_or_a_verdict(self):
        """Issue #772: consent, template, live check, stale proof, human observation and frozen closure."""
        self._plan_guide()

        def handoff():
            return self.run_cli("task", "handoff", "guide")[0]

        before = handoff()
        self.assertIn("command:1 proof is missing; criterion: not reported", before)
        self.assertIn("ask a person to confirm", before)
        form = json.loads(self.run_cli("task", "result", "guide", "--template")[0])
        self.assertIn("a plan, not a result", form["instructions"])
        machine, manual = form["criteria"]
        self.assertEqual(machine, {"criterion": "c1", "verified_by": "command:1", "status": "", "evidence": ""})
        self.assertEqual(manual, {"criterion": "c2", "verified_by": "", "status": "", "evidence": ""})
        self.write("docs/guide.md", "Example output: 1")
        self.commit("First draft")
        self.run_cli("task", "verify", "guide")
        self.assertIn("command:1 proof is passed; criterion: not reported", handoff())
        self.assertIn("criterion:c1", self.contract("guide")["remaining"])
        machine.update(status="not-met", evidence="The command succeeded but the output needs inspection.")
        self.report("guide", [machine])
        self.assertIn("command:1 proof is passed; criterion: not-met", handoff())
        machine.update(status="met", evidence="The example printed 1.")
        manual.update(status="met", evidence="CM read the example at 320px without scrolling sideways.")
        self.write("docs/guide.md", "Example output: 1.\n")
        self.commit("Final draft")
        self.assertIn("command:1 proof is stale", handoff())
        self.run_cli("task", "verify", "guide")
        self.report("guide", [machine, manual])
        self.assertIn("manual observation (declared only); criterion: met", handoff())
        self.assertEqual(self.run_cli("task", "complete", "guide")[0].splitlines()[0], "done")
        self.assertNotIn("Evidence by criterion", handoff())
        self.run_cli("task", "export", "guide")
        self.commit("Record the decision")
        ci = json.loads(self.run_cli("guard", "--ci", "--base", "main", "--json")[0])
        self.assertTrue(ci["ok"], ci)

    def test_replacing_planned_evidence_needs_renewed_consent(self):
        """Issue #772: a result cannot remove the approved link or pass off a manual check as automatic."""
        self._plan_guide()
        for criterion, source in ((" c1 ", ""), ("c1", "notes.md"), ("c2", "command:1"), (" c2 ", "manual")):
            entry = {"criterion": criterion, "status": "met", "evidence": "Checked.", "verified_by": source}
            path = self.write(".openguildkit/work/wrong.json", json.dumps({"criteria": [entry], "checks": []}))
            _, error = self.run_cli("task", "result", "guide", "--file", path, code=1)
            self.assertIn("requires the approved proof source", error)
        self.run_cli("task", "revise", "guide", "--proof", "c1=manual", "--by", "CM", "--reason", "Read by hand",
                     typed="guide")
        contract = self.contract("guide")
        self.assertEqual(contract["status"], "reviewed")
        self.assertEqual(contract["intent"]["criteria"][0]["planned_check"], "manual")
        self.assertIn("approval:person", contract["remaining"])

    def test_issue_623_a_routine_change_reaches_its_final_check_with_only_its_obligations(self):
        """Issue #623: a routine change under the policy goes to its final check through only what applies to it."""
        self.run_cli("profile", "set", "light-paths", "docs/**", "--by", "CM", "--reason", "Docs fixes",
                     typed="docs/**")
        self.write("docs/guide.md", "The exprot page lists your requests.\n")
        self.on_a_branch()
        self.run_cli("task", "new", "Fix the typo exprot in the guide", "--id", "typo", "--lane", "light",
                     "--paths", "docs/**", "--criterion", "The guide says export")
        self.run_cli("task", "consult", "typo")
        contract = self.contract("typo")
        ids = [item["id"] for item in contract["obligations"]]
        self.assertEqual([item for item in ids if not item.startswith("rules:")],
                         ["board:developer-relations-and-docs", "approval:person", "check:command:1", "criterion:c1"])
        self.assertFalse([item for item in contract["obligations"] if item["kind"] == "fact"])
        self.assertEqual(contract["obligations"][0]["trigger"], {"kind": "lane", "ref": "light_paths"})

        self.run_passes("typo", ["developer-relations-and-docs"])
        self.run_cli("task", "decide", "typo", "--approve", "--by", "CM", "--reason", "Typo only", typed="typo")
        self.write("docs/guide.md", "The export page lists your requests.\n")
        self.commit("Fix the typo")
        self.run_cli("task", "verify", "typo")
        self.report("typo", [{"criterion": "c1", "status": "met", "evidence": "docs/guide.md says export.",
                              "verified_by": "command:1"}])
        self.assertEqual(self.contract("typo")["remaining"], [])
        self.assertEqual(self.run_cli("task", "complete", "typo")[0].splitlines()[0], "done")
        done = self.contract("typo")
        self.assertEqual(done["outcome"], {"state": "done", "terminal": True, "success": True})
        self.assertEqual(sorted(item["id"] for item in done["obligations"]), sorted(ids))
        self.assertEqual(done["policy"]["source"], "sealed at approval")

        self.run_cli("task", "export", "typo")
        self.commit("The decision")
        ci = json.loads(self.run_cli("guard", "--ci", "--base", "main", "--json")[0])
        self.assertEqual((ci["ok"], ci["decisions"], ci["problems"]), (True, ["typo"], []))


    def test_issue_637_partial_criteria_do_not_announce_a_task_as_ready(self):
        """Issue #637: task result and verify said ready although complete still required another criterion."""
        self.run_cli("profile", "set", "light-paths", "docs/**", "--by", "CM", "--reason", "Docs fixes",
                     typed="docs/**")
        self.on_a_branch()
        self.run_cli("task", "new", "Fix the typo in the guide", "--id", "guide", "--lane", "light",
                     "--paths", "docs/**", "--criterion", "The guide spells export correctly",
                     "--criterion", "The guide still names the CSV format")
        self.run_cli("task", "consult", "guide")
        self.run_passes("guide", ["developer-relations-and-docs"])
        self.run_cli("task", "decide", "guide", "--approve", "--by", "CM", "--reason", "Typo only", typed="guide")
        self.write("docs/guide.md", "Use export for a CSV file.\n")
        self.commit("Correct the guide")
        self.run_cli("task", "verify", "guide")
        first = {"criterion": "c1", "status": "met", "evidence": "docs/guide.md says export."}
        partial = self.report("guide", [first])[0]
        verified = self.run_cli("task", "verify", "guide")[0]
        refused = self.run_cli("task", "complete", "guide", code=1)[1]
        missing = "Criterion c2 of the intent has no result"
        self.assertIn(missing, refused)
        self.assertEqual(self.contract("guide")["remaining"], ["criterion:c2"])
        for command, output in (("result", partial), ("verify", verified)):
            with self.subTest(command=command):
                self.assertIn(missing, output)
                self.assertNotIn("Ready", output)
        second = {"criterion": "c2", "status": "met", "evidence": "docs/guide.md mentions CSV."}
        self.assertIn("Ready: run task complete.", self.report("guide", [first, second])[0])
        self.assertEqual(self.run_cli("task", "complete", "guide")[0].splitlines()[0], "done")

    def test_loosening_the_verification_retry_limit_requires_a_terminal(self):
        """Issue #626: raising or removing a verification retry limit requires a person."""
        command = ("profile", "set", "verification-retries")
        actor = ("--by", "CM", "--reason", "Adjust verification work")
        profile = self.root / ".openguildkit/project.json"
        self.run_cli(*command, "2", *actor)
        self.run_cli(*command, "0", *actor)
        saved = profile.read_bytes()
        for value in ("1", "none"):
            with self.subTest(value=value):
                _, error = self.run_cli(*command, value, *actor, code=1, stdin="")
                self.assertIn("interactive terminal", error)
                self.assertIn("verification retry limit", error)
                self.assertEqual(profile.read_bytes(), saved)
        self.run_cli(*command, "1", *actor, typed="1")
        self.assertEqual(json.loads(profile.read_bytes())["verification_retries"], 1)
        self.run_cli(*command, "none", *actor, typed="none")
        self.assertNotIn("verification_retries", json.loads(profile.read_bytes()))

    def test_issue_626_exhaustion_survives_a_revision_and_leaves_other_checks_running(self):
        """Issue #626: a profile gives each failed command its own retry budget."""
        setting = ("profile", "set", "verification-retries")
        person = ("--by", "CM", "--reason", "Bound the verification work")
        # OGK-VERIFY-001
        self.assertIn("non-negative whole number", self.run_cli(*setting, "-1", *person, code=1)[1])
        # OGK-VERIFY-002
        self.assertIn("one number or none", self.run_cli(*setting, "1", "2", *person, code=1)[1])
        self.run_cli(*setting, "1", *person)
        self.run_cli("profile", "set", "light-paths", "docs/**", *person, typed="docs/**")
        command = f'"{sys.executable}" -B check.py'
        self.run_cli("profile", "add", "check", command, *person)
        self.run_cli("profile", "add", "check", f'"{sys.executable}" -B healthy.py', *person)
        self.write("healthy.py", """from pathlib import Path

with Path(".openguildkit/work/healthy").open("a") as log:
    log.write("passed\\n")
""")
        self.write("check.py", """from pathlib import Path

with Path(".openguildkit/work/attempts").open("a") as log:
    log.write("failed\\n")
raise SystemExit(1)
""")
        self.on_a_branch()
        self.run_cli("task", "new", "Fix the typo in the guide", "--id", "typo", "--lane", "light", "--paths", "docs/**",
                     "--criterion", "The guide spells export correctly")
        self.run_cli("task", "consult", "typo")
        self.run_passes("typo", ["developer-relations-and-docs"])
        self.run_cli("task", "decide", "typo", "--approve", *person, typed="typo")
        policy = self.contract("typo")["policy"]
        self.assertEqual(policy["verification_retries"], 1)

        self.run_cli("task", "verify", "typo", code=1)
        self.write("docs/guide.md", "Export your support requests.")
        self.commit("Correct the guide")
        self.run_cli("task", "verify", "typo", code=1)
        log = self.root / ".openguildkit/work/attempts"
        self.assertEqual(log.read_text(encoding="utf-8").splitlines(), ["failed", "failed"])
        result, diagnostics = self.run_cli("task", "verify", "typo", "--json", code=1)
        self.assertEqual(json.loads(result)["result"]["verification_failures"], {"command:2": 2})
        self.assertIn("command:2: retry budget exhausted", diagnostics)
        self.assertIn("command:3: passed", diagnostics)
        self.assertEqual(log.read_text(encoding="utf-8").splitlines(), ["failed", "failed"])
        healthy = self.root / ".openguildkit/work/healthy"
        self.assertEqual(healthy.read_text(encoding="utf-8").splitlines(), ["passed"] * 3)


class SensitiveJourneyTests(JourneyCase):
    profile = {"personal_data": "yes", "norms": {"gdpr-personal-data": "yes"},
               "checks": [f'"{sys.executable}" -B -m unittest discover -s tests'], "verification_retries": 1}

    def setUp(self):
        super().setUp()
        self.run_cli("profile", "set", "separate-requester", "on", "--by", "CM", "--reason", "Four eyes", typed="on")
        self.on_a_branch()
        self.run_cli("task", "new", "Let customers download the history of their own support requests",
                     "--id", "export", "--requested-by", "Sam", "--criterion", "A customer downloads only their own "
                     "requests", "--invokes", "q:personal_data", "--scope", "src/**")

    def test_issue_623_customer_data_takes_the_review_and_approval_its_profile_fixes(self):
        """Issue #623: a feature with customer data triggers the review and the human approval of its profile."""
        before = {item["id"]: item for item in self.contract("export")["obligations"]}
        self.assertEqual(before["fact:personal_data"]["status"], "satisfied")
        for board in ("board:security", "board:legal"):
            self.assertEqual(before[board]["trigger"], {"kind": "intent", "ref": "q:personal_data"})
        self.assertIn("fact:personal_data", before["approval:person"]["prerequisites"])
        self.assertEqual(before["approval:separate-requester"]["trigger"], {"kind": "profile", "ref": "separate_requester"})

        self.run_cli("task", "consult", "export", "--answers", EXAMPLE / "answers.json")
        contract = self.contract("export")
        rules = {item["id"]: item for item in contract["obligations"] if item["kind"] == "rules"}
        self.assertEqual(rules["rules:gdpr"]["trigger"], {"kind": "onboarding", "ref": "q:personal_data=yes"})
        self.assertTrue(ENFORCED <= {(item["before"], item["after"]) for item in contract["order"]["enforced"]})

        # The agent orders the passes as it likes: here the last boards first.
        boards = json.loads(self.run_cli("task", "show", "export", "--json")[0])["consultation"]["boards"]
        self.run_passes("export", list(reversed(boards)))
        # What carries a guarantee waits for the approval: a protected write, then the checks.
        self.assertFalse(self.edit_allowed("src/export.py"))
        self.assertIn("approved task", self.run_cli("task", "verify", "export", code=1)[1])
        self.assertIn("Sam", self.run_cli("task", "decide", "export", "--approve", "--by", "Sam", "--reason",
                                          "Mine", code=1, typed="export")[1])
        self.run_cli("task", "decide", "export", "--approve", "--by", "CM", "--reason", "Own requests only",
                     typed="export")
        self.assertTrue(self.edit_allowed("src/export.py"))

        # The rest goes in any order: the criterion before the checks it names.
        self.write("tests/test_export.py", """import unittest

from src.export import history


class ExportTests(unittest.TestCase):
    def test_owner_gets_their_requests(self):
        self.assertEqual(history("alice", {"alice": ["A"], "bob": ["B"]}), ["A"])

    def test_unknown_account_gets_no_customer_requests(self):
        self.assertEqual(history("mallory", {"alice": ["A"]}), [])
""")
        self.write("src/export.py", """def history(account, requests):
    return requests.get(account, [])
""")
        self.write("docs/records.md", "Processing record and impact assessment decision, reviewed by CM.\n")
        self.commit("The export")
        self.report("export", [{"criterion": "c1", "status": "met", "evidence": "Test two synthetic accounts.",
                                "verified_by": "command:1"}])
        # Issue #637: the contract must not report a criterion as verified on the declaration alone.
        self.assert_awaiting_proof("missing", "pending")
        self.assertIn("proof is missing", self.run_cli("task", "complete", "export", code=1)[1])

        # Simulate a regression of the permitted/denied access check using synthetic data.
        self.write("src/export.py", "def history(account, requests):\n    return []\n")
        self.commit("Introduce a regression in the test fixture")
        self.report("export")
        output, _ = self.run_cli("task", "verify", "export", code=1)
        self.assertIn("Criterion c1: command:1 proof is failed", output)
        self.assert_awaiting_proof("failed", "failed")
        self.write("src/export.py", "def history(account, requests):\n    return requests.get(account, [])\n")
        self.commit("Restore account separation")
        self.assert_awaiting_proof("stale", "pending")
        self.assertIn("proof is stale", self.run_cli("task", "complete", "export", code=1)[1])
        self.run_cli("task", "verify", "export")
        proof, = self.contract("export")["criterion_proofs"]
        self.assertEqual((proof["status"], proof["revision"]), ("passed", self.git("rev-parse", "HEAD")))
        self.assertTrue(proof["sha256"])
        outcome, notes = self.run_cli("task", "verify", "export", "--json")
        self.assertIn("Reused current proof: command:1", notes)
        self.assertNotIn("verification_failures", json.loads(outcome)["result"])
        self.assertEqual(self.contract("export")["remaining"], [])
        # A data protection rule declared not applicable is the person's to confirm, at their terminal.
        self.assertIn("A person confirms each", self.run_cli("task", "complete", "export", code=1)[1])
        self.run_cli("task", "complete", "export", "--by", "CM", typed="export")
        self.assertTrue(self.contract("export")["outcome"]["success"])

        # CI judges the record by the policy its approval sealed: a changed copy is refused.
        exported = self.root / self.run_cli("task", "export", "export")[0].strip()
        record = json.loads(exported.read_text(encoding="utf-8"))
        self.assertIn("rules:gdpr", record["decision"]["payload"]["policy"]["obligations"])
        self.assertEqual(record["result"]["criterion_proofs"], [proof])
        self.commit("The decision")
        ci = json.loads(self.run_cli("guard", "--ci", "--base", "main", "--json")[0])
        self.assertEqual((ci["ok"], ci["decisions"]), (True, ["export"]))
        record["decision"]["payload"]["policy"]["obligations"].remove("rules:gdpr")
        exported.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
        self.commit("Drop an obligation")
        refused = json.loads(self.run_cli("guard", "--ci", "--base", "main", "--json", code=1)[0])
        self.assertFalse(refused["ok"])
        self.assertIn("the seal does not match the approval", " ".join(refused["problems"]))

    def test_issue_623_resuming_shows_what_remains_and_the_decision_a_revision_reopens(self):
        """Issue #623: resuming shows the remaining result and why a step is blocked; a revision that changes what
        the approval covered shows the decision to give again."""
        self.run_cli("task", "consult", "export", "--answers", EXAMPLE / "answers.json")
        self.run_passes("export", json.loads(self.run_cli("task", "show", "export", "--json")[0])["consultation"]["boards"])
        self.run_cli("task", "decide", "export", "--approve", "--by", "CM", "--reason", "Own requests only",
                     typed="export")
        resumed = self.run_cli("task", "obligations", "export")[0]
        self.assertIn("Remaining: check:command:1", resumed)
        self.assertIn("criterion:c1", resumed.partition("Remaining: ")[2].splitlines()[0])

        # The person adds a decision about people the profile does not answer: the approval is to give again,
        # after a new consultation, and only it waits for the answer.
        self.run_cli("task", "revise", "export", "--invokes", "q:personal_data", "--invokes", "q:people_decisions",
                     "--by", "CM", "--reason", "The export ranks requests by customer", typed="export")
        renew = {item["obligation"]: item for item in self.contract("export")["renew"]}
        self.assertEqual(renew["approval:person"]["given_by"], "CM")
        self.assertIn("changed invokes", renew["approval:person"]["because"])
        self.assertIn("board:security", renew)
        self.assertFalse(self.edit_allowed("src/export.py"))
        self.run_cli("task", "consult", "export", "--reuse-answers")
        self.run_passes("export", json.loads(self.run_cli("task", "show", "export", "--json")[0])["consultation"]["boards"])
        contract = self.contract("export")
        self.assertEqual(contract["blocked"][0]["obligation"], "approval:person")
        self.assertIn("fact:people_decisions", contract["blocked"][0]["reason"])
        self.assertIn("q:people_decisions", contract["next"])
        resumed = self.run_cli("task", "obligations", "export")[0]
        self.assertIn("Blocked: approval:person, waits for fact:people_decisions", resumed)
        self.assertIn("To renew: approval:person, because intent revision 2 by CM", resumed)
        self.assertIn("OGK-CONTRACT-013", self.run_cli("task", "decide", "export", "--approve", "--by", "CM",
                                                       "--reason", "Again", code=1, typed="export")[1])
        task = json.loads(self.run_cli("task", "show", "export", "--json")[0])
        self.assertEqual(task["rounds"][-1]["revised"]["changed"], ["invokes"])


if __name__ == "__main__":
    unittest.main()
