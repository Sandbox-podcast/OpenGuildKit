"""Optional retry budget for automatic checks in an approved task.

Entry: retry_limit, checks_within_budget, remember_check_failures, require_outcome_snapshot, verification_lock
Tests: tests/test_task_journeys.py
"""

from contextlib import contextmanager
from pathlib import Path

from .errors import OgkError
from .records import Profile, Task


def retry_limit(value: object) -> int:
    if type(value) is not int or value < 0:
        raise OgkError("OGK-VERIFY-001", "verification_retries must be a non-negative whole number, or absent.")
    return value


def exhausted_checks(task: Task, limit: int | None) -> dict[str, int]:
    if limit is None:
        return {}
    return {check: count for check, count in (task.get("result") or {}).get("verification_failures", {}).items()
            if count > limit}


def checks_within_budget(task: Task, limit: int, candidates: set[str]) -> tuple[set[str], list[str]]:
    """Stop checks that have used their allowance. Other checks can still run."""
    from .results import declared_cannot_run

    exhausted = {check: count for check, count in exhausted_checks(task, limit).items() if check in candidates}
    notes = [f"{check}: retry budget exhausted ({count} failed attempts, {limit} retries allowed). "
             "A person can review the failure and renew the approval." for check, count in sorted(exhausted.items())]
    declared = set(declared_cannot_run(task)) & candidates
    notes.extend(f"{check}: waiting for the person who declared it unavailable to withdraw that declaration."
                 for check in sorted(declared - exhausted.keys()))
    return candidates - exhausted.keys() - declared, notes


def remember_check_failures(profile: Profile, merged: dict, outcomes: list[dict]) -> None:
    """Count recorded command failures since the last pass, across delivered revisions."""
    if "verification_retries" not in profile:
        return
    failures = dict(merged.get("verification_failures", {}))
    for outcome in outcomes:
        if "exit_code" not in outcome or outcome.get("cannot_run") or outcome["check"].startswith("chaosfolk:"):
            continue
        check = outcome["check"]
        if outcome["status"] == "failed":
            failures[check] = failures.get(check, 0) + 1
        elif outcome["status"] == "passed":
            failures.pop(check, None)
    if failures:
        merged["verification_failures"] = failures
    else:
        merged.pop("verification_failures", None)


def require_outcome_snapshot(state: Path, task: Task) -> Task:
    """Read the state a verification or closing is based on before saving an outcome."""
    from .task_files import read_task

    current = read_task(state, task["id"])
    if current != task:
        raise OgkError("OGK-TASK-124", "The task changed meanwhile. Retry.")
    return current


@contextmanager
def verification_lock(state: Path, task: Task, enabled: bool):
    """Serialize capped runs of one task without holding the project lock during a check."""
    if not enabled:
        yield
        return
    from .storage import project_lock

    checks = state / "tasks" / f"{task['id']}-checks"
    checks.mkdir(parents=True, exist_ok=True)
    with project_lock(checks):
        yield
