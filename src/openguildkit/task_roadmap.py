"""Report unique local task counts for features and versions and explain changes between snapshots.

Entry: add_roadmap, run_roadmap
Tests: tests/test_task_roadmap.py
"""

from datetime import date
from pathlib import Path

from . import clock
from .approval_check import DONE_STATUSES
from .errors import OgkError
from .storage import canonical_sha256, print_json, read_json
from .task_files import validate_task_id
from .tasks import list_tasks
from .tasks_record import STATUSES


def add_roadmap(actions) -> None:
    parser = actions.add_parser("roadmap", help="Print feature and version progress from local tasks as JSON.")
    parser.add_argument("--file", type=Path, required=True, help="Local roadmap JSON with feature links.")
    parser.add_argument("--compare", type=Path, help="Earlier task roadmap JSON report for this project.")


def _roadmap_id(value: object) -> str:
    if not isinstance(value, str):
        raise OgkError("OGK-TASK-154", "Use string IDs for features, versions and tasks.")
    validate_task_id(value)
    return value


def _links(data: dict) -> dict:
    features = data.get("features")
    if data.keys() != {"features"} or not isinstance(features, dict):
        raise OgkError("OGK-TASK-155", "Supply a features object keyed by feature ID.")
    links = {}
    for key, row in features.items():
        _roadmap_id(key)
        if (not isinstance(row, dict) or row.keys() - {"tasks", "version"}
                or not isinstance(row.get("tasks"), list)):
            raise OgkError("OGK-TASK-156", f"Supply a tasks array and optional version for feature {key}.")
        version = _roadmap_id(row["version"]) if "version" in row else None
        links[key] = {"version": version, "tasks": sorted({_roadmap_id(t) for t in row["tasks"]})}
    return links


def _count(ids: set[str], statuses: dict) -> dict:
    closed = {key for key in ids if statuses[key] in DONE_STATUSES}
    return {"tasks": sorted(ids), "done": len(closed), "total": len(ids),
            "percent": round(100 * len(closed) / len(ids), 2) if ids else None,
            "remaining": sorted(ids - closed),
            "reservations": sorted(key for key in closed if statuses[key] == "done-with-reservations"),
            "unavailable": sorted(key for key in ids if statuses[key] in ("missing", "unreadable"))}


def _previous(path: Path) -> dict:
    report = read_json(path)
    snapshot = report.get("snapshot")
    if (not isinstance(snapshot, dict) or snapshot.keys() != {"date", "statuses", "links"}
            or report.get("revision") != canonical_sha256(snapshot)
            or not isinstance(snapshot["statuses"], dict) or not isinstance(snapshot["date"], str)):
        raise OgkError("OGK-TASK-157", "Supply an unchanged snapshot and revision from task roadmap.")
    try:
        date.fromisoformat(snapshot["date"])
    except ValueError:
        raise OgkError("OGK-TASK-158", "The roadmap snapshot date is invalid.") from None
    links = _links({"features": snapshot["links"]})
    ids = {key for row in links.values() for key in row["tasks"]}
    allowed = {*STATUSES, "unreadable", "missing"}
    if ids != snapshot["statuses"].keys() or any(
        not isinstance(value, str) or value not in allowed for value in snapshot["statuses"].values()
    ):
        raise OgkError("OGK-TASK-159", "The snapshot must have one known status per linked task.")
    return report


def _version_moves(previous: dict, current: dict) -> dict:
    moves = {}
    for key in sorted(previous.keys() & current.keys()):
        old, new = previous[key].get("version"), current[key].get("version")
        if old != new:
            moves[key] = {"from": old, "to": new}
    return moves


def _change(previous: dict, current: dict, links: dict) -> dict:
    old = previous["snapshot"]["statuses"]
    baseline = _count(set(old), old)
    before, after = baseline["percent"], _count(set(current), current)["percent"]
    common = old.keys() & current.keys()
    return {"previous_revision": previous["revision"], "previous_date": previous["snapshot"]["date"],
            "previous": baseline, "added": sorted(current.keys() - old.keys()),
            "removed": sorted(old.keys() - current.keys()),
            "changed": {k: {"from": old[k], "to": current[k]} for k in sorted(common) if old[k] != current[k]},
            "version_moves": _version_moves(previous["snapshot"]["links"], links),
            "percentage_points": round(after - before, 2) if before is not None and after is not None else None}


def roadmap(data: dict, local: dict, compare: Path | None = None) -> dict:
    links = _links(data)
    versions: dict[str, set[str]] = {}
    features = {}
    statuses = {}
    for key, row in sorted(links.items()):
        ids = set(row["tasks"])
        statuses.update({t: local.get(t, "missing") for t in sorted(ids)})
        if row["version"] is not None:
            versions.setdefault(row["version"], set()).update(ids)
        features[key] = {"version": row["version"], **_count(ids, statuses)}
    saved = {k: {field: v for field, v in row.items() if v is not None} for k, row in links.items()}
    snapshot = {"date": clock.today().isoformat(), "statuses": statuses, "links": saved}
    report = {"revision": canonical_sha256(snapshot), "snapshot": snapshot, "features": features,
              "versions": {v: _count(ids, statuses) for v, ids in sorted(versions.items())},
              "unplanned": sorted(k for k, row in links.items() if row["version"] is None),
              "overall": _count(set(statuses), statuses)}
    if compare:
        report["comparison"] = _change(_previous(compare), statuses, links)
    return report


def run_roadmap(args, root, state, profile, catalog) -> None:
    rows = list_tasks(state, profile=profile, catalog=catalog, root=root)
    print_json(roadmap(read_json(args.file), {r["id"]: r["status"] for r in rows}, args.compare))
