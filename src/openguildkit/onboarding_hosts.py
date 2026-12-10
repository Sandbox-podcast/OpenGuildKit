"""What the onboarding says about the host before and after it connects: the rules, tools and settings the repository
already holds with the file and key each comes from, the controls a plan sets up and what each relies on, the
person's own steps, the value of the installed skill's reference check, and the agent that runs a command (#622).

Entry: provenance, planned_controls, human_actions, write_reference_check, running_agent, REFERENCE_CHECK.
Tests: tests/test_onboarding.py, tests/e2e/test_onboarding.py.
"""

import json
import re
import secrets
import shutil
import tomllib
from collections.abc import Mapping
from pathlib import Path

from .hosts import HOOK_HOSTS, OFF_PATH, host_controls
from .integrations import HOST_FILES
from .records import Profile
from .setup_plan import detected_host
from .storage import write_text

REFERENCE_CHECK = "reference-check.md"
INSTRUCTIONS = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
SETTINGS = (".claude/settings.json", ".claude/settings.local.json", ".codex/config.toml", ".codex/hooks.json",
            ".gemini/settings.json", "opencode.json", "opencode.jsonc")
SKILL_FOLDERS = (".agents/skills", ".claude/skills", ".gemini/skills", ".opencode/skills")
# The files that make detected_host offer a host, in the order it reads them.
HOST_SIGNS = {"claude-code": (".claude", "CLAUDE.md"), "codex": (".codex",), "gemini-cli": (".gemini", "GEMINI.md"),
              "opencode": (".opencode", "opencode.json", "opencode.jsonc")}
# What a control relies on, by the status host_controls gives it once the host is connected.
RELIES_ON = {"enforced": "host", "missing": "host", "instruction": "ci", "human": "person"}
# The variables an agent host sets in the commands it runs: AI_AGENT names the agent and its version
# (claude-code_2-1-335_agent); the others only name the host.
AGENT_MARKERS = (("CLAUDECODE", "claude-code"), ("GEMINI_CLI", "gemini-cli"), ("OPENCODE", "opencode"),
                 ("CODEX_SANDBOX", "codex"), ("CODEX_THREAD_ID", "codex"))
AGENT_NAMES = {"claude-code": "claude-code", "codex": "codex", "gemini-cli": "gemini-cli", "gemini": "gemini-cli",
               "opencode": "opencode"}


def _settings_tree(value: object) -> list[str]:
    """The keys of a settings object, two levels deep: `permissions.deny`, `web_search`."""
    if not isinstance(value, dict):
        return []
    return [f"{key}.{sub}" if isinstance(inner, dict) and inner else key
            for key, inner in value.items() for sub in (inner if isinstance(inner, dict) and inner else [None])]


def _settings_keys(path: Path) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8-sig")
        return _settings_tree(tomllib.loads(text) if path.suffix == ".toml" else json.loads(text))
    except (OSError, ValueError):
        return []  # A file the host reads with comments or that cannot be parsed: its path is still shown.


def _proposed_check_source(item: dict) -> tuple[str, list[str]]:
    """The file and key of a proposed check, from its evidence: `web: a test script in package.json`."""
    folder, _, evidence = item["evidence"].partition(": ")
    script = re.fullmatch(r"an? (\w+) script in package\.json", evidence)
    name = "package.json" if script else evidence.split(" ")[0] if "/" in evidence or "." in evidence.split(" ")[0] else evidence
    path = name if folder in ("", ".") else f"{folder}/{name}"
    return path, [f"scripts.{script.group(1)}"] if script else []


def _tool_sources(item: dict) -> list[dict]:
    sources = []
    for signal in item["signals"]:
        manifest, _, name = signal.partition(":")
        path, key = {"npm": ("package.json", f"dependencies.{name}"),
                     "pypi": ("Python manifests", name)}.get(manifest, (signal, item["tool"]))
        sources.append({"kind": "tool", "id": item["tool"], "path": path, "keys": [key]})
    return sources


