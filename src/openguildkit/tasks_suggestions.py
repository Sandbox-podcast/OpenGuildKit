"""The boards the agent suggests at the routing, each with its reason, and the person's answer to each (#637).

A suggestion names one board the routing did not select, or two boards that read the same files (BOARD+BOARD), one
of them at least outside the selection. It never changes the selection: the person adds the board with --add, as for
any change of the boards, or dismisses it. It is kept in the task under board_suggestions, outside the approval's
seal, and reads as added once every board it names is in the selection, as pending until then, or as dismissed.

Entry: board_change_options, suggestion_options, record_suggestion, suggestions_view, suggestion_lines, pending_line
Tests: tests/test_tasks_suggestions.py
"""

from collections.abc import Iterable

from .errors import OgkError
from .records import Part, Task
from .sensitive import redact_credentials
from .storage import project_lock
from .task_files import read_task, task_path
from .tasks import write_task
from .tasks_command import TaskCommand
from .tasks_record import timestamp

# The statuses in which the boards can still change: an approved or closed task keeps the boards it was approved with.
OPEN_ROUTING = ("draft", "consulting", "reviewed", "changes-requested")


def board_change_options(command) -> None:
    command.add_argument("--add", action="append", default=[], metavar="BOARD", help="Add a board to the consultation.")
    command.add_argument("--remove", action="append", default=[], metavar="BOARD", help="Remove a proposed board.")
    command.add_argument("--reason", help="Why the boards were added or removed.")
    command.add_argument("--delegate", action="append", default=[], metavar="BOARD=NAME",
                         help="Name the person who reviews a required board the project has not enabled.")


def suggestion_options(command) -> None:
    given = command.add_mutually_exclusive_group()
    given.add_argument("--suggest", metavar="BOARD[+BOARD]",
                       help="Record, with --reason, a board the routing did not select, or two boards that read the "
                            "same files; it changes no board: only the person adds it with --add.")
    given.add_argument("--dismiss", metavar="BOARD[+BOARD]",
                       help="Dismiss a pending suggestion, with --reason (the person's decision).")


def selection_in_force(task: Task, preview: Iterable[str] = ()) -> list[str]:
    """The boards a suggestion is compared with: the consultation's once there is one, the previewed routing before."""
    return list(task["consultation"]["boards"]) if "consultation" in task else list(preview)


def _route_command(task: Task) -> str:
    """The task route command that lists the suggestions: a task consulted has its answers, a draft needs them."""
    return f"openguildkit task route {task['id']}{'' if 'answers' in task else ' --answers FILE'}"


def _named_boards(value: str, enabled: set[str]) -> list[str]:
    boards = [part.strip() for part in value.split("+")]
    if len(boards) > 2 or "" in boards or len(set(boards)) != len(boards):
        raise OgkError("OGK-ROUTE-011", f"{value!r}: name one board, or two boards that read the same files joined by +, "
                                        "such as security+backend.")
    unknown = [board_id for board_id in boards if board_id not in enabled]
    if unknown:
        raise OgkError("OGK-ROUTE-012", f"Board {unknown[0]!r} is not enabled for this project: openguildkit brains lists "
                                        "the boards, and a person enables one in the profile.")
    return boards


def _state(item: Part, selection: Iterable[str]) -> str:
    if "dismissed" in item:
        return "dismissed"
    return "added" if set(item["boards"]) <= set(selection) else "pending"


def _new_suggestion(task: Task, boards: list[str], reason: str, selection: list[str]) -> Part:
    if not [board_id for board_id in boards if board_id not in selection]:
        raise OgkError("OGK-ROUTE-013", f"Board {boards[0]} is already selected for this task: nothing to suggest."
                       if len(boards) == 1 else
                       f"{boards[0]} and {boards[1]} both review this task already: to read the files they share once, "
                       f"run their passes in one sequence with openguildkit task pass {task['id']} BOARD --mode "
                       "sequential, which needs no one's decision.")
    if any(set(item["boards"]) == set(boards) and _state(item, selection) == "pending"
           for item in task.get("board_suggestions", [])):
        raise OgkError("OGK-ROUTE-014", f"{'+'.join(boards)} is already suggested and waits for the person: "
                                        f"{_route_command(task)} lists it.")
    return {"boards": boards, "reason": reason, "at": timestamp()}


