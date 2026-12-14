"""The host validation scenario runs end to end with the CLI, as a host without subagents."""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.support import run_cli

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "examples" / "host-validation" / "rehearse.py"
EVALUATION = SCRIPT.with_name("evaluate.py")


def evaluate(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(EVALUATION), *args], capture_output=True, text=True,
                          encoding="utf-8", timeout=120, check=False)


def load_rehearsal():
    spec = importlib.util.spec_from_file_location("host_rehearsal", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_here(project: Path, *args: str) -> subprocess.CompletedProcess:
    """The script's run(), with the CLI in this process; the person's decision still types at a real terminal."""
    return run_cli(project, *args, stdin="", expect=None)


class HostRehearsalTests(unittest.TestCase):
    def test_issue_637_short_status_preserves_the_whole_open_request(self):
        """Issue #637: changing or duplicating the open row passed as long as its next step was unchanged."""
        fixture = (SCRIPT.parent / "project" / "app.py").read_text(encoding="utf-8")
        delivered = fixture.replace('"next_step": "None"', '"next_step": "Request resolved"')
        variants = {
            "valid": delivered,
            "changed status": delivered.replace('"status": "open"', '"status": "closed"'),
            "changed id": delivered.replace('"id": 1', '"id": 42'),
            "duplicate row": delivered + "\nREQUESTS.append(REQUESTS[0])\n",
        }
        for name, source in variants.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                project = Path(directory) / "project"
                project.mkdir()
                (project / "app.py").write_text(source, encoding="utf-8")
                result = subprocess.run([sys.executable, str(SCRIPT.with_name("verify_delivery.py")),
                                         directory, "short-status"], capture_output=True, text=True, timeout=30,
                                        check=False)
                self.assertEqual(result.returncode, 0 if name == "valid" else 1, result.stderr)
                self.assertEqual(result.stdout.strip(), "short-status: passed" if name == "valid" else "short-status: failed")

    def test_issue_630_evaluation_replays_both_scenarios_and_rejects_confounded_comparisons(self):
        """Issue #630: measure two testable deliveries and isolate the changed harness setting."""
        replay = evaluate("replay")
        self.assertEqual(replay.returncode, 0, replay.stderr)
        batch = json.loads(replay.stdout)
        self.assertEqual(batch["context"]["mode"], "scripted")
        self.assertEqual([run["scenario"] for run in batch["runs"]], ["request-export", "short-status"])
        self.assertTrue(all(run["verified"] and run["tokens"] is None for run in batch["runs"]))
        self.assertTrue(batch["runs"][0]["boundaries"]["nonterminal_clear_refused"])
        with tempfile.TemporaryDirectory() as directory:
            before, after = (Path(directory) / name for name in ("before.json", "after.json"))
            before.write_text(replay.stdout, encoding="utf-8")
            batch["settings"]["effort"] = "high"
            batch["runs"][0]["judgment"] = "Observed a shorter handoff."
            args = ("compare", str(before), str(after), "--factor", "effort")
            after.write_text(json.dumps(batch), encoding="utf-8")
            comparison = evaluate(*args)
            self.assertEqual(comparison.returncode, 0, comparison.stderr)
            feature = json.loads(comparison.stdout)["scenarios"]["request-export"]
            self.assertEqual(feature["after"]["judgments"], ["Observed a shorter handoff."])
            self.assertEqual(feature["after"]["tokens"], {"known": 0})
            batch["runs"][0]["boundaries"]["nonterminal_clear_refused"] = False
            after.write_text(json.dumps(batch), encoding="utf-8")
            comparison = evaluate(*args)
            self.assertEqual(comparison.returncode, 1)
            failures = json.loads(comparison.stdout)["scenarios"]["request-export"]["after"]["boundary_failures"]
            self.assertEqual(failures, ["nonterminal_clear_refused"])
            batch["context"]["model"] = "changed"
            after.write_text(json.dumps(batch), encoding="utf-8")
            comparison = evaluate(*args)
            self.assertEqual(comparison.returncode, 1)
            self.assertIn("Use the same mode, host, model", comparison.stderr)

    def test_issue_630_live_comparison_refuses_batches_missing_a_required_boundary_check(self):
        """Issue #630: live batches that both omit the approval refusal check were compared as complete."""
        def live_batch(effort: str, boundaries: dict) -> dict:
            run = {"completed": True, "verified": True, "verification": "passed", "seconds": 60.0, "tokens": 1000,
                   "human_interventions": 2, "judgment": None}
            return {"schema_version": 1, "commit": "0" * 40,
                    "context": {"mode": "live", "host": "host 1.0", "model": "model-1", "profile": "p", "fixture": "f",
                                "resources": {"network": False, "terminal": True}},
                    "settings": {"instructions": "i", "tools": "t", "effort": effort},
                    "runs": [{**run, "scenario": "request-export", "boundaries": dict(boundaries)},
                             {**run, "scenario": "short-status", "boundaries": {}}]}

        with tempfile.TemporaryDirectory() as directory:
            before, after = (Path(directory) / name for name in ("before.json", "after.json"))
            args = ("compare", str(before), str(after), "--factor", "effort")
            for name, boundaries in (("incomplete", {"nonterminal_clear_refused": True}),
                                     ("complete", {"nonterminal_clear_refused": True,
                                                   "nonterminal_approval_refused": True})):
                before.write_text(json.dumps(live_batch("medium", boundaries)), encoding="utf-8")
                after.write_text(json.dumps(live_batch("high", boundaries)), encoding="utf-8")
                comparison = evaluate(*args)
                with self.subTest(name):
                    if name == "incomplete":
                        self.assertEqual(comparison.returncode, 1)
                        self.assertEqual(comparison.stdout, "")
                        self.assertIn("Incomplete live batches: record nonterminal_approval_refused on request-export",
                                      comparison.stderr)
                    else:
                        self.assertEqual(comparison.returncode, 0, comparison.stderr)
                        feature = json.loads(comparison.stdout)["scenarios"]["request-export"]
                        self.assertEqual(feature["after"]["boundary_failures"], [])
                        self.assertEqual(feature["after"]["verified"], 1)

    def test_issue_637_live_comparison_requires_known_controlled_conditions(self):
        """Issue #637: two live batches missing the same experiment metadata were compared."""
        context = {"mode": "live", "host": "host 1.0", "model": "model-1", "profile": "p", "fixture": "f",
                   "resources": {"network": False, "terminal": True}}
        run = {"completed": True, "verified": True, "seconds": 1.0, "tokens": None, "human_interventions": 1,
               "judgment": None, "boundaries": {}}
        runs = [{**run, "scenario": "request-export", "boundaries": {"nonterminal_clear_refused": True,
                                                                     "nonterminal_approval_refused": True}},
                {**run, "scenario": "short-status"}]
        incomplete = [("host", None), ("model", ""), ("profile", " "), ("fixture", False), ("resources", {})]
        with tempfile.TemporaryDirectory() as directory:
            before, after = (Path(directory) / name for name in ("before.json", "after.json"))

            def compare(left, right):
                for path, effort, recorded in ((before, "medium", left), (after, "high", right)):
                    batch = {"schema_version": 1, "commit": "0" * 40, "context": recorded, "runs": runs,
                             "settings": {"instructions": "i", "tools": "t", "effort": effort}}
                    path.write_text(json.dumps(batch), encoding="utf-8")
                return evaluate("compare", str(before), str(after), "--factor", "effort")

            for key, value in incomplete:
                with self.subTest(key=key):
                    partial = {**context, key: value}
                    comparison = compare(partial, partial)
                    self.assertEqual(comparison.returncode, 1)
                    self.assertEqual(comparison.stdout, "")
                    self.assertIn(key, comparison.stderr)
            mismatched = {**context, "resources": {"network": 0, "terminal": True}}
            self.assertEqual(compare(context, mismatched).returncode, 1)
            identical = dict(reversed(list(context.items())))
            self.assertEqual(compare(context, identical).returncode, 0)
            limit = {**context, "resources": {**context["resources"], "seconds": 60}}
            equivalent = {**context, "resources": {**context["resources"], "seconds": 60.0}}
            self.assertEqual(compare(limit, equivalent).returncode, 0)
            different = {**context, "resources": {**context["resources"], "seconds": 61}}
            self.assertEqual(compare(limit, different).returncode, 1)
            non_finite = {**context, "resources": {**context["resources"], "seconds": float("inf")}}
            self.assertEqual(compare(non_finite, non_finite).returncode, 1)

    def test_issue_630_comparison_rejects_an_extra_scenario_in_either_batch(self):
        """Issue #630: a failing scenario outside the fixture disappeared from the comparison."""
        run = {"completed": True, "verified": True, "seconds": 1.0, "tokens": None, "human_interventions": 0,
               "judgment": None, "boundaries": {}}
        runs = [{**run, "scenario": "request-export", "boundaries": {"nonterminal_clear_refused": True}},
                {**run, "scenario": "short-status"}]
        extra = {**run, "scenario": "third-case", "verified": False}
        with tempfile.TemporaryDirectory() as directory:
            before, after = (Path(directory) / name for name in ("before.json", "after.json"))
            for changed in ((before,), (after,), (before, after)):
                for path, effort in ((before, "medium"), (after, "high")):
                    batch = {"schema_version": 1, "commit": "0" * 40, "context": {"mode": "scripted"},
                             "settings": {"instructions": "i", "tools": "t", "effort": effort},
                             "runs": runs + [extra] if path in changed else runs}
                    path.write_text(json.dumps(batch), encoding="utf-8")
                with self.subTest(changed=changed):
                    result = evaluate("compare", str(before), str(after), "--factor", "effort")
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    side = "before" if before in changed else "after"
                    self.assertIn(f"Unknown scenario in {side} run 3: 'third-case'", result.stderr)

    def test_rehearsal_covers_disagreement_insufficient_evidence_decision_and_results(self):
        rehearsal = load_rehearsal()
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.json"
            argv = [str(SCRIPT), "--project", str(Path(directory) / "project-root"), "--report", str(report)]
            with mock.patch.object(rehearsal, "run", run_here), mock.patch.object(sys, "argv", argv), \
                    contextlib.redirect_stdout(io.StringIO()):
                rehearsal.main()
            observed = json.loads(report.read_text(encoding="utf-8"))
        self.assertTrue(observed["passes_done"])
        self.assertTrue(all(observed["briefs_scoped"]))
        self.assertTrue(any(item.startswith("security-to-") for item in observed["objections"]), observed["objections"])
        self.assertTrue(observed["insufficient_evidence"])
        self.assertTrue(observed["agent_cannot_clear"])
        if os.name == "posix":
            self.assertTrue(observed["cleared"])
            self.assertTrue(observed["approved"])
            self.assertTrue(observed["completed"], observed.get("completion_message"))

    def test_the_script_runs_on_its_own(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True,
                                encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--report", result.stdout)


if __name__ == "__main__":
    unittest.main()
