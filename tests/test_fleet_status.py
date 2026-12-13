"""Exercise the local fleet reconciliation command on synthetic status artifacts."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class FleetStatusTests(unittest.TestCase):
    def test_issue_733_counts_absent_repositories_and_refuses_conflicting_credit(self):
        """Issue #733: missing or contradictory reports must not inflate fleet coverage."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "reconcile_fleet.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inventory = root / "inventory.json"
            inventory.write_text(json.dumps({f"org/{letter}": "current" for letter in "abcde"}), encoding="utf-8")
            project = {"path": ".", "state": "project", "guard": "observe", "secret": "never repeat"}
            paths = []
            for repo, revision in (("a", "current"), ("b", "current"), ("c", "current"), ("d", "old"),
                                   ("a", "current"), ("outside", "current")):
                path = root / f"report-{len(paths)}.json"
                path.write_text(json.dumps({"repository": f"org/{repo}", "revision": revision,
                                            "projects": [project]}),
                                encoding="utf-8")
                paths.append(path)
            broken = root / "broken.json"
            broken.write_text("{", encoding="utf-8")
            paths.append(broken)

            def run():
                output = subprocess.check_output([sys.executable, str(script), str(inventory), *map(str, paths)])
                self.assertNotIn(b"never repeat", output)
                return json.loads(output)

            result = run()
            self.assertEqual((result["current"], result["expected"]), (3, 5))
            self.assertEqual([row["state"] for row in result["repositories"]],
                             ["current", "current", "current", "different-revision", "missing"])
            self.assertEqual(result["outside_inventory"], ["org/outside"])
            self.assertEqual(result["unreadable_reports"], [str(broken)])
            paths[4].write_text(json.dumps({"repository": "org/a", "revision": "old",
                                            "projects": [project]}), encoding="utf-8")
            result = run()
            self.assertEqual(result["repositories"][0]["state"], "conflicting")
            self.assertEqual(result["current"], 2)
            paths[4].write_text('{"repository":"org/a","revision":"current","projects":[]}', encoding="utf-8")
            self.assertEqual(run()["repositories"][0]["state"], "invalid")

            paths[4].write_text(json.dumps({"repository": "org/a", "revision": "current",
                                            "projects": [{**project, "guard": "enforce"}]}),
                                encoding="utf-8")
            self.assertEqual(run()["repositories"][0]["state"], "conflicting")
            paths[4].write_text(json.dumps({"repository": "org/a", "revision": "current",
                                            "projects": [{"path": ".", "state": "invented"}]}), encoding="utf-8")
            self.assertEqual(run()["repositories"][0]["state"], "invalid")
