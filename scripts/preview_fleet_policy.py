"""Simulate two local organization policy revisions against project copies (#734)."""

import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openguildkit import org_policy  # noqa: E402 INTENTIONAL(#482): run from a checkout
from openguildkit.lock import project_catalog  # noqa: E402 INTENTIONAL(#482): run from a checkout
from openguildkit.project import STATE_DIR, load_profile  # noqa: E402 INTENTIONAL(#482): run from a checkout


def _findings(profile, catalog, policy):
    findings = org_policy.gaps(profile, catalog, policy)
    if freeze := org_policy.frozen_text(policy):
        findings["frozen"] = freeze
    return findings


def compare(projects, current, candidate):
    """Classify each rule by its stable key, keeping the details from each revision."""
    rows = []
    for project in sorted({path.resolve() for path in projects}):
        state = project / STATE_DIR
        try:
            catalog = project_catalog(None, state)
            profile = load_profile(state, catalog)
        except (OSError, ValueError):
            rows.append({"project": str(project), "status": "indeterminate"})
            continue
        before = _findings(profile, catalog, current)
        after = _findings(profile, catalog, candidate)
        findings = []
        for rule in sorted(before.keys() | after.keys()):
            status = "persistent" if rule in before and rule in after else ("new" if rule in after else "resolved")
            findings.append({"rule": rule, "status": status, "current": before.get(rule), "candidate": after.get(rule)})
        rows.append({"project": str(project), "status": "evaluated", "findings": findings})
    return {"simulation": True, "current_revision": current["commit"], "candidate_revision": candidate["commit"],
            "projects": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current", required=True, type=Path, help="Local current policy.json")
    parser.add_argument("--current-revision", required=True)
    parser.add_argument("--candidate", required=True, type=Path, help="Local candidate policy.json")
    parser.add_argument("--candidate-revision", required=True)
    parser.add_argument("projects", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        current = org_policy.parse(args.current.read_bytes(), args.current_revision)
        candidate = org_policy.parse(args.candidate.read_bytes(), args.candidate_revision)
        if current["commit"] == candidate["commit"] and current != candidate:
            raise ValueError("The same revision names two different policies.")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    print(json.dumps(compare(args.projects, current, candidate), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
