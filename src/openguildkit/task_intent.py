"""The intent of a task, which a person or the agent proposes: its goal (the brief), why, the acceptance criteria with the
IDs the CLI gives and never gives again, the proposed scope and the onboarding decisions it invokes.

A task of schema_version 1, written before the intent, is read as an intent whose goal is its brief, with no criterion,
scope or decision invoked, and is never rewritten for it. Once the consultation has started, only the person changes
the intent (task revise, at their terminal); each revision keeps the intent it replaces in the history.

Entry: INVOCABLE, new_intent, intent_of, revised_intent, renewed_by, consultation_change, invoked_boards,
add_invoked_boards, unanswered, criterion_ids, criteria_problems, plan_proofs, require_planned_checks
Tests: tests/test_task_intent.py
"""

import re
from typing import cast

from .decisions import sealed_intent
from .errors import OgkError
from .records import Catalog, Profile, Task

SCHEMA_VERSION = 2
# The onboarding decisions an intent can invoke: the profile field that answers it and the value of profile set.
INVOCABLE = {"q:personal_data": ("personal_data", "personal-data"),
             "q:people_decisions": ("people_decisions", "people-decisions")}
MAX_CRITERIA, MAX_SCOPE, MAX_TEXT = 20, 50, 500
# What the boards read of the intent: a revision of one of these renews their review, not only the approval.
CONSULTATION_FIELDS = ("goal", "scope", "invokes")
INVOKED = "Invoked by the task intent"


def _intent_text(value: object, label: str) -> str:
    """One line of text, without a credential (sensitive.redact_credentials)."""
    if not isinstance(value, str) or not value.strip():
        raise OgkError("OGK-CONTRACT-001", f"{label} is empty: write it as one line of text.")
    if "\n" in value.strip() or len(value.strip()) > MAX_TEXT:
        raise OgkError("OGK-CONTRACT-002", f"{label} holds one line of {MAX_TEXT} characters at most.")
    from .sensitive import redact_credentials  # Only a new or revised intent needs it (#539).

    return redact_credentials(" ".join(value.split()))


def _scope(values: list[str]) -> list[str]:
    """The proposed scope: project paths, folder globs or component names, relative to the project."""
    entries = []
    for value in values:
        entry = _intent_text(value, "A --scope entry").replace("\\", "/")
        if entry.startswith("/") or re.match(r"[A-Za-z]:", entry) or ".." in entry.split("/"):
            raise OgkError("OGK-CONTRACT-003", f"--scope {entry}: name a path inside the project, without a leading / "
                                               "or ..: such as src/portal/** or a component name.")
        entries.append(entry)
    if len(entries) > MAX_SCOPE:
        raise OgkError("OGK-CONTRACT-004", f"The proposed scope holds {MAX_SCOPE} entries at most.")
    return list(dict.fromkeys(entries))


def _invokes(values: list[str]) -> list[str]:
    unknown = [value for value in values if value not in INVOCABLE]
    if unknown:
        raise OgkError("OGK-CONTRACT-005", f"--invokes {unknown[0]} is not an onboarding decision a task can invoke: "
                                           f"use {' or '.join(INVOCABLE)}.")
    return list(dict.fromkeys(values))


def _numbered_criteria(texts: list[str], first: int) -> list[dict]:
    return [{"id": f"c{number}", "text": _intent_text(text, "A criterion")} for number, text in enumerate(texts, first)]


def _command_digests(checks: list[str]) -> dict[str, str]:
    from .storage import canonical_sha256

    return {f"command:{index}": canonical_sha256(command) for index, command in enumerate(checks, 1)}


def plan_proofs(criteria: list[dict], choices: list[str] | None, checks: list[str]) -> list[dict]:
    """Bind each explicit choice to a criterion and the exact command, without mutating earlier revisions."""
    if not choices:
        return criteria
    available = _command_digests(checks)
    planned = {item["id"]: item.copy() for item in criteria}
    seen: set[str] = set()
    for choice in choices:
        key, _, source = choice.partition("=")
        if key not in planned or key in seen or (source != "manual" and source not in available):
            raise OgkError("OGK-CONTRACT-017", "Use --proof once per existing criterion with a configured check "
                           "(c1=command:1) or a manual observation (c2=manual).")
        seen.add(key)
        planned[key]["planned_check"] = source
        if source == "manual":
            planned[key].pop("command_sha256", None)
        else:
            planned[key]["command_sha256"] = available[source]
    return list(planned.values())


