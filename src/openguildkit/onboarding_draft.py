"""Keeps one setup draft per project and resolves the next question for a browser or an agent.

Entry: CHAPTERS, TOPICS, topic_choices, draft_path, read_draft, save_draft, edit_draft, next_onboarding_step,
onboarding_steps, first_blocked, plan_answers.
Tests: tests/test_onboarding.py.
"""

from pathlib import Path
from typing import Any

from .clock import real_timestamp
from .errors import OgkError
from .patterns import pattern_selection
from .project import profile_recommendations
from .project_setup import complete_answers, is_norm, is_unsure
from .records import Catalog
from .sensitive import credential_kind
from .storage import read_json, write_json, write_text

CHAPTERS = {
    "projet": ("name", "sector", "stack", "components"),
    "equipe": ("roles",),
    "donnees": ("personal_data", "people_decisions", "norms"),
    "regles": ("patterns", "packs"),
    "conseil": ("boards", "research"),
    "agent": ("host", "guard"),
    "habitudes": ("tools", "conventions", "checks"),
}
ESSENTIAL = {"name", "sector", "personal_data", "people_decisions", "norms", "host"}
# The chapters a personalised setup chooses, with what each sets and what it keeps when left out: its questions then
# take their defaults, as in express. Every path asks the essential questions, so "donnees" is never a choice.
TOPICS = {
    "projet": "The stack and components the rules are scoped to. Left out: what the repository shows.",
    "equipe": "The roles whose methods the agent follows. Left out: none, the stack and sector choose the patterns.",
    "regles": "The patterns and extra rule packs. Left out: the recommended preselection and packs.",
    "conseil": "The boards that may advise and public research. Left out: every board, project sources only.",
    "agent": "The guard on the agent's edits. Left out: observe, the agent is warned and never blocked.",
    "habitudes": "The team's tools, project checks and conventions. Left out: the tools the repository shows, no "
                 "check and no convention.",
}
# Named paths select questions, never policy. The existing express/topics pair remains the
# only stored representation, so changing paths keeps explicit answers and older drafts readable.
USAGES: dict[str, dict[str, bool | list[str] | None]] = {
    "individual": {"express": True, "topics": []},
    "team": {"express": False, "topics": ["projet", "equipe", "agent", "habitudes"]},
    "enterprise": {"express": False, "topics": None},
}
DRAFT_FILE = "onboarding.json"
_FIELDS = ("answers", "norms", "edits", "express", "step", "topics")
_SHAPING = ("sector", "stack", "components", "roles", "personal_data", "people_decisions")


def draft_path(state: Path) -> Path:
    path = state / "work" / DRAFT_FILE
    if path.resolve() != path:
        raise OgkError("OGK-ONBOARDING-001", "The onboarding draft and its folder must stay inside the project.")
    return path


def new_onboarding_draft() -> dict[str, Any]:
    return {"schema_version": 1, "revision": 0, "answers": {}, "norms": {}, "edits": {"added": [], "removed": []},
            "express": False, "topics": None, "step": None, "source": None, "deployment": None}


def read_draft(state: Path) -> dict[str, Any]:
    path = draft_path(state)
    if not path.is_file():
        return new_onboarding_draft()
    value = read_json(path)
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise OgkError("OGK-ONBOARDING-002", "This version of OpenGuildKit does not read the saved onboarding draft.")
    value.setdefault("topics", None)  # A draft saved before the personalised setup asks every chapter.
    return value


def deployment_pending(state: Path) -> bool:
    try:
        deployment = read_draft(state)["deployment"]
    except (OSError, ValueError, KeyError):
        return False
    return bool(deployment and deployment.get("phase") != "ready")


def save_draft(state: Path, draft: dict[str, Any]) -> None:
    path = draft_path(state)
    ignore = path.parent / ".gitignore"
    if not ignore.exists():
        # Also ignore the draft before init has written .openguildkit/.gitignore.
        write_text(ignore, f"/{DRAFT_FILE}\n/.lock\n/.*.tmp\n/.gitignore\n")
    if "started_at" not in draft:
        draft["started_at"] = real_timestamp()
    write_json(path, draft)


def _contains_credential(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_contains_credential(item) for pair in value.items() for item in pair)
    if isinstance(value, list):
        return any(_contains_credential(item) for item in value)
    return isinstance(value, str) and credential_kind(value) is not None


