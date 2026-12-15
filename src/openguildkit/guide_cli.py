"""Read the next OpenGuildKit step without creating work or deciding anything (#779).

Entry: run
Tests: tests/test_guide_cli.py
"""

from . import short_lane
from .approval_check import DONE_STATUSES, approval_problem
from .command import Command
from .guard_export import record_of_another_task
from .project_rules import Fingerprints
from .storage import print_json
from .task_files import read_task
from .tasks import list_tasks, status_of, waiting_for
from .tasks_approval import stale_review_message
from .tasks_status import next_step
from .workflow import is_decision_task


def _guide_action(actor: str, reason: str, *argv: str) -> dict:
    return {"actor": actor, "reason": reason, "argv": list(argv)}


def _task_guide(command: Command) -> dict:
    task_id = command.args.id
    task = read_task(command.state, task_id)
    status = task["status"]
    problem = approval_problem(task, command.profile, command.catalog, command.root)
    decision = task.get("decision") or {}
    base = decision.get("base_revision")
    approved_revision = base.get("commit") if isinstance(base, dict) else None
    delivery_revision = (task.get("result") or {}).get("revision")
    waits = waiting_for(task, {name: status_of(command.state, name) for name in task.get("after", [])})
    recorded = {"id": task_id, "status": status, "approval_revision": approved_revision,
                "delivery_revision": delivery_revision, "approval_problem": problem, "waiting_for": waits}
    # These are reading suggestions only. In particular, never infer authority to call task decide or task verify.
    if problem and problem["severity"] == "error":
        action = _guide_action("person", problem["message"], "task", "show", task_id)
    elif status in DONE_STATUSES:
        action = _guide_action("reader", "This is a past delivery. Read its closing, including any reservations.",
                         "task", "show", task_id, "--closing")
    elif status == "abandoned":
        action = _guide_action("reader", "This task was abandoned; there is no work to resume.", "task", "show", task_id)
    elif record_of_another_task(command.state, task):
        action = _guide_action("person", "An exported decision uses this ID for another task. Resolve the ID clash first.",
                         "task", "list", "--decisions")
    elif waits:
        action = _guide_action("person", "This task waits for another task. Check the dependencies before proceeding.",
                         "task", "show", task_id)
    elif status == "reviewed" and not Fingerprints(command.profile, command.catalog).holds(task.get("profile_fingerprint")):
        action = _guide_action("person", stale_review_message(task_id), "task", "show", task_id)
    elif status == "reviewed":
        action = _guide_action("person", next_step(task, command.profile) + " No approval has been recorded.",
                         "task", "challenge", task_id)
    elif status == "consulting":
        action = _guide_action("guide", next_step(task, command.profile), "task", "progress", task_id)
    elif status == "changes-requested":
        action = _guide_action("guide", "Read the requested changes and agree the scope again.", "task", "show", task_id)
    elif status == "approved":
        if is_decision_task(task):
            action = _guide_action("guide", "This is a decision, not an instruction to edit files.", "task", "handoff", task_id)
        elif task.get("result"):
            action = _guide_action("guide", "Inspect the recorded checks and what remains; reported is not the same as verified.",
                             "task", "checks", task_id)
        else:
            action = _guide_action("guide", "Read the approved handoff before proposing or implementing any change.",
                             "task", "handoff", task_id)
    elif short_lane.is_light(task):
        action = _guide_action("guide", next_step(task, command.profile), "task", "show", task_id)
    else:
        action = _guide_action("guide", next_step(task, command.profile), "task", "questions", task_id)
    return {"status": status, "task": recorded, "next": action}


def _project_guide(command: Command) -> dict:
    if not (command.state / "project.json").is_file():
        return {"status": "setup", "next": _guide_action(
            "person", "No configured project in this folder. Review setup without applying it. Setup does not attest a host.",
            "onboarding", "--json")}
    rows = list_tasks(command.state, skip=(*DONE_STATUSES, "abandoned"), indexed=False)
    overview = [{"id": row["id"], "status": row["status"]} for row in rows[:12]]
    return {"status": "select-task" if rows else "no-active-task", "task_count": len(rows), "tasks": overview,
            "next": (_guide_action("person", "These are recorded statuses. Choose a task with openguildkit guide TASK to re-check it.", "task", "list")
                     if rows else _guide_action("person", "No active local task. Describe the request before opening one.",
                                           "task", "list"))}


def run(command: Command) -> None:
    result = {"role": "guide-master", "read_only": True,
              **(_task_guide(command) if command.args.id is not None else _project_guide(command))}
    if command.args.json:
        print_json(result)
        return
    print(f"Guide Master · {result['status']}")
    if task := result.get("task"):
        print(f"Task: {task['id']}")
        if task["approval_revision"]:
            print(f"Recorded approval revision: {task['approval_revision']}")
        if task["waiting_for"]:
            print("Waiting for: " + ", ".join(item["task"] for item in task["waiting_for"]))
        if task["approval_problem"] and task["approval_problem"]["severity"] == "note":
            print(task["approval_problem"]["message"])
        if task["delivery_revision"]:
            print(f"Recorded delivery revision (not re-checked): {task['delivery_revision']}")
    for row in result.get("tasks", []):
        print(f"- {row['id']} [{row['status']}]")
    action = result["next"]
    print(f"Next ({action['actor']}): {action['reason']}")
    print("Inspect from the project root: openguildkit " + " ".join(action["argv"]))
    print("The guide did not execute the suggested action, change anything, approve anything or run checks.")
