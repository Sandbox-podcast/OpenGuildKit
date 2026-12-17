"""The policy a task resolves to, computed and never typed: each obligation with the onboarding answer or profile rule
that triggered it, why, what it waits for and the evidence that satisfies it; the approval seals a copy of it.

The intent (task_intent.py) adds obligations and never removes one: only the profile removes or relaxes them. A fact
the intent needs and the profile does not answer blocks only the step that needs it, the approval. Only an order that
carries a guarantee is a prerequisite: the review before the approval that seals it, the approval before a protected
write and before the evidence that verifies the approved scope. Passes, checks and criteria go in any order.

Entry: resolve, catalog_version, sealed_policy, projection, ORDER
Tests: tests/test_task_intent.py, tests/test_task_journeys.py
"""

from pathlib import Path
from typing import cast

from . import requester, short_lane
from .records import Catalog, Profile, Task
from .storage import canonical_sha256
from .task_intent import INVOCABLE, INVOKED, intent_of, invoked_boards

APPROVAL, SEPARATE = "approval:person", "approval:separate-requester"
DONE = ("done", "done-with-reservations")
DECIDED = ("approved", *DONE)
# The orders the CLI enforces, each with the guarantee it carries; nothing else is ordered.
ORDER = [
    {"before": "review", "after": APPROVAL, "because": "the approval seals the review the person read"},
    {"before": "fact:*", "after": APPROVAL, "because": "the approval rests on the facts the intent invokes"},
    {"before": APPROVAL, "after": "protected write", "because": "the guard covers an edit with an approval only"},
    {"before": APPROVAL, "after": "check:*, rules:*, criterion:*",
     "because": "their evidence verifies the approved scope"},
]
FREE = ("Board passes run in any order, one by one or grouped; check commands, rule answers and criteria are "
        "reported in any order and as often as needed.")
# The kinds of trigger, the strongest first: the one a board or a pack shows is the first of its reasons.
_RANK = ("profile", "onboarding", "intent", "task-answer", "requester", "lane", "brief", "catalog", "workflow")


def _obligation(oid: str, kind: str, trigger: dict, reason: str, prerequisites: list[str], evidence: str) -> dict:
    return {"id": oid, "kind": kind, "trigger": trigger, "reason": reason, "prerequisites": prerequisites,
            "evidence": evidence}


def _board_trigger(task: Task, board_id: str, reason: str) -> dict:
    """What selected a board, from the reason its routing recorded."""
    from .routing import _CONCEPTS, _STRUCTURED_ROUTES, NO_DISCIPLINE

    answers = task.get("answers", {})
    for question, routes in _STRUCTURED_ROUTES.items():
        values = answers.get(question)
        for value in values if isinstance(values, list) else [values]:
            if isinstance(value, str) and routes.get(value, {}).get(board_id) == reason:
                return {"kind": "task-answer", "ref": f"{question}={value}"}
    concepts = {cast(dict[str, str], concept["boards"]).get(board_id): concept["id"] for concept in _CONCEPTS}
    plain = reason.removeprefix("Concerns unsure, so this topic stays open: ")
    prefixes = (("Required by the project", "profile", "required_boards"),
                (INVOKED, "intent", reason[len(INVOKED) + 2:].partition(")")[0]),
                ("Added by the requester", "requester", "task consult --add"),
                ("Declared role of the project", "profile", "roles"), ("Short lane", "lane", "light_paths"))
    for prefix, kind, ref in prefixes:
        if reason.startswith(prefix):
            return {"kind": kind, "ref": ref}
    if plain in concepts:
        return {"kind": "task-answer", "ref": f"concerns={concepts[plain] if plain == reason else 'unsure'}"}
    return {"kind": "workflow", "ref": "no discipline recognised"} if reason == NO_DISCIPLINE \
        else {"kind": "brief", "ref": "brief"}


def _strongest(triggers: list[dict]) -> dict:
    return min(triggers, key=lambda trigger: _RANK.index(trigger["kind"]))


