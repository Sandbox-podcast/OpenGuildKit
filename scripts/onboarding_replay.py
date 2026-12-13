#!/usr/bin/env python3
"""Replay the setup scenarios of #667 on a disposable fixture and report what a script can measure.

Each automated scenario runs the real `openguildkit onboarding` commands in separate processes on a temporary repository that
holds one line of `AGENTS.md` (plus the files the scenario names). Nothing else is read or recorded: no secrets, no
repository content, only step names, durations, counts and fingerprints.

The automated durations are the script's, not a person's: they exclude reading, thinking, the host session and the browser.
`first_request_recorded` is a proxy for the first useful result (the task draft a first request creates); the result
itself needs a live agent. See docs/onboarding-replay-results.md.

Usage: python scripts/onboarding_replay.py [--json] [--host HOST ...] [--scenario NAME ...]
For an observer timing a person instead: python scripts/onboarding_replay.py --observe --host codex --scenario fresh-express
"""

import argparse
import hashlib
import json
import os
import platform
import re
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


def harness_verified(deployment: dict) -> bool:
    """Match the two verdicts the installer requires before marking the harness verified."""
    return deployment.get("check", {}).get("passes") is True and deployment.get("host_check_passed") is True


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
        else:
            # An installed CLI would make the missing-hook-dependency case pass on a developer's machine.
            paths = environment.get("PATH", "").split(os.pathsep)
            environment["PATH"] = os.pathsep.join(p for p in paths if p and not shutil.which("openguildkit", path=p))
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
        return {"plan": plan, "applied": applied, "connected": connected, **self.verify(host)}

    def verify(self, host: str) -> dict:
        verified = self.onboarding("verify", "--verify")
        deployment = (verified["payload"] or {}).get("draft", {}).get("deployment", {})
        if verified["exit"] != 0:
            deployment = {}
        if harness_verified(deployment):
            probe = reference_value(self.project, host)
            if probe:
                self.onboarding("probe", "--probe", probe)
        return {"verified": verified, "deployment": deployment}

    def seconds(self, *, through: str | None = None) -> float | None:
        """Include every command from the start up to the milestone, if reached."""
        elapsed = 0.0
        for step in self.steps:
            elapsed += step["seconds"]
            if step["step"] == through:
                return round(elapsed, 3)
        return round(elapsed, 3) if through is None else None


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
    passed = harness_verified(deployment)
    setup = session.seconds(through="verify") if passed else None
    first_try = passed and all(step["exit"] == 0 for step in session.steps if step["step"] != "probe")
    recorded = passed and first_request(session)["recorded"]
    return {
        "host": host,
        "harness_verified": passed,
        "first_attempt_success": first_try,
        "script_seconds_to_verified_harness": setup,
        "product_seconds_to_first_check": deployment.get("seconds_to_first_check"),
        "first_request_recorded": recorded,
        "script_seconds_to_first_request": session.seconds() if recorded else None,
        "questions_answered": session.answers,
        "questions_without_a_sendable_default": session.stalled,
        "technical_decisions": session.technical,
        "failed_steps": [step for step in session.steps if step["exit"] != 0],
        "targets": {"express_seconds": TARGET_VERIFIED_SECONDS, "first_value_seconds": TARGET_FIRST_VALUE_SECONDS},
    }


def express_answers(host: str) -> dict:
    return {"express": "true", "sector": "general", "personal_data": "no", "host": host}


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
    result["test_script_detected"] = any(item["path"] == "package.json" and "scripts.test" in item["keys"]
                                         for item in seen["provenance"] if item["kind"] == "check")
    return result


def interrupted(root: Path, host: str) -> dict:
    """Stop after saved answers, resume from a new process, then finish: the answers and the revision must survive."""
    session = Session(root)
    session.answer_all({"express": "true", "sector": "general"})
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
    path = target.relative_to(session.project).as_posix()
    named = path in refused["stderr"].replace("\\", "/")
    confirmation = re.search(r"--connect ([0-9a-f]{12})\b", refused["stderr"])
    # Only retry the known fixture edit. An unrelated refusal is not a request for confirmation.
    retry = None
    if refused["exit"] != 0 and code == "OGK-ONBOARDING-028" and named and confirmation:
        retry = session.onboarding("connect accepted", "--connect", confirmation.group(1))["step"]
    verified = session.verify(host) if retry and retry["exit"] == 0 else {"deployment": {}}
    result = outcome(session, verified, host)
    return {**result, "edited_host_file": path, "first_connect_exit": refused["exit"], "error_code": code,
            "refusal_names_the_file": named, "retry_exit": retry["exit"] if retry else None,
            "retry_error": retry.get("error", "") if retry else None, "retry_seconds": retry["seconds"] if retry else None,
            "verified_after_recovery": result["harness_verified"]}


