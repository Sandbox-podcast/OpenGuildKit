"""The time and budget of a task as task progress shows them, from what task observe and task stop record (#627).

task observe keeps what a host, a pilot or a person reports (a deadline, tokens used, a token limit, a budget status),
each value with its source and time; task stop keeps why work stops before the task's end, what is verified and what
remains. OpenGuildKit sets no limit of its own: a value nobody reported is null with a null source, never 0 or
unlimited. The task's start is its created_at, on the record clock that dates the passes.

Entry: run_observe, run_stop, budget_view, budget_lines, stop_line, observe_options, stop_options, budget_option
Tests: tests/test_tasks_budget.py
"""

import sys
from datetime import UTC, datetime

from . import clock
from .decisions import git_revision
from .errors import OgkError
from .records import Task
from .sensitive import redact_credentials
from .storage import project_lock
from .task_files import read_task, task_path
from .tasks import write_task
from .tasks_command import TaskCommand
from .tasks_record import BUDGET_SOURCES, BUDGET_STATUSES, STOP_CAUSES, timestamp

# What a value nobody reported reads as: distinct from 0 tokens and from no limit at all.
UNKNOWN = {"value": None, "source": None}
CLOSED = ("done", "done-with-reservations")


def observe_options(parser) -> None:
    parser.add_argument("--source", choices=BUDGET_SOURCES, required=True,
                        help="Who reports the values: the agent's host, the pilot that runs it, or a person.")
    parser.add_argument("--deadline", metavar="TIME",
                        help="When the work must end, with its time zone, as in 2026-12-10T18:00:00Z.")
    parser.add_argument("--tokens-used", type=int, metavar="N", help="Tokens used, as the host counts them.")
    parser.add_argument("--token-limit", type=int, metavar="N", help="Tokens allowed, as the host counts them.")
    parser.add_argument("--budget-status", choices=BUDGET_STATUSES, help="The state of the budget the host reports.")


def stop_options(parser) -> None:
    parser.add_argument("--cause", choices=STOP_CAUSES, required=True,
                        help="budget-exhausted (a reported limit is reached), human-wait (the person must act), "
                             "early-stop (any other stop before the end) or tool-failure (a tool the work needs "
                             "fails).")
    parser.add_argument("--verified", required=True,
                        help="What is done and how it was checked: the test, the command or the commit.")
    parser.add_argument("--remaining", required=True, help="What is left to do.")


def budget_option(parser) -> None:
    parser.add_argument("--budget", action="store_true",
                        help="Print only the time and budget: elapsed, deadline, tokens and stops; with --json, as "
                             "JSON.")


def parsed_moment(text: object) -> datetime | None:
    """A time with its zone, or None: a time without a zone cannot be compared with another."""
    try:
        moment = datetime.fromisoformat(text) if isinstance(text, str) else None
    except ValueError:
        return None
    return moment if moment is not None and moment.tzinfo is not None else None


def _span(seconds: int) -> str:
    """A duration as task progress writes it: 12 min, 2 h 05 min, 3 d 04 h 00 min."""
    minutes = seconds // 60
    if minutes < 1:
        return "less than a minute"
    if minutes < 60:
        return f"{minutes} min"
    hours = f"{minutes // 60 % 24:02d} h {minutes % 60:02d} min"
    return f"{minutes // 1440} d {hours}" if minutes >= 1440 else hours.lstrip("0")


def _budget_field(task: Task, name: str) -> dict:
    stored = task.get("budget", {}).get(name)
    return dict(stored) if stored else dict(UNKNOWN)


def _remaining_seconds(end: datetime, now: datetime) -> int:
    """Keep whole seconds for display, but never report zero while time remains."""
    seconds = int((end - now).total_seconds())
    return max(1, seconds) if end > now else seconds


def _completion_moment(task: Task) -> datetime | None:
    moment = parsed_moment(task.get("completed_at"))
    fraction = task.get("completed_at_microsecond")
    if moment is not None and type(fraction) is int and 0 < fraction < 1_000_000:
        return moment.replace(microsecond=fraction)
    # Older records only saved a whole second; their missing fraction cannot be reconstructed.
    return moment


