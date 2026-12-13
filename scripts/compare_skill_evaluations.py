"""Compare recorded skill evaluations offline against named scenario checks (#736)."""

import argparse
import json
import math
from pathlib import Path


def _unique(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate JSON field.")
    return value


def _context(report):
    if not isinstance(report, dict):
        raise ValueError("Each evaluation report must be a JSON object.")
    value = report.get("context")
    if not isinstance(value, dict) or not value:
        raise ValueError("Each run must record a non-empty evaluation context.")
    json.dumps(value, allow_nan=False)
    return value


def _same_context(first, second):
    if isinstance(first, bool) or isinstance(second, bool):
        return type(first) is type(second) and first == second
    if isinstance(first, dict) and isinstance(second, dict):
        return first.keys() == second.keys() and all(_same_context(value, second[key]) for key, value in first.items())
    if isinstance(first, list) and isinstance(second, list):
        return len(first) == len(second) and all(_same_context(a, b) for a, b in zip(first, second, strict=True))
    return first == second


def trials(report, name):
    """Validate measurements while keeping missing values distinct from measured zero."""
    rows = report["trials"]
    for row in rows:
        if not isinstance(row["scenario"], str) or not isinstance(row["check"], str):
            raise ValueError(f"{name}: each trial needs a scenario and a check")
        if row.get("verdict") not in (None, "pass", "fail"):
            raise ValueError(f"{name}: expected pass, fail or null")
        for field in ("interventions", "seconds"):
            value = row.get(field)
            valid_type = type(value) is int or (field == "seconds" and type(value) is float)
            if value is not None and (not valid_type or value < 0 or (type(value) is float and not math.isfinite(value))):
                raise ValueError(f"{name}: invalid {field}")
    return rows


def summary(rows):
    checked = [row["verdict"] for row in rows if row.get("verdict") is not None]
    result = {"trials": len(rows), "verified": checked.count("pass"), "failed": checked.count("fail"),
              "unknown_verdict": len(rows) - len(checked),
              "verified_rate": checked.count("pass") / len(checked) if checked else None}
    for field in ("interventions", "seconds"):
        values = [row[field] for row in rows if row.get(field) is not None]
        result[field] = {"measured": len(values), "unknown": len(rows) - len(values),
                         "mean": sum(values) / len(values) if values else None}
    return result


def compare(scenarios, first, second):
    """Compare only scenarios sharing the declared check and the recorded context."""
    if not _same_context(_context(first), _context(second)):
        raise ValueError("Both runs must record the same evaluation context.")
    if not all(isinstance(report["variant"], str) and report["variant"] for report in (first, second)):
        raise ValueError("Each run must name its variant.")
    if first["variant"] == second["variant"]:
        raise ValueError("The two variants must have distinct names.")
    if not isinstance(scenarios, dict) or not all(isinstance(check, str) and check.strip() for check in scenarios.values()):
        raise ValueError("Scenarios must map identifiers to explicit checks.")
    left, right = trials(first, "first"), trials(second, "second")
    rows = []
    for scenario, check in sorted(scenarios.items()):
        groups = [[row for row in side if row["scenario"] == scenario] for side in (left, right)]
        valid = all(row["check"] == check for group in groups for row in group)
        state = "different-check" if not valid else ("comparable" if all(groups) else "missing")
        rows.append({"scenario": scenario, "check": check, "status": state,
                     "first": summary(groups[0]) if groups[0] and valid else None,
                     "second": summary(groups[1]) if groups[1] and valid else None,
                     "trial_counts": [len(group) for group in groups]})
    outside = sorted({row["scenario"] for row in left + right} - scenarios.keys())
    return {"variants": [first["variant"], second["variant"]], "scenarios": rows, "outside_scenarios": outside}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", type=Path)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    try:
        result = compare(*(json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique) for path in (args.scenarios, args.first, args.second)))
        output = json.dumps(result, indent=2, allow_nan=False)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError) as error:
        parser.error(str(error))
    print(output)


if __name__ == "__main__":
    main()
