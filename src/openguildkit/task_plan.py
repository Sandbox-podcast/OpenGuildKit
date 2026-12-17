"""Preview a local proposal without changing any task.

Entry: preview_plan
Tests: tests/test_task_plan.py
"""

import hashlib
import json
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from .errors import OgkError
from .storage import read_json
from .task_files import validate_task_id
from .task_intent import new_intent, plan_proofs
from .tasks_record import validate_brief


def _strings(value: object, field: str, *, empty: bool = False) -> list[str]:
    if not isinstance(value, list) or not (value or empty) or not all(isinstance(s, str) for s in value):
        raise OgkError("OGK-CONTRACT-019", f"Supply {field} as a list of strings" +
                       ("." if empty else " with at least one entry."))
    return value


def _proposal_id(value: object) -> str:
    if not isinstance(value, str):
        raise OgkError("OGK-CONTRACT-020", "Supply the plan ID and each task ID as a string.")
    validate_task_id(value)
    return value


def _plan_task(row: object, checks: list[str]) -> dict:
    if not isinstance(row, dict) or not isinstance(row.get("goal"), str) or (
            row.keys() - {"id", "goal", "scope", "criteria", "proofs", "after", "days", "agent"}):
        raise OgkError("OGK-CONTRACT-021", "Each task takes id, goal, scope, criteria, proofs and optionally after, days and agent.")
    task_id = _proposal_id(row.get("id"))
    goal = validate_brief(row["goal"])
    intent = new_intent(None, _strings(row.get("criteria"), f"{task_id}.criteria"),
                        _strings(row.get("scope"), f"{task_id}.scope"), [])
    proofs = _strings(row.get("proofs"), f"{task_id}.proofs")
    intent["criteria"] = plan_proofs(intent["criteria"], proofs, checks)
    if len(proofs) != len(intent["criteria"]):
        raise OgkError("OGK-CONTRACT-022", f"Provide one proof per criterion for {task_id}.")
    after = _strings(row.get("after", []), f"{task_id}.after", empty=True)
    task: dict = {"id": task_id, "goal": goal, "intent": intent, "after": sorted({_proposal_id(dep) for dep in after})}
    if "days" in row:
        if type(row["days"]) is not int or row["days"] < 1:
            raise OgkError("OGK-CONTRACT-027", f"Supply a positive whole number of days for {task_id}.")
        task["days"] = row["days"]
    if "agent" in row:
        task["agent"] = _proposal_id(row["agent"])
    return task


def _stages(tasks: dict[str, dict]) -> list[list[str]]:
    graph: TopologicalSorter[str] = TopologicalSorter()
    for task_id, task in tasks.items():
        for dep in task["after"]:
            if dep not in tasks:
                raise OgkError("OGK-CONTRACT-023", f"Task {task_id} depends on unknown task {dep}.")
        graph.add(task_id, *task["after"])
    try:
        graph.prepare()
    except CycleError as error:
        raise OgkError("OGK-CONTRACT-024", "Dependency cycle: " + " -> ".join(error.args[1])) from None
    stages = []
    while graph.is_active():
        batch = sorted(graph.get_ready())
        stages.append(batch)
        graph.done(*batch)
    return stages


def _schedule(tasks: list[dict]) -> dict:
    """Earliest intervals in topological order, before resource leveling."""
    dependents: dict[str, list[str]] = {t["id"]: [] for t in tasks}
    for task in tasks:
        for dep in task["after"]:
            dependents[dep].append(task["id"])
    result: dict = {"dependents": dependents, "minimum_days": None, "critical_path": None,
                    "intervals": None, "overlaps": None}
    if any("days" not in t for t in tasks):
        return result
    finish: dict[str, int] = {}
    parent: dict[str, str | None] = {}
    intervals: dict[str, dict] = {}
    assignments: dict[str, list[str]] = {}
    for task in tasks:
        key = task["id"]
        pred = max(task["after"], key=finish.__getitem__, default=None)
        parent[key] = pred
        start = finish[pred] if pred else 0
        finish[key] = start + task["days"]
        intervals[key] = {"start": start, "end": finish[key]}
        if "agent" in task:
            assignments.setdefault(task["agent"], []).append(key)
    last: str | None = max(finish, key=finish.__getitem__)
    path = []
    while last is not None:
        path.append(last)
        last = parent[last]
    overlaps: list[dict] = []
    for agent, keys in assignments.items():
        latest = None
        for key in sorted(keys, key=lambda k: intervals[k]["start"]):
            if latest is not None and intervals[key]["start"] < finish[latest]:
                overlaps.append({"agent": agent, "tasks": [latest, key]})
            if latest is None or finish[latest] < finish[key]:
                latest = key
    return {**result, "minimum_days": max(finish.values()), "critical_path": path[::-1],
            "intervals": intervals, "overlaps": overlaps}


def preview_plan(path: Path, checks: list[str], compare: Path | None = None) -> dict:
    """Dependency stages assume previous stages finish. They confer no authorization."""
    plan = read_json(path)
    if (plan.keys() != {"id", "request", "tasks"} or not isinstance(plan["request"], str)
            or not isinstance(plan["tasks"], list) or not plan["tasks"]):
        raise OgkError("OGK-CONTRACT-025", "A plan requires id, request and a non-empty tasks list.")
    plan_id = _proposal_id(plan["id"])
    request = validate_brief(plan["request"])
    tasks: dict[str, dict] = {}
    for row in plan["tasks"]:
        task = _plan_task(row, checks)
        if task["id"] in tasks:
            raise OgkError("OGK-CONTRACT-026", f"Duplicate task ID: {task['id']}.")
        tasks[task["id"]] = task
    stages = _stages(tasks)
    canonical = json.dumps([plan_id, request, tasks], sort_keys=True, separators=(",", ":"))
    revision = hashlib.sha256(canonical.encode()).hexdigest()
    result: dict = {"revision": revision, "id": plan_id, "request": request, "status": "preview",
                    "authorized": False, "stages": stages,
                    "tasks": [tasks[name] for stage in stages for name in stage]}
    result["schedule"] = _schedule(result["tasks"])
    if compare:
        result["comparison"] = compare_plans(result, preview_plan(compare, checks))
    return result


def compare_plans(current: dict, previous: dict) -> dict:
    """Compare validated proposals without treating either file as a decision."""
    old = {task["id"]: task for task in previous["tasks"]}
    new = {task["id"]: task for task in current["tasks"]}
    changes = {}
    for key in sorted(old.keys() & new.keys()):
        fields = {}
        for field in ("goal", "after", "intent", "days", "agent"):
            before, after = old[key].get(field), new[key].get(field)
            if before != after:
                fields[field] = {"before": before, "after": after}
        if fields:
            changes[key] = fields
    return {"previous_minimum_days": previous["schedule"]["minimum_days"],
            "previous_revision": previous["revision"], "same_revision": current["revision"] == previous["revision"],
            "previous_id": previous["id"], "previous_request": previous["request"],
            "added": sorted(new.keys() - old.keys()), "removed": sorted(old.keys() - new.keys()),
            "changed": changes}
