#!/usr/bin/env python3
"""Replay the setup scenarios of #667 on a disposable fixture and report what a script can measure.

Each scenario runs the real `openguildkit onboarding` commands in separate processes on a temporary repository that
holds one line of `AGENTS.md` (plus the files the scenario names). Nothing else is read or recorded: no secrets, no
repository content, only step names, durations, counts and fingerprints.

The durations are the script's, not a person's: they exclude reading, thinking, the host session and the browser.
`first_request_recorded` is a proxy for the first useful result (the task draft a first request creates); the result
itself needs a live agent. See docs/onboarding-replay-results.md.

Usage: python scripts/onboarding_replay.py [--json] [--host HOST ...] [--scenario NAME ...]
"""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOSTS = ("claude-code", "codex", "gemini-cli", "opencode", "other")
SCENARIOS = ("fresh-express", "expert-personalised", "team-profile", "interrupted", "recoverable-error",
             "terminal-approval", "no-connector", "determinism")
AGENT_MARKERS = ("AI_AGENT", "CLAUDECODE", "GEMINI_CLI", "OPENCODE", "CODEX_SANDBOX", "CODEX_THREAD_ID")
# Questions that name the project; every other answer is a technical decision the person could be spared.
IDENTITY = {"express", "name", "sector", "personal_data"}
TARGET_VERIFIED_SECONDS, TARGET_FIRST_VALUE_SECONDS = 120, 300
SRC = Path(__file__).resolve().parent.parent / "src"


class Session:
    """One temporary repository, the commands run on it and what they cost."""

    def __init__(self, root: Path, name: str = "repo", with_command: bool = True):
        self.root, self.project = root, root / name
        self.project.mkdir()
        (self.project / "AGENTS.md").write_text("# Team instructions\n", encoding="utf-8")
        self.steps: list[dict] = []
        self.revision = 0
        self.answers = 0
        self.technical = 0
        self.stalled: list[str] = []
        self.environment = self._environment(with_command)

    def _environment(self, with_command: bool) -> dict:
        environment = {**os.environ, **{name: "" for name in AGENT_MARKERS}}
        environment["PYTHONPATH"] = str(SRC) + os.pathsep + environment.get("PYTHONPATH", "")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        if with_command:  # The command the hooks of the host run; the real one comes from pipx or uv tool.
            shim = self.root / "bin"
            shim.mkdir(exist_ok=True)
            windows = os.name == "nt"
            command = shim / ("openguildkit.cmd" if windows else "openguildkit")
            command.write_text("@python -m openguildkit %*\n" if windows else '#!/bin/sh\nexec python3 -m openguildkit "$@"\n',
                               encoding="utf-8")
            command.chmod(0o755)
            environment["PATH"] = str(shim) + os.pathsep + environment["PATH"]
        return environment

    def run(self, label: str, *arguments: str, stdin: str = "") -> dict:
        started = time.perf_counter()
        process = subprocess.run([sys.executable, "-m", "openguildkit", "--project", str(self.project), *arguments],
                                 capture_output=True, text=True, encoding="utf-8", input=stdin,
                                 env=self.environment, timeout=180, check=False)
        try:
            payload = json.loads(process.stdout) if process.stdout.strip().startswith("{") else None
        except ValueError:
            payload = None
        step = {"step": label, "seconds": round(time.perf_counter() - started, 3), "exit": process.returncode}
        code = next((word for word in process.stderr.split() if word.startswith("[OGK-")), "")
        if code:
            step["error"] = code.strip("[]:")
        self.steps.append(step)
        return {"payload": payload, "exit": process.returncode, "stdout": process.stdout, "stderr": process.stderr, "step": step}

    def onboarding(self, label: str, *arguments: str, stdin: str = "") -> dict:
        return self.run(label, "onboarding", *arguments, "--json", stdin=stdin)

    def answer(self, field: str, value) -> dict:
        text = value if isinstance(value, str) else json.dumps(value)
        result = self.onboarding(f"answer {field}", "--answer", field, "--value", text, "--revision", str(self.revision))
        if result["payload"] and "draft" in result["payload"]:
            self.revision = result["payload"]["draft"]["revision"]
            self.answers += 1
            if field not in IDENTITY:
                self.technical += 1
        return result

    def answer_all(self, values: dict) -> dict:
        result = {}
        for field, value in values.items():
            result = self.answer(field, value)
        return result

    def accept_defaults(self, state: dict, limit: int = 60) -> dict:
        """Answer each remaining question with its default, as a person who accepts what is proposed.

        A multi-select with no default (the preselection of patterns has none the CLI can send back) stops the walk and
        is recorded in `self.stalled`: an answer of `[]` would mean "none" and weaken the plan.
        """
        for _ in range(limit):
            key = state["payload"]["next"]["key"]
            if key == "review":
                return state
            if key.startswith("norm:"):
                state = self.answer(key, "yes")
                continue
            question = state["payload"]["next"]["question"]
            choices = [choice["id"] for choice in question.get("choices", [])]
            default = question.get("default")
            if default is None and question["type"] == "multi-select":
                self.stalled.append(question["id"])
                break
            state = self.answer(question["id"], default if default is not None else choices[0] if choices else "")
        return state

    def deploy(self, host: str) -> dict:
        """Preview, apply, connect, verify and answer the reference check; returns the plan and the outcomes."""
        plan = self.onboarding("preview", "--preview")["payload"]
        applied = self.onboarding("apply", "--apply", plan["confirm"])
        connected = self.onboarding("connect", "--connect")
        verified = self.onboarding("verify", "--verify")
        deployment = (verified["payload"] or {}).get("draft", {}).get("deployment", {})
        if deployment.get("check", {}).get("passes"):
            probe = reference_value(self.project, host)
            if probe:
                self.onboarding("probe", "--probe", probe)
        return {"plan": plan, "applied": applied, "connected": connected, "verified": verified, "deployment": deployment}

    def seconds(self, *labels: str) -> float:
        return round(sum(step["seconds"] for step in self.steps if not labels or step["step"].split()[0] in labels), 3)


