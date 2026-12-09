"""Runs the shared project onboarding from an agent or the local web interface.

Entry: run.
Tests: tests/test_onboarding.py, tests/e2e/test_onboarding.py.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from .check_cli import check_status
from .clock import real_now
from .command import Command
from .errors import OgkError
from .hosts import (
    CLAUDE_SETTINGS_FILE,
    CODEX_CONFIG_FILE,
    CODEX_HOOKS_FILE,
    CODEX_RULES_FILE,
    GEMINI_SETTINGS_FILE,
    apply_host_settings,
    codex_search_update,
    host_controls,
)
from .init_cli import require_setup_answers, setup_questions
from .integrations import HOST_FILES, VERSION_FILE, install_agent_files, packaged_file
from .lock import build_lock, installed_catalog, read_lock, write_lock
from .onboarding_draft import (
    answer_draft,
    decorate_questions,
    draft_path,
    edit_draft,
    next_onboarding_step,
    plan_answers,
    read_draft,
    recommendations,
    save_draft,
)
from .project_instructions import initialize, sync_instructions
from .project_rules import require_resolved_conflicts, rule_plan
from .project_setup import is_norm, setup_profile
from .records import Catalog, Profile
from .storage import canonical_sha256, print_json, project_lock, read_json, write_json

PROFILE_RECORD = "onboarding-profile.json"
_HOST_PATHS = {
    "claude-code": (CLAUDE_SETTINGS_FILE,),
    "codex": (CODEX_HOOKS_FILE, CODEX_RULES_FILE, CODEX_CONFIG_FILE),
    "gemini-cli": (Path("GEMINI.md"), GEMINI_SETTINGS_FILE),
}


def _snapshot(command: Command, draft: dict, questions: list[dict]) -> dict:
    if draft["deployment"]:
        draft = {**draft, "deployment": {key: value for key, value in draft["deployment"].items() if key != "profile"}}
    result = {"draft": draft, "initialized": (command.state / "project.json").is_file()}
    if not draft["deployment"]:
        plan = recommendations(draft, questions, command.catalog)
        upcoming = next_onboarding_step(draft, questions, plan, command.catalog)
        result.update(next=upcoming, existing=_existing(command))
        question = upcoming.get("question", {}).get("id")
        if question in ("patterns", "packs"):
            result["recommendations"] = {key: plan[key] for key in ("matched", "suggested", "recommended_packs")}
        if command.args.questions:
            result["questions"] = decorate_questions(questions)
    return result


def _existing(command: Command) -> list[str]:
    paths = ["AGENTS.md", "CLAUDE.md", "GEMINI.md", ".agents/skills", ".opencode", "opencode.json", "opencode.jsonc",
             *(path.as_posix() for group in _HOST_PATHS.values() for path in group)]
    return [path for path in dict.fromkeys(paths) if (command.root / path).exists()]


def _files(command: Command, profile: Profile) -> list[dict]:
    host = profile.get("host", "other")
    skill = HOST_FILES[host]
    paths = [Path(name) for name in ("AGENTS.md", "CLAUDE.md", ".openguildkit/.gitignore",
                                    ".openguildkit/project.json", ".openguildkit/catalog.lock.json",
                                    f".openguildkit/{PROFILE_RECORD}")]
    hooks = (CODEX_HOOKS_FILE, GEMINI_SETTINGS_FILE)
    paths.extend(path for path in _HOST_PATHS.get(host, ()) if path not in hooks or profile.get("guard") != "off")
    paths.extend(skill.values())
    paths.extend(path.parents[1 if path.parent.name == "references" else 0] / VERSION_FILE for path in skill.values())
    sources = {path: name for name, path in skill.items()}
    result = []
    for path in dict.fromkeys(paths):
        target = command.root / path
        if not target.resolve().is_relative_to(command.root):
            raise OgkError("OGK-ONBOARDING-012", f"Setup cannot write outside the project: {path.as_posix()}")
        source = sources.get(path)
        previous = target.read_bytes() if target.is_file() else None
        action = "create"
        if previous is not None:
            if source is not None:
                contents = previous.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n")
                action = "unchanged" if contents == packaged_file(source).encode("utf-8") else "keep"
            else:
                action = "replace" if path == CODEX_RULES_FILE else "merge"
        result.append({"path": path.as_posix(), "action": action,
                       "previous": canonical_sha256(previous.hex()) if previous is not None else None})
    return result


def _profile_from_draft(draft: dict, questions: list[dict], catalog: Catalog) -> Profile:
    plan = recommendations(draft, questions, catalog)
    answers = plan_answers(draft, plan, catalog)
    require_setup_answers(answers, questions)
    undecided = [item["id"] for item in plan["matched"] if is_norm(catalog["patterns"][item["id"]])
                 and item["id"] not in answers.get("norms", {})]
    if undecided:
        raise OgkError("OGK-ONBOARDING-024", f"Record the person's answer for each proposed regulation: {', '.join(undecided)}.")
    return setup_profile(answers, catalog, questions)[0]


def _preview_setup_plan(command: Command, draft: dict, profile: Profile, *, require_host: bool = False) -> dict:
    files = _files(command, profile)
    plan = rule_plan(profile, command.catalog)
    key = canonical_sha256({"profile": profile, "plan": plan, "files": files, "source": draft["source"]})
    host = profile.get("host", "other")
    host_issue = None
    if host == "codex":
        try:
            codex_search_update(command.root, profile.get("research", "local-only") == "local-only")
        except OgkError as error:
            if require_host:
                raise
            host_issue = str(error)
    return {**plan, "confirm": key, "host": host, "guard": profile.get("guard", "off"),
            "hook_available": host in _HOST_PATHS and profile.get("guard", "off") != "off",
            "host_issue": host_issue, "source": draft["source"],
            "files": [{key: value for key, value in item.items() if key != "previous"} for item in files]}


def _apply_setup_plan(command: Command, draft: dict, questions: list[dict], approval: str) -> None:
    state, root = command.state, command.root
    with project_lock(state):
        live, bundled = installed_catalog(command.args, state)
        profile_path = state / "project.json"
        deploy = draft["deployment"]
        if deploy:
            if approval != deploy["approval"]:
                raise OgkError("OGK-ONBOARDING-013", "The deployment no longer matches the approved setup plan.")
            if deploy["phase"] != "applying":
                return
            profile = deploy["profile"]
            _files(command, profile)
        else:
            profile = _profile_from_draft(draft, questions, live)
            _refuse_installed(command, draft)
            preview = _preview_setup_plan(command, draft, profile, require_host=True)
            if approval != preview["confirm"]:
                raise OgkError("OGK-ONBOARDING-014", "The setup changed since the preview. Review the current plan before applying it.")
            require_resolved_conflicts(profile, live)
            deploy = {"approval": approval, "profile_sha256": canonical_sha256(profile), "phase": "applying",
                      "profile": profile}
            draft["deployment"] = deploy
            save_draft(state, draft)
        if profile_path.exists():
            if canonical_sha256(read_json(profile_path)) != deploy["profile_sha256"]:
                raise OgkError("OGK-ONBOARDING-015", "The project profile differs from the one approved in this draft.")
            sync_instructions(root, profile, live)
        else:
            initialize(root, state, profile, live)
        write_lock(state, build_lock(profile, live, bundled, read_lock(state)))
        write_json(state / PROFILE_RECORD, {"schema_version": 1, "profile_sha256": deploy["profile_sha256"],
                                            "source": draft["source"]})
        deploy["phase"] = "installed"
        deploy.pop("profile", None)
        save_draft(state, draft)


def _connections(command: Command, draft: dict) -> None:
    root, profile = command.root, command.profile
    host = profile.get("host", "other")
    _files(command, profile)
    files = apply_host_settings(root, profile)
    report = install_agent_files(root, host)
    controls = host_controls(root, profile)
    draft["deployment"].update(phase="connected", host=host, controls=controls,
                               written=[*(f"Wrote {path}" for path in files),
                                        *(f"{item['file']}: {item['action']}" for item in report)],
                               host_check_passed=all(control["status"] != "missing" for control in controls))
    draft["deployment"].pop("check", None)
    draft["deployment"].pop("probe", None)
    save_draft(command.state, draft)


def _verify_setup_installation(command: Command, draft: dict) -> None:
    command.args.format = "text"
    previous_json = command.args.json
    command.args.json = False
    try:
        result = check_status(command.args, command.root, {})
    finally:
        command.args.json = previous_json
    controls = host_controls(command.root, command.profile)
    host_passes = all(control["status"] != "missing" for control in controls)
    passed = result["passes"] and host_passes
    phase = ("ready" if draft["deployment"].get("probe") else "verified") if passed else "connected"
    if passed and draft.get("started_at") and "seconds_to_first_check" not in draft["deployment"]:
        elapsed = (real_now() - datetime.fromisoformat(draft["started_at"])).total_seconds()
        draft["deployment"]["seconds_to_first_check"] = max(0, round(elapsed))
    if not passed:
        draft["deployment"].pop("probe", None)
    draft["deployment"].update(phase=phase,
                               check=result, controls=controls, host_check_passed=host_passes)
    save_draft(command.state, draft)


def _probe(command: Command, draft: dict) -> None:
    host = command.profile.get("host", "other")
    files = HOST_FILES[host]
    skill = [(source, command.root / target) for source, target in files.items() if source.startswith("skills/")]
    if not all(path.is_file() and path.read_text(encoding="utf-8-sig") == packaged_file(source) for source, path in skill):
        raise OgkError("OGK-ONBOARDING-016", "The installed OpenGuildKit skill is missing or differs from this release.")
    _verify_setup_installation(command, draft)
    if not draft["deployment"]["check"]["passes"] or not draft["deployment"]["host_check_passed"]:
        return
    draft["deployment"].update(phase="ready", probe={"host": host, "skill": "openguildkit", "passes": True})
    save_draft(command.state, draft)


def _finish(command: Command, draft: dict, action: str) -> None:
    deploy = draft["deployment"]
    allowed = {"connect": ("installed", "connected", "verified", "ready"),
               "verify": ("connected", "verified", "ready"), "probe": ("verified", "ready")}
    if not deploy or deploy["phase"] not in allowed[action]:
        raise OgkError("OGK-ONBOARDING-017", "Complete the preceding onboarding step first. Read the current draft to resume.")
    if action == "connect":
        # The host installer and its MCP permissions use the project lock themselves.
        _connections(command, draft)
    else:
        with project_lock(command.state):
            {"verify": _verify_setup_installation, "probe": _probe}[action](command, draft)


def _import_answers(command: Command, draft: dict, path: Path) -> dict:
    imported = read_json(path)
    answers = dict(imported)
    norms = answers.pop("norms", {})
    if not isinstance(norms, dict):
        raise OgkError("OGK-ONBOARDING-019", "The imported norms must be an object.")
    previous_revision = draft["revision"]
    draft = edit_draft(draft, {"answers": {**draft["answers"], **answers}, "step": "q:name",
                               "norms": {key: {"answer": value} if isinstance(value, str) else value
                                         for key, value in norms.items()}}, command.args.revision)
    draft["source"] = {"name": path.name, "sha256": canonical_sha256(imported)}
    if draft["revision"] == previous_revision:
        draft["revision"] += 1
    return draft


def _refuse_installed(command: Command, draft: dict) -> None:
    """A profile written outside this draft (init, another session) is never a plan to preview or apply again."""
    if (command.state / "project.json").exists() and not draft["deployment"]:
        raise OgkError("OGK-ONBOARDING-020", "This repository already has a profile. Use profile export to onboard a second repository.")


def _edit_setup_answers(command: Command, draft: dict, questions: list[dict]) -> dict:
    args = command.args
    _refuse_installed(command, draft)
    if args.save:
        value = read_json(args.save)
        return edit_draft(draft, value, value.get("revision"))
    if args.import_profile:
        return _import_answers(command, draft, args.import_profile)
    if args.revision != draft["revision"]:
        raise OgkError("OGK-ONBOARDING-022", "Read the current draft and pass its revision to record an answer.")
    if args.value is None:
        raise OgkError("OGK-ONBOARDING-023", "Use --value to record the answer shown in the questionnaire.")
    try:
        value = json.loads(args.value)
    except json.JSONDecodeError:
        value = args.value
    return answer_draft(draft, args.answer, value, questions, command.catalog)


def _run_onboarding(command: Command, draft: dict, questions: list[dict]) -> dict:
    args = command.args
    if args.save or args.answer or args.import_profile:
        draft = _edit_setup_answers(command, draft, questions)
        result = _snapshot(command, draft, questions)
        save_draft(command.state, draft)
        return result
    elif args.preview:
        _refuse_installed(command, draft)
        return _preview_setup_plan(command, draft, _profile_from_draft(draft, questions, command.catalog))
    elif args.apply:
        _apply_setup_plan(command, draft, questions, args.apply)
    elif args.connect or args.verify or args.probe:
        _finish(command, draft, "connect" if args.connect else "verify" if args.verify else "probe")
    return _snapshot(command, draft, questions)


def run(command: Command) -> None:
    """Use a separate draft lock: applying an approved deployment also takes the existing project lock."""
    args = command.args
    edits = args.save or args.answer or args.import_profile or args.apply or args.connect or args.verify or args.probe
    state = command.state
    questions = setup_questions(command.root, state, command.catalog)[0]
    if edits:
        with project_lock(draft_path(state).parent):
            result = _run_onboarding(command, read_draft(state), questions)
    else:
        result = _run_onboarding(command, read_draft(state), questions)
    if args.json:
        print_json(result)
    elif args.preview:
        print(f"Review setup for {result['host']} with guard {result['guard']} ({result['rule_count']} rules).")
        for item in result["files"]:
            print(f"  {item['action']:9} {item['path']}")
        if result["host_issue"]:
            print(result["host_issue"])
        else:
            print(f"After approval: openguildkit onboarding --apply {result['confirm']}")
    else:
        draft = result["draft"]
        step = result.get("next", {})
        print(f"Setup draft revision {draft['revision']}.")
        if "question" in step:
            print(step["question"]["prompt"])
        elif "norm" in step:
            print(f"Does this rule apply? {step['norm']['id']}")
        elif draft["deployment"]:
            print(f"Deployment: {draft['deployment']['phase']}")
        else:
            print("Review the plan with openguildkit onboarding --preview.")
        print("Use openguildkit onboarding --json for the complete question or deployment results.", file=sys.stderr)