def edit_draft(current: dict[str, Any], update: dict, revision: object) -> dict[str, Any]:
    if current["deployment"]:
        raise OgkError("OGK-ONBOARDING-003", "This draft is already approved. Continue its deployment.")
    if type(revision) is not int or current["revision"] != revision:
        raise OgkError("OGK-ONBOARDING-004", "The draft changed in another session. Read it again before saving.")
    proposed = {**current, **{key: update[key] for key in _FIELDS if key in update}}
    if (not isinstance(proposed["answers"], dict) or not isinstance(proposed["norms"], dict)
            or not isinstance(proposed["edits"], dict) or type(proposed["express"]) is not bool
            or (proposed["step"] is not None and not isinstance(proposed["step"], str))):
        raise OgkError("OGK-ONBOARDING-005", "Save answers, norms and edits as objects, express as a boolean and step as text.")
    proposed["answers"] = {
        key: ("yes" if value else "no") if key in ("personal_data", "people_decisions") and isinstance(value, bool) else value
        for key, value in proposed["answers"].items()
    }
    _validate_draft_choices(proposed)
    if not proposed["answers"] and not proposed["norms"] and proposed["step"] is None:
        proposed["source"] = None
    if proposed != current:
        proposed["revision"] += 1
    return proposed


def _validate_draft_choices(draft: dict[str, Any]) -> None:
    topics = draft.get("topics")
    if topics is not None and (not isinstance(topics, list) or any(topic not in TOPICS for topic in topics)
                               or len(set(topics)) != len(topics)):
        raise OgkError("OGK-ONBOARDING-034", f"Choose topics as null, every chapter, or a JSON list among {', '.join(TOPICS)}.")
    if any(not isinstance(value, dict) or value.get("answer") not in ("yes", "no")
           or any(not isinstance(value.get(key, ""), str) for key in ("by", "reason"))
           for value in draft["norms"].values()):
        raise OgkError("OGK-ONBOARDING-006", "A regulation answer needs yes or no, with who and why in text for a refusal.")
    for key in ("added", "removed"):
        ids = draft["edits"].get(key)
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise OgkError("OGK-ONBOARDING-007", "Pattern edits list the added and removed IDs.")
    if _contains_credential([draft["answers"], draft["norms"], draft["edits"]]):
        raise OgkError("OGK-ONBOARDING-008", "The answer appears to contain a credential. Remove it before saving the draft.")


def topic_choices() -> list[dict]:
    """The chapters a personalised setup chooses: the optional questions each asks, and what leaving it out keeps."""
    return [{"id": topic, "questions": [key for key in CHAPTERS[topic] if key not in ESSENTIAL], "help": text}
            for topic, text in TOPICS.items()]


def decorate_questions(questions: list[dict]) -> list[dict]:
    chapters = {key: chapter for chapter, keys in CHAPTERS.items() for key in keys}
    return [{**question, "chapter": chapters.get(question["id"], "habitudes"),
             "essential": question["id"] in ESSENTIAL} for question in questions]


def recommendations(draft: dict, questions: list[dict], catalog: Catalog) -> dict:
    shaping = {key: value for key, value in draft["answers"].items() if key in _SHAPING}
    completed = complete_answers(shaping, questions, catalog)[0]
    return profile_recommendations(completed, catalog)


def _personal(draft: dict) -> bool:
    answer = draft["answers"].get("personal_data")
    return answer is True or answer == "yes" or is_unsure(answer)


def _settled(norm: dict) -> bool:
    return norm.get("answer") == "yes" or bool(norm.get("by", "").strip() and norm.get("reason", "").strip())


def plan_answers(draft: dict, plan: dict, catalog: Catalog) -> dict:
    answers = dict(draft["answers"])
    if not _personal(draft):
        answers.pop("people_decisions", None)
    norms = {}
    for pattern, entry in draft["norms"].items():
        if _settled(entry):
            norms[pattern] = "yes" if entry["answer"] == "yes" else {
                "answer": "no", "by": entry["by"].strip(), "reason": entry["reason"].strip(),
            }
    if norms:
        answers["norms"] = norms
    added, removed = (draft["edits"][key] for key in ("added", "removed"))
    if added or removed:
        if "patterns" not in answers:
            answers["patterns"] = [
                {"id": item["id"], "components": item["components"]} if item.get("components") else item["id"]
                for item in plan["matched"] if not is_norm(catalog["patterns"][item["id"]])
            ]
        if isinstance(answers["patterns"], list) and all(isinstance(item, str) or
                (isinstance(item, dict) and isinstance(item.get("id"), str)) for item in answers["patterns"]):
            chosen = {pattern_selection(item)[0]: item for item in answers["patterns"]}
            for key in removed:
                chosen.pop(key, None)
            for key in added:
                chosen.setdefault(key, key)
            answers["patterns"] = list(chosen.values())
    return answers


