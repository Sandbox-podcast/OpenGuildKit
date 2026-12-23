"""Offline benchmark comparisons with synthetic samples."""

import json
import tempfile
import unittest
from pathlib import Path

from openguildkit.benchmark import compare_benchmark_runs
from openguildkit.errors import OgkError
from tests.support import run_cli

FIXTURES = Path(__file__).parent / "fixtures"


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.paths = [FIXTURES / name for name in ("bench-policy.json", "bench-base.json", "bench-candidate.json")]
        self.policy, self.base, self.new = (json.loads(p.read_text(encoding="utf-8")) for p in self.paths)

    def report(self):
        return compare_benchmark_runs(self.policy, self.base, self.new)

    def test_gate(self):
        """Issue #808: a faster candidate cannot override accuracy and memory failures."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            policy, base, candidate = self.paths
            args = ("evidence", "benchmark", "--policy", policy, "--baseline", base, "--candidate")
            result = json.loads(run_cli(root, *args, candidate, expect=1).stdout)
            self.assertEqual(result["blockers"], ["accuracy", "vram"])
            self.assertEqual(result["metrics"]["rate"]["change_percent"], 20)
            self.assertEqual(result, json.loads(run_cli(root, *args, candidate, expect=1).stdout))
            self.assertEqual(json.loads(run_cli(root, *args, base).stdout)["verdict"], "passed")
            self.assertEqual(list(root.iterdir()), [])

    def test_environment_and_failures(self):
        """Issue #808: an interrupted run or a hardware change cannot produce a score."""
        prior = self.report()
        self.new["protocol"]["gpu"] = "B"
        self.assertEqual(self.report()["verdict"], "incompatible")
        self.assertEqual(self.report()["changed_conditions"], ["gpu"])
        self.assertEqual(prior["verdict"], "blocked")
        self.new["complete"] = False
        self.assertEqual(self.report()["verdict"], "incomplete")
        self.assertEqual(self.report()["metrics"], {})

    def test_report_identifies_measurements_and_simulations(self):
        """Issue #808: every verdict carries the protocol of both inputs."""
        self.new["metrics"] = self.base["metrics"]
        for mode in ("simulation", "measurement"):
            self.base["protocol"]["mode"] = self.new["protocol"]["mode"] = mode
            report = self.report()
            self.assertEqual(report["verdict"], "passed")
            self.assertEqual(report["protocols"], {
                "baseline": self.base["protocol"], "candidate": self.new["protocol"]})
        self.new["protocol"]["mode"] = "simulation"
        for complete, verdict in ((True, "incompatible"), (False, "incomplete")):
            self.new["complete"] = complete
            report = self.report()
            self.assertEqual(report["verdict"], verdict)
            self.assertEqual(report["protocols"]["baseline"]["mode"], "measurement")
            self.assertEqual(report["protocols"]["candidate"]["mode"], "simulation")

    def test_large_integer_mean_preserves_limit(self):
        """Issue #808: large integer samples must be compared without rounding."""
        limit = 2**53 + 1
        self.policy["metrics"] = {"rate": dict(unit="items", direction="higher", limit=limit, severity="block")}
        self.base["metrics"] = {"rate": dict(unit="items", samples=[limit, limit])}
        self.new["metrics"] = {"rate": dict(unit="items", samples=[limit - 1, limit + 1])}
        self.assertEqual(self.report()["verdict"], "passed")
        self.assertEqual(self.report()["metrics"]["rate"]["candidate"], limit)
        self.new["metrics"]["rate"]["samples"] = [limit - 1, limit]
        self.assertEqual(self.report()["verdict"], "blocked")

    def test_float_limit_preserves_fractional_mean(self):
        """Issue #808: float thresholds must preserve exact benchmark comparisons."""
        limit = 2**53
        self.policy["metrics"] = {"rate": dict(unit="items", direction="higher", limit=float(limit), severity="block")}
        self.base["metrics"] = {"rate": dict(unit="items", samples=[limit, limit])}
        self.new["metrics"] = {"rate": dict(unit="items", samples=[limit - 1, limit])}
        self.assertEqual(self.report()["verdict"], "blocked")

    def test_absence_and_units(self):
        self.new["metrics"]["rate"]["samples"] = [91]
        del self.new["metrics"]["accuracy"]
        self.new["metrics"]["vram"]["unit"] = "MB"
        report = self.report()
        self.assertEqual(report["blockers"], ["accuracy", "rate", "vram"])
        self.assertEqual(report["metrics"]["accuracy"]["status"], "missing")
        self.assertEqual(report["metrics"]["rate"]["status"], "insufficient")
        self.assertEqual(report["metrics"]["vram"]["status"], "incompatible")
        for rule in self.policy["metrics"].values():
            rule["severity"] = "info"
        self.assertEqual(self.report()["verdict"], "incomplete")

    def test_audio(self):
        self.policy["metrics"] = {
            "latency": dict(unit="ms", direction="lower", tolerance_percent=10, severity="warn"),
            "dropouts": dict(unit="count", direction="lower", limit=0, severity="block")}
        for run in (self.base, self.new):
            run["protocol"] = {"bench": "audio-1", "duration": "60s", "mode": "simulation"}
            run["metrics"] = {"latency": dict(unit="ms", samples=[10, 10]),
                              "dropouts": dict(unit="count", samples=[0, 0])}
        self.new["metrics"]["latency"]["samples"] = [12, 12]
        self.assertEqual(self.report()["warnings"], ["latency"])
        self.assertEqual(self.report()["verdict"], "warning")
        self.new["metrics"]["dropouts"]["samples"] = [1, 0]
        self.assertEqual(self.report()["blockers"], ["dropouts"])
        self.assertIsNone(self.report()["metrics"]["dropouts"]["change_percent"])
        self.policy["metrics"]["dropouts"]["tolerance_percent"] = 10
        self.assertIn("undefined_relative_change", self.report()["metrics"]["dropouts"]["failures"])

    def test_schema(self):
        for obj, key, bad, code in (
            (self.policy, "minimum_samples", True, "OGK-BENCH-004"),
            (self.policy["metrics"]["rate"], "direction", "up", "OGK-BENCH-001"),
            (self.base, "protocol", {}, "OGK-BENCH-002"),
            (self.new["metrics"]["rate"], "samples", [float("nan")], "OGK-BENCH-003"),
        ):
            old = obj[key]
            obj[key] = bad
            with self.assertRaises(OgkError) as caught:
                self.report()
            self.assertEqual(caught.exception.code, code)
            obj[key] = old