def terminal_approval(root: Path, host: str) -> dict:
    """Declining a regulation weakens a protection: the plan must hand its application to a person's terminal."""
    session = Session(root)
    session.answer_all({"express": "true", "name": "Support portal", "sector": "general", "personal_data": "yes",
                        "host": host})
    session.answer("norm:gdpr-personal-data", {"answer": "no", "by": "QA", "reason": "Test data only"})
    plan = session.onboarding("preview", "--preview")["payload"]
    refused = session.onboarding("apply without terminal", "--apply", plan["confirm"])
    return {**outcome(session, {"deployment": {}}, host),
            "weakens": plan["weakens"], "needs_terminal": plan["needs_terminal"],
            "terminal_command_given": bool(plan["terminal_command"]), "apply_exit_without_terminal": refused["exit"],
            "error_code": refused["step"].get("error", ""),
            "wrote_the_profile": (session.project / ".openguildkit" / "project.json").exists()}


def no_connector_project_check(check: dict, *, expects_missing_cli: bool) -> bool:
    """Accept only the fixture's exact project error, never a second reported error."""
    findings = check.get("findings")
    if not isinstance(findings, list):
        return False
    errors = [(finding.get("code"), finding.get("message")) for finding in findings
              if finding.get("level") == "error"]
    if not expects_missing_cli:
        return check.get("passes") is True and not errors
    # The code is shared with missing host configuration; the exact text distinguishes PATH only.
    missing_cli = ("openguildkit is not on this workstation's PATH, so the hooks of the host cannot run it: the board is not "
                   "consulted here. Install it with pipx install or uv tool install, or activate its environment before "
                   "starting the agent; host apply cannot fix this.")
    return check.get("passes") is False and errors == [("host-settings-missing", missing_cli)]


def no_connector(root: Path, host: str) -> dict:
    """The command the hooks run is not on PATH, and the host is one with no hook (`other`) or a hooked one."""
    session = Session(root, with_command=False)
    session.answer_all(express_answers(host))
    result = session.deploy(host)
    seconds = session.seconds()  # Keep the original duration before attempting the optional draft.
    report = outcome(session, result, host)
    exits = {s["step"]: s["exit"] for s in session.steps if s["step"] in ("apply", "connect", "verify")}
    deployment = result["deployment"]
    missing = [c.get("cause") for c in deployment.get("controls", []) if c["status"] == "missing"]
    return {**report, "verified": report["harness_verified"], "exit_codes": exits, "seconds": seconds,
            "only_missing_cli": missing == ["path"],
            "project_check_expected": no_connector_project_check(
                deployment.get("check", {}), expects_missing_cli=host not in ("opencode", "other")),
            "host_check_expected": deployment.get("host_check_passed") is (host in ("opencode", "other"))}


def team_profile(root: Path, host: str) -> dict:
    source = Session(root, "source")
    source.answer_all({**express_answers(host), "name": "Support portal"})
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
    passed = []
    for index in range(2):
        (root / f"run{index}").mkdir()
        session = Session(root / f"run{index}")
        session.answer_all(express_answers(host))
        result = session.deploy(host)
        passed.append(harness_verified(result["deployment"]))
        prints.append(fingerprint(session.project, result["plan"]))
    return {"host": host, "both_verified": all(passed), "same_plan": prints[0]["plan"] == prints[1]["plan"],
            "same_files": prints[0]["files"] == prints[1]["files"],
            "files_compared": sorted(prints[0]["files"]), "plan_fingerprint": prints[0]["plan"][:12]}


RUNNERS = {"fresh-express": fresh_express, "expert-personalised": expert_personalised, "team-profile": team_profile,
           "interrupted": interrupted, "recoverable-error": recoverable_error, "terminal-approval": terminal_approval,
           "no-connector": no_connector, "determinism": determinism}


def runtime() -> dict:
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=SRC.parent, check=False)
    return {"commit": commit.stdout.strip() or "unknown", "os": platform.platform(), "python": platform.python_version()}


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
    return {**runtime(), "node": version("node"), "claude": version("claude"), "codex": version("codex"),
            "opencode": version("opencode"),
            "client": "automated simulation: separate CLI processes, no live agent, no browser"}


def expected_result(scenario: str, row: dict) -> bool | None:
    """A refusal can be the expected result. Only the two hosts with no file to edit skip recovery."""
    no_settings = row["host"] in ("opencode", "other")
    if scenario == "determinism":
        return (row["both_verified"] and row["same_plan"] and row["same_files"]
                and ".openguildkit/project.json" in row["files_compared"])
    if scenario == "terminal-approval":
        return (row["needs_terminal"] and row["terminal_command_given"] and row["apply_exit_without_terminal"] != 0
                and row["error_code"] == "OGK-ONBOARDING-025" and not row["wrote_the_profile"])
    if scenario == "recoverable-error":
        if row.get("applicable") is False:
            return None if no_settings else False
        return (not no_settings and row["first_connect_exit"] != 0 and row["error_code"] == "OGK-ONBOARDING-028"
                and row["refusal_names_the_file"] and row["retry_exit"] == 0 and row["verified_after_recovery"]
                and not row["first_attempt_success"] and row["first_request_recorded"])
    if scenario == "no-connector":
        return (row["project_check_expected"] and row["host_check_expected"]
                and row["exit_codes"] == {"apply": 0, "connect": 0, "verify": 0}
                and row["only_missing_cli"] == (not no_settings)
                and row["verified"] == no_settings and row["first_request_recorded"] == no_settings)
    if not (row["first_attempt_success"] and row["first_request_recorded"]):
        return False
    if scenario == "expert-personalised":
        return "AGENTS.md" in row["existing_detected"] and row["test_script_detected"]
    if scenario == "team-profile":
        return row["source_recorded"] and row["same_plan_as_source"]
    if scenario == "interrupted":
        return row["draft_kept_by_a_new_process"] and row["resumed_at"] == "q:personal_data"
    return True