def reference_value(project: Path, host: str) -> str:
    folder = ".claude" if host == "claude-code" else ".agents"
    path = project / folder / "skills" / "openguildkit" / "references" / "reference-check.md"
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    marker = "onboarding --probe "
    return text.split(marker, 1)[1].split()[0] if marker in text else ""


def first_request(session: Session) -> dict:
    """The proxy for the first useful result: the first request becomes a task draft the person can read."""
    created = session.run("first_request_recorded new", "task", "new", "Add a status value to the status command",
                          "--id", "first-request")
    shown = session.run("first_request_recorded show", "task", "show", "first-request")
    return {"recorded": created["exit"] == 0 and shown["exit"] == 0}


def outcome(session: Session, result: dict, host: str) -> dict:
    """The numbers the issue asks for, for one complete installation."""
    deployment = result["deployment"]
    check = deployment.get("check", {})
    setup = session.seconds("answer", "preview", "apply", "connect", "verify", "probe")
    value = first_request(session)
    attempts = [step for step in session.steps if step["step"] in ("apply", "connect", "verify")]
    return {
        "host": host,
        "harness_verified": bool(check.get("passes")),
        "first_attempt_success": all(step["exit"] == 0 for step in attempts) and bool(check.get("passes")),
        "script_seconds_to_verified_harness": setup,
        "product_seconds_to_first_check": deployment.get("seconds_to_first_check"),
        "first_request_recorded": value["recorded"],
        "script_seconds_to_first_request": session.seconds(),
        "questions_answered": session.answers,
        "questions_without_a_sendable_default": session.stalled,
        "technical_decisions": session.technical,
        "failed_steps": [step for step in session.steps if step["exit"] != 0],
        "targets": {"express_seconds": TARGET_VERIFIED_SECONDS, "first_value_seconds": TARGET_FIRST_VALUE_SECONDS},
    }


def express_answers(host: str) -> dict:
    return {"express": "true", "name": "Support portal", "sector": "general", "personal_data": "no", "host": host}


def fresh_express(root: Path, host: str) -> dict:
    session = Session(root)
    session.answer_all(express_answers(host))
    return outcome(session, session.deploy(host), host)