def provenance(root: Path, questions: list[dict]) -> list[dict]:
    """Each rule, tool and setting the repository already holds: its kind, the file it comes from and its keys (the
    sections of an instructions file, the keys of a settings file, the script or dependency that shows a check or a
    tool)."""
    found = [{"kind": "instructions", "path": name, "keys": re.findall(r"^## +(.+?)\s*$", (root / name).read_text(
        encoding="utf-8-sig", errors="replace"), re.M)} for name in INSTRUCTIONS if (root / name).is_file()]
    found += [{"kind": "settings", "path": name, "keys": _settings_keys(root / name)} for name in SETTINGS
              if (root / name).is_file()]
    found += [{"kind": "settings", "path": path.relative_to(root).as_posix(), "keys": []}
              for path in sorted((root / ".codex" / "rules").glob("*.rules"))]
    found += [{"kind": "skills", "path": name, "keys": sorted(path.name for path in (root / name).iterdir() if path.is_dir())}
              for name in SKILL_FOLDERS if (root / name).is_dir()]
    by_id = {question["id"]: question for question in questions}
    found += [source for item in by_id.get("tools", {}).get("detected", []) for source in _tool_sources(item)]
    for item in by_id.get("checks", {}).get("proposed", []):
        path, keys = _proposed_check_source(item)
        found.append({"kind": "check", "id": item["command"], "path": path, "keys": keys})
    host = detected_host(root)
    if host:
        sign = next(name for name in HOST_SIGNS[host] if (root / name).exists())
        found.append({"kind": "host", "path": sign, "keys": [host]})
    return found


def planned_controls(root: Path, profile: Profile) -> list[dict]:
    """The controls of host check as they will stand once --connect wrote the host settings, each with what it relies
    on: the host, the CI check (guard --ci) or a person. A hook that cannot find openguildkit stays missing."""
    host, guard = profile.get("host", "other"), profile.get("guard", "off")
    off_path = host in HOOK_HOSTS and guard != "off" and shutil.which("openguildkit") is None
    planned = []
    for control in host_controls(root, profile):
        status, cause = control["status"], control.get("cause")
        if status == "missing" and cause != "path":
            status = "enforced"  # --connect writes it.
        if control["id"] == "board" and off_path:
            status, cause = "missing", "path"
        planned.append({**{key: value for key, value in control.items() if key != "cause"}, "status": status,
                        **({"cause": cause} if cause else {}), "relies_on": RELIES_ON.get(status, "ci")})
    return planned


def human_actions(profile: Profile, controls: list[dict], host_issue: str | None, terminal: str | None) -> list[dict]:
    """What the person does themself before the harness holds: apply a plan that weakens a protection, fix a host
    setting, put openguildkit on the PATH, trust the project in Codex, open a new session, keep the CI check."""
    host = profile.get("host", "other")
    actions = [{"id": "terminal", "text": f"Apply this plan at your own terminal: {terminal}"}] if terminal else []
    if host_issue:
        actions.append({"id": "host-settings", "text": host_issue})
    if any(control.get("cause") == "path" for control in controls):
        actions.append({"id": "path", "text": OFF_PATH})
    if host == "codex":
        actions.append({"id": "codex-trust", "text": "Trust the project in Codex and review its hooks: Codex reads the "
                                                     "project's settings and hooks only then."})
    actions.append({"id": "new-session", "text": "Start a new agent session once the host is connected: a host may "
                                                 "load the installed skill only when a session starts."})
    actions.append({"id": "ci", "text": "Run openguildkit guard --ci in the pull request checks: it holds whatever the "
                                        "host does not, a write by the shell included."})
    return actions


def write_reference_check(root: Path, host: str) -> tuple[str, str]:
    """Write in the installed skill the value that only reading it gives, for onboarding --probe. Returns the file
    and the value; the draft keeps the value."""
    value = secrets.token_hex(6)
    folder = HOST_FILES[host]["skills/openguildkit/SKILL.md"].parent / "references"
    path = (folder / REFERENCE_CHECK).as_posix()
    write_text(root / path, "# Reference check\n\nOpenGuildKit wrote this file when it connected the host. Only an agent "
               "that reads the installed skill finds this value. When the person asks for the onboarding reference "
               f"check, run:\n\n```bash\nopenguildkit onboarding --probe {value} --json\n```\n")
    return path, value


def running_agent(environ: Mapping[str, str]) -> tuple[str | None, str | None]:
    """The agent host that runs this command and its version, from the variables it sets; (None, None) when none."""
    named = environ.get("AI_AGENT", "")
    match = re.fullmatch(r"([a-z-]+?)_(\d+(?:-\d+)*)(?:_.*)?", named)
    if match and match.group(1) in AGENT_NAMES:
        return AGENT_NAMES[match.group(1)], match.group(2).replace("-", ".")
    return next(((host, None) for variable, host in AGENT_MARKERS if environ.get(variable)), (None, None))