def require_planned_checks(task: Task, profile: Profile) -> None:
    """A check number may have changed meaning between the proposal, consultation and consent."""
    from .workflow import is_decision_task

    planned = [item for item in (task.get("intent") or {}).get("criteria", []) if "planned_check" in item]
    if not planned:
        return
    scope = _command_digests(task["consultation"]["scope"].get("checks", []))
    current = _command_digests(profile.get("checks", []))
    for item in planned:
        source = item["planned_check"]
        if source == "manual" and "command_sha256" not in item:
            continue
        if (is_decision_task(task) or source not in scope
                or scope[source] != item.get("command_sha256") or scope[source] != current.get(source)):
            raise OgkError("OGK-CONTRACT-018", f"The planned check for {item['id']} is unavailable or changed. "
                           f"Use task revise {task['id']} --proof {item['id']}=manual or select a current project "
                           "check for implementation work, then renew the consultation if its checks changed.")


def new_intent(rationale: str | None, criteria: list[str], scope: list[str], invokes: list[str]) -> dict:
    """The intent task new writes: revision 1, its criteria numbered from c1."""
    if len(criteria) > MAX_CRITERIA:
        raise OgkError("OGK-CONTRACT-006", f"An intent holds {MAX_CRITERIA} criteria at most.")
    intent = {"revision": 1, "criteria": _numbered_criteria(criteria, 1), "scope": _scope(scope), "invokes": _invokes(invokes)}
    if rationale is not None:
        intent["rationale"] = _intent_text(rationale, "--rationale")
    return intent


def intent_of(task: Task) -> dict:
    """The intent as every reader shows it, CLI, web and skill alike; a task of schema_version 1 reads as its brief."""
    stored = task.get("intent")
    shown = {"schema_version": task["schema_version"], "revision": stored["revision"] if stored else 1,
             **sealed_intent(task), "rationale": (stored or {}).get("rationale")}
    if stored is None:
        shown["read_as"] = "a task written before the intent: its goal is its brief, with no criterion"
    history = (stored or {}).get("history", [])
    if history:
        shown["revised"] = [{"revision": item["revision"] + 1, **item["replaced"]} for item in history]
    return shown


def criterion_ids(task: Task) -> list[str]:
    return [item["id"] for item in (task.get("intent") or {}).get("criteria", [])]


def _highest(intent: dict) -> int:
    """The highest criterion number ever given, in any revision: a dropped ID is never given again."""
    numbers = [int(item["id"][1:]) for entry in [intent, *intent.get("history", [])] for item in entry["criteria"]]
    return max(numbers, default=0)


def revised_intent(task: Task, changes: dict, by: str, reason: str, at: str) -> tuple[dict, str, list[str]]:
    """The intent after task revise, the brief that holds its goal, and the fields the revision changed.

    changes may hold goal, rationale, add (criteria texts), drop (criterion IDs), scope and invokes (lists that
    replace the current ones). The intent replaced goes to the history with who revised it, when and why.
    """
    current = task.get("intent") or {"revision": 1, "criteria": [], "scope": [], "invokes": []}
    known = criterion_ids(task)
    dropped = [item for item in changes.get("drop") or [] if item not in known]
    if dropped:
        raise OgkError("OGK-CONTRACT-007", f"{dropped[0]} is not a criterion of the intent of {task['id']}: "
                                           f"{', '.join(known) or 'it has none'}.")
    criteria = [item for item in current["criteria"] if item["id"] not in (changes.get("drop") or [])]
    criteria += _numbered_criteria(changes.get("add") or [], _highest(current) + 1)
    criteria = plan_proofs(criteria, changes.get("proof"), changes.get("checks", []))
    if len(criteria) > MAX_CRITERIA:
        raise OgkError("OGK-CONTRACT-009", f"A revised intent holds {MAX_CRITERIA} criteria at most: drop one first.")
    revised = {"revision": current["revision"] + 1, "criteria": criteria,
               "scope": current["scope"] if changes.get("scope") is None else _scope(changes["scope"]),
               "invokes": current["invokes"] if changes.get("invokes") is None else _invokes(changes["invokes"])}
    rationale = current.get("rationale") if changes.get("rationale") is None else _intent_text(changes["rationale"], "--rationale")
    if rationale:
        revised["rationale"] = rationale
    goal = task["brief"] if changes.get("goal") is None else changes["goal"]
    after = {"goal": goal, **{key: revised[key] for key in ("criteria", "scope", "invokes")}, "rationale": rationale}
    before = {**sealed_intent(task), "rationale": current.get("rationale")}
    changed = [field for field in ("goal", "rationale", "criteria", "scope", "invokes") if before[field] != after[field]]
    if not changed:
        raise OgkError("OGK-CONTRACT-008", f"The revision changes nothing in the intent of {task['id']}.")
    replaced = {key: value for key, value in current.items() if key != "history"}
    entry = {**replaced, "goal": task["brief"], "replaced": {"by": by, "at": at, "reason": reason, "changed": changed}}
    revised["history"] = [*current.get("history", []), entry]
    return revised, goal, changed