def _boards(task: Task, profile: Profile, catalog: Catalog) -> list[dict]:
    """One review per board of the consultation; before it, the boards the intent or the short lane already call for."""
    routing = task["consultation"]["routing"] if "consultation" in task else invoked_boards(task, profile, catalog)
    if "consultation" not in task and short_lane.is_light(task):
        board_id, reason = short_lane.board_for(task["paths"])
        routing = {board_id: [reason]}
    found = []
    for board_id, reasons in routing.items():
        trigger = _strongest([_board_trigger(task, board_id, reason) for reason in reasons])
        found.append(_obligation(f"board:{board_id}", "review", trigger, "; ".join(reasons), ["consultation"],
                                 f"the {board_id} board's entry in the recorded review (task submit, task review)"))
    return found


def _facts(task: Task, profile: Profile) -> list[dict]:
    """One fact per onboarding decision the intent invokes: the profile's answer, which only the approval waits for."""
    found = []
    for ref in (task.get("intent") or {}).get("invokes", []):
        field, value = INVOCABLE[ref]
        answer = profile.get(field)
        said = "the profile does not answer it: only the approval waits for it" if answer is None \
            else f"the profile answers {'yes' if answer else 'no'}"
        found.append(_obligation(f"fact:{field}", "fact", {"kind": "intent", "ref": ref},
                                 f"The task invokes {ref}; {said}.", [],
                                 f"the person's answer: openguildkit profile set {value} yes|no --by INITIALS --reason WHY"))
    return found


def _approvals(task: Task, profile: Profile) -> list[dict]:
    """The person's approval as the profile defines it, and the separation of requester and approver when it is on."""
    signed = (profile.get("approval") or {}).get("mode") == "signed"
    how = "signed with a key of the allowed signers file" if signed else "typed at their terminal"
    found = [_obligation(APPROVAL, "approval", {"kind": "profile", "ref": f"approval.mode={'signed' if signed else 'local'}"},
                         f"A person approves the reviewed scope, {how}, before any protected write.",
                         ["review", "blockers cleared or waived", *(item["id"] for item in _facts(task, profile))],
                         "the sealed decision (task decide --approve)")]
    if requester.active(profile):
        found.append(_obligation(SEPARATE, "approval", {"kind": "profile", "ref": "separate_requester"},
                                 f"The approver is not the requester ({task.get('requested_by', 'not named')}).",
                                 [], "an approval that records the separation"))
    return found


def _checks(task: Task, profile: Profile) -> list[dict]:
    from .workflow import is_decision_task

    commands = task["consultation"]["scope"].get("checks", []) if "consultation" in task else profile.get("checks", [])
    return [] if is_decision_task(task) else [
        _obligation(f"check:command:{index}", "check", {"kind": "profile", "ref": "checks"},
                    f"The project runs {command} on every change.", [APPROVAL],
                    f"command:{index} passed in task verify")
        for index, command in enumerate(commands, start=1)]


def _pack_trigger(reason: str) -> dict:
    """The trigger of a pack, from why the profile holds it (project_rules.pack_provenance)."""
    for words, ref in (("personal data", "q:personal_data=yes"), ("decisions about people", "q:people_decisions=yes"),
                       ("sector ", "q:sector"), ("role ", "q:roles")):
        if words in reason:
            return {"kind": "onboarding", "ref": ref}
    if reason.startswith("dependency of"):
        return {"kind": "catalog", "ref": "depends_on"}
    return {"kind": "profile", "ref": "patterns" if reason.startswith("pattern") else "packs"}


def relevance_now(task: Task, profile: Profile, catalog: Catalog, changed: list[str] | None = None) -> dict:
    from .relevance import pack_relevance

    return {"packs": pack_relevance(task, profile, catalog, changed) if "consultation" in task else {},
            "changed": changed, "every": False}


