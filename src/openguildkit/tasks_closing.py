"""Deciding and closing a task: the decision and its withdrawal, the abandonment of a task, authorizations of
external actions, the result, evidence handed to a follow-up task, and the points left open.

Entry: record_decision, revoke_approval, revise_task, abandon_task, record_authorization, record_result, complete_task,
points_left_open
Tests: tests/test_blocker_clearances.py, tests/test_blockers.py, tests/test_closing_points.py,
tests/test_deliberation.py, tests/test_task_abandon.py
"""

import re
from pathlib import Path

from . import clock, delivered_review
from .approval_check import DONE_STATUSES
from .decisions import decision_payload, seal, signing_time_of
from .errors import OgkError
from .records import Profile, Task, as_dict
from .relevance import sensitive_area
from .result_form import validate_result
from .results import (
    asked_checks,
    completion_problems,
    evidence_state,
    merge_results,
    not_concerned,
    outcomes,
    result_warnings,
    waiting_evidence,
)
from .task_intent import renewed_by, require_full_lane, revised_intent
from .tasks_approval import decided_message, revoke_command
from .tasks_blockers import expired_waiver_step, expired_waivers, unresolved_blockers, verification_blocker_problems
from .tasks_record import timestamp, validate_brief
from .tasks_review import archived_round
from .wording import plural
from .workflow import (
    TaskStateError,
    blocker_list,
    is_decision_task,
    pending_removals,
    resolution_field,
    validate_deliberation,
)

CHANGED_EVIDENCE_GROUP = "Evidence changed since it was accepted"


def accepted_evidence(task: Task) -> list[tuple[str, str, str | None]]:
    """Each evidence a clearance or a passed named evidence cites: the evidence, what it was accepted for and its
    fingerprint, None for one recorded before fingerprints."""
    cited = [(item["resolution"]["evidence"], f"blocker {item['id']}", item["resolution"].get("fingerprint"))
             for item in blocker_list(task) if item["resolution"] and item["resolution"]["kind"] == "cleared"]
    return cited + [(item["evidence"], item["check"], item.get("fingerprint"))
                    for item in task.get("result", {}).get("checks", [])
                    if item["check"].startswith("evidence:") and item["status"] == "passed" and "evidence" in item]


def evidence_states(task: Task, root: Path) -> list[dict]:
    """Each evidence a clearance or a passed named evidence cites, with its state now, once one has a fingerprint:
    a task recorded before fingerprints lists none."""
    cited = accepted_evidence(task)
    if not any(fingerprint for _, _, fingerprint in cited):
        return []
    return [{"evidence": value, "for": name, "state": evidence_state(root, value, fingerprint)}
            for value, name, fingerprint in cited]


def changed_evidence(task: Task, root: Path) -> list[str]:
    """The evidence changed or gone since it was accepted, with who accepted it and when: an open point of the
    closing and a line of task list. guard --ci does not read it (question Q2 of the plan is not decided)."""
    accepted = {f"blocker {item['id']}": f"cleared on {item['resolution'].get('at', '')[:10]} by {item['resolution']['by']}"
                for item in blocker_list(task) if item["resolution"] and item["resolution"]["kind"] == "cleared"}
    accepted.update({item["check"]: f"confirmed by {item.get('owner', 'nobody named')}"
                     for item in task.get("result", {}).get("checks", []) if item["check"].startswith("evidence:")})
    points = []
    for item in evidence_states(task, root):
        if item["state"] in ("changed", "missing"):
            how = "was cleared" if item["for"].startswith("blocker ") else "was recorded"
            points.append(f"{item['evidence']} {'changed' if item['state'] == 'changed' else 'is missing'} since "
                          f"{item['for']} {how} ({accepted[item['for']]})")
    return points