def expert_personalised(root: Path, host: str) -> dict:
    session = Session(root)
    (session.project / "package.json").write_text(json.dumps({"scripts": {"test": "node --test"}}), encoding="utf-8")
    seen = session.onboarding("questions", "--questions")["payload"]
    state = session.answer_all({"topics": None, "name": "Support portal", "sector": "general",
                                "personal_data": "no", "host": host})
    after_topics = state["payload"]["next"]["key"]
    state = session.accept_defaults(state)
    result = outcome(session, session.deploy(host), host)
    result["existing_detected"] = seen["existing"]
    result["next_after_choosing_the_chapters"] = after_topics
    result["provenance_entries"] = len(seen["provenance"])
    return result


def interrupted(root: Path, host: str) -> dict:
    """Stop after saved answers, resume from a new process, then finish: the answers and the revision must survive."""
    session = Session(root)
    session.answer_all({"express": "true", "name": "Support portal", "sector": "general"})
    before = session.onboarding("snapshot before the stop")["payload"]["draft"]
    resumed = session.onboarding("snapshot after the resume")["payload"]
    kept = resumed["draft"] == before
    key = resumed["next"]["key"]
    session.answer_all({"personal_data": "no", "host": host})
    result = outcome(session, session.deploy(host), host)
    result.update({"draft_kept_by_a_new_process": kept, "resumed_at": key})
    return result


