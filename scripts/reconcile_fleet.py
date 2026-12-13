"""Compare an explicit fleet inventory with downloaded OpenGuildKit status reports (#733)."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+")
SHA = re.compile(r"[0-9a-fA-F]{40}")


def _unique(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return value


def _object(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def _signature(report):
    """Fingerprint a usable observation without keeping its contents. A failed check is still evidence."""
    revision, projects = report.get("revision"), report.get("projects")
    if not isinstance(revision, str) or not SHA.fullmatch(revision) or not isinstance(projects, list) or not projects:
        return None
    rows = {}
    for project in projects:
        if not isinstance(project, dict) or project.get("state") not in ("project", "not-a-project", "unreadable"):
            return None
        path = project.get("path")
        if not isinstance(path, str) or not path.strip() or path in rows:
            return None
        if (project["state"] == "project") != ("check" in project):
            return None
        if "check" in project:
            check = project["check"]
            if not isinstance(check, dict) or not isinstance(check.get("passes"), bool):
                return None
            if "code" in check and (type(check["code"]) is not int or (check["code"] == 0) != check["passes"]):
                return None
        rows[path] = project
    encoded = json.dumps(rows, sort_keys=True, allow_nan=False).encode("ascii")
    unreadable = any(row["state"] == "unreadable" for row in rows.values())
    return revision.lower(), sha256(encoded).digest(), unreadable


def reconcile(inventory, reports):
    """Count each expected repository once and keep unreadable inputs visible."""
    observations = {}
    unreadable = []
    for path in sorted(set(reports)):
        try:
            report = _object(path)
            name = report.get("repository")
            if not isinstance(name, str) or not REPOSITORY.fullmatch(name):
                raise ValueError("Expected owner/repository")
            signature = _signature(report)
        except (OSError, ValueError, RecursionError):
            unreadable.append(str(path))
            continue
        observations.setdefault(name.lower(), set()).add(signature)

    def state(name, revision):
        found = observations.pop(name.lower(), set())
        if not found:
            return "missing"
        if None in found:
            return "invalid"
        if len(found) > 1:
            return "conflicting"
        if revision is None:
            return "unknown"
        actual, _, unreadable = next(iter(found))
        if unreadable:
            return "unreadable-project"
        return "current" if actual == revision.lower() else "stale"

    rows = [{"repository": name, "state": state(name, revision)} for name, revision in sorted(inventory.items())]
    return {"current": sum(row["state"] == "current" for row in rows), "expected": len(rows),
            "repositories": rows, "outside_inventory": sorted(observations), "unreadable_reports": unreadable}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path, help="JSON object mapping owner/repository to expected GitHub SHA or null")
    parser.add_argument("reports", type=Path, nargs="*", help="Downloaded openguildkit-status.json files")
    args = parser.parse_args()
    try:
        inventory = _object(args.inventory)
        if len({name.lower() for name in inventory}) != len(inventory):
            raise ValueError("Duplicate repository name")
        for name, revision in inventory.items():
            if not REPOSITORY.fullmatch(name) or (revision is not None and
                                                  (not isinstance(revision, str) or not SHA.fullmatch(revision))):
                raise ValueError("Expected owner/repository mapped to a 40-digit commit SHA or null")
    except (OSError, ValueError, RecursionError) as error:
        parser.error(f"{args.inventory}: {error}")
    print(json.dumps(reconcile(inventory, args.reports), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
