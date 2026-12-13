"""Exercise the local fleet reconciliation command on synthetic status artifacts."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "reconcile_fleet.py"
HEAD = "a" * 40
OLDER = "b" * 40
PROJECT = {"path": ".", "state": "project", "guard": "observe",
           "check": {"passes": False, "code": 1, "message": "never repeat"}}


class FleetStatusTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.inventory = self.root / "inventory.json"

    def report(self, repo, revision=HEAD, *projects):
        path = self.root / f"report-{len(list(self.root.iterdir()))}.json"
        path.write_text(json.dumps({"repository": repo, "revision": revision, "projects": projects or [PROJECT]}),
                        encoding="utf-8")
        return path

    def summary(self, inventory, *reports):
        self.inventory.write_text(json.dumps(inventory), encoding="utf-8")
        before = {p: p.read_bytes() for p in self.root.iterdir()}
        output = subprocess.check_output([sys.executable, str(SCRIPT), str(self.inventory), *map(str, reports)],
                                         cwd=self.root, timeout=10)
        self.assertNotIn(b"never repeat", output)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})
        return json.loads(output)

    def test_issue_733_compares_revision_not_the_success_of_a_run_or_check(self):
        """Issue #733: an unknown target stays in the denominator even with a readable artifact."""
        inventory = {"org/a": HEAD, "org/b": None, "org/c": HEAD}
        result = self.summary(inventory, self.report("org/a", OLDER), self.report("org/b"), self.report("org/c"))
        self.assertEqual((result["current"], result["expected"]), (1, 3))
        self.assertEqual([row["state"] for row in result["repositories"]], ["stale", "unknown", "current"])

    def test_issue_733_counts_absent_repositories_and_refuses_conflicting_credit(self):
        """Issue #733: missing or contradictory reports must not inflate fleet coverage."""
        inventory = {f"org/{letter}": HEAD for letter in "abcde"}
        paths = [self.report("org/a"), self.report("org/b"), self.report("org/c", HEAD, {"path": ".", "state": "not-a-project"}),
                 self.report("org/d", OLDER), self.report("org/a"), self.report("org/outside")]
        broken = self.root / "broken.json"
        broken.write_text("{", encoding="utf-8")
        paths.append(broken)
        result = self.summary(inventory, *paths)
        self.assertEqual((result["current"], result["expected"]), (3, 5))
        self.assertEqual([row["state"] for row in result["repositories"]],
                         ["current", "current", "current", "stale", "missing"])
        self.assertEqual(result["outside_inventory"], ["org/outside"])
        self.assertEqual(result["unreadable_reports"], [str(broken)])
        self.assertEqual(self.summary(inventory, *reversed(paths), paths[0]), result)
        for other in (self.report("org/a", OLDER), self.report("ORG/a", HEAD, {**PROJECT, "guard": "enforce"})):
            result = self.summary(inventory, *paths, other)
            self.assertEqual(result["repositories"][0]["state"], "conflicting")
            self.assertEqual(result["current"], 2)

    def test_issue_733_recognizes_an_unreadable_project_status_artifact(self):
        """Issue #733: the producer can describe an unreadable project in a valid report."""
        report = self.report("org/a", HEAD, {"path": ".", "state": "unreadable"})
        result = self.summary({"org/a": HEAD}, report)
        self.assertEqual(result["repositories"][0]["state"], "unreadable-project")
        self.assertEqual(result["current"], 0)

    def test_issue_733_rejects_malformed_or_contradictory_evidence(self):
        """Issue #733: a matching SHA cannot rescue a malformed report."""
        for bad in (self.report("org/a", "short"), self.report("org/a", HEAD, {"path": ".", "state": "invented"}),
                    self.report("org/a", HEAD, {"path": ".", "state": "unreadable", "check": {"passes": False}}),
                    self.report("org/a", HEAD, {"path": ".", "state": "project"}),
                    self.report("org/a", HEAD, {**PROJECT, "state": "not-a-project"}),
                    self.report("org/a", HEAD, PROJECT, {**PROJECT, "guard": "enforce"}),
                    self.report("org/a", HEAD, {**PROJECT, "check": {"passes": True, "code": 1}})):
            result = self.summary({"org/a": HEAD}, self.report("org/a"), bad)
            self.assertEqual(result["repositories"][0]["state"], "invalid")
            self.assertEqual(result["current"], 0)
        broken = self.root / "empty.json"
        broken.write_text(json.dumps({"repository": "org/a", "revision": HEAD, "projects": []}), encoding="utf-8")
        self.assertEqual(self.summary({"org/a": HEAD}, broken)["repositories"][0]["state"], "invalid")

    def test_issue_733_rejects_ambiguous_inventory_without_echoing_its_contents(self):
        """Issue #733: duplicate names and arbitrary labels cannot silently become an expected SHA."""
        for data in ('{"org/a":null,"org/a":null}', '{"org/a":null,"ORG/A":null}', '{"org/a":"never repeat"}'):
            self.inventory.write_text(data, encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), str(self.inventory)], capture_output=True,
                                    timeout=10, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(b"never repeat", result.stderr)