def consultation_change(task: Task) -> dict | None:
    """The latest revision the boards have not read: one that changed what they read after the consultation, with who
    made it, when and why. None when the consultation reads the current intent, or there is none yet."""
    if "consultation" not in task:
        return None
    consulted = task["consultation"].get("intent_revision", 1)
    for entry in reversed((task.get("intent") or {}).get("history", [])):
        if entry["revision"] + 1 > consulted and set(entry["replaced"]["changed"]) & set(CONSULTATION_FIELDS):
            return {"revision": entry["revision"] + 1, "consulted": consulted, **entry["replaced"]}
    return None


def renewed_by(changed: list[str]) -> str:
    """What a revision renews: the approval only, or the boards' review and the approval."""
    return "consultation" if set(changed) & set(CONSULTATION_FIELDS) else "approval" if set(changed) - {"rationale"} \
        else "nothing"


def require_current_consultation(task: Task) -> None:
    if consultation_change(task):
        raise OgkError("OGK-CONTRACT-016", f"The consultation predates the intent revision. "
                       f"Run openguildkit task consult {task['id']} --reuse-answers first.")


def require_full_lane(task_id: str, invokes: list[str] | None, lane: object) -> None:
    if invokes and lane:
        raise OgkError("OGK-CONTRACT-011", f"Task {task_id} is in the short lane, which convenes one board: a task "
                       "that invokes an onboarding decision takes the full path.")


def _boards_of(ref: str) -> dict[str, str]:
    """The boards an onboarding decision calls for, with their angle: the routing of personal data, and that of a
    decision about people."""
    from .routing import _CONCEPTS, _STRUCTURED_ROUTES  # Only a consultation and the obligations read them.

    if ref == "q:personal_data":
        return _STRUCTURED_ROUTES["data"]["personal"]
    return next(cast(dict[str, str], concept["boards"]) for concept in _CONCEPTS if concept["id"] == "people-decisions")


def invoked_boards(task: Task, profile: Profile, catalog: Catalog) -> dict[str, list[str]]:
    """The boards the decisions the intent invokes add to the consultation, with why: those the profile enables."""
    enabled = set(profile.get("boards") or catalog["boards"])
    found: dict[str, list[str]] = {}
    for ref in (task.get("intent") or {}).get("invokes", []):
        for board_id, angle in _boards_of(ref).items():
            if board_id in enabled:
                found.setdefault(board_id, []).append(f"{INVOKED} ({ref}): {angle}")
    return found


def add_invoked_boards(routing: dict, task: Task, profile: Profile, catalog: Catalog) -> None:
    """Add the reviews called for by onboarding decisions invoked by the intent."""
    for board_id, reasons in invoked_boards(task, profile, catalog).items():
        routing.setdefault(board_id, []).extend(reason for reason in reasons if reason not in routing[board_id])


def unanswered(task: Task, profile: Profile) -> list[tuple[str, str, str]]:
    """The decisions the intent invokes that the profile does not answer: (decision, field, value of profile set)."""
    return [(ref, *INVOCABLE[ref]) for ref in (task.get("intent") or {}).get("invokes", [])
            if profile.get(INVOCABLE[ref][0]) is None]


def criteria_problems(task: Task) -> list[str]:
    """Why the intent's criteria keep the task open: each criterion with no result (task complete says the others)."""
    reported = {item["criterion"] for item in task.get("result", {}).get("criteria", [])}
    return [f"Criterion {criterion} of the intent has no result: report it with task result (\"criterion\": "
            f"\"{criterion}\")." for criterion in criterion_ids(task) if criterion not in reported]