def record_result(task: Task, profile: Profile, payload: dict, source: str = "report", relevance: dict | None = None,
                  root: Path | None = None, *, changed: list[str] | None = None) -> Task:
    """Add a delivery report to an approved task; later reports update earlier checks.

    A named evidence that cannot be recorded is held back under "_held" (for the caller to print and
    drop) and the rest is recorded: the task then waits for that evidence from its owner.
    """
    if task["status"] != "approved":
        raise TaskStateError("OGK-TASK-105", "Results belong to an approved task that is not done yet.")
    validated = validate_result(task, profile, payload, source, relevance, root, changed=changed)
    held = validated.pop("_held", [])
    result = merge_results(task.get("result"), validated, source)
    if source == "verify" and "verification_retries" in profile:
        from .verification_retries import remember_check_failures

        remember_check_failures(profile, result, validated["checks"])
    if source == "report" and task.get("answers", {}).get("outcome") and not result["criteria"]:
        raise OgkError("OGK-TASK-049",
            "The task has an expected outcome: report at least one acceptance criterion. Run task result ID --template."
        )
    updated: Task = {**task, "result": result}
    for key, value in (("waiting_for", waiting_evidence(updated, profile, relevance)),
                       ("warnings", result_warnings(updated, profile, relevance))):
        result.pop(key, None)
        if value:
            result[key] = value
    closed = _with_wait(updated)
    closed["_held"] = held
    return closed


def _with_wait(task: Task) -> Task:
    """Next to the status, the evidence an approved task waits for, so task show and the export say it too."""
    task = task.copy()
    task.pop("waiting_for", None)
    waiting = task.get("result", {}).get("waiting_for", [])
    if waiting:
        task["waiting_for"] = [f"{item['title']} ({item['check']}) from {item['owner']}" for item in waiting]
    return task


def defer_evidence(task: Task, profile: Profile, deferrals: list[tuple[str, Task]], by: str,
                   relevance: dict | None = None) -> Task:
    """Hand named evidence that is still awaited to a follow-up task, recorded on behalf of its owner."""
    waiting = {item["check"]: item for item in waiting_evidence(task, profile, relevance)}
    entries = []
    for check_id, follow_up in deferrals:
        if check_id not in waiting:
            listed = ", ".join(waiting) or "none"
            raise OgkError("OGK-TASK-126", f"{check_id} is not a named evidence this task waits for. Awaited: {listed}.")
        if follow_up.get("follows", {}).get("task") != task["id"]:
            raise OgkError("OGK-TASK-127", f"Task {follow_up['id']} does not follow {task['id']}: open it with "
                             f'openguildkit task new "BRIEF" --follows {task["id"]}.')
        entries.append({"check": check_id, "task": follow_up["id"], "owner": waiting[check_id]["owner"],
                        "by": by, "at": timestamp()})
    result = {**task["result"], "deferred": [*task["result"].get("deferred", []), *entries]}
    result.pop("waiting_for", None)
    return _with_wait({**task, "result": result})