def _topic_asked(draft: dict, chapter: str, key: str) -> bool:
    """Every path asks the essential questions; express no other, a personalised setup those of the chapters it
    chose, and a draft without topics every chapter."""
    topics = draft.get("topics")
    return key in ESSENTIAL or not draft["express"] and (topics is None or chapter in topics)


def onboarding_steps(draft: dict, questions: list[dict], plan: dict, catalog: Catalog) -> list[dict]:
    """The questions, laws and review the draft asks, in order: the same as the page's buildSteps (journey.ts), which
    tests/fixtures/onboarding/journeys.json holds both to."""
    by_id = {question["id"]: question for question in questions}
    has_components = bool(by_id["components"].get("default"))
    steps: list[dict] = []
    for chapter, ids in CHAPTERS.items():
        for key in ids:
            question = by_id[key]
            if key == "name" and draft["express"] and str(draft["answers"].get(key, question.get("default")) or "").strip():
                continue
            if not _topic_asked(draft, chapter, key):
                continue
            if (key == "stack" and has_components) or (key == "components" and not has_components):
                continue
            if question.get("when") and not _personal(draft):
                continue
            if key == "norms":
                steps.extend({"key": f"norm:{item['id']}", "chapter": chapter, "norm": item}
                             for item in plan["matched"] if is_norm(catalog["patterns"][item["id"]]))
            else:
                steps.append({"key": f"q:{key}", "chapter": chapter, "question": question})
    return [*steps, {"key": "review", "chapter": "sceau"}]


def _blocks(step: dict, draft: dict) -> bool:
    """A law without a yes or a complete no, a project without a name, a required question without an answer: the
    same as the page's blocker (journey.ts)."""
    if "norm" in step:
        return not _settled(draft["norms"].get(step["norm"]["id"], {}))
    question = step.get("question")
    if question is None:
        return False
    value = draft["answers"].get(question["id"], question.get("default"))
    if question["id"] == "name":
        return not str(value or "").strip()
    return bool(question.get("required")) and value in (None, "")


def first_blocked(draft: dict, questions: list[dict], plan: dict, catalog: Catalog) -> str | None:
    """The first step that still stops the setup, from the start, or None when the plan can be previewed."""
    return next((step["key"] for step in onboarding_steps(draft, questions, plan, catalog) if _blocks(step, draft)), None)


_ORDER = [f"q:{key}" for ids in CHAPTERS.values() for key in ids]


def _step_rank(key: str | None) -> float | None:
    """Where a step key stands in the full questionnaire, whether or not the draft still shows it: express, a
    question that no longer applies and a regulation no longer proposed keep their place."""
    if key == "review":
        return float(len(_ORDER))
    if isinstance(key, str) and key.startswith("intro:") and key.removeprefix("intro:") in CHAPTERS:
        return _ORDER.index(f"q:{CHAPTERS[key.removeprefix('intro:')][0]}") - 0.5
    key = "q:norms" if isinstance(key, str) and key.startswith("norm:") else key
    return float(_ORDER.index(key)) if key in _ORDER else None


def next_onboarding_step(draft: dict, questions: list[dict], plan: dict, catalog: Catalog, after: str | None = None) -> dict:
    steps = onboarding_steps(draft, questions, plan, catalog)
    cursor = after if after is not None else draft["step"]
    for index, step in enumerate(steps):
        if step["key"] == cursor:
            return steps[min(index + (after is not None), len(steps) - 1)]
    # The saved step is no longer shown: resume at the first step shown at or after its place, never back at the start.
    rank = _step_rank(cursor)
    if rank is None:
        return steps[0]
    return next((step for step in steps if (_step_rank(step["key"]) or 0.0) >= rank), steps[-1])


def _pattern_choice_id(entry: object) -> str | None:
    """Check the shape now; the preview checks scope against the project's final set of components."""
    if isinstance(entry, str):
        return entry
    if not isinstance(entry, dict) or set(entry) != {"id", "components"}:
        return None
    scope = entry["components"]
    if not isinstance(scope, list) or any(not isinstance(item, str) or len(item.strip().splitlines()) != 1 for item in scope):
        return None
    return entry["id"] if isinstance(entry["id"], str) else None


