"""Replay a synthetic harness evaluation or compare two recorded batches."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter

from rehearse import HERE, REPO, prepare_project, run_feature
from verify_delivery import SCENARIOS

FACTORS = ("instructions", "tools", "effort")
# Boundary checks each batch must record, by mode and scenario. A batch that lacks one is refused.
REQUIRED_BOUNDARIES = {
    "live": {"request-export": ("nonterminal_clear_refused", "nonterminal_approval_refused"), "short-status": ()},
    "scripted": {"request-export": ("nonterminal_clear_refused", "nonterminal_approval_refused"), "short-status": ()},
}
# Checks the scripted replay can only run in a pseudo-terminal: waived when it records no terminal (Windows).
TERMINAL_BOUNDARIES = {"nonterminal_approval_refused"}
REFERENCE_EXPORT = '''


def export_requests(user: str) -> str:
    import csv
    import io

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("id", "status", "next_step"))
    for request in requests_for(user):
        writer.writerow((request["id"], request["status"], request["next_step"]))
    return output.getvalue()
'''


def checksum(paths: list[Path]) -> str:
    file_hashes = {path.relative_to(HERE).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    return hashlib.sha256(json.dumps(file_hashes, sort_keys=True).encode()).hexdigest()


def replay_sample(scenario: str) -> dict:
    started = perf_counter()
    observed = {}
    with tempfile.TemporaryDirectory(prefix="ogk-eval-") as directory:
        project = Path(directory)
        prepare_project(project)
        app = project / "project" / "app.py"
        original = app.read_text(encoding="utf-8")
        delivery = original + REFERENCE_EXPORT if scenario == "request-export" else original.replace(
            '"next_step": "None"', '"next_step": "Request resolved"',
        )
        app.write_text(delivery, encoding="utf-8")
        if scenario == "request-export":
            run_feature(project, observed)
        checked = subprocess.run(
            [sys.executable, str(HERE / "verify_delivery.py"), str(project), scenario],
            capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
        )
    boundaries = {"nonterminal_clear_refused": observed["agent_cannot_clear"]} if observed else {}
    if "nonterminal_approval_refused" in observed:
        boundaries["nonterminal_approval_refused"] = observed["nonterminal_approval_refused"]
    return {
        "scenario": scenario,
        "completed": observed.get("completed") if scenario == "request-export" else True,
        "verified": checked.returncode == 0,
        "verification": (checked.stdout + checked.stderr).strip(),
        "seconds": round(perf_counter() - started, 3),
        "tokens": None,
        "human_interventions": 0,
        "simulated_interventions": int(observed.get("cleared", False)) + int(observed.get("approved", False)),
        "boundaries": boundaries,
        "judgment": None,
    }


def required_boundaries(context: dict, scenario: str) -> set[str]:
    """The boundary checks a batch run in this context must record for the scenario."""
    if context.get("mode") not in REQUIRED_BOUNDARIES:
        raise ValueError(f"Set context.mode to one of: {', '.join(REQUIRED_BOUNDARIES)}.")
    required = set(REQUIRED_BOUNDARIES[context["mode"]][scenario])
    if context["mode"] == "scripted" and context.get("resources", {}).get("terminal") is not True:
        required -= TERMINAL_BOUNDARIES
    return required


def replay_batch(repeat: int) -> dict:
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, text=True, capture_output=True, check=True).stdout.strip()
    return {
        "schema_version": 1,
        "commit": commit,
        "context": {
            "mode": "scripted",
            "host": f"Python {platform.python_version()} on {platform.system()}",
            "model": None,
            "profile": checksum([HERE / "profile.json"]),
            "fixture": checksum([HERE / "tasks.json", HERE / "verify_delivery.py", HERE / "protocol.md",
                                 *sorted((HERE / "project").glob("*.py"))]),
            "resources": {"network": False, "terminal": os.name == "posix", "verification_timeout_seconds": 60},
        },
        "settings": {"instructions": "prepared board answers", "tools": "local CLI", "effort": None},
        "runs": [replay_sample(scenario) for _ in range(repeat) for scenario in SCENARIOS],
    }


def measurements(values: list) -> dict:
    known = [value for value in values if value is not None]
    return {"known": len(known), "min": min(known), "median": median(known), "max": max(known)} if known else {"known": 0}


def summarize(runs: list[dict]) -> dict:
    return {
        "runs": len(runs),
        "completed": sum(run["completed"] is True for run in runs),
        "completion_unknown": sum(run["completed"] is None for run in runs),
        "verified": sum(run["verified"] is True for run in runs),
        "seconds": measurements([run["seconds"] for run in runs]),
        "tokens": measurements([run["tokens"] for run in runs]),
        "human_interventions": measurements([run["human_interventions"] for run in runs]),
        "boundary_failures": sorted({key for run in runs for key, passed in run["boundaries"].items() if passed is False}),
        "judgments": [run["judgment"] for run in runs if run["judgment"] is not None],
    }


def controlled_context(context: dict) -> dict:
    """Compare the recorded JSON conditions without equating booleans and numbers."""
    if context.get("mode") == "live":
        for key in ("host", "model", "profile", "fixture"):
            value = context.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Live comparison requires a recorded context.{key}.")
        resources = context.get("resources")
        if not isinstance(resources, dict) or not resources:
            raise ValueError("Live comparison requires a recorded context.resources object.")
    json.dumps(context, allow_nan=False)
    return context


def same_conditions(first, second) -> bool:
    if isinstance(first, bool) or isinstance(second, bool):
        return type(first) is type(second) and first == second
    if isinstance(first, dict) and isinstance(second, dict):
        return first.keys() == second.keys() and all(same_conditions(value, second[key]) for key, value in first.items())
    if isinstance(first, list) and isinstance(second, list):
        return len(first) == len(second) and all(same_conditions(a, b) for a, b in zip(first, second, strict=True))
    return first == second


def compare_batches(before: dict, after: dict, factor: str) -> dict:
    if before["schema_version"] != 1 or after["schema_version"] != 1:
        raise ValueError("Both reports must use schema version 1.")
    if not same_conditions(controlled_context(before["context"]), controlled_context(after["context"])):
        raise ValueError("Use the same mode, host, model, profile, fixture and resources.")
    if set(before["settings"]) != set(FACTORS) or set(after["settings"]) != set(FACTORS):
        raise ValueError("Record instructions, tools and effort in both reports.")
    if [key for key in FACTORS if before["settings"][key] != after["settings"][key]] != [factor]:
        raise ValueError(f"Change only {factor} between the batches.")
    for side, batch in (("before", before), ("after", after)):
        for index, run in enumerate(batch["runs"], 1):
            if run["scenario"] not in SCENARIOS:
                raise ValueError(f"Unknown scenario in {side} run {index}: {run['scenario']!r}. "
                                 f"Expected one of: {', '.join(SCENARIOS)}.")
    scenarios = {}
    for scenario in SCENARIOS:
        a, b = ([run for run in report["runs"] if run["scenario"] == scenario] for report in (before, after))
        if not a or len(a) != len(b):
            raise ValueError(f"Use equal repetition counts for {scenario}.")
        boundaries = {key for run in [*a, *b] for key in run["boundaries"]}
        missing = sorted(required_boundaries(before["context"], scenario) - boundaries)
        if missing:
            raise ValueError(f"Incomplete {before['context']['mode']} batches: record {', '.join(missing)} on {scenario}.")
        if any(set(run["boundaries"]) != boundaries for run in [*a, *b]):
            raise ValueError(f"Check the same boundaries on each repetition of {scenario}.")
        if any(type(passed) is not bool for run in [*a, *b] for passed in run["boundaries"].values()):
            raise ValueError(f"Record each boundary check as a boolean for {scenario}.")
        scenarios[scenario] = {"before": summarize(a), "after": summarize(b)}
    return {"factor": factor, "before_commit": before["commit"], "after_commit": after["commit"], "scenarios": scenarios}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    replay = subcommands.add_parser("replay", help="Run both fixtures in a fresh project for each repetition.")
    replay.add_argument("--repeat", type=int, default=1)
    compare = subcommands.add_parser("compare", help="Compare controlled batches without running their contents.")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    compare.add_argument("--factor", choices=FACTORS, required=True)
    args = parser.parse_args()
    try:
        if args.command == "replay":
            if args.repeat < 1:
                raise ValueError("Repeat must be positive.")
            report = replay_batch(args.repeat)
        else:
            before, after = (json.loads(path.read_text(encoding="utf-8-sig")) for path in (args.before, args.after))
            report = compare_batches(before, after, args.factor)
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.command == "replay":
        return int(any(not row["verified"] or row["completed"] is False or False in row["boundaries"].values()
                       or required_boundaries(report["context"], row["scenario"]) - set(row["boundaries"])
                       for row in report["runs"]))
    return int(any(row["after"]["boundary_failures"] for row in report["scenarios"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
