#!/usr/bin/env python3
"""Summarize local reports from onboarding_replay.py --observe; never start an agent or a replay."""

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from onboarding_replay import HOSTS, SCENARIOS, TARGET_FIRST_VALUE_SECONDS, TARGET_VERIFIED_SECONDS

VERIFIED = "observed_seconds_to_verified_harness"
FIRST_VALUE = "observed_seconds_to_first_value"
OUTCOMES = ("completed", "blocked", "abandoned")
STAGES = ("verified_harness", "first_value")
MEASURES = ("questions_answered", "technical_decisions")
OBSERVATIONS = ("first_attempt_success", "recovered_after_error", "setting_found_unaided")
VERSION = r"[0-9]{1,6}(?:\.[0-9]{1,6}){0,4}|unknown"


def label(value: object, pattern: str) -> str:
    if not isinstance(value, str) or re.fullmatch(pattern, value) is None:
        raise ValueError("invalid cohort metadata")
    return value


def platform_family(value: object) -> str:
    """Group observer platform strings without keeping kernel builds or other device details."""
    if not isinstance(value, str) or not value:
        return "unknown"
    name = value.split("-", 1)[0].lower()
    if name in ("darwin", "macos"):
        return "macos"
    return name if name in ("linux", "windows") else "other"


def cohort(row: dict) -> tuple[str, ...]:
    env = row.get("environment")
    if not isinstance(env, dict) or env.get("client") != "observed session":
        raise ValueError("expected an observed session, not a scripted replay")
    host, scenario = env.get("host"), row.get("scenario")
    if host not in HOSTS or scenario not in SCENARIOS or scenario == "determinism":
        raise ValueError("unknown host or participant scenario")
    revision = label(env.get("commit"), r"[0-9a-f]{4,64}|unknown")
    browser = label(env.get("browser"), r"chrome|edge|firefox|safari|other|none")
    host_version = label(env.get("host_version"), VERSION)
    browser_version = "none" if browser == "none" else label(env.get("browser_version"), VERSION)
    return revision, platform_family(env.get("os")), host, host_version, browser, browser_version, scenario


def seconds(value: object) -> float:
    try:
        if type(value) in (int, float) and 0 <= float(value) < math.inf:
            return float(value)
    except OverflowError:
        pass
    raise ValueError("milestone duration must be a non-negative finite number")


def validate(row: dict) -> None:
    elapsed = seconds(row["elapsed_seconds"])
    verified, value = (None if row[key] is None else seconds(row[key]) for key in (VERIFIED, FIRST_VALUE))
    outcome, stop = row["outcome"], row["stopped_before"]
    if outcome not in OUTCOMES or (outcome == "completed") != (stop is None):
        raise ValueError("invalid session outcome")
    reached = (verified is not None, value is not None)
    if {None: (True, True), STAGES[0]: (False, False), STAGES[1]: (True, False)}.get(stop) != reached:
        raise ValueError("milestones do not match where the session ended")
    if (verified is not None and verified > elapsed) or (value is not None and not verified <= value <= elapsed):
        raise ValueError("milestone durations are out of order")
    answers, decisions = (row[key] for key in MEASURES)
    if type(answers) is not int or type(decisions) is not int or not 0 <= decisions <= answers <= 999:
        raise ValueError("invalid question or decision counts")
    if any(row[key] is not None and type(row[key]) is not bool for key in OBSERVATIONS):
        raise ValueError("invalid observation verdict")
    # The observer offers first/recovered after verification and failed/unknown before it.
    attempts = ((True, None), (False, True)) if verified is not None else ((False, False), (None, None))
    if (row["first_attempt_success"], row["recovered_after_error"]) not in attempts:
        raise ValueError("setup attempt does not match the verified milestone")


def load_files(paths: list[Path]) -> dict[tuple[str, ...], list[dict]]:
    groups = defaultdict(list)
    seen = set()
    for number, path in enumerate(paths, 1):
        try:
            resolved = path.resolve()
            if resolved in seen:
                raise ValueError("the same input file was supplied twice")
            seen.add(resolved)
            row = json.loads(resolved.read_text(encoding="utf-8-sig"))
            if not isinstance(row, dict):
                raise ValueError("expected one JSON object per input")
            key = cohort(row)
            validate(row)
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise ValueError(f"input {number}: cannot read an observation JSON file") from None
        except (KeyError, TypeError):
            raise ValueError(f"input {number}: incomplete or invalid observer report") from None
        except ValueError as error:
            raise ValueError(f"input {number}: {error}") from None
        groups[key].append(row)
    return groups


def milestone(rows: list[dict], field: str, target: int | None) -> dict:
    measured = [row[field] for row in rows if row[field] is not None]
    return {
        "measured": len(measured),
        "missing": len(rows) - len(measured),
        "median_seconds": median(measured) if measured else None,
        "target": None if target is None else {
            "strictly_under_seconds": target,
            "cohort_sessions": len(rows),
            "met": sum(time < target for time in measured),
            "missed": sum(time >= target for time in measured),
            "not_measured": len(rows) - len(measured),
        },
    }


def summarize(key: tuple[str, ...], rows: list[dict]) -> dict:
    revision, platform, host, host_version, browser, browser_version, scenario = key
    outcomes = Counter(row["outcome"] for row in rows)
    stops = Counter((row["outcome"], row["stopped_before"]) for row in rows)
    report = {
        "revision": revision, "platform": platform, "host": host, "host_version": host_version, "browser": browser,
        "browser_version": browser_version, "scenario": scenario, "sessions": len(rows),
        "outcomes": {name: outcomes[name] for name in OUTCOMES},
        "stopped_before": {stage: {name: stops[name, stage] for name in ("blocked", "abandoned")} for stage in STAGES},
        "verified_harness": milestone(rows, VERIFIED, TARGET_VERIFIED_SECONDS if scenario == "fresh-express" else None),
        "first_value": milestone(rows, FIRST_VALUE, TARGET_FIRST_VALUE_SECONDS),
        **{key: {"total": sum(row[key] for row in rows), "median": median(row[key] for row in rows)} for key in MEASURES},
    }
    for field in OBSERVATIONS:
        verdicts = Counter(row[field] for row in rows)
        report[field] = {"yes": verdicts[True], "no": verdicts[False], "not_measured": verdicts[None]}
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs="+", help="one JSON file per observed session")
    args = parser.parse_args()
    try:
        groups = load_files(args.reports)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps({"sessions": len(args.reports),
                      "cohorts": [summarize(key, groups[key]) for key in sorted(groups)]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
