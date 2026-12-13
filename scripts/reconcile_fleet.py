"""Compare an explicit fleet inventory with downloaded OpenGuildKit status reports (#733)."""

import argparse
import json
from pathlib import Path


PROJECT_STATES = {"project", "unreadable", "not-a-project", "missing", "not-a-folder"}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _object(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def reconcile(inventory, reports):
    """Count each expected repository once and keep unreadable inputs visible."""
    observations = {}
    unreadable = []
    for path in sorted(set(reports)):
        try:
            report = _object(path)
        except (OSError, ValueError):
            unreadable.append(str(path))
            continue
        name, revision, projects = (report.get(key) for key in ("repository", "revision", "projects"))
        if not _text(name):
            unreadable.append(str(path))
            continue
        valid = _text(revision) and isinstance(projects, list) and bool(projects) and all(
            isinstance(project, dict) and _text(project.get("path"))
            and _text(project.get("state")) and project["state"] in PROJECT_STATES for project in projects
        )
        signature = (revision, tuple(sorted(json.dumps(row, sort_keys=True) for row in projects))) if valid else None
        observations.setdefault(name, set()).add(signature)

    def state(name, revision):
        found = observations.get(name, set())
        if not found:
            return "missing"
        if None in found:
            return "invalid"
        if len(found) > 1:
            return "conflicting"
        return "current" if next(iter(found))[0] == revision else "different-revision"

    rows = [{"repository": name, "state": state(name, revision)} for name, revision in sorted(inventory.items())]
    return {"current": sum(row["state"] == "current" for row in rows), "expected": len(rows),
            "repositories": rows, "outside_inventory": sorted(observations.keys() - inventory.keys()),
            "unreadable_reports": unreadable}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path, help="JSON object mapping repository names to expected revisions")
    parser.add_argument("reports", type=Path, nargs="*", help="Downloaded openguildkit-status.json files")
    args = parser.parse_args()
    try:
        inventory = _object(args.inventory)
        if not all(_text(name) and _text(revision) for name, revision in inventory.items()):
            raise ValueError("Expected repository names and revisions as non-empty strings")
    except (OSError, ValueError) as error:
        parser.error(f"{args.inventory}: {error}")
    print(json.dumps(reconcile(inventory, args.reports), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