def _rules(task: Task, profile: Profile, catalog: Catalog, relevance: dict) -> list[dict]:
    """One obligation per pack whose rules concern the task: each rule answered in the result."""
    from .project_rules import pack_provenance
    from .results import asked_checks

    if "consultation" not in task:
        return []
    counts: dict[str, int] = {}
    for check in asked_checks(task, profile, relevance):
        if check["kind"] != "command":
            counts[check["pack"]] = counts.get(check["pack"], 0) + 1
    provenance = pack_provenance(profile, catalog)
    return [_obligation(f"rules:{pack_id}", "rules", _strongest([_pack_trigger(item) for item in
                                                                  provenance.get(pack_id, ["selected"])]),
                        f"{'; '.join(provenance.get(pack_id, ['selected']))}: {count} rule and evidence answers",
                        [APPROVAL], "an outcome for each of its rules and named evidence in task result")
            for pack_id, count in counts.items()]


def _criterion_evidence(item: dict) -> str:
    source = item.get("planned_check")
    if source == "manual":
        return f"criterion {item['id']} met in task result, manual observation (declared only)"
    return f"criterion {item['id']} met in task result, verified_by {source or 'a check or a test'}"


def _criterion_obligations(task: Task) -> list[dict]:
    """The intent's criteria; a task without one that names an expected outcome reports at least one criterion."""
    criteria = (task.get("intent") or {}).get("criteria", [])
    found = [_obligation(f"criterion:{item['id']}", "criterion", {"kind": "intent", "ref": item["id"]}, item["text"],
                         [APPROVAL], _criterion_evidence(item))
             for item in criteria]
    outcome = task.get("answers", {}).get("outcome")
    if not found and outcome:
        found.append(_obligation("criterion:outcome", "criterion", {"kind": "task-answer", "ref": "outcome"}, outcome,
                                 [APPROVAL], "at least one acceptance criterion met in task result"))
    return found


def resolve(task: Task, profile: Profile, catalog: Catalog, relevance: dict | None = None) -> list[dict]:
    """Every obligation of the task under this profile and catalog, in the order the work meets them."""
    relevance = relevance if relevance is not None else relevance_now(task, profile, catalog)
    return [*_facts(task, profile), *_boards(task, profile, catalog), *_approvals(task, profile),
            *_checks(task, profile), *_rules(task, profile, catalog, relevance), *_criterion_obligations(task)]


def catalog_version(profile: Profile, catalog: Catalog) -> str:
    """The catalog the obligations come from, as one digest: the version of each pack in force and the boards."""
    from .project_rules import resolved_profile

    packs = resolved_profile(profile, catalog)["packs"]
    return canonical_sha256({"packs": {pack_id: catalog["packs"][pack_id].get("version") for pack_id in sorted(packs)},
                             "boards": sorted(profile.get("boards") or catalog["boards"])})


def sealed_policy(task: Task, profile: Profile, catalog: Catalog) -> dict:
    """The copy of the policy an approval seals: what CI and every later reader compare, never recomputed."""
    return {"profile_fingerprint": task["profile_fingerprint"], "catalog_version": catalog_version(profile, catalog),
            "obligations": [item["id"] for item in resolve(task, profile, catalog)],
            **({"verification_retries": profile["verification_retries"]} if "verification_retries" in profile else {})}


def _review_status(task: Task, board_id: str) -> tuple[str, str]:
    """A board's review: recorded, or where its pass stands."""
    status = task["status"]
    if status in ("reviewed", *DECIDED):
        entry = next((item for item in task.get("review", {}).get("boards", []) if item["id"] == board_id), None)
        verdict = (entry or {}).get("challenge", {}).get("verdict")
        return ("satisfied", f"reviewed{f', verdict {verdict}' if verdict else ''}") if entry \
            else ("pending", "not in the recorded review")
    if status == "consulting":
        state = task.get("passes", {}).get("boards", {}).get(board_id, {}).get("status")
        return "pending", {"done": "pass submitted, review not recorded yet", "started": "pass started",
                           "failed": "pass failed: run it again"}.get(state or "", "no pass yet")
    if status == "changes-requested":
        return "pending", "changes were requested: consult again"
    return "pending", "selected at the consultation" if status == "draft" else f"the task is {status}"


