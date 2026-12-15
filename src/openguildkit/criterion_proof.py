"""Proof of an intent criterion from its recorded check and the verified Git revision.

Entry: check_fingerprint, criterion_proofs, proof_problems, reusable_checks
Tests: tests/test_task_journeys.py
"""

from pathlib import Path

from .decisions import git_revision
from .records import Profile, Task
from .storage import canonical_sha256, file_sha256


def linked_checks(task: Task) -> dict[str, str]:
    criteria = {item["id"] for item in (task.get("intent") or {}).get("criteria", [])}
    return {entry["criterion"]: entry["verified_by"]
            for entry in (task.get("result") or {}).get("criteria", [])
            if entry["criterion"] in criteria and entry.get("verified_by", "").startswith("command:")}


def check_fingerprint(task: Task, check: dict) -> str:
    return canonical_sha256({"profile": task["profile_fingerprint"], "check": check["id"],
                             "command": check["command"]})


def _check_proof_state(task: Task, check: dict, outcome: dict, revision: dict | None) -> str:
    if not outcome:
        return "missing"
    if outcome.get("cannot_run"):
        return "inaccessible"
    stamp = outcome.get("revision") or {}
    if (revision is None or revision["dirty"] or stamp.get("clean") is not True
            or stamp.get("commit") != revision["commit"]
            or outcome.get("check_fingerprint") != check_fingerprint(task, check)):
        return "stale"
    if outcome["status"] == "passed" and (not outcome.get("journal") or not outcome.get("sha256")):
        return "missing"
    return outcome["status"]


def criterion_proofs(task: Task, profile: Profile, root: Path | None, relevance: dict | None = None,
                     *, include_planned: bool = False) -> list[dict]:
    """A handoff can inspect planned checks before a claim. Only reported links count for completion and reuse."""
    links = linked_checks(task)
    if include_planned and task["status"] == "approved":
        links.update({item["id"]: item["planned_check"] for item in (task.get("intent") or {}).get("criteria", [])
                      if item.get("planned_check", "").startswith("command:")})
    if not links:
        return []
    from .results import asked_checks

    result = task.get("result") or {}
    if task["status"] in ("done", "done-with-reservations"):
        return result.get("criterion_proofs", [])
    revision = git_revision(root, include_untracked=True) if root is not None else None
    candidate = revision if revision and result.get("revision") == revision["commit"] else None
    checks = {item["id"]: item for item in asked_checks(task, profile, relevance) if item["kind"] == "command"}
    outcomes = {item["check"]: item for item in result.get("checks", [])}
    proofs = []
    for criterion, check_id in links.items():
        check, outcome = checks.get(check_id), outcomes.get(check_id) or {}
        state = _check_proof_state(task, check, outcome, candidate) if check else "unavailable"
        if state == "passed" and root is not None and not _proof_journal_holds(root, outcome):
            state = "stale"
        stamp = outcome.get("revision") or {}
        proof = {"criterion": criterion, "check": check_id, "status": state,
                 "revision": stamp.get("commit"), "profile_fingerprint": task["profile_fingerprint"],
                 "check_fingerprint": outcome.get("check_fingerprint"), "sha256": outcome.get("sha256")}
        if state == "failed" and outcome.get("message"):
            proof["message"] = outcome["message"]
        proofs.append(proof)
    return proofs


def proof_problems(task: Task, profile: Profile, root: Path | None, relevance: dict | None) -> list[str]:
    if root is None:
        return []
    problems = []
    for row in criterion_proofs(task, profile, root, relevance):
        if row["status"] != "passed":
            detail = row.get("message", "Commit the delivered files and run task verify again.")
            problems.append(f"Criterion {row['criterion']}: {row['check']} proof is {row['status']}. {detail}")
    return problems


def _proof_journal_holds(root: Path, outcome: dict) -> bool:
    evidence = root / outcome["evidence"]
    try:
        return file_sha256(evidence) == outcome["sha256"]
    except OSError:
        return False


def reusable_checks(task: Task, profile: Profile, root: Path, relevance: dict | None) -> set[str]:
    return {row["check"] for row in criterion_proofs(task, profile, root, relevance) if row["status"] == "passed"}


def verify_with_existing_proof(root: Path, state: Path, task: Task, profile: Profile,
                               relevance: dict) -> tuple[list[dict], list[str]]:
    from .results import expected_checks, keep_declarations, run_command_checks

    reuse = reusable_checks(task, profile, root, relevance)
    limit = profile.get("verification_retries")
    only = {item["id"] for item in expected_checks(task, profile, relevance)} - reuse if reuse or limit is not None else None
    retry_notes: list[str] = []
    if limit is not None and only is not None:
        from .verification_retries import checks_within_budget

        only, retry_notes = checks_within_budget(task, limit, only)
    results, notes = keep_declarations(task, run_command_checks(root, state, task, profile, relevance=relevance, only=only))
    if reuse:
        notes.append(f"Reused current proof: {', '.join(sorted(reuse))}.")
    return results, [*retry_notes, *notes]


def no_check_command() -> str:
    from .doc_links import doc_link

    return ("No project check command is configured: task verify ran no test. To have it run one: openguildkit "
            f"profile add check \"COMMAND\" --by INITIALS --reason WHY ({doc_link('docs/workflow.md', 'project-checks')}); "
            "the change applies to tasks consulted after it.")