def run(scenarios: list[str], hosts: list[str]) -> dict:
    report = {"environment": environment_report(), "results": {}}
    for name in scenarios:
        report["results"][name] = []
        for host in hosts:
            with tempfile.TemporaryDirectory(prefix="ogk-replay-") as folder:
                row = RUNNERS[name](Path(folder).resolve(), host)
                row["matches_expectation"] = expected_result(name, row)
                report["results"][name].append(row)
    return report


def ask(prompt: str, pattern: str) -> str:
    """Only keep bounded choices and numbers, never participants' text. Leave stdout for the report."""
    while True:
        print(prompt, file=sys.stderr, flush=True)
        answer = input().strip().lower()
        if re.fullmatch(pattern, answer):
            return answer


def observe(scenario: str, host: str) -> dict:
    """Time one participant from a single start. No agent, browser, installation or replay launched here."""
    version = r"[0-9]{1,6}(?:\.[0-9]{1,6}){0,4}|unknown"
    environment = {**runtime(), "client": "observed session", "host": host}
    environment["host_version"] = ask("Agent version (digits and dots, or unknown):", version)
    browsers = "chrome|edge|firefox|safari|other|none"
    environment["browser"] = ask(f"Browser ({browsers}):", browsers)
    if environment["browser"] != "none":
        environment["browser_version"] = ask("Browser version (digits and dots, or unknown):", version)
    ask("With a compatible environment and test data, press Enter as the participant opens setup.", "")
    start = time.monotonic_ns()
    times = {"verified_harness": None, "first_value": None}
    for stage, event in (("verified_harness", "harness verification passes"),
                         ("first_value", "the participant sees the requested change and a passing check, not a draft")):
        stop = ask(f"Enter when {event}. If the session ends, type blocked or abandoned.", "(?:blocked|abandoned)?")
        elapsed = (time.monotonic_ns() - start) // 1_000_000 / 1000
        if stop:
            break
        times[stage] = elapsed

    questions = int(ask("Number of questions answered (0-999):", "[0-9]{1,3}"))
    while (technical := int(ask(f"Technical decisions among them (0-{questions}):", "[0-9]{1,3}"))) > questions:
        print("Decisions cannot exceed answers.", file=sys.stderr)
    verified, value = times["verified_harness"], times["first_value"]
    attempts = "first|recovered" if verified is not None else "failed|unknown"
    attempt = ask(f"Setup attempt ({attempts}):", attempts)
    setting = ask("Setting found unaided: yes, no or untested?", "yes|no|untested")
    return {
        "environment": environment, "scenario": scenario, "outcome": stop or "completed",
        "stopped_before": stage if stop else None, "elapsed_seconds": elapsed,
        "observed_seconds_to_verified_harness": verified, "observed_seconds_to_first_value": value,
        "express_under_120s": (verified < TARGET_VERIFIED_SECONDS
                               if scenario == "fresh-express" and verified is not None else None),
        "first_value_under_300s": value < TARGET_FIRST_VALUE_SECONDS if value is not None else None,
        "questions_answered": questions, "technical_decisions": technical,
        "first_attempt_success": None if attempt == "unknown" else attempt == "first",
        "recovered_after_error": attempt == "recovered" if attempt in ("recovered", "failed") else None,
        "setting_found_unaided": None if setting == "untested" else setting == "yes",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--host", action="append", choices=HOSTS, help="a host to replay (default: all)")
    parser.add_argument("--scenario", action="append", choices=SCENARIOS, help="a scenario to replay (default: all)")
    parser.add_argument("--observe", action="store_true", help="time one person instead of simulating setup")
    arguments = parser.parse_args(argv)
    if arguments.observe:
        if len(arguments.host or []) != 1 or len(arguments.scenario or []) != 1 or arguments.scenario == ["determinism"]:
            parser.error("--observe needs one --host and one participant --scenario (not determinism)")
        try:
            observation = observe(arguments.scenario[0], arguments.host[0])
        except EOFError:
            parser.error("observation interrupted; no report produced")
        print(json.dumps(observation, indent=2, sort_keys=True))
        return 0
    report = run(arguments.scenario or list(SCENARIOS), arguments.host or list(HOSTS))
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(any(row["matches_expectation"] is False for rows in report["results"].values() for row in rows))


if __name__ == "__main__":
    sys.exit(main())
