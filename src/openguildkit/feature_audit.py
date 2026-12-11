"""One review by one agent, with shared evidence and findings grouped by review angle.

Entry: feature_audit_template, record_feature_audit, feature_audit_view
Tests: tests/test_task_intent.py
"""

from pathlib import Path

from .errors import OgkError
from .records import Task


def feature_audit_template(consultation: dict) -> dict:
    template = consultation["review_template"]
    return {
        "consultation_id": consultation["id"],
        "summary": template["summary"],
        "evidence_item": template.get("evidence_item"),
        "blocker_item": template.get("blocker_item"),
        "evidence": [],
        "angles": [{**{key: value for key, value in board.items() if key != "evidence"}, "skills": []}
                   for board in template["boards"]],
    }


def _audit_angle(angle: object, evidence: list) -> tuple[dict, list[str]]:
    if not isinstance(angle, dict) or not isinstance(angle.get("id"), str) or "evidence" in angle:
        raise OgkError("OGK-AUDIT-014", "Each audit angle names its ID and uses the shared evidence list.")
    skills = angle.get("skills")
    if not isinstance(skills, list) or not skills or any(
        not isinstance(skill, str) or not skill.strip() or len(skill) > 120 or len(skill.splitlines()) != 1
        for skill in skills
    ):
        raise OgkError("OGK-AUDIT-015", f"Name the skills used for the {angle['id']} angle in its skills list.")
    entry = {key: value for key, value in angle.items() if key != "skills"}
    return {**entry, "evidence": evidence}, list(dict.fromkeys(skill.strip() for skill in skills))


def record_feature_audit(task: Task, audit: dict, root: Path) -> Task:
    from .tasks_review import record_review

    required = {"consultation_id", "summary", "evidence", "angles"}
    if (not isinstance(audit, dict) or not required <= audit.keys() <= required | {"evidence_item", "blocker_item"}
            or not isinstance(audit["evidence"], list) or not isinstance(audit["angles"], list)):
        raise OgkError("OGK-AUDIT-016", "An audit requires consultation_id, summary, evidence and angles. "
                       "Run task template ID --audit.")
    entries = [_audit_angle(angle, audit["evidence"]) for angle in audit["angles"]]
    result = record_review(task, {"consultation_id": audit["consultation_id"], "summary": audit["summary"],
                                  "boards": [entry for entry, _ in entries], "execution": "sequential"}, root)
    result["review"]["audit"] = {"skills": {entry["id"]: skills for entry, skills in entries}}
    return result


def feature_audit_view(task: Task) -> dict | None:
    """One view for the CLI and web, built from the findings and checked evidence in the recorded review."""
    review = task.get("review") or {}
    metadata = review.get("audit")
    if not metadata:
        return None
    from .workflow import blocker_list, objections

    boards = review["boards"]
    evidence = boards[0]["evidence"] if boards else []
    routing = task["consultation"].get("routing", {})
    deliberation = task.get("deliberation")
    open_objections = ([item for item in deliberation["objections"] if item["id"] not in deliberation["agreed"]]
                       if deliberation else objections(review, task["consultation"].get("domains")))
    return {"summary": review["summary"], "evidence": evidence,
            "open_objections": [{"id": item["id"], "from": item["from"], "point": item["point"]}
                                for item in open_objections],
            "blockers": [{"id": item["id"], "point": item["finding"]}
                         for item in blocker_list(task) if not item["resolution"]],
            "angles": [{"id": board["id"], "skills": metadata["skills"][board["id"]],
                        "reasons": routing.get(board["id"], []),
                        "findings": board.get("challenge", {}).get("specialists", []),
                        "open_questions": board["open_questions"]}
                       for board in boards]}