def _require_choice(question: dict, value: Any) -> None:
    """Refuse at once an answer its question cannot take: a choice it does not list, a list where it wants text."""
    if is_unsure(value) or isinstance(value, bool) and question["id"] in ("personal_data", "people_decisions"):
        return
    choices = [choice["id"] for choice in question.get("choices", [])]
    kind = question["type"]
    ids = value if isinstance(value, list) else None
    if ids is not None and question["id"] == "patterns":
        ids = [_pattern_choice_id(item) for item in ids]
    valid = {"select": lambda: value in choices, "multi-select": lambda: ids is not None and all(item in choices for item in ids),
             "text": lambda: isinstance(value, str),
             "list": lambda: ids is not None and all(isinstance(item, str) for item in ids)}.get(kind, lambda: True)()
    if not valid:
        listed = ", ".join(choices[:12]) + (" ..." if len(choices) > 12 else "")
        expected = {"select": f"one of {listed}", "multi-select": f"a JSON list of IDs among {listed}",
                    "text": "text", "list": "a JSON list of texts"}[kind]
        if question["id"] == "patterns":
            expected += ". For a scoped pattern, give its id and a components list of names"
        raise OgkError("OGK-ONBOARDING-032", f"{question['id']} takes {expected}. openguildkit onboarding --questions --json "
                       "lists every choice.")


def _cursor(previous: str | None, answered: str, draft: dict, questions: list[dict], plan: dict, catalog: Catalog) -> str:
    """Where the person goes after an answer: back to the review they came from, or to the first step that now
    stops it; back to the later step they were at when they corrected an earlier one; else the next step."""
    if answered.startswith("norm:") and not _settled(draft["norms"][answered.removeprefix("norm:")]):
        return answered
    if previous == "review":
        return first_blocked(draft, questions, plan, catalog) or "review"
    answered_rank, previous_rank = _step_rank(answered), _step_rank(previous)
    if answered_rank is not None and previous_rank is not None and answered_rank < previous_rank:
        # Where the person was, or the first step shown from its place on (next_onboarding_step, #639).
        return next_onboarding_step({**draft, "step": previous}, questions, plan, catalog)["key"]
    return next_onboarding_step(draft, questions, plan, catalog, after=answered)["key"]


def answer_draft(draft: dict, key: str, value: Any, questions: list[dict], catalog: Catalog) -> dict:
    key = key.strip()
    update: dict[str, Any] = {}
    if key.startswith("norm:"):
        norm_id = key.removeprefix("norm:")
        if norm_id not in catalog["patterns"] or not is_norm(catalog["patterns"][norm_id]):
            raise OgkError("OGK-ONBOARDING-009", "Choose a regulation ID shown by the onboarding questionnaire.")
        entry = {"answer": "yes"} if value == "yes" else value
        if not isinstance(entry, dict) or entry.get("answer") not in ("yes", "no"):
            raise OgkError("OGK-ONBOARDING-010", 'Answer yes or pass {"answer":"no","by":"INITIALS","reason":"WHY"}.')
        update["norms"] = {**draft["norms"], norm_id: entry}
    elif key == "usage":
        if not isinstance(value, str) or value not in USAGES:
            raise OgkError("OGK-ONBOARDING-036", f"Choose a usage: {', '.join(USAGES)}.")
        update = USAGES[value]
    elif key == "express":
        update["express"] = value
    elif key == "topics":  # Choosing the chapters is the personalised path; null chooses every chapter.
        update["topics"], update["express"] = value, False
    elif key in {question["id"] for question in questions} - {"norms"} or key == "resolutions":
        if key != "resolutions":
            _require_choice(next(question for question in questions if question["id"] == key), value)
        update["answers"] = {**draft["answers"], key: value}
        if key == "patterns":
            update["edits"] = {"added": [], "removed": []}
    else:
        raise OgkError("OGK-ONBOARDING-011", "Choose a field of the onboarding questionnaire.")
    changed = edit_draft(draft, update, draft["revision"])
    plan = recommendations(changed, questions, catalog)
    answered = key if key.startswith("norm:") else f"q:{key}"
    if key == "usage":  # An explicit switch starts at the first visible question, without resetting imported provenance.
        changed["step"] = onboarding_steps(changed, questions, plan, catalog)[0]["key"]
    elif key not in ("resolutions", "express", "topics"):
        changed["step"] = _cursor(draft["step"], answered, changed, questions, plan, catalog)
    elif key != "resolutions":  # The path can hide the saved step: keep the draft on the step the snapshot resumes at.
        changed["step"] = next_onboarding_step(changed, questions, plan, catalog)["key"]
    if changed["step"] != draft["step"] and changed["revision"] == draft["revision"]:
        changed["revision"] += 1
    return changed
