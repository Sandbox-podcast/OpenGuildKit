"""The team inventory of `projects --team-profile` (#629): read by the owners the team file names, what holds each open
task, a new version simulated on two repositories, then imported with `profile import` and found again as deployed."""

import json
import tempfile
import unittest
from pathlib import Path

from openguildkit import webui
from openguildkit.storage import canonical_sha256, read_json, write_json
from tests.support import copy_initialized_project, run_cli
from tests.test_trace import snapshot

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"
TOKEN = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
CAUSE = "The test service refused the token; raw log: HTTP 403 at /v1/requests"


class TeamInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.code = Path(temporary.name) / "code"
        self.code.mkdir()
        self.portal, self.billing = self.code / "portal", self.code / "billing"
        profile = Path(temporary.name) / "profile.json"
        write_json(profile, {**json.loads((EXAMPLE / "profile.json").read_text(encoding="utf-8")), "checks": []})
        for root in (self.portal, self.billing):
            copy_initialized_project(self, profile, root)
        self.team = {**json.loads(run_cli(self.portal, "profile", "export").stdout), "inventory_owners": ["CM", "ops-team"]}
        self.team_file = self.code / "team.json"
        write_json(self.team_file, self.team)

    def projects(self, *arguments, code=0):
        return run_cli(self.code, "projects", self.portal, self.billing, "--team-profile", *arguments, expect=code)

    def new_version(self, **changes) -> Path:
        path = self.code / "team-v2.json"
        write_json(path, {**self.team, **changes})
        return path

    def test_only_an_owner_the_team_file_names_reads_or_exports_the_inventory(self):
        """Issue #629: who reads and exports the team inventory is decided by the team profile, nobody by default."""
        before = [snapshot(self.portal), snapshot(self.billing)]
        error = self.projects(self.team_file, "--json", code=1).stdout + self.projects(self.team_file, code=1).stderr
        self.assertIn("OGK-PROJECT-088", error)
        self.assertIn("add --as INITIALS", error)
        refused = self.projects(self.team_file, "--as", "ZZ", code=1).stderr
        self.assertIn("OGK-PROJECT-089", refused)
        self.assertIn("ZZ is not among the inventory_owners of team.json", refused)
        nobody = self.code / "nobody.json"
        write_json(nobody, {key: value for key, value in self.team.items() if key != "inventory_owners"})
        self.assertIn("OGK-PROJECT-087", self.projects(nobody, "--as", "CM", code=1).stderr)
        write_json(nobody, {**self.team, "inventory_owners": "CM"})
        self.assertIn("OGK-PROJECT-086", self.projects(nobody, "--as", "CM", code=1).stderr)
        alone = run_cli(self.code, "projects", self.portal, "--as", "CM", expect=1).stderr
        self.assertIn("OGK-PROJECT-090", alone)
        self.assertIn("OGK-PROJECT-090", run_cli(self.code, "projects", self.portal, "--simulate", expect=1).stderr)
        self.assertNotIn("portal:", error + refused)
        self.assertEqual([snapshot(self.portal), snapshot(self.billing)], before)
        result = json.loads(self.projects(self.team_file, "--as", "ops-TEAM", "--json").stdout)
        self.assertEqual(result["team_profile"], {"file": "team.json", "sha256": canonical_sha256(self.team),
                                                  "read_by": "ops-TEAM"})

    def test_the_owners_stay_with_the_team_file_and_never_reach_a_repository_profile(self):
        """Issue #629: setup and onboarding import read the team file without its inventory_owners."""
        fresh = self.code / "fresh"
        fresh.mkdir()
        run_cli(fresh, "init", "--answers", self.team_file)
        self.assertNotIn("inventory_owners", read_json(fresh / ".openguildkit" / "project.json"))
        draft = self.code / "draft"
        draft.mkdir()
        imported = json.loads(run_cli(draft, "onboarding", "--import", self.team_file, "--revision", "0", "--json").stdout)
        self.assertNotIn("inventory_owners", imported["draft"]["answers"])
        self.assertEqual(imported["draft"]["source"]["sha256"], canonical_sha256(self.team))

    def test_a_new_version_is_simulated_on_two_repositories_then_imported_and_found_deployed(self):
        """Issue #629: a team simulates a new harness version on two repositories and finds the proof of its deployment."""
        run_cli(self.billing, "profile", "set", "guard", "enforce", "--by", "CM", "--reason", "Billing is stricter")
        version = self.new_version(guard="observe", conventions=["Name each branch after its task."])
        before = snapshot(self.code)
        result = json.loads(self.projects(version, "--as", "CM", "--simulate", "--json").stdout)
        self.assertEqual(snapshot(self.code), before)
        portal, billing = (row["simulation"] for row in result["projects"])
        self.assertEqual(portal["changes"], ["conventions", "guard"])
        self.assertEqual(portal["weakens"], [])
        self.assertEqual(billing["changes"], ["conventions", "guard"])
        self.assertEqual(billing["weakens"], ["guard enforce -> observe"])
        self.assertIn(f"profile import {version.as_posix()}", billing["apply"])
        text = self.projects(version, "--as", "CM", "--simulate").stdout
        self.assertIn("Weakens, so a person confirms it at a terminal: guard enforce -> observe.", text)

        run_cli(self.portal, "profile", "import", version, "--by", "CM", "--reason", "Team harness v2")
        refused = run_cli(self.billing, "profile", "import", version, "--by", "CM", "--reason", "Team harness v2", expect=1,
                          stdin="")
        self.assertIn("OGK-PROFILE-035", refused.stderr)
        run_cli(self.billing, "profile", "import", version, "--by", "CM", "--reason", "Team harness v2", typed="team-v2.json")
        rows = json.loads(self.projects(version, "--as", "CM", "--json").stdout)["projects"]
        sha = canonical_sha256(read_json(version))
        for row in rows:
            deployment = row["deployment"]
            self.assertEqual((deployment["team_status"], deployment["profile_status"]), ("current", "current"))
            self.assertEqual(deployment["imported_team_sha256"], sha)
            self.assertEqual(deployment["differences"], [])
            self.assertEqual(deployment["proof"]["via"], "profile import")
            self.assertEqual(deployment["proof"]["by"], "CM")
        history = read_json(self.billing / ".openguildkit" / "project.json")["changes"][-1]
        self.assertEqual(history["change"], f"import team profile team-v2.json {sha[:12]}")
        self.assertEqual(read_json(self.billing / ".openguildkit" / "project.json")["guard"], "observe")
        self.assertIn("Deployed by profile import, by CM on", self.projects(version, "--as", "CM").stdout)
        again = run_cli(self.portal, "profile", "import", version, "--by", "CM", "--reason", "Record it again").stdout
        self.assertIn("none, they already matched", again)
        old = json.loads(self.projects(self.team_file, "--as", "CM", "--json").stdout)["projects"][0]["deployment"]
        self.assertEqual((old["team_status"], old["proof"]), ("different", None))

    def test_open_tasks_are_sorted_by_what_holds_them_and_an_unknown_measure_is_never_0(self):
        """Issue #629: the view separates human wait, the environment, the checks and the budget, with each source."""
        run_cli(self.portal, "task", "new", "--file", EXAMPLE / "brief.md", "--id", "request-status")
        run_cli(self.portal, "task", "consult", "request-status", "--answers", EXAMPLE / "answers.json")
        template = json.loads(run_cli(self.portal, "task", "template", "request-status").stdout)
        write_json(self.portal / "review.json", {"consultation_id": template["consultation_id"],
                                                 **json.loads((EXAMPLE / "review.json").read_text(encoding="utf-8"))})
        run_cli(self.portal, "task", "review", "request-status", "--file", self.portal / "review.json")
        run_cli(self.billing, "task", "new", "Export the requests as CSV", "--id", "request-export")
        run_cli(self.billing, "task", "report-environment", "request-export", "--phase", "framing", "--kind",
                "access-refused", "--cause", f"{CAUSE} {TOKEN}")
        output = self.projects(self.team_file, "--as", "CM", "--json").stdout
        portal, billing = (row["waits"] for row in json.loads(output)["projects"])
        self.assertEqual([(item["task"], item["status"]) for item in portal["human"]], [("request-status", "reviewed")])
        self.assertIn(portal["human"][0]["for"], ("decision", "blockers"))
        self.assertEqual((portal["environment"], portal["checks"]), ([], []))
        self.assertEqual([(item["task"], item["phase"], item["kind"]) for item in billing["environment"]],
                         [("request-export", "framing", "access-refused")])
        self.assertEqual(billing["human"], [])
        for waits in (portal, billing):
            self.assertEqual(waits["budget"], {"value": None, "source": None})
            measure = waits["measures"][0]
            self.assertIsInstance(measure["elapsed_seconds"]["value"], int)
            self.assertEqual(measure["elapsed_seconds"]["source"], "task record: created_at to the time of this reading")
            for unknown in ("tokens", "cost_usd", "human_interventions"):
                self.assertEqual(measure[unknown], {"value": None, "source": None})
        text = self.projects(self.team_file, "--as", "CM").stdout
        self.assertIn("Open tasks, waiting for a person: request-status (", text)
        self.assertIn("environment: request-export (access-refused in framing); failed checks: none; budget: unknown.", text)

    def test_partial_token_observations_do_not_imply_a_budget_verdict(self):
        """Issue #691: a usage count or a limit alone was enough to report no budget stop."""
        for root, option, amount in ((self.portal, "--tokens-used", "0"), (self.billing, "--token-limit", "10")):
            run_cli(root, "task", "new", "Export request status", "--id", "status")
            run_cli(root, "task", "observe", "status", "--source", "host", option, amount)
        output = self.projects(self.team_file, "--as", "CM", "--json").stdout
        portal, billing = (row["waits"] for row in json.loads(output)["projects"])
        self.assertEqual(portal["measures"][0]["tokens"], {"value": 0, "source": "host"})
        for waits in (portal, billing):
            self.assertEqual(waits["budget"], {"value": None, "source": None})
        self.assertIn("budget: unknown; tokens: status (0 from host)", self.projects(self.team_file, "--as", "CM").stdout)

        run_cli(self.portal, "task", "observe", "status", "--source", "host", "--token-limit", "10")
        run_cli(self.billing, "task", "observe", "status", "--source", "host", "--budget-status", "within")
        output = self.projects(self.team_file, "--as", "CM", "--json").stdout
        for row in json.loads(output)["projects"]:
            self.assertEqual(row["waits"]["budget"]["value"], [])

        run_cli(self.portal, "task", "new", "Unmeasured task", "--id", "pending")
        output = self.projects(self.team_file, "--as", "CM", "--json").stdout
        self.assertIsNone(json.loads(output)["projects"][0]["waits"]["budget"]["value"])

    def test_issue_691_the_inventory_shows_reported_tokens_and_current_budget_stops(self):
        """Issue #691: budget stops and token measurements were shown as unknown."""
        run_cli(self.portal, "task", "new", "Export request status", "--id", "status")
        run_cli(self.billing, "task", "new", "Review billing", "--id", "billing")
        run_cli(self.portal, "task", "observe", "status", "--source", "host", "--tokens-used", "10", "--token-limit", "10")
        run_cli(self.portal, "task", "stop", "status", "--cause", "budget-exhausted", "--verified", "Nothing",
                "--remaining", "Export")
        output = self.projects(self.team_file, "--as", "CM", "--json").stdout
        portal, billing = (row["waits"] for row in json.loads(output)["projects"])
        self.assertEqual(portal["measures"][0]["tokens"], {"value": 10, "source": "host"})
        self.assertEqual(portal["budget"]["value"], [{"task": "status", "limits": ["token_limit"]}])
        self.assertEqual(billing["budget"], {"value": None, "source": None})
        text = self.projects(self.team_file, "--as", "CM").stdout
        self.assertIn("budget: status (token_limit); tokens: status (10 from host)", text)
        task_path = self.portal / ".openguildkit/tasks/status.json"
        task = json.loads(task_path.read_text(encoding="utf-8"))
        task["stops"][-1]["at"] = "2026-12-12T12:00:00Z"
        task["budget"]["token_limit"]["at"] = "2026-12-12T11:00:00Z"
        for observed_at, expected in (
            ("2026-12-12T13:59:59+02:00", [{"task": "status", "limits": ["budget-exhausted"]}]),
            ("2026-12-12T12:00:00+00:00", []),
            ("2026-12-12T11:00:00.500-01:00", []),
        ):
            with self.subTest(observed_at=observed_at):
                task["budget"]["tokens_used"].update(value=9, at=observed_at)
                write_json(task_path, task)
                output = self.projects(self.team_file, "--as", "CM", "--json").stdout
                self.assertEqual(json.loads(output)["projects"][0]["waits"]["budget"]["value"], expected)

    def test_a_failed_check_is_a_check_outcome_not_a_wait_for_a_person(self):
        """Issue #629: an approved task whose result names a failed check is held by the check, not by a person."""
        run_cli(self.portal, "task", "new", "--file", EXAMPLE / "brief.md", "--id", "request-status")
        run_cli(self.portal, "task", "consult", "request-status", "--answers", EXAMPLE / "answers.json")
        template = json.loads(run_cli(self.portal, "task", "template", "request-status").stdout)
        write_json(self.portal / "review.json", {"consultation_id": template["consultation_id"],
                                                 **json.loads((EXAMPLE / "review.json").read_text(encoding="utf-8"))})
        run_cli(self.portal, "task", "review", "request-status", "--file", self.portal / "review.json")
        run_cli(self.portal, "task", "decide", "request-status", "--approve", "--by", "Camille", "--reason", "Ship it",
                typed="request-status")
        checks = [{"check": item["id"], "status": "not-applicable", "reason": "Out of scope.", "owner": "Camille"}
                  for item in json.loads(run_cli(self.portal, "task", "checks", "request-status", "--json").stdout)
                  if item["kind"] == "rule"]
        checks[0] = {"check": checks[0]["check"], "status": "failed", "evidence": "The linter reports errors."}
        write_json(self.portal / "result.json", {"pull_request": "https://github.com/example/portal/pull/7", "checks": checks, "criteria": [
            {"criterion": "Users only see their own requests.", "status": "met", "evidence": "tests/test_access.py"}]})
        run_cli(self.portal, "task", "result", "request-status", "--file", self.portal / "result.json")
        waits = json.loads(self.projects(self.team_file, "--as", "CM", "--json").stdout)["projects"][0]["waits"]
        self.assertEqual(waits["human"], [])
        self.assertEqual(waits["checks"], [{"task": "request-status", "status": "approved", "failed": [checks[0]["check"]]}])

    def test_the_export_carries_no_secret_no_cause_and_no_transcript(self):
        """Issue #629: exports carry neither secret identifiers nor raw transcripts."""
        version = self.new_version(conventions=[f"Never paste {TOKEN} in a prompt."])
        run_cli(self.billing, "task", "new", "Export the requests as CSV", "--id", "request-export")
        run_cli(self.billing, "task", "report-environment", "request-export", "--phase", "implementation", "--kind",
                "unavailable-tool", "--cause", f"{CAUSE} {TOKEN}")
        output = self.projects(version, "--as", "CM", "--simulate", "--json").stdout
        output += self.projects(version, "--as", "CM", "--simulate").stdout
        for kept_out in (TOKEN, "raw log", "Export the requests as CSV", "Never paste"):
            self.assertNotIn(kept_out, output)
        self.assertNotIn('"cause"', output)
        self.assertNotIn('"brief"', output)

    def test_the_web_page_reads_the_repositories_named_at_launch_for_an_owner_only(self):
        """Issue #629: the page reads another repository only when the person named it with ui --team, and the owner
        check of the CLI answers there too."""
        portal, billing = self.portal.resolve(), self.billing.resolve()
        argv = ["projects", str(portal), str(billing), "--team-profile", "@upload:team.json", "--json"]
        uploads = {"team.json": self.team_file.read_text(encoding="utf-8")}
        with self.assertRaises(webui.Refused) as refused:
            webui.CliRunner(portal).run([*argv, "--as", "CM"], uploads)
        self.assertEqual(refused.exception.reason, "outside-project")
        runner = webui.CliRunner(portal, webui.team_folders([self.billing]))
        answer = runner.run([*argv, "--as", "CM"], uploads)
        self.assertEqual(answer["code"], 0, answer["stderr"])
        self.assertEqual([row["deployment"]["expected_team_sha256"] for row in answer["json"]["projects"]],
                         [canonical_sha256(self.team)] * 2)
        stranger = runner.run([*argv, "--as", "ZZ"], uploads)
        self.assertEqual((stranger["code"], stranger["json"]), (1, None))
        self.assertIn("OGK-PROJECT-089", stranger["stderr"])
        with self.assertRaises(webui.Refused):
            runner.run(["check", "--project", str(billing)])
        with self.assertRaises(Exception) as missing:
            webui.team_folders([self.code / "nowhere"])
        self.assertIn("OGK-WEB-059", getattr(missing.exception, "code", ""))
        server, app = webui.make_server(portal, 0, None, team=(self.billing,))
        self.addCleanup(server.server_close)
        self.assertEqual(app.session()["team_folders"], [str(billing)])

    def test_the_page_shows_the_import_command_without_the_deleted_upload_folder(self):
        """Issue #629: on the page, the import command of --simulate named the uploaded team file in a temporary folder
        deleted once the request ended; that folder reads <upload> in the text and in the JSON."""
        portal = self.portal.resolve()
        argv = ["projects", str(portal), "--team-profile", "@upload:team.json", "--as", "CM", "--simulate"]
        uploads = {"team.json": self.team_file.read_text(encoding="utf-8")}
        runner = webui.CliRunner(portal)
        answer = runner.run([*argv, "--json"], uploads)
        self.assertEqual(answer["code"], 0, answer["stderr"])
        self.assertIn("profile import <upload>/team.json --by", answer["json"]["projects"][0]["simulation"]["apply"])
        text = runner.run(argv, uploads)
        self.assertIn("profile import <upload>/team.json --by", text["stdout"])
        self.assertNotIn("ogk-ui-", text["stdout"] + json.dumps(answer["json"]))


if __name__ == "__main__":
    unittest.main()
