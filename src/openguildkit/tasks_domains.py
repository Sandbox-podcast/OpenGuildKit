"""task domains: the boards whose domain the files of a change enter, with what their specialists check (#637).

The agent reads a board's knowledge while it implements, the security board's when it touches authentication, and not
only at the consultation. A path enters a board's domain when its words name one of the board's triggers or an
abbreviation of one, when it is a test or documentation file, or when it lies in a component of the profile whose stack
names the board's triggers. It writes nothing. #624 plans one audit that loads such a competence when the context calls
for it: this command names which competence applies.

Entry: domains_options, run_domains, path_domains, PATH_ABBREVIATIONS
Tests: tests/test_tasks_domains.py
"""

import re
from pathlib import Path

from . import short_lane
from .consultation import lens_concerned
from .errors import OgkError
from .questionnaire import as_list
from .records import Catalog, Profile, Task
from .relevance import changed_files
from .routing import normalize_text, trigger_matches
from .storage import print_json
from .tasks_command import TaskCommand

# The words of code paths that stand for a trigger without being one: src/auth/ is authentication, perf/ performance.
PATH_ABBREVIATIONS = {
    "auth": "authentication", "authn": "authentication", "authz": "authorization", "login": "authentication",
    "signin": "authentication", "acl": "access control", "perms": "permission", "crypto": "encryption",
    "creds": "credential", "pwd": "password", "perf": "performance", "infra": "infrastructure",
    "dockerfile": "docker", "db": "database",
}
# How many files a board lists as entering its domain, and how many files the end names as entering none.
SHOWN_PATHS = 5
_CAMEL = re.compile(r"([a-z0-9])([A-Z])")
_PATH_SEPARATORS = re.compile(r"[\\/._\-\s]+")


def domains_options(command) -> None:
    given = command.add_mutually_exclusive_group(required=True)
    given.add_argument("--path", nargs="+", metavar="PATH", help="The project files you change or are about to change.")
    given.add_argument("--changed", action="store_true",
                       help="The files changed since the approved revision, committed or not.")
    command.add_argument("--json", action="store_true", help="Print the boards and their checks as JSON.")


def _path_text(path: str) -> tuple[str, dict[str, str]]:
    """The words of a path as routing reads a brief, each abbreviation replaced by the trigger it stands for, and
    which abbreviation gave which trigger."""
    words, read_as = [], {}
    for word in _PATH_SEPARATORS.split(_CAMEL.sub(r"\1 \2", path)):
        folded = normalize_text(word)
        if folded in PATH_ABBREVIATIONS:
            read_as[PATH_ABBREVIATIONS[folded]] = folded
            folded = PATH_ABBREVIATIONS[folded]
        if folded:
            words.append(folded)
    return " ".join(words), read_as


def _component_reasons(path: str, profile: Profile, boards: dict) -> dict[str, str]:
    """The boards a component's stack names, for a path inside that component's folder."""
    found: dict[str, str] = {}
    for component in profile.get("components", []):
        folder = (component.get("path") or "").strip("/") if isinstance(component, dict) else ""
        if folder and (path == folder or path.startswith(folder + "/")):
            for board_id, words in trigger_matches(boards, ", ".join(component.get("stack", []))).items():
                found.setdefault(board_id, f"in component {component['id']}, whose stack names {', '.join(words)}")
    return found


def path_domains(paths: list[str], catalog: Catalog, profile: Profile) -> dict[str, list[tuple[str, str]]]:
    """The enabled boards whose domain each path enters, in catalog order, each with (path, reason) pairs."""
    enabled = set(profile.get("boards") or catalog["boards"])
    boards = {board_id: board for board_id, board in catalog["boards"].items() if board_id in enabled}
    found: dict[str, list[tuple[str, str]]] = {}
    for path in paths:
        text, read_as = _path_text(path)
        reasons = {board_id: "; ".join(f'"{read_as[trigger]}" stands for {trigger}' if trigger in read_as
                                       else f'names "{trigger}"' for trigger in triggers)
                   for board_id, triggers in trigger_matches(boards, text).items()}
        kind_board, _ = short_lane.board_for([path])
        if kind_board != short_lane.DEFAULT_BOARD and kind_board in boards:
            reasons.setdefault(kind_board, "a test file" if kind_board == short_lane.TESTS_BOARD else "a documentation file")
        for board_id, reason in _component_reasons(path, profile, boards).items():
            reasons.setdefault(board_id, reason)
        for board_id, reason in reasons.items():
            found.setdefault(board_id, []).append((path, reason))
    return {board_id: found[board_id] for board_id in boards if board_id in found}