def _approval_status(task: Task, waiting: list[str], problem: dict | None) -> tuple[str, str]:
    decision = task.get("decision") or {}
    if task["status"] in DECIDED and decision.get("outcome") == "approved":
        if problem and problem["severity"] == "error" and task["status"] == "approved":
            return "to-renew", problem["message"]
        return "satisfied", f"approved by {decision['by']} on {decision['at'][:10]}"
    if waiting and task["status"] not in ("abandoned", *DONE):
        return "blocked", f"waits for {', '.join(waiting)}: no other step does"
    if task["status"] == "reviewed":
        return "pending", "the review is recorded: the person decides at their terminal"
    if task["status"] == "changes-requested":
        return "pending", f"changes requested by {decision.get('by')}: {decision.get('reason')}"
    return "pending", "waits for the review"


def _check_status(task: Task, check_id: str) -> tuple[str, str]:
    item = next((entry for entry in task.get("result", {}).get("checks", []) if entry["check"] == check_id), None)
    if item is None:
        return "pending", "not run yet" if task["status"] in DECIDED else "runs once the approval is given"
    if item.get("cannot_run"):
        return "satisfied", f"cannot run here, a reservation of the closing: {item.get('reason', '')}"
    if item["status"] == "passed":
        return "satisfied", "passed"
    return "failed", f"{item['status']}{': ' + item['message'] if item.get('message') else ''}"


def _criterion_status(task: Task, criterion: str, proof: dict | None) -> tuple[str, str]:
    reported = task.get("result", {}).get("criteria", [])
    if criterion == "outcome":
        met = [item for item in reported if item["status"] == "met"]
        return ("satisfied", f"{len(met)} criteria met") if met else ("pending", "no criterion met yet")
    item = next((entry for entry in reported if entry["criterion"] == criterion), None)
    if item is None:
        return "pending", "not reported"
    if proof and proof["status"] != "passed":
        status = "failed" if proof["status"] == "failed" or item["status"] != "met" else "pending"
        return status, f"{proof['check']} proof is {proof['status']}"
    verified = f", verified by {item['verified_by']}" if item.get("verified_by") else ", declared only"
    return ("satisfied", f"met{verified}") if item["status"] == "met" else ("failed", "not met")


def _rules_status(pack_id: str, asked: list[dict], reported: dict) -> tuple[str, str]:
    ids = [check["id"] for check in asked if check.get("pack") == pack_id and check["kind"] != "command"]
    answered = sum(check_id in reported for check_id in ids)
    return ("satisfied" if answered == len(ids) else "pending"), f"{answered} of {len(ids)} answered"


def _statuses(task: Task, profile: Profile, obligations: list[dict], relevance: dict, problem: dict | None,
              proofs: list[dict]) -> None:
    """Set the status and its detail on each obligation, from the evidence the task holds."""
    from .results import asked_checks, outcomes

    by_criterion = {proof["criterion"]: proof for proof in proofs}
    consulted = "consultation" in task
    asked = asked_checks(task, profile, relevance) if consulted else []
    reported = outcomes(task, profile, relevance) if consulted and task.get("result") else {}
    waiting = [item["id"] for item in obligations if item["kind"] == "fact"
               and profile.get(item["id"].partition(":")[2]) is None]
    decision = task.get("decision") or {}
    for item in obligations:
        kind, ref = item["kind"], item["id"].partition(":")[2]
        if kind == "fact":
            found = ("pending", "unanswered") if item["id"] in waiting else ("satisfied", "answered in the profile")
        elif kind == "review":
            found = _review_status(task, ref)
        elif item["id"] == APPROVAL:
            found = _approval_status(task, waiting, problem)
        elif kind == "approval":
            separated = decision.get("separate_requester") is True and task["status"] in DECIDED
            found = ("satisfied", "recorded with the approval") if separated else ("pending", "at the approval")
        elif kind == "check":
            found = _check_status(task, ref)
        elif kind == "rules":
            found = _rules_status(ref, asked, reported)
        else:
            found = _criterion_status(task, ref, by_criterion.get(ref))
        item["status"], item["detail"] = found


