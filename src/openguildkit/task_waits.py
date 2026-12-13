"""Sort a repository's open tasks by what holds them, a person, the environment, a check or a budget, with what each
run measured and the source of each measure; the team inventory of `projects --team-profile` reads it (#629).

A measure no source gives stays unknown, a null value with a null source, never 0: the tokens, the cost and the budget
come from the host's observations (#627), the interventions of a person outside the acts only a person makes from a
measured session (scripts/agent_cost.py --task, #599).

Entry: task_waits
Tests: tests/test_team_inventory.py
"""

from collections.abc import Iterable
from datetime import datetime

from . import clock
from .records import Task
from .tasks_blockers import unresolved_blockers
from .tasks_budget import budget_view, parsed_moment

CLOSED = frozenset({"done", "done-with-reservations", "abandoned"})


def _unknown() -> dict:
    return {"value": None, "source": None}


def _failed_checks(task: Task) -> list[str]:
    """The checks the recorded result names as failed: the outcome of the checks, not of the environment."""
    checks = task.get("result", {}).get("checks", [])
    return [item["check"] for item in checks if isinstance(item, dict) and item.get("status") == "failed"]


def _person_step(task: Task) -> str | None:
    """What a person does next for the task to move on (decide, clear its blockers, close it), or None when the next
    act is the agent's."""
    if task["status"] == "reviewed":
        return "blockers" if unresolved_blockers(task) else "decision"
    if task["status"] == "approved" and task.get("result") and not _failed_checks(task):
        return "closing"
    return None


def _elapsed(task: Task) -> dict:
    """The time from the task's creation to its closing, or to now while it is open, read from its record."""
    try:
        start = datetime.fromisoformat(task["created_at"])
        end = datetime.fromisoformat(task["completed_at"]) if task.get("completed_at") else clock.now()
        seconds = int((end - start).total_seconds())
    except (TypeError, ValueError):  # A time without a zone or that cannot be read gives no measure.
        return _unknown()
    source = ("task record: created_at to completed_at" if task.get("completed_at")
              else "task record: created_at to the time of this reading")
    return {"value": max(0, seconds), "source": source}


def _budget_wait(view: dict) -> list[str]:
    reached = view["limit_reached"]
    last = view["stops"][-1] if view["stops"] else {}
    if reached or last.get("cause") != "budget-exhausted":
        return reached
    fields = ("deadline", "tokens_used", "token_limit", "budget_status")
    stopped_at = parsed_moment(last.get("at"))
    resumed = stopped_at is not None and any(
        observed_at >= stopped_at for field in fields
        if (observed_at := parsed_moment(view[field].get("at"))) is not None
    )
    return [] if resumed else ["budget-exhausted"]


def task_waits(tasks: Iterable[Task]) -> dict:
    """The open tasks waiting for a person, held by the environment or by a failed check, the budget stops, and the
    measures of each open task with their source."""
    open_tasks = [task for task in tasks if task["status"] not in CLOSED]
    human = [{"task": task["id"], "status": task["status"], "for": step}
             for task in open_tasks if (step := _person_step(task))]
    environment = [{"task": task["id"], "status": task["status"],
                    **{key: task["environment_problems"][-1][key] for key in ("phase", "kind", "at")}}
                   for task in open_tasks if task.get("environment_problems")]
    checks = [{"task": task["id"], "status": task["status"], "failed": failed}
              for task in open_tasks if (failed := _failed_checks(task))]
    views = [budget_view(task) for task in open_tasks]
    measures = [{"task": task["id"], "elapsed_seconds": _elapsed(task),
                 "tokens": {key: view["tokens_used"][key] for key in ("value", "source")}, "cost_usd": _unknown(),
                 "human_interventions": _unknown()} for task, view in zip(open_tasks, views, strict=True)]
    blocked = [{"task": view["task"], "limits": limits} for view in views if (limits := _budget_wait(view))]
    # Report known stops, but "none" needs a usable budget observation for every open task.
    known = bool(views) and all(
        view["budget_status"]["value"] is not None or view["remaining_seconds"]["value"] is not None
        or (view["tokens_used"]["value"] is not None and view["token_limit"]["value"] is not None)
        for view in views
    )
    budget = {"value": blocked, "source": "task budget records"} if blocked or known else _unknown()
    return {"human": human, "environment": environment, "checks": checks, "budget": budget, "measures": measures}