def _lenses(task: Task, board: dict) -> list[dict]:
    """The board's lenses that concern the task: its pass's when it reviewed the task, the catalog's otherwise."""
    stored = task.get("consultation", {}).get("board_briefs", {}).get(board["id"])
    if stored:
        return [{key: lens[key] for key in ("id", "title", "focus", "checks") if key in lens} for lens in stored["lenses"]]
    answers = task.get("answers", {})
    return [{key: lens[key] for key in ("id", "title", "focus", "checks") if key in lens}
            for lens in board.get("review", {}).get("specialists", [])
            if lens_concerned(lens, as_list(answers.get("surface")), as_list(answers.get("concerns")))]


def _as_project_path(root: Path, value: str) -> str:
    """A path as the project names it: relative to the root, with forward slashes."""
    path = value.replace("\\", "/")
    if Path(value).is_absolute():
        try:
            path = Path(value).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return path
    return path.removeprefix("./")


def _domain_report(task: Task, catalog: Catalog, profile: Profile, paths: list[str]) -> dict:
    reviewed = set(task.get("consultation", {}).get("boards", []))
    domains = path_domains(paths, catalog, profile)
    entered = {path for pairs in domains.values() for path, _ in pairs}
    boards = [{
        "id": board_id, "title": catalog["boards"][board_id]["title"], "reviewed": board_id in reviewed,
        "purpose": catalog["boards"][board_id]["description"],
        "matched_paths": [{"path": path, "reason": reason} for path, reason in pairs],
        "lenses": _lenses(task, catalog["boards"][board_id]),
    } for board_id, pairs in domains.items()]
    return {"task": task["id"], "paths": len(paths), "boards": boards,
            "outside": [path for path in paths if path not in entered]}


def _board_lines(task_id: str, board: dict) -> list[str]:
    """One board's part of the text: the files that enter its domain, then each lens with its checks (its focus when
    it names none); --json gives the focus of every lens."""
    entered = [f"{item['path']} ({item['reason']})" for item in board["matched_paths"][:SHOWN_PATHS]]
    more = len(board["matched_paths"]) - SHOWN_PATHS
    lines = ["", f"## {board['id']}: {board['title']} ({'reviewed' if board['reviewed'] else 'did not review'} this task)",
             f"Entered by: {', '.join(entered)}{f', and {more} more files' if more > 0 else ''}.",
             board["purpose"], "What its specialists check:"]
    lines.extend(f"- {lens['title']}: {' '.join(lens.get('checks') or [lens['focus']])}" for lens in board["lenses"])
    if board["reviewed"]:
        lines.append(f"Its pass, with the rules of its packs that concern the task: openguildkit task brief {task_id} "
                     f"--board {board['id']}.")
    else:
        lines.append("It did not review this task: apply what it checks, and if the change needs its review, stop and "
                     "tell the person, as for any change of scope.")
    return lines


def _print_report(report: dict) -> None:
    boards, outside = report["boards"], report["outside"]
    if not boards:
        print(f"Files read: {report['paths']}. They enter no board's domain.")
        return
    print(f"Files read: {report['paths']}. Boards whose domain they enter: {len(boards)}. Read what each one checks "
          "before you change these files.")
    for board in boards:
        print("\n".join(_board_lines(report["task"], board)))
    if outside:
        named = ", ".join(outside[:SHOWN_PATHS]) + (f", and {len(outside) - SHOWN_PATHS} more" if len(outside) > SHOWN_PATHS else "")
        print(f"\nIn no board's domain: {named}.")
    print("A board's methods and references: openguildkit brains --id BOARD.")


def run_domains(command: TaskCommand) -> None:
    """The boards whose domain the given or changed files enter, with what their specialists check."""
    args, root, task = command.args, command.root, command.task
    if args.changed:
        changed = changed_files(root, task)
        if changed is None:
            raise OgkError("OGK-ROUTE-016", f"--changed compares the files with the revision the person approved, and task "
                                            f"{task['id']} has none Git can compare (not approved yet, or a project "
                                            f"outside Git): name the files with openguildkit task domains {task['id']} "
                                            "--path PATH.")
        paths = changed
    else:
        paths = list(dict.fromkeys(_as_project_path(root, value) for value in args.path))
    report = _domain_report(task, command.catalog, command.profile, paths)
    if args.json:
        print_json(report)
    elif not paths:
        print(f"No file changed since the approved revision of {task['id']}.")
    else:
        _print_report(report)