def budget_view(task: Task) -> dict:
    """What task progress --budget --json prints: each value with its source, null when nobody reported it."""
    now = _completion_moment(task) if task["status"] in CLOSED else clock.now()
    started = parsed_moment(task.get("created_at"))
    deadline = _budget_field(task, "deadline")
    end = parsed_moment(deadline["value"])
    view: dict = {
        "task": task["id"], "status": task["status"],
        "started_at": {"value": task["created_at"], "source": "task"} if started else dict(UNKNOWN),
        "elapsed_seconds": {"value": max(0, int((now - started).total_seconds())), "source": "task"}
        if started and now else dict(UNKNOWN),
        "deadline": deadline,
        "remaining_seconds": {"value": _remaining_seconds(end, now), "source": deadline["source"]} if end and now
        else dict(UNKNOWN),
        "tokens_used": _budget_field(task, "tokens_used"),
        "token_limit": _budget_field(task, "token_limit"),
        "budget_status": _budget_field(task, "status"),
        "stops": list(task.get("stops", [])),
    }
    view["limit_reached"] = _limits_reached(view)
    return view


def _limits_reached(view: dict) -> list[str]:
    """The reported limits the task has reached: a deadline passed, the tokens used at the limit, a spent budget."""
    used, limit = view["tokens_used"]["value"], view["token_limit"]["value"]
    reached = {"deadline": view["remaining_seconds"]["value"] is not None and view["remaining_seconds"]["value"] <= 0,
               "token_limit": used is not None and limit is not None and used >= limit,
               "budget_status": view["budget_status"]["value"] == "exhausted"}
    return [name for name, yes in reached.items() if yes]


def _seconds_since(moment: datetime) -> int:
    return max(0, int((clock.now() - moment).total_seconds()))


def _reported(field: dict) -> str:
    """Who reported a value and how long ago, as in (host, reported 12 min ago)."""
    at = parsed_moment(field.get("at"))
    when = f", reported {_span(_seconds_since(at))} ago" if at else ""
    return f"({field['source']}{when})"


def _value_part(field: dict, label: str) -> str:
    return f"{label} unknown" if field["value"] is None else f"{label} {field['value']} {_reported(field)}"


def budget_lines(view: dict) -> list[str]:
    """The text of task progress before the passes: elapsed time, deadline, tokens, a reached limit, the last stop."""
    elapsed, remaining = view["elapsed_seconds"]["value"], view["remaining_seconds"]["value"]
    deadline = view["deadline"]
    lines = [f"Elapsed: {_span(elapsed)} since the task started at {view['started_at']['value']} (task record)."
             if elapsed is not None else "Elapsed: unknown, the task record has no start time it can read."]
    if view["status"] in CLOSED and elapsed is None and view["started_at"]["value"] is not None:
        lines[0] = "Elapsed: unknown, the task record has no completion time it can read."
    if remaining is None and deadline["value"] is not None:
        lines.append(f"Deadline: {deadline['value']}, " + ("time remaining at completion unknown"
                     if view["status"] in CLOSED else "the reported time could not be read") + ".")
    elif remaining is None:
        lines.append("Deadline: unknown, no host, pilot or person reported one.")
    else:
        left = f"{_span(remaining)} left" if remaining > 0 else f"passed {_span(-remaining)} ago"
        lines.append(f"Deadline: {deadline['value']}, {left} {_reported(deadline)}.")
    lines.append(f"Tokens: {_value_part(view['tokens_used'], 'used')}, {_value_part(view['token_limit'], 'limit')}, "
                 f"{_value_part(view['budget_status'], 'budget status')}.")
    if view["limit_reached"]:
        lines.append(_limit_line(view))
    if view["stops"]:
        lines.append(stop_line(view["stops"], view["status"]))
    return lines


def _limit_line(view: dict) -> str:
    """What to do at a reached limit: record the stop, or, when a stop already recorded it and nothing was reported
    since, report the budget the work has now."""
    reached, task_id = ", ".join(view["limit_reached"]), view["task"]
    if view["status"] in CLOSED:
        return f"Limit reached at completion ({reached})."
    last = view["stops"][-1] if view["stops"] else {}
    reported = [moment for name in ("deadline", "tokens_used", "token_limit", "budget_status")
                if (moment := parsed_moment(view[name].get("at")))]
    stopped = parsed_moment(last.get("at")) if last.get("cause") == "budget-exhausted" else None
    if stopped and all(moment <= stopped for moment in reported):
        return (f"Limit reached ({reached}) before the last stop: report the deadline or the budget the work has now "
                f"with openguildkit task observe {task_id} --source SOURCE, or stop again.")
    return (f"Limit reached ({reached}): record what is verified and what remains with openguildkit task stop "
            f"{task_id} --cause budget-exhausted --verified TEXT --remaining TEXT.")


def _sentence_end(text: str) -> str:
    return text if text.endswith((".", "!", "?")) else f"{text}."