def complete_task(task: Task, profile: Profile, root: Path | None = None, relevance: dict | None = None,
                  by: str | None = None, *, changed: list[str] | None = None) -> Task:
    """Close the task: done when nothing is left open, done-with-reservations otherwise.

    Closing over a skipped or failed data protection, security or AI rule that concerns the task
    needs the person's name (the command line also asks for a terminal).
    """
    problems = (verification_blocker_problems(task, profile, root)
                + [f"Blocker {item['id']}: {expired_waiver_step(task, item)}" for item in expired_waivers(blocker_list(task))
                   if item.get("phase") != "verification"]
                + completion_problems(task, profile, relevance, changed=changed, root=root))
    from .criterion_proof import criterion_proofs, proof_problems

    problems += proof_problems(task, profile, root, relevance)
    if problems:
        raise OgkError("OGK-TASK-050", "The task cannot be declared done:\n- " + "\n- ".join(problems))
    groups = points_left_open(task, profile, relevance, root)
    sensitive = next((group for group in groups if group["group"] == SENSITIVE_GROUP), None)
    if sensitive and not (by or "").strip():
        raise OgkError("OGK-TASK-051",
            f"{plural(len(sensitive['points']), 'data protection, security or AI point')} "
            f"{'is' if len(sensitive['points']) == 1 else 'are'} skipped, failed or declared not "
            "applicable as a pack. A person "
            f"confirms closing over them: openguildkit task complete {task['id']} --by INITIALS, at a terminal."
        )
    result = {**task.get("result", {}),
              "closing": {"open_points": groups, "not_concerned": not_concerned(task, profile, relevance)}}
    if proofs := criterion_proofs(task, profile, root, relevance):
        result["criterion_proofs"] = proofs
    if by and by.strip():
        result["closing"]["by"] = by.strip()
    if not task["consultation"]["scope"].get("checks") and not is_decision_task(task):
        result["closing"]["verification"] = NO_COMMAND
    status = "done-with-reservations" if groups else "done"
    completed = clock.now()
    closed: Task = {**task, "status": status, "completed_at": completed.isoformat(timespec="seconds"), "result": result}
    # Keep the existing timestamp format for logs and sorted histories; budgets additionally use the fraction.
    closed.pop("completed_at_microsecond", None)
    if completed.microsecond:
        closed["completed_at_microsecond"] = completed.microsecond
    return _with_wait(closed)


SENSITIVE_GROUP = "Data protection, security or AI rules skipped, failed or declared not applicable as a pack"
# The other titles of the closing that other readers (the retrospective) tell apart.
NOT_RUN_GROUP = "Project checks that could not run in this environment"
OTHER_RULES_GROUP = "Other rules skipped or failed"
VERDICTS_GROUP = "Board verdicts at approval that asked for changes"
NO_COMMAND = ("No project check command ran for this task: the profile lists none (checks in "
              ".openguildkit/project.json), so nothing was run to verify the change.")


def _open_disagreements(task: Task) -> list[str]:
    """Each disagreement left open with its point and its two boards, then the decision the person takes."""
    deliberation = task.get("deliberation", {})
    objections = {item["id"]: item for item in deliberation.get("objections", [])}
    points = []
    for item_id in deliberation.get("open", []):
        objection = objections.get(item_id)
        points.append(f"{objection['from']} objects to {objection['to']}: {objection['point']}" if objection
                      else f"disagreement {item_id} was left open")
    if points and deliberation.get("decision_needed"):
        points.append(f"Decision needed: {deliberation['decision_needed']}")
    return points


def _blocks_not_lifted(task: Task) -> list[str]:
    """A board that said block, approved over blockers that were waived or left open rather than cleared."""
    points = []
    for entry in task.get("review", {}).get("boards", []):
        if entry.get("challenge", {}).get("verdict") != "block":
            continue
        open_ones = [item for item in blocker_list(task) if item["board"] == entry["id"]
                     and not (item["resolution"] and item["resolution"]["kind"] == "cleared")]
        details = "; ".join(
            f"blocker {item['id']} is waived until {item['resolution']['until']}, not cleared"
            if item["resolution"] else f"blocker {item['id']} is not cleared" for item in open_ones)
        if open_ones:
            points.append(f"{entry['id']} said block; {details}")
    return points


