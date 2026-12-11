"""Resolve an approval's file scope and classify changes for hooks, completion and CI.

Entry: resolve_approved_scope, covers_file, problem, working_scope_problems
Tests: tests/test_decisions.py
"""

from pathlib import Path, PurePosixPath

from . import short_lane
from .errors import OgkError
from .records import Profile, Task


def resolve_approved_scope(task: Task, profile: Profile) -> dict:
    """Map named components to their declared folders and normalize explicit paths."""
    components = {component["id"]: component.get("path") for component in profile.get("components", [])}
    proposed = (task.get("intent") or {}).get("scope", [])
    if not proposed:
        raise OgkError("OGK-SCOPE-001", f"Task {task['id']} needs an approved file scope. "
                       f"Have the person run task revise {task['id']} --scope PATH and consult again.")
    paths, resolved = [], {}
    for entry in proposed:
        if entry in components:
            folder = components[entry]
            if not folder or PurePosixPath(folder.replace("\\", "/")) == PurePosixPath("."):
                raise OgkError("OGK-SCOPE-002", f"Component {entry} needs a declared folder within the project. "
                               "Use explicit paths in the task's scope.")
            folder = PurePosixPath(folder.replace("\\", "/")).as_posix()
            pattern = f"{folder}/**"
            if "*" in folder or "?" in folder:
                raise OgkError("OGK-SCOPE-003", f"Component {entry} needs a literal folder to approve its scope.")
            resolved[entry] = pattern
        else:
            pattern = entry
        paths.append(_pattern(pattern))
    return {"version": 1, "paths": sorted(set(paths)), "components": resolved}


def _pattern(value: str) -> str:
    if ":" in value:
        raise OgkError("OGK-SCOPE-004", f"Use a project-relative scope path: {value}.")
    return short_lane.normalize_entry(value)


def paths_of(scope: object) -> list[str]:
    """The paths of a supported scope, or an empty list if the decision cannot cover files."""
    if not isinstance(scope, dict) or type(scope.get("version")) is not int or scope["version"] != 1:
        return []
    paths = scope.get("paths")
    if not isinstance(paths, list):
        return []
    try:
        if any(not isinstance(path, str) or _pattern(path) != path for path in paths):
            return []
    except ValueError:
        return []
    return paths


def covers_file(path: str, paths: list[str]) -> bool:
    return any(short_lane.matches(pattern, path) for pattern in paths)


def problem(task_id: str, paths: list[str], files: list[str] | None) -> str | None:
    if not paths or files is None:
        return (f"Task {task_id} needs a fresh approval with explicit paths and a Git revision "
                "before it can cover changes.")
    outside = sorted({path for path in files if not covers_file(path, paths)})
    if outside:
        return (f"Task {task_id} needs a renewed approval for paths outside its scope: {', '.join(outside)}.")
    return None


def working_scope_problems(root: Path, task: Task, profile: Profile) -> list[str]:
    from .guard_export import changes_since_approval
    from .workflow import is_decision_task

    policy = (task.get("decision") or {}).get("policy") or {}
    signed = policy.get("approved_scope")
    if signed is None and (not profile.get("require_approved_scope") or is_decision_task(task)
                           or short_lane.is_light(task)):
        return []
    issue = problem(task["id"], paths_of(signed), changes_since_approval(root, task))
    return [issue] if issue else []