def _dismissal(task: Task, boards: list[str], reason: str, selection: list[str]) -> list[Part]:
    items = [dict(item) for item in task.get("board_suggestions", [])]
    for item in items:
        if set(item["boards"]) == set(boards) and _state(item, selection) == "pending":
            item["dismissed"] = {"reason": reason, "at": timestamp()}
            return items
    pending = ", ".join("+".join(item["boards"]) for item in items if _state(item, selection) == "pending")
    raise OgkError("OGK-ROUTE-015", f"No pending suggestion names {'+'.join(boards)}. Pending: {pending or 'none'}.")


def record_suggestion(command: TaskCommand, preview: Iterable[str]) -> Task:
    """Record the agent's suggestion, or the person's dismissal of one, under the project lock; returns the task
    written. preview is the routing task route shows, the selection of a task not consulted yet."""
    args, state = command.args, command.state
    if args.add or args.remove or args.delegate:
        raise OgkError("OGK-ROUTE-008", "A suggestion and a change of the boards go in separate commands: the agent "
                                        "suggests with --suggest, the person adds with --add or dismisses with --dismiss.")
    reason = redact_credentials(" ".join((args.reason or "").split()))
    if not reason:
        raise OgkError("OGK-ROUTE-009", f"Give the --reason of the {'suggestion' if args.suggest else 'dismissal'}: "
                                        "the person reads it before deciding.")
    enabled = set(command.profile.get("boards") or command.catalog["boards"])
    boards = _named_boards(args.suggest or args.dismiss, enabled)
    with project_lock(state):
        task = read_task(state, args.id)
        if task["status"] not in OPEN_ROUTING:
            raise OgkError("OGK-ROUTE-010", f"Task {args.id} is {task['status']}: its boards no longer change. A board "
                                            "it needs goes to a follow-up task: openguildkit task new \"BRIEF\" "
                                            f"--follows {args.id}.")
        selection = selection_in_force(task, preview)
        if args.suggest:
            items = [*task.get("board_suggestions", []), _new_suggestion(task, boards, reason, selection)]
        else:
            items = _dismissal(task, boards, reason, selection)
        task["board_suggestions"] = items
        write_task(task_path(state, args.id), task)
    return task


def suggestions_view(task: Task, preview: Iterable[str] = ()) -> list[dict]:
    """Each suggestion with its state, and the boards the person would add to accept a pending one."""
    selection = selection_in_force(task, preview)
    view = []
    for item in task.get("board_suggestions", []):
        state = _state(item, selection)
        entry = {**item, "state": state}
        if state == "pending":
            entry["to_add"] = [board_id for board_id in item["boards"] if board_id not in selection]
        view.append(entry)
    return view


def suggestion_lines(task: Task, preview: Iterable[str] = ()) -> list[str]:
    """What task route prints of the suggestions: each with its reason and state, and how the person decides."""
    view = suggestions_view(task, preview)
    if not view:
        return []
    lines = ["Boards suggested by the agent; a suggestion changes no board, only the person adds or dismisses it:"]
    for entry in view:
        label = "+".join(entry["boards"])
        shared = ", two boards that read the same files" if len(entry["boards"]) == 2 else ""
        state = f"dismissed ({entry['dismissed']['reason']})" if entry["state"] == "dismissed" else entry["state"]
        add = f" Add: {' '.join(f'--add {board_id}' for board_id in entry.get('to_add', []))} --reason TEXT." \
            if entry["state"] == "pending" else ""
        lines.append(f"  {label}{shared}, {state}: {entry['reason']}{add}")
    if any(entry["state"] == "pending" for entry in view):
        lines.append(f"  Dismiss: {_route_command(task)} --dismiss BOARD --reason TEXT.")
    return lines


def pending_line(task: Task) -> str | None:
    """One line for task show and task progress when suggestions wait for the person, None otherwise."""
    pending = [entry for entry in suggestions_view(task) if entry["state"] == "pending"]
    if not pending:
        return None
    return (f"Suggested boards waiting for the person: {', '.join('+'.join(entry['boards']) for entry in pending)} "
            f"({_route_command(task)} gives the reasons).")
