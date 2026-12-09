"""Replays the onboarding contract through separate CLI processes with each supported host (#622)."""

import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from tests.support import run_cli

# What each host's files must hold once connected, read from the files themselves: a deny rule or hook command of
# the host, or the skill folder alone for OpenCode, which has no hook.
HOST_FILES = {
    "claude-code": {".claude/settings.json": ("Bash(openguildkit task decide:*)", "openguildkit guard --hook pre-edit"),
                    ".claude/skills/openguildkit/SKILL.md": ("name: openguildkit",)},
    "codex": {".codex/hooks.json": ("openguildkit guard --hook pre-edit",),
              ".codex/rules/openguildkit.rules": ("task", "decide"), ".codex/config.toml": ('web_search = "disabled"',),
              ".agents/skills/openguildkit/SKILL.md": ("name: openguildkit",)},
    "gemini-cli": {".gemini/settings.json": ("BeforeTool", "openguildkit guard --hook"),
                   "GEMINI.md": ("AGENTS.md",), ".agents/skills/openguildkit/SKILL.md": ("name: openguildkit",)},
    "opencode": {".agents/skills/openguildkit/SKILL.md": ("name: openguildkit",)},
}
NOT_WRITTEN = {"opencode": (".claude", ".codex", ".gemini", "GEMINI.md")}
# The agent hosts' own variables: cleared, so that the reference check names the profile's host, as a script would.
AGENT_MARKERS = {name: "" for name in ("AI_AGENT", "CLAUDECODE", "GEMINI_CLI", "OPENCODE", "CODEX_SANDBOX", "CODEX_THREAD_ID")}


class OnboardingFlowTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        bin_path = self.root / "bin"
        bin_path.mkdir()
        command = bin_path / ("openguildkit.cmd" if os.name == "nt" else "openguildkit")
        command.write_text("@python -m openguildkit %*\n" if os.name == "nt" else '#!/bin/sh\nexec python3 -m openguildkit "$@"\n',
                           encoding="utf-8")
        command.chmod(0o755)
        self.environment = {"PATH": f"{bin_path}{os.pathsep}{os.environ['PATH']}", **AGENT_MARKERS}

    def cli(self, project, *args):
        return json.loads(run_cli(project, "onboarding", *args, "--json", subprocess_mode=True,
                                  env=self.environment).stdout)

    def fixture(self, project):
        project.mkdir()
        (project / "AGENTS.md").write_text("# Team instructions\n", encoding="utf-8")

    def answers(self, host, project):
        self.fixture(project)
        snapshot = self.cli(project, "--questions")
        self.assertIn("AGENTS.md", snapshot["existing"])
        revision = snapshot["draft"]["revision"]
        for field, value in (("express", "true"), ("name", "Support portal"), ("sector", "general")):
            snapshot = self.cli(project, "--answer", field, "--value", value, "--revision", str(revision))
            revision = snapshot["draft"]["revision"]
        self.assertEqual(snapshot["next"]["key"], "q:personal_data")
        self.assertFalse((project / ".openguildkit" / "project.json").exists())
        resumed = self.cli(project)
        self.assertEqual(resumed["draft"], snapshot["draft"])
        self.assertEqual(resumed["next"]["key"], "q:personal_data")
        for field, value in (("personal_data", "no"), ("host", host)):
            snapshot = self.cli(project, "--answer", field, "--value", value, "--revision", str(revision))
            revision = snapshot["draft"]["revision"]
        self.assertEqual(snapshot["next"]["key"], "review")
        return snapshot["draft"]["answers"]

    def deploy(self, project, plan, host):
        installed = self.cli(project, "--apply", plan["confirm"])
        self.assertEqual(installed["draft"]["deployment"]["phase"], "installed")
        connected = self.cli(project, "--connect")["draft"]["deployment"]
        self.assertTrue(connected["host_check_passed"], connected["controls"])
        written = {}
        for path, parts in HOST_FILES[host].items():
            written[path] = (project / path).read_text(encoding="utf-8")
            for part in parts:
                self.assertIn(part, written[path], path)
        for path in NOT_WRITTEN.get(host, ()):
            self.assertFalse((project / path).exists(), path)
        self.assertEqual(self.cli(project)["draft"]["deployment"]["phase"], "connected")
        verified = self.cli(project, "--verify")["draft"]["deployment"]
        self.assertTrue(verified["check"]["passes"], verified)
        self.assertGreaterEqual(verified["seconds_to_first_check"], 0)
        skill = HOST_FILES[host].keys() - {".claude/settings.json"}
        folder = next(Path(path).parent for path in skill if path.endswith("SKILL.md"))
        text = (project / folder / "references" / "reference-check.md").read_text(encoding="utf-8")
        value = re.search(r"onboarding --probe (\S+) --json", text).group(1)
        finished = self.cli(project, "--probe", value)["draft"]["deployment"]
        self.assertEqual(finished["probe"], {"host": host, "host_source": "profile", "passes": True, "skill": "openguildkit"})
        profile = json.loads((project / ".openguildkit/project.json").read_text(encoding="utf-8"))
        return profile, {path: text for path, text in written.items() if not path.endswith("SKILL.md")}

    def test_issue_622_compatible_agent_hosts_and_web_snapshots_produce_the_same_plan_and_profile(self):
        for host in HOST_FILES:
            with self.subTest(host=host):
                agent = self.root / f"{host}-agent"
                answers = self.answers(host, agent)
                browser = self.root / f"{host}-browser"
                self.fixture(browser)
                upload = self.root / "draft.json"
                upload.write_text(json.dumps({"revision": 0, "express": True, "answers": answers, "step": "review"}),
                                  encoding="utf-8")
                self.cli(browser, "--save", upload)
                plan = self.cli(agent, "--preview")
                self.assertEqual(plan, self.cli(browser, "--preview"))
                agent_profile, agent_files = self.deploy(agent, plan, host)
                self.assertEqual((agent_profile, agent_files), self.deploy(browser, plan, host))

    def test_issue_622_a_second_repository_keeps_the_identifier_of_the_imported_team_profile(self):
        source = self.root / "source"
        self.answers("opencode", source)
        self.deploy(source, self.cli(source, "--preview"), "opencode")
        export = run_cli(source, "profile", "export", subprocess_mode=True).stdout
        path = self.root / "team-profile.json"
        path.write_text(export, encoding="utf-8")
        target = self.root / "target"
        self.fixture(target)
        imported = self.cli(target, "--import", path, "--revision", "0")["draft"]
        self.assertEqual(imported["step"], "q:name")
        self.assertEqual(imported["source"]["name"], "team-profile.json")
        plan = self.cli(target, "--preview")
        self.deploy(target, plan, "opencode")
        record = json.loads((target / ".openguildkit/onboarding-profile.json").read_text(encoding="utf-8"))
        self.assertEqual(record["source"], imported["source"])
