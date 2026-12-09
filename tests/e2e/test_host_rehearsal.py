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