def stop_line(stops: list[dict], status: str) -> str:
    """The last stop in one line: its cause, its age, the status and commit it was recorded at, and what remained."""
    last = stops[-1]
    at = parsed_moment(last.get("at"))
    age = f" {_span(_seconds_since(at))} ago" if at else ""
    revision = last.get("revision")
    commit = f", commit {revision['commit'][:12]}{' with uncommitted changes' if revision['dirty'] else ''}" \
        if revision else ""
    now = f" (now {status})" if status != last["status"] else ""
    return (f"Last stop ({len(stops)} recorded): {last['cause']}{age}, at status {last['status']}{now}{commit}. "
            f"Verified: {_sentence_end(last['verified'])} Remaining: {_sentence_end(last['remaining'])}")


def _deadline_value(text: str) -> str:
    moment = parsed_moment(text.strip())
    if moment is None:
        raise OgkError("OGK-BUDGET-002", f"--deadline {text}: write a date and time with its time zone, as in "
                                         "2026-12-10T18:00:00Z or 2026-12-10T19:00:00+01:00.")
    return moment.astimezone(UTC).isoformat()


def _observed_values(args) -> dict:
    """The values an observation reports, by field of the record; the ones it leaves out stay as they were."""
    values = {"deadline": None if args.deadline is None else _deadline_value(args.deadline),
              "tokens_used": args.tokens_used, "token_limit": args.token_limit, "status": args.budget_status}
    values = {name: value for name, value in values.items() if value is not None}
    if not values:
        raise OgkError("OGK-BUDGET-001", "Give at least one value to record: --deadline, --tokens-used, --token-limit "
                                         "or --budget-status.")
    if values.get("tokens_used", 0) < 0 or values.get("token_limit", 1) < 1:
        raise OgkError("OGK-BUDGET-003", "--tokens-used is a whole number of tokens from 0, and --token-limit from 1: "
                                         "leave out a value the host does not report rather than write 0.")
    return values


def run_observe(command: TaskCommand) -> None:
    """Save what a host, a pilot or a person reports of the task's time and budget, each value with its source; a
    later report of a value replaces it. The task's status stays."""
    args, state = command.args, command.state
    values = _observed_values(args)
    with project_lock(state):
        task = read_task(state, args.id)
        at = timestamp()
        task["budget"] = {**task.get("budget", {}),
                          **{name: {"value": value, "source": args.source, "at": at} for name, value in values.items()}}
        write_task(task_path(state, args.id), task)
    print(f"Recorded on {args.id} from the {args.source}: {', '.join(name.replace('_', ' ') for name in values)}.")
    print("\n".join(budget_lines(budget_view(task))))


def run_stop(command: TaskCommand) -> None:
    """Save why work on the task stops before its end, what is verified and what remains, with the status and the
    commit it stops at. The task's status stays: a stop decides nothing in the person's place."""
    args, state = command.args, command.state
    verified, remaining = (redact_credentials(" ".join(text.split())) for text in (args.verified, args.remaining))
    if not verified or not remaining:
        raise OgkError("OGK-BUDGET-004", "Say what is verified with --verified and what remains with --remaining.")
    revision = git_revision(command.root)
    with project_lock(state):
        task = read_task(state, args.id)
        if task["status"] in CLOSED:
            raise OgkError("OGK-BUDGET-005", f"Task {args.id} is {task['status']}: no work on it is left to stop.")
        if args.cause == "budget-exhausted" and not budget_view(task)["limit_reached"]:
            raise OgkError("OGK-BUDGET-006", f"No reported limit is reached on {args.id}: record what the host or the "
                                             f"pilot reports first (openguildkit task observe {args.id} --source host "
                                             "--budget-status exhausted), or give the cause that applies: human-wait, "
                                             "early-stop or tool-failure.")
        stop = {"cause": args.cause, "verified": verified, "remaining": remaining, "status": task["status"],
                "at": timestamp(), **({"revision": revision} if revision else {})}
        task["stops"] = [*task.get("stops", []), stop]
        write_task(task_path(state, args.id), task)
    print(f"Stop recorded on {args.id}: {args.cause}, at status {task['status']}.")
    if args.cause == "tool-failure":
        print(f"Name the tool too: openguildkit task report-environment {args.id} --phase PHASE --kind KIND --cause "
              "TEXT.", file=sys.stderr)
    print(f"On resuming, openguildkit task progress {args.id} shows this stop with the time and budget left.",
          file=sys.stderr)
