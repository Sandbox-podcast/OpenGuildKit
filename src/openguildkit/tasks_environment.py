"""Record the environment problems an agent encounters outside a board pass.

Entry: run_report_environment, fleet_incidents
Tests: tests/test_environment_problems.py
"""

from collections.abc import Iterable
from pathlib import Path

from .errors import OgkError
from .records import Task
from .sensitive import redact_credentials
from .shell import shell_word
from .storage import project_lock
from .task_files import read_task, task_path
from .tasks import write_task
from .tasks_command import TaskCommand
from .tasks_record import ENVIRONMENT_KINDS, ENVIRONMENT_PHASES, timestamp


def report_options(parser) -> None:
    parser.add_argument("--phase", choices=ENVIRONMENT_PHASES, required=True, help="Phase when the agent saw the problem.")
    parser.add_argument("--kind", choices=ENVIRONMENT_KINDS, required=True, help="What failed in the environment.")
    parser.add_argument("--cause", required=True, help="One sentence about the cause, without secrets or a raw log.")


def run_report_environment(command: TaskCommand) -> None:
    """Save a diagnostic on the task. This action records what happened and leaves the task status alone."""
    args, state = command.args, command.state
    cause = redact_credentials(" ".join(args.cause.split()))
    if not cause:
        raise OgkError("OGK-ENVIRONMENT-001", "Give a short cause for the environment problem.")
    with project_lock(state):
        task = read_task(state, args.id)
        incident = {"phase": args.phase, "kind": args.kind, "cause": cause, "status": task["status"]}
        reports = task.get("environment_problems", [])
        if not reports or any(reports[-1].get(key) != value for key, value in incident.items()):
            task["environment_problems"] = [*reports, {**incident, "at": timestamp()}]
            write_task(task_path(state, args.id), task)
    print(f"Environment problem recorded on {args.id}: {args.phase}, {args.kind}.")


def fleet_incidents(tasks: Iterable[Task], root: Path) -> list[dict]:
    """Project inventory shows the affected task and recorded conditions. The cause stays in the task record."""
    incidents = [
        {"task": task["id"], "current_status": task["status"],
         **{key: entry[key] for key in ("phase", "kind", "at", "status")},
         "diagnostic": f"openguildkit --project {shell_word(root.as_posix())} task show {task['id']} --full"}
        for task in tasks for entry in task.get("environment_problems", [])
    ]
    return sorted(incidents, key=lambda row: (row["at"], row["task"]), reverse=True)
