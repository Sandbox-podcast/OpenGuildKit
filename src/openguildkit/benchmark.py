"""Compare offline benchmark samples against explicit project thresholds without executing a benchmark.

Entry: compare_benchmark_runs
Tests: tests/test_benchmark.py
"""

from fractions import Fraction

from .errors import OgkError
from .storage import canonical_sha256


def _finite_metric(value: object) -> bool:
    return type(value) in (float, int) and isinstance(value, (int, float)) and abs(value) <= 1e100


def _metric_rule(rule: dict) -> None:
    if (not isinstance(rule, dict) or rule.keys() - {"unit", "direction", "limit", "tolerance_percent", "severity"}
            or not isinstance(rule.get("unit"), str) or not rule["unit"].strip()
            or rule.get("direction") not in ("higher", "lower")
            or rule.get("severity") not in ("block", "warn", "info")
            or not ({"limit", "tolerance_percent"} & rule.keys())
            or ("limit" in rule and not _finite_metric(rule["limit"]))
            or ("tolerance_percent" in rule and
                (not _finite_metric(rule["tolerance_percent"]) or rule["tolerance_percent"] < 0))):
        raise OgkError("OGK-BENCH-001", "Give each metric a unit, direction, severity and a finite limit or nonnegative tolerance_percent.")


def _run_summary(run: dict) -> None:
    if (run.keys() != {"revision", "protocol", "complete", "metrics"}
            or not isinstance(run["revision"], str) or not run["revision"].strip()
            or not isinstance(run["protocol"], dict) or not {"bench", "mode"} <= run["protocol"].keys()
            or run["protocol"]["mode"] not in ("simulation", "measurement")
            or not all(isinstance(v, str) and v.strip() for v in run["protocol"].values())
            or type(run["complete"]) is not bool or not isinstance(run["metrics"], dict)):
        raise OgkError("OGK-BENCH-002", "Supply revision, protocol strings including bench and mode (simulation or measurement), complete boolean and metrics object.")
    for series in run["metrics"].values():
        if (not isinstance(series, dict) or series.keys() != {"unit", "samples"}
                or not isinstance(series["unit"], str) or not isinstance(series["samples"], list)
                or not all(_finite_metric(v) for v in series["samples"])):
            raise OgkError("OGK-BENCH-003", "Supply a unit and a list of finite numeric samples for each series.")


def _report_mean(value: Fraction) -> int | float:
    return value.numerator if value.denominator == 1 else float(value)


def _metric_result(rule: dict, base: dict, candidate: dict, minimum: int) -> dict:
    if not base or not candidate:
        return {"status": "missing"}
    if base["unit"] != rule["unit"] or candidate["unit"] != rule["unit"]:
        return {"status": "incompatible"}
    counts = [len(series["samples"]) for series in (base, candidate)]
    if min(counts) < minimum:
        return {"status": "insufficient", "counts": counts}
    old, new = (sum(map(Fraction, series["samples"]), Fraction(0)) / count
                for series, count in zip((base, candidate), counts))
    change = 100 * (new - old) / abs(old) if old else None
    sign = 1 if rule["direction"] == "higher" else -1
    failures = []
    if "limit" in rule and sign * (new - Fraction(rule["limit"])) < 0:
        failures.append("limit")
    if "tolerance_percent" in rule:
        if change is None:
            failures.append("undefined_relative_change")
        elif sign * change < -Fraction(rule["tolerance_percent"]):
            failures.append("tolerance_percent")
    trend = "stable" if old == new else "improved" if sign * (new - old) > 0 else "regressed"
    try:
        display_change = float(change) if change is not None else None
    except OverflowError:
        display_change = None
    return {"status": "outside" if failures else "within", "failures": failures, "trend": trend,
            "counts": counts, "baseline": _report_mean(old), "candidate": _report_mean(new), "change_percent": display_change}


def compare_benchmark_runs(policy: dict, baseline: dict, candidate: dict) -> dict:
    """Return all findings, including independent failures on the same candidate."""
    if (policy.keys() != {"minimum_samples", "metrics"} or type(policy["minimum_samples"]) is not int
            or policy["minimum_samples"] < 1 or not isinstance(policy["metrics"], dict) or not policy["metrics"]):
        raise OgkError("OGK-BENCH-004", "Supply positive minimum_samples and a nonempty metrics policy.")
    for rule in policy["metrics"].values():
        _metric_rule(rule)
    for run in (baseline, candidate):
        _run_summary(run)
    left, right = baseline["protocol"], candidate["protocol"]
    report: dict = {"baseline": baseline["revision"], "candidate": candidate["revision"],
                    "inputs": {name: canonical_sha256(value) for name, value in
                               (("policy", policy), ("baseline", baseline), ("candidate", candidate))},
                    "protocols": {"baseline": dict(left), "candidate": dict(right)},
                    "method": "arithmetic mean", "metrics": {}, "blockers": [], "warnings": []}
    if not baseline["complete"] or not candidate["complete"]:
        return {**report, "verdict": "incomplete"}
    if left != right:
        changed = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
        return {**report, "verdict": "incompatible", "changed_conditions": changed}
    for name, rule in sorted(policy["metrics"].items()):
        result = _metric_result(rule, baseline["metrics"].get(name, {}), candidate["metrics"].get(name, {}),
                                policy["minimum_samples"])
        report["metrics"][name] = {"rule": rule, **result}
        if result["status"] != "within" and rule["severity"] != "info":
            report["blockers" if rule["severity"] == "block" else "warnings"].append(name)
    evaluated = any(row["status"] in ("within", "outside") for row in report["metrics"].values())
    if not evaluated and not report["blockers"]:
        return {**report, "verdict": "incomplete"}
    report["verdict"] = "blocked" if report["blockers"] else "warning" if report["warnings"] else "passed"
    return report