def points_left_open(task: Task, profile: Profile, relevance: dict | None = None, root: Path | None = None) -> list[dict]:
    """What a closed task leaves open, grouped by nature, most serious first; empty groups are left out. With the
    project root, evidence changed since it was accepted too."""
    checks = {check["id"]: check for check in asked_checks(task, profile, relevance)}
    reported = outcomes(task, profile, relevance)
    sensitive: list[str] = []
    other: list[str] = []
    for item in reported.values():
        check = checks.get(item["check"])
        if check is None or check["kind"] == "command" or item["status"] not in ("skipped", "failed"):
            continue
        detail = f": {item['reason']} ({item['owner']})" if item.get("reason") else ""
        line = f"{item['check']} is {item['status']}{detail}"
        area = sensitive_area(check.get("pack", ""))
        (sensitive if area else other).append(f"{line} [{area}]" if area else line)
    result = task.get("result", {})
    sweeping = {item.get("via_pack") for item in reported.values()}
    for item in result.get("packs", []):
        area = sensitive_area(item["pack"])
        if area and item["pack"] in sweeping:
            sensitive.append(f"pack {item['pack']} is declared not applicable as a whole: {item['reason']} "
                             f"({item['owner']}) [{area}]")
    groups = [
        (SENSITIVE_GROUP, sensitive),
        ("Board blocks not lifted", _blocks_not_lifted(task)),
        (delivered_review.FINDINGS_GROUP, delivered_review.open_points(task)),
        (CHANGED_EVIDENCE_GROUP, changed_evidence(task, root) if root is not None else []),
        (NOT_RUN_GROUP, [
            f"{item['check']} could not run: {item['reason']} (recorded by {item['owner']})"
            for item in result.get("checks", []) if item.get("cannot_run")]),
        ("Blockers waived rather than cleared", [
            f"blocker {item['id']} is waived until {item['resolution']['until']}"
            for item in blocker_list(task) if item["resolution"] and item["resolution"]["kind"] == "waived"]),
        ("Disagreements between boards left open", _open_disagreements(task)),
        ("Named evidence handed to a follow-up task", [
            f"{item['check']} is handed to task {item['task']}, provided by {item['owner']} (recorded by {item['by']})"
            for item in result.get("deferred", [])]),
        (OTHER_RULES_GROUP, other),
        ("Warnings on the result", list(result.get("warnings", []))),
    ]
    found = [{"group": title, "points": points} for title, points in groups if points]
    verdicts = [f"{entry['id']} said {entry['challenge']['verdict']}" for entry in task.get("review", {}).get("boards", [])
                if entry.get("challenge", {}).get("verdict") == "revise"]
    if found and verdicts:
        found.append({"group": VERDICTS_GROUP, "points": verdicts})
    return found


def record_deliberation(task: Task, payload: dict) -> Task:
    return {**task, "deliberation": validate_deliberation(task, payload)}


def record_decision(
    task: Task, approve: bool, by: str, reason: str, base_revision: dict | None = None, signature: dict | None = None,
    confirmed_removals: list[str] | None = None, separate: bool = False, signed_at: str | None = None,
    dated: bool = False, contract: dict | None = None,
) -> Task:
    """Record the person's decision. Approving needs their confirmation of each protected board removed. separate
    says that the profile separated the requester from the approver: the approval and its seal record it. signed_at,
    when the approver signed a payload that carries it, is recorded and sealed with the approval. dated has a local
    approval carry the time of its decision as signed_at, under its seal (the audit log, #454); a signed approval
    keeps the time its signer gave, or none: the signer signs before the decision is dated."""
    if task["status"] != "reviewed":
        decided = decided_message(task)
        if decided:
            raise OgkError("OGK-TASK-052", decided)
        raise TaskStateError("OGK-TASK-106", "Record the boards' review before deciding.")
    unconfirmed = [board for board in pending_removals(task) if board not in (confirmed_removals or [])]
    if approve and unconfirmed:
        raise OgkError("OGK-TASK-128",
            f"Approval cancelled: the removal of the {', '.join(unconfirmed)} board was not confirmed. Type its name "
            "at the approval prompt, or request changes and consult again with it."
        )
    open_blockers = unresolved_blockers(task)
    if approve and open_blockers:
        raise OgkError("OGK-TASK-053",
            f"Resolve each blocker before approving: {', '.join(open_blockers)}. Clear it with evidence "
            "(task clear), waive it if the project allows (task waive), or request changes."
        )
    if not by.strip() or not reason.strip():
        raise OgkError("OGK-TASK-129", "Supply the decision owner and a reason.")
    status = "approved" if approve else "changes-requested"
    # A person's decision is dated by the real clock, which its age is measured with (clock.py).
    at = clock.real_timestamp()
    decision: dict[str, object] = {"outcome": status, "by": by.strip(), "reason": reason.strip(), "at": at}
    if approve:
        if dated and signature is None and not signed_at:
            signed_at = signing_time_of(at)
        payload = decision_payload(task, by, reason, base_revision, separate=separate, signed_at=signed_at, policy=contract)
        decision.update(base_revision=base_revision, seal=seal(payload))
        if contract is not None:
            decision["policy"] = contract
        if separate:
            decision["separate_requester"] = True
        if signed_at:
            decision["signed_at"] = signed_at
        if signature is not None:
            decision.update(signer=signature["signer"], signature=signature["text"])
        if pending_removals(task):
            decision["confirmed_removals"] = pending_removals(task)
    return {**task, "status": status, "decision": decision}