def recoverable_error(root: Path, host: str) -> dict:
    """A host file edited after the preview: connect must refuse, name the file, and succeed after the change is read."""
    if host in ("opencode", "other"):
        return {"host": host, "applicable": False, "reason": "connect writes no host settings file for this host"}
    session = Session(root)
    session.answer_all(express_answers(host))
    plan = session.onboarding("preview", "--preview")["payload"]
    session.onboarding("apply", "--apply", plan["confirm"])
    target = session.project / {"codex": ".codex/config.toml", "gemini-cli": ".gemini/settings.json"}.get(
        host, ".claude/settings.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('model = "test-model"\n' if host == "codex" else '{"model": "test-model"}\n', encoding="utf-8")
    refused = session.onboarding("connect refused", "--connect")
    code = refused["step"].get("error", "")
    named = refused["stderr"].split("--connect ")[-1].split()[0] if "--connect " in refused["stderr"] else ""
    accepted = session.onboarding("connect accepted", "--connect", named) if named else refused
    verified = session.onboarding("verify", "--verify")
    passes = ((verified["payload"] or {}).get("draft", {}).get("deployment", {}).get("check", {}) or {}).get("passes")
    return {"host": host, "edited_host_file": str(target.relative_to(session.project)).replace("\\", "/"),
            "first_connect_exit": refused["exit"], "error_code": code, "refusal_names_the_file": bool(named), "retry_exit": accepted["exit"], "retry_error": accepted["step"].get("error", ""),
            "retry_seconds": accepted["step"]["seconds"], "verified_after_recovery": bool(passes)}


def terminal_approval(root: Path, host: str) -> dict:
    """Declining a regulation weakens a protection: the plan must hand its application to a person's terminal."""
    session = Session(root)
    session.answer_all({"express": "true", "name": "Support portal", "sector": "general", "personal_data": "yes",
                        "host": host})
    session.answer("norm:gdpr-personal-data", {"answer": "no", "by": "QA", "reason": "Test data only"})
    plan = session.onboarding("preview", "--preview")["payload"]
    refused = session.onboarding("apply without terminal", "--apply", plan["confirm"])
    return {"host": host, "weakens": plan["weakens"], "needs_terminal": plan["needs_terminal"],
            "terminal_command_given": bool(plan["terminal_command"]), "apply_exit_without_terminal": refused["exit"],
            "error_code": refused["step"].get("error", ""),
            "wrote_the_profile": (session.project / ".openguildkit" / "project.json").exists()}


def no_connector(root: Path, host: str) -> dict:
    """The command the hooks run is not on PATH, and the host is one with no hook (`other`) or a hooked one."""
    session = Session(root, with_command=False)
    session.answer_all(express_answers(host))
    result = session.deploy(host)
    check = result["deployment"].get("check", {})
    return {"host": host, "verified": bool(check.get("passes")), "exit_codes": {s["step"]: s["exit"] for s in session.steps
            if s["step"] in ("apply", "connect", "verify")}, "seconds": session.seconds()}


def team_profile(root: Path, host: str) -> dict:
    source = Session(root, "source")
    source.answer_all(express_answers(host))
    source.deploy(host)
    exported = source.run("profile export", "profile", "export")
    path = root / "team-profile.json"
    path.write_text(exported["stdout"], encoding="utf-8")
    target = Session(root, "target")
    imported = target.onboarding("import", "--import", str(path), "--revision", "0")
    target.revision = imported["payload"]["draft"]["revision"]
    target.answer("name", "Support portal")
    result = outcome(target, target.deploy(host), host)
    result["source_recorded"] = bool((imported["payload"]["draft"].get("source") or {}).get("name"))
    result["same_plan_as_source"] = (target.onboarding("preview again", "--preview")["payload"]["files"]
                                     == source.onboarding("preview again", "--preview")["payload"]["files"])
    return result


def fingerprint(project: Path, plan: dict) -> dict:
    """Hashes of the plan, the profile and the host files: they say 'same' without keeping any content."""
    def digest(text: str) -> str:
        return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()[:16]
    names = [".openguildkit/project.json", ".claude/settings.json", ".codex/hooks.json", ".codex/config.toml",
             ".codex/rules/openguildkit.rules", ".gemini/settings.json", "GEMINI.md", "AGENTS.md", "CLAUDE.md"]
    files = {name: digest((project / name).read_text(encoding="utf-8")) for name in names if (project / name).is_file()}
    return {"plan": plan["confirm"], "files": files}


def determinism(root: Path, host: str) -> dict:
    """Same answers, same host, two empty repositories and one browser snapshot: the same plan, profile and files."""
    prints = []
    for index in range(2):
        (root / f"run{index}").mkdir()
        session = Session(root / f"run{index}")
        session.answer_all(express_answers(host))
        result = session.deploy(host)
        prints.append(fingerprint(session.project, result["plan"]))
    return {"host": host, "same_plan": prints[0]["plan"] == prints[1]["plan"], "same_files": prints[0]["files"] == prints[1]["files"],
            "files_compared": sorted(prints[0]["files"]), "plan_fingerprint": prints[0]["plan"][:12]}


RUNNERS = {"fresh-express": fresh_express, "expert-personalised": expert_personalised, "team-profile": team_profile,
           "interrupted": interrupted, "recoverable-error": recoverable_error, "terminal-approval": terminal_approval,
           "no-connector": no_connector, "determinism": determinism}


def environment_report() -> dict:
    def version(command: str) -> str:
        found = shutil.which(command)
        if not found:
            return "not installed"
        try:
            done = subprocess.run([found, "--version"], capture_output=True, text=True, timeout=30, check=False)
            return (done.stdout or done.stderr).strip().splitlines()[0]
        except (OSError, subprocess.SubprocessError, IndexError):
            return "present, version unreadable"
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=SRC.parent, check=False)
    return {"commit": commit.stdout.strip() or "unknown", "os": platform.platform(), "python": platform.python_version(),
            "node": version("node"), "claude": version("claude"), "codex": version("codex"), "opencode": version("opencode"),
            "client": "automated simulation: separate CLI processes, no live agent, no browser"}


def run(scenarios: list[str], hosts: list[str]) -> dict:
    report = {"environment": environment_report(), "results": {}}
    for name in scenarios:
        report["results"][name] = []
        for host in hosts:
            with tempfile.TemporaryDirectory(prefix="ogk-replay-") as folder:
                report["results"][name].append(RUNNERS[name](Path(folder).resolve(), host))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--host", action="append", choices=HOSTS, help="a host to replay (default: all)")
    parser.add_argument("--scenario", action="append", choices=SCENARIOS, help="a scenario to replay (default: all)")
    arguments = parser.parse_args(argv)
    report = run(arguments.scenario or list(SCENARIOS), arguments.host or list(HOSTS))
    print(json.dumps(report, indent=2, sort_keys=True))
    unequal = [row for row in report["results"].get("determinism", []) if not (row["same_plan"] and row["same_files"])]
    return 1 if unequal else 0


if __name__ == "__main__":
    sys.exit(main())
