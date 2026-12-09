"""Runs the shared project onboarding from an agent or the local web interface.

Entry: run.
Tests: tests/test_onboarding.py, tests/e2e/test_onboarding.py.
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import cast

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
from .integrations import HOST_FILES, VERSION_FILE, install_agent_files, packaged_file
from .lock import build_lock, installed_catalog, read_lock, write_lock
from .onboarding_draft import (
    answer_draft,
    decorate_questions,
    draft_path,
    edit_draft,
    first_blocked,
    next_onboarding_step,
    read_draft,
    recommendations,
    save_draft,
)
from .onboarding_record import RECORD_FILE, record_first_check, write_record
from .project_instructions import initialize, sync_instructions
from .project_rules import require_resolved_conflicts, rule_plan
from .records import Catalog, Profile
from .setup_plan import plan_weakens, profile_from_draft, setup_questions
from .shell import shell_command
from .storage import canonical_sha256, print_json, project_lock, read_json
from .terminal import typed

_HOST_PATHS = {
    "claude-code": (CLAUDE_SETTINGS_FILE,),
    "codex": (CODEX_HOOKS_FILE, CODEX_RULES_FILE, CODEX_CONFIG_FILE),
    "gemini-cli": (Path("GEMINI.md"), GEMINI_SETTINGS_FILE),
}


# The files apply writes, before --connect writes the host settings and the skill: --abandon refuses once one changed.
_APPLY_PATHS = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".openguildkit/.gitignore", ".openguildkit/project.json",
                ".openguildkit/catalog.lock.json", f".openguildkit/{RECORD_FILE}")


def _snapshot(command: Command, draft: dict, questions: list[dict]) -> dict:
    if draft["deployment"]:
        draft = {**draft, "deployment": {key: value for key, value in draft["deployment"].items() if key != "profile"}}
    result = {"draft": draft, "initialized": (command.state / "project.json").is_file()}
    if not draft["deployment"]:
        plan = recommendations(draft, questions, command.catalog)
        upcoming = next_onboarding_step(draft, questions, plan, command.catalog)
        result.update(next=upcoming, blocked=first_blocked(draft, questions, plan, command.catalog),
                      existing=_existing(command))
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
                                    f".openguildkit/{RECORD_FILE}")]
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


def _setup_apply_command(command: Command, approval: str) -> str:
    return shell_command(["openguildkit", "--project", str(command.root), "onboarding", "--apply", approval])


def _preview_setup_plan(command: Command, draft: dict, profile: Profile, questions: list[dict], *,
                        require_host: bool = False) -> dict:
    files = _files(command, profile)
    plan = rule_plan(profile, command.catalog)
    key = canonical_sha256({"profile": profile, "plan": plan, "files": files, "source": draft["source"]})
    weakens = plan_weakens(draft, questions, command.catalog, profile)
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
            "host_issue": host_issue, "source": draft["source"], "weakens": weakens, "needs_terminal": bool(weakens),
            "terminal_command": _setup_apply_command(command, key) if weakens else None,
            "files": [{key: value for key, value in item.items() if key != "previous"} for item in files]}


def _confirm_weakening(command: Command, approval: str, weakens: list[str]) -> None:
    """A plan that weakens a protection is the person's to apply: they type its short ID at a terminal, as for
    task decide. Without a terminal the refusal gives the whole command to copy; nothing is written."""
    what = "; ".join(weakens)
    refusal = OgkError("OGK-ONBOARDING-025", f"This setup weakens a protection ({what}): the person applies it at an "
                       f"interactive terminal with {_setup_apply_command(command, approval)} Nothing was written.")
    typed(approval[:8], f"This setup weakens a protection of the project ({what}). Type {approval[:8]} to apply it: ",
          refusal=refusal, cancelled="Setup cancelled. Nothing was written.")


def _fingerprint(target: Path) -> str | None:
    """The fingerprint of a file as the preview saw it, None when it does not exist."""
    return canonical_sha256(target.read_bytes().hex()) if target.is_file() else None


def _host_files(command: Command, profile: Profile) -> dict[str, str | None]:
    """The host settings --connect merges into, with their fingerprints now."""
    paths = _HOST_PATHS.get(profile.get("host", "other"), ())
    return {path.as_posix(): _fingerprint(command.root / path) for path in paths}


def _resumed_profile(command: Command, deploy: dict, live: Catalog) -> Profile:
    """The approved profile of an interrupted apply, checked again as the first attempt checked it: its fingerprint,
    its conflicts and the rules the installed catalog gives it."""
    profile_path = command.state / "project.json"
    profile = cast(Profile, read_json(profile_path) if profile_path.exists() else deploy.get("profile") or {})
    if canonical_sha256(profile) != deploy["profile_sha256"]:
        if profile_path.exists():
            raise OgkError("OGK-ONBOARDING-015", "The project profile differs from the one approved in this draft.")
        raise OgkError("OGK-ONBOARDING-026", "The profile saved in the draft differs from the approved plan, so it is not "
                       "written. Run openguildkit onboarding --abandon, then review a new plan with openguildkit "
                       "onboarding --preview.")
    _files(command, profile)
    require_resolved_conflicts(profile, live)
    if canonical_sha256(rule_plan(profile, live)) != deploy["plan_sha256"]:
        raise OgkError("OGK-ONBOARDING-027", "The installed catalog changes the approved rules: OpenGuildKit or the project "
                       f"catalog changed since the approval. Restore it and run openguildkit onboarding --apply "
                       f"{deploy['approval']} again, or run openguildkit onboarding --abandon and review a new plan.")
    return profile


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
            profile = _resumed_profile(command, deploy, live)
        else:
            profile = profile_from_draft(draft, questions, live)
            preview = _preview_setup_plan(command, draft, profile, questions, require_host=True)
            if profile_path.exists() or approval != preview["confirm"]:
                raise OgkError("OGK-ONBOARDING-014", "The setup changed since the preview. Review the current plan before applying it.")
            require_resolved_conflicts(profile, live)
            if preview["weakens"]:
                _confirm_weakening(command, approval, preview["weakens"])
            deploy = {"approval": approval, "profile_sha256": canonical_sha256(profile), "phase": "applying",
                      "profile": profile, "plan_sha256": canonical_sha256(rule_plan(profile, live)),
                      "files": {item["path"]: item["previous"] for item in _files(command, profile)
                                if item["path"] in _APPLY_PATHS},
                      "host_files": _host_files(command, profile)}
            draft["deployment"] = deploy
            save_draft(state, draft)
        if profile_path.exists():
            sync_instructions(root, profile, live)
        else:
            initialize(root, state, profile, live)
        write_lock(state, build_lock(profile, live, bundled, read_lock(state)))
        write_record(state, profile, draft["source"])
        deploy["phase"] = "installed"
        deploy.pop("profile", None)
        save_draft(state, draft)


def _abandon(command: Command, draft: dict) -> dict:
    """Leave an approved setup that wrote nothing in the repository yet: the answers stay and the review comes back."""
    deploy = draft["deployment"]
    if not deploy:
        raise OgkError("OGK-ONBOARDING-029", "No approved setup waits in this draft: there is nothing to abandon.")
    if deploy["phase"] != "applying":
        raise OgkError("OGK-ONBOARDING-031", "The harness is already installed: continue with openguildkit onboarding --json, "
                       "or change it with openguildkit profile.")
    written = [path for path, previous in deploy["files"].items() if _fingerprint(command.root / path) != previous]
    if written:
        raise OgkError("OGK-ONBOARDING-030", f"The approved setup already wrote {', '.join(written)}. Resume it with "
                       f"openguildkit onboarding --apply {deploy['approval']}, or restore these files (git restore, "
                       "or delete a file it created) and abandon again.")
    return {**draft, "deployment": None, "step": "review", "revision": draft["revision"] + 1}


def _connections(command: Command, draft: dict, accepted: str | None) -> None:
    root, profile = command.root, command.profile
    host = profile.get("host", "other")
    _files(command, profile)
    current = _host_files(command, profile)
    expected = draft["deployment"].get("host_files", {})
    changed = [path for path, fingerprint in current.items() if fingerprint != expected.get(path)]
    if changed and accepted != canonical_sha256(current)[:12]:
        raise OgkError("OGK-ONBOARDING-028", f"{', '.join(changed)} changed since the approved preview, and connecting "
                       "merges the host settings into it. Show the person the change; once they accept the files as "
                       f"they are now, run openguildkit onboarding --connect {canonical_sha256(current)[:12]}")
    files = apply_host_settings(root, profile)
    report = install_agent_files(root, host)
    controls = host_controls(root, profile)
    draft["deployment"].update(phase="connected", host=host, controls=controls,
                               written=[*(f"Wrote {path}" for path in files),
                                        *(f"{item['file']}: {item['action']}" for item in report)],
                               host_check_passed=all(control["status"] != "missing" for control in controls),
                               host_files=_host_files(command, profile))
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
        record_first_check(command.state, draft["deployment"]["seconds_to_first_check"], command.profile.get("host", "other"))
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
        _connections(command, draft, command.args.connect if isinstance(command.args.connect, str) else None)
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


def _edit_setup_answers(command: Command, draft: dict, questions: list[dict]) -> dict:
    args = command.args
    if (command.state / "project.json").is_file() and not draft["deployment"]:
        raise OgkError("OGK-ONBOARDING-020", "This repository already has a profile. Use profile export to onboard a second repository.")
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
        return _preview_setup_plan(command, draft, profile_from_draft(draft, questions, command.catalog), questions)
    elif args.apply:
        _apply_setup_plan(command, draft, questions, args.apply)
    elif args.abandon:
        draft = _abandon(command, draft)
        save_draft(command.state, draft)
    elif args.connect or args.verify or args.probe:
        _finish(command, draft, "connect" if args.connect else "verify" if args.verify else "probe")
    return _snapshot(command, draft, questions)


def run(command: Command) -> None:
    """Use a separate draft lock: applying an approved deployment also takes the existing project lock."""
    args = command.args
    edits = (args.save or args.answer or args.import_profile or args.apply or args.connect or args.verify or args.probe
             or args.abandon)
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
        for text in result["weakens"]:
            print(f"  weakens  {text}")
        if result["host_issue"]:
            print(result["host_issue"])
        elif result["needs_terminal"]:
            print(f"This plan weakens a protection: the person applies it at their terminal: {result['terminal_command']}")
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