def revoke_approval(task: Task, by: str, reason: str) -> Task:
    """Withdraw an approval: the task goes back to changes requested, and the approval goes to the rounds with who
    withdrew it, when and why. The person does it at their terminal, as they approved; the guard stops counting the
    task at once."""
    task_id, status = task["id"], task["status"]
    if status in DONE_STATUSES:
        raise OgkError("OGK-TASK-054", decided_message(task))
    if status != "approved":
        raise TaskStateError("OGK-TASK-107", "Only an approved task has an approval to withdraw.")
    if not by.strip() or not reason.strip():
        raise OgkError("OGK-TASK-130", "Name the person who withdraws the approval with --by and say why with --reason.")
    at = clock.real_timestamp()
    archived = {**archived_round(task), "revoked": {"by": by.strip(), "reason": reason.strip(), "at": at}}
    decision = {"outcome": "changes-requested", "by": by.strip(), "reason": f"Approval withdrawn: {reason.strip()}",
                "at": at, "withdraws": task["decision"]["at"]}
    result: Task = {**task, "status": "changes-requested", "decision": decision, "rounds": [*task["rounds"], archived]}
    for key in (resolution_field("verification"), "result", "waiting_for", "completed_at", "completed_at_microsecond"):
        as_dict(result).pop(key, None)
    return result


# The statuses whose intent can be revised: a closed or abandoned task keeps its record as history.
REVISABLE = ("draft", "consulting", "reviewed", "changes-requested", "approved")


def _renews(task: Task, impact: str) -> list[dict]:
    """What a revision of the intent marks to renew without erasing it: the approval given, and the boards' reviews or
    passes when it changed what they read."""
    renews = []
    if impact == "consultation":
        reviewed = [entry["id"] for entry in task.get("review", {}).get("boards", [])]
        passed = [board_id for board_id, item in task.get("passes", {}).get("boards", {}).items() if item.get("entry")]
        renews += [{"obligation": f"board:{board_id}"} for board_id in dict.fromkeys(reviewed or passed)]
    decision = task.get("decision") or {}
    if impact != "nothing" and task["status"] == "approved":
        renews.append({"obligation": "approval:person", "given_by": decision["by"], "on": decision["at"][:10]})
    return renews


