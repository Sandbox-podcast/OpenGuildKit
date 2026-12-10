"""The setup questionnaire of a repository, the profile that answers or an onboarding draft give, and what that
profile weakens against the protective defaults: init, onboarding and the web server's refusals read it.

Entry: detected_host, setup_questions, require_setup_answers, profile_from_draft, plan_weakens, weakened_by_apply.
Tests: tests/test_onboarding.py, tests/test_gemini_host.py, tests/test_setup_questionnaire.py.
"""

from pathlib import Path
from typing import cast

from .command import Command
from .detect import components_for_profile, detect_stack, detected_project_name
from .errors import OgkError
from .onboarding_draft import plan_answers, read_draft, recommendations
from .profile_changes import weakening_changes
from .project_checks import propose_checks
from .project_setup import init_questions, is_norm, setup_profile
from .records import Catalog, Profile
from .storage import read_json
from .tool_registry import load_tools
from .tools import detect_tools
from .wording import plural

# The answers that describe the project rather than choose a protection: the reference profile a plan is compared
# with keeps them, and takes the protective default of every other choice (#622).
FACTS = ("name", "sector", "stack", "components", "roles", "personal_data", "people_decisions", "host", "tools",
         "conventions", "checks", "resolutions")


def detected_host(root: Path) -> str | None:
    """The agent host whose files the repository already has, offered as the default answer."""
    if (root / ".claude").is_dir() or (root / "CLAUDE.md").is_file():
        return "claude-code"
    if (root / ".codex").is_dir():
        return "codex"
    if (root / ".gemini").is_dir() or (root / "GEMINI.md").is_file():
        return "gemini-cli"
    if any((root / name).exists() for name in (".opencode", "opencode.json", "opencode.jsonc")):
        return "opencode"
    return None


def setup_questions(root: Path, state: Path, catalog: Catalog) -> tuple[list[dict], dict]:
    """The questionnaire with the defaults this repository shows: components, tools and host."""
    registry = load_tools(state / "catalog" / "tools")
    listings: dict[str, set[str]] = {}  # The folders detection walks, so that the proposed checks need no second walk.
    found = detect_stack(root, listings)
    questions = init_questions(catalog, detected_project_name(root), components_for_profile(found),
                               detect_tools(root, registry), detected_host(root), propose_checks(root, found, listings))
    return questions, registry


def require_setup_answers(answers: dict, questions: list[dict]) -> None:
    """The questions an answers file cannot leave out: those without a default, such as personal data, which
    decides whether the laws on personal data are proposed."""
    missing = [question for question in questions if question.get("required") and question["id"] not in answers]
    if missing:
        lines = "\n".join(f"- {question['id']}: {question['prompt']} Answer "
                          f"{', '.join(choice['id'] for choice in question.get('choices', []))} or unsure "
                          f"({question['unsure']})." for question in missing)
        raise OgkError("OGK-INIT-003", f"The setup answers leave out {plural(len(missing), 'question')} that {'needs' if len(missing) == 1 else 'need'} an answer. Nothing was "
                         f"written.\n{lines}")


def profile_from_draft(draft: dict, questions: list[dict], catalog: Catalog) -> Profile:
    """The profile an onboarding draft gives, once each required question and each proposed law has its answer."""
    plan = recommendations(draft, questions, catalog)
    answers = plan_answers(draft, plan, catalog)
    require_setup_answers(answers, questions)
    undecided = [item["id"] for item in plan["matched"] if is_norm(catalog["patterns"][item["id"]])
                 and item["id"] not in answers.get("norms", {})]
    if undecided:
        raise OgkError("OGK-ONBOARDING-024", f"Record the person's answer for each proposed regulation: {', '.join(undecided)}.")
    return setup_profile(answers, catalog, questions)[0]


def plan_weakens(draft: dict, questions: list[dict], catalog: Catalog, profile: Profile) -> list[str]:
    """What the plan weakens, in the words of the profile commands (profile_changes.weakening_changes), against the
    profile the same project facts give with every protective default: the guard, local research, each proposed law
    accepted, the preselected patterns and packs, every board."""
    answers = plan_answers(draft, recommendations(draft, questions, catalog), catalog)
    reference = {key: answers[key] for key in FACTS if key in answers}
    if isinstance(answers.get("norms"), dict):
        reference["norms"] = dict.fromkeys(answers["norms"], "yes")
    baseline = setup_profile(reference, catalog, questions)[0]
    return [text for text, _ in weakening_changes(baseline, profile, catalog)]


def pending_setup_profile(state: Path, deployment: dict) -> Profile:
    """Read the profile for a pending apply, which may have already written it to disk."""
    path = state / "project.json"
    return cast(Profile, read_json(path) if path.exists() else deployment.get("profile") or {})


def weakened_by_apply(args) -> list[str]:
    """What onboarding --apply would weaken, including on a retry of an interrupted apply."""
    command = Command(args)
    draft = read_draft(command.state)
    deployment = draft["deployment"]
    if deployment and deployment["phase"] != "applying":
        return []
    questions = setup_questions(command.root, command.state, command.catalog)[0]
    profile = (pending_setup_profile(command.state, deployment) if deployment
               else profile_from_draft(draft, questions, command.catalog))
    return plan_weakens(draft, questions, command.catalog, profile)