def _renewals(task: Task, obligations: list[dict]) -> list[dict]:
    """The approvals and reviews a revision of the intent marked to renew, while they are not given again."""
    satisfied = {item["id"] for item in obligations if item["status"] == "satisfied"}
    found: dict[str, dict] = {}
    for entry in (task.get("intent") or {}).get("history", []):
        replaced = entry["replaced"]
        for item in replaced.get("renews", []):
            found[item["obligation"]] = {**item, "because": f"intent revision {entry['revision'] + 1} by "
                                                            f"{replaced['by']} on {replaced['at'][:10]} changed "
                                                            f"{', '.join(replaced['changed'])}: {replaced['reason']}"}
    return [item for oid, item in found.items() if oid not in satisfied]


def _outcome(task: Task) -> dict:
    status = task["status"]
    if status == "abandoned":
        gone = task["abandoned"]
        return {"state": "abandoned", "terminal": True, "success": False,
                "said": f"abandoned by {gone['by']} on {gone['at'][:10]}: {gone['reason']}"}
    if status in DONE:
        return {"state": status, "terminal": True, "success": True}
    return {"state": "open", "terminal": False, "success": None}


def _policy(task: Task, profile: Profile, catalog: Catalog, obligations: list[dict]) -> dict:
    """Where the obligations come from: the copy the approval sealed, or the current profile and catalog."""
    sealed = (task.get("decision") or {}).get("policy") if task["status"] in DECIDED else None
    ids = [item["id"] for item in obligations]
    if not isinstance(sealed, dict):
        return {"source": "computed from the current profile and catalog",
                "profile_fingerprint": task.get("profile_fingerprint"),
                "catalog_version": catalog_version(profile, catalog)}
    for item in obligations:
        item["sealed"] = item["id"] in sealed["obligations"]
    return {"source": "sealed at approval", **sealed,
            "added_since": [oid for oid in ids if oid not in sealed["obligations"]],
            "not_resolved_now": [oid for oid in sealed["obligations"] if oid not in ids]}


def projection(task: Task, profile: Profile, catalog: Catalog, *, problem: dict | None = None,
               changed: list[str] | None = None, root: Path | None = None) -> dict:
    """What task obligations prints, and what the web and the skill read: the intent, each obligation with its status
    and the evidence that satisfies it, what remains, what blocks and why, what is to renew, and the next command."""
    from .criterion_proof import criterion_proofs, criterion_verification, linked_checks
    from .tasks_status import next_command

    relevance = relevance_now(task, profile, catalog, changed)
    obligations = resolve(task, profile, catalog, relevance)
    observations = criterion_proofs(task, profile, root, relevance, include_planned=True)
    links = linked_checks(task)
    proofs = [row for row in observations if row["criterion"] in links]
    _statuses(task, profile, obligations, relevance, problem, proofs)
    intent = intent_of(task)
    verification = criterion_verification(task, intent["criteria"], observations)
    by_id = {item["id"]: item for item in obligations}
    intent["criteria"] = [
        {**criterion, "status": by_id[f"criterion:{criterion['id']}"]["detail"],
         "verification": verification[criterion["id"]]} for criterion in intent["criteria"]
    ]
    blocked = [{"obligation": item["id"], "reason": item["detail"]} for item in obligations if item["status"] == "blocked"]
    outcome = _outcome(task)
    facts = [item for item in obligations if item["kind"] == "fact" and item["status"] != "satisfied"]
    after = next_command(task) if not outcome["terminal"] else None
    from .feature_audit import feature_audit_view

    audit = feature_audit_view(task)
    return {"task": task["id"], "status": task["status"], "outcome": outcome, "intent": intent,
            **({"criterion_proofs": proofs} if proofs else {}),
            **({"audit": audit} if audit is not None else {}),
            "policy": _policy(task, profile, catalog, obligations), "obligations": obligations,
            "remaining": [] if outcome["terminal"] else [item["id"] for item in obligations if item["status"] != "satisfied"],
            "blocked": blocked, "renew": _renewals(task, obligations), "order": {"enforced": ORDER, "free": FREE},
            "next": f"the person answers {facts[0]['trigger']['ref']}: {facts[0]['evidence'].partition(': ')[2]}"
                    if facts and blocked and task["status"] == "reviewed" else after}