def revise_task(task: Task, changes: dict, by: str, reason: str) -> Task:
    """The person's revision of the intent (task_intent.revised_intent), recorded in its history. An approval it
    alters goes to the rounds as a withdrawal, marked revised: the task waits for the person's decision again, or for
    a new consultation when the revision changed what the boards read. Nothing is erased."""
    if task["status"] not in REVISABLE:
        raise OgkError("OGK-CONTRACT-010", decided_message(task) or f"Task {task['id']} is closed ({task['status']}): "
                       f'its intent stays as it was approved. Open a follow-up task: openguildkit task new "BRIEF" '
                       f"--follows {task['id']}.")
    require_full_lane(task["id"], changes.get("invokes"), task.get("lane"))
    if not by.strip() or not reason.strip():
        raise OgkError("OGK-CONTRACT-012", "Name the person who revises the intent with --by and say why with --reason.")
    at = clock.real_timestamp()
    intent, goal, changed = revised_intent(task, changes, by.strip(), reason.strip(), at)
    impact = renewed_by(changed)
    renews = _renews(task, impact)
    if renews:
        intent["history"][-1]["replaced"]["renews"] = renews
    said = f"Intent revised (revision {intent['revision']}): {reason.strip()}"
    # The round keeps the approval with the brief it approved: the intent's history keeps the rest.
    withdrawn = task["status"] == "approved" and impact != "nothing"
    result: Task = {**(revoke_approval(task, by, said) if withdrawn else task), "schema_version": 2,
                    "brief": validate_brief(goal), "intent": intent}
    if withdrawn:
        result["rounds"][-1]["revised"] = {"revision": intent["revision"], "changed": changed}
        if impact == "approval":
            as_dict(result).pop("decision")
            result["status"] = "reviewed"
    elif task["status"] == "reviewed" and impact == "consultation":
        result["status"] = "changes-requested"
        result["decision"] = {"outcome": "changes-requested", "by": by.strip(), "reason": said, "at": at}
    return result


# The statuses a person may abandon a task from: before any approval, and after a change request (#618).
ABANDONABLE = ("draft", "consulting", "changes-requested")


def abandon_task(task: Task, by: str, reason: str) -> Task:
    """End a task that holds no approval: opened by mistake, or no longer wanted. The record stays, with who abandoned
    it, when, why and from which status; task list leaves it out and no command changes it again. The person does it at
    their terminal, as they withdraw an approval."""
    task_id, status = task["id"], task["status"]
    if status not in ABANDONABLE:
        refusals = {
            "reviewed": f"Task {task_id} is reviewed and waits for the person's decision: request changes first "
                        f"(openguildkit task decide {task_id} --request-changes --by INITIALS --reason TEXT), then "
                        "abandon it.",
            "approved": f"Task {task_id} is approved: an approval is not abandoned. The person withdraws it at their "
                        f"terminal first ({revoke_command(task_id)}), then abandons the task.",
        }
        raise OgkError("OGK-TASK-150", decided_message(task) if status == "abandoned" else refusals.get(status, (
            f"Task {task_id} is closed ({status}): a completed task keeps its record as history and is not abandoned.")))
    if not by.strip() or not reason.strip():
        raise OgkError("OGK-TASK-151", "Name the person who abandons the task with --by and say why with --reason.")
    abandoned = {"by": by.strip(), "reason": reason.strip(), "at": clock.real_timestamp(), "from": status}
    return {**task, "status": "abandoned", "abandoned": abandoned}


ACTIONS = ("public-research", "external-api", "send-message", "publish", "install-dependency", "other")
_TARGET = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}")


def record_authorization(task: Task, action: str, target: str, allow: bool, by: str, reason: str) -> Task:
    """Record a person's decision on an external action outside the authorized scope."""
    if action not in ACTIONS:
        raise OgkError("OGK-TASK-131", f"Choose the action from {', '.join(ACTIONS)}.")
    if not _TARGET.fullmatch(target) or "?" in target or "@" in target:
        raise OgkError("OGK-TASK-055", "Name the target as a host or tool name, without a query, an address or private details.")
    if not by.strip() or not reason.strip():
        raise OgkError("OGK-TASK-132", "Supply the decision owner and a reason.")
    entry = {
        "action": action, "target": target, "decision": "allow" if allow else "deny",
        "by": by.strip(), "reason": reason.strip(), "at": clock.real_timestamp(),
    }
    return {**task, "authorizations": [*task.get("authorizations", []), entry]}
