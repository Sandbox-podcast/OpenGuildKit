"""Arguments shared by task creation and the person's revision of an explicit task intent.

Entry: add_options, revise_options, intent_from
Tests: tests/test_task_intent.py
"""

from .cli_surface import add_by


def add_options(command, criterion_option: str) -> None:
    command.add_argument("--rationale", help="Why this outcome matters.")
    command.add_argument(criterion_option, dest="criteria", action="append", metavar="TEXT",
                         help="Add an acceptance criterion with a stable ID. Repeat for more.")
    command.add_argument("--proof", action="append", metavar="ID=SOURCE",
                         help="Plan evidence before editing: c1=command:1 or c2=manual. Repeat for distinct criteria.")
    command.add_argument("--scope", action="append", metavar="PATH",
                         help="Propose a project path or component. Repeat for more.")
    command.add_argument("--invokes", action="append", metavar="DECISION",
                         help="Reference an onboarding decision. Repeat for more.")


def revise_options(command) -> None:
    add_by(command, required=True)
    command.add_argument("--reason", required=True, help="Why the intent is revised.")
    add_options(command, "--add-criterion")
    command.add_argument("--goal", help="Replace the task goal.")
    command.add_argument("--drop-criterion", action="append", metavar="ID", help="Drop a criterion. Repeat for more.")


def intent_from(args, lane: dict | None, checks: list[str]) -> dict | None:
    if all(value is None for value in (args.rationale, args.criteria, args.proof, args.scope, args.invokes)):
        return None
    from .task_intent import new_intent, plan_proofs, require_full_lane

    require_full_lane(args.id or "new task", args.invokes, lane)
    intent = new_intent(args.rationale, args.criteria or [], args.scope or [], args.invokes or [])
    intent["criteria"] = plan_proofs(intent["criteria"], args.proof, checks)
    return intent
