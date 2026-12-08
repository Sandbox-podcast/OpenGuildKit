"""The MCP tools an instructions file forbids by name, refused by the host: Claude Code deny rules and Codex
disabled_tools (#588)."""

import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit.tool_instructions import INCOMPLETE, parse_instructions
from openguildkit.tool_rules import claude_rule
from tests.support import run_cli

RULES = ["mcp__atlassian-rovo__createJiraIssue", "mcp__atlassian-rovo__editJiraIssue"]


def instructions(*tools: str) -> str:
    listed = "".join(f"- {tool}\n" for tool in tools)
    return (f"# Instructions\n\n## Purpose\n\nRead the issues.\n\n## Allowed\n\n- Read an issue.\n\n## Forbidden\n\n"
            f"- Change an issue.\n\n## Forbidden tools\n\n{listed}")


class RuleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        # host apply and check fail while the hooks cannot find openguildkit, which a source checkout does not install.
        on_path = patch("openguildkit.hosts.shutil.which", return_value="/opt/tools/openguildkit")
        on_path.start()
        self.addCleanup(on_path.stop)

    def start(self, host: str, *tools: str) -> None:
        answers = self.root / "answers.json"
        answers.write_text(json.dumps({"personal_data": "no", "name": "Portal", "host": host}), encoding="utf-8")
        run_cli(self.root, "init", "--answers", answers)
        self.file = self.root / ".openguildkit" / "mcp" / "atlassian-rovo.md"
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(instructions(*tools), encoding="utf-8")
        self.cli("tools", "apply", "jira", "--yes")

    def cli(self, *arguments, expect=0, typed=None):
        return run_cli(self.root, *arguments, expect=expect, stdin=None if typed else "", typed=typed)

    def control(self, expect=0) -> dict:
        controls = json.loads(self.cli("host", "check", "--json", expect=expect).stdout)
        return next(control for control in controls if control["id"] == "mcp-tools")

    def denied(self) -> list[str]:
        settings = json.loads((self.root / ".claude" / "settings.json").read_text(encoding="utf-8"))
        return [rule for rule in settings["permissions"]["deny"] if rule.startswith("mcp__")]

    def test_issue_588_a_forbidden_tool_gets_a_deny_rule_that_host_check_checks_and_leaves_with_the_tool(self):
        """Issue #588: host apply writes mcp__SERVER__TOOL for each forbidden tool and host check controls it; a tool
        that leaves the list takes its rule away once a person accepted the file (#589), and a team's rule stays."""
        self.start("claude-code", "createJiraIssue", "`editJiraIssue`")
        self.assertEqual(self.control(expect=1)["status"], "missing")
        shown = json.loads(self.cli("tools", "instructions", "atlassian-rovo", "--json").stdout)
        self.assertEqual(shown["host_rules"], [{"host": "claude-code", "refused": [],
                                                "not_refused": ["createJiraIssue", "editJiraIssue"],
                                                "next": "openguildkit host apply writes their deny rules"}])
        self.cli("host", "apply")
        self.assertEqual(self.denied(), RULES)
        self.assertEqual(self.control()["status"], "enforced")
        self.assertIn("claude-code refuses createJiraIssue, editJiraIssue", self.cli("tools", "instructions", "jira").stdout)
        settings_path = self.root / ".claude" / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        settings["permissions"]["deny"].append("mcp__atlassian-rovo__deleteJiraIssue")
        settings_path.write_text(json.dumps(settings), encoding="utf-8")
        self.file.write_text(instructions("createJiraIssue", "deleteJiraIssue"), encoding="utf-8")
        self.cli("host", "apply")
        self.assertEqual(self.denied(), [*RULES, "mcp__atlassian-rovo__deleteJiraIssue"])
        self.cli("tools", "instructions", "atlassian-rovo", "--accept", typed="atlassian-rovo")
        self.file.write_text(instructions("createJiraIssue"), encoding="utf-8")
        self.cli("tools", "instructions", "atlassian-rovo", "--accept", typed="atlassian-rovo")
        self.cli("host", "apply")
        self.assertEqual(self.denied(), [RULES[0], "mcp__atlassian-rovo__deleteJiraIssue"])
        manifest = json.loads((self.root / ".openguildkit" / "tools.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["claude_deny_rules"], [RULES[0]])

    def test_issue_588_codex_gets_disabled_tools_in_the_block_tools_apply_writes(self):
        """Issue #588: the Codex table of a server tools apply wrote lists its forbidden tools as disabled_tools, host
        apply keeps it in step with the file, host check controls it, and tools status still reads it as configured."""
        self.start("codex", "createJiraIssue")
        config = self.root / ".codex" / "config.toml"

        def disabled():
            return tomllib.loads(config.read_text(encoding="utf-8"))["mcp_servers"]["atlassian-rovo"].get("disabled_tools")

        self.assertEqual(disabled(), ["createJiraIssue"])
        self.assertIn("configured", self.cli("tools", "status").stdout)
        self.file.write_text(instructions("createJiraIssue", "editJiraIssue"), encoding="utf-8")
        self.assertEqual(self.control(expect=1)["status"], "missing")
        self.cli("host", "apply")
        self.assertEqual(disabled(), ["createJiraIssue", "editJiraIssue"])
        self.assertEqual(self.control()["status"], "enforced")
        self.file.write_text(instructions(), encoding="utf-8")
        self.cli("host", "apply")
        self.assertEqual(disabled(), ["createJiraIssue", "editJiraIssue"], "kept until a person accepts the change")
        self.cli("tools", "instructions", "atlassian-rovo", "--accept", typed="atlassian-rovo")
        self.cli("host", "apply")
        self.assertIsNone(disabled())

    def test_issue_588_a_host_without_rules_leaves_the_forbidden_tools_as_instructions(self):
        """Issue #588: for the host other, host check says the forbidden tools stay instructions."""
        answers = self.root / "answers.json"
        answers.write_text(json.dumps({"personal_data": "no", "name": "Portal", "host": "other"}), encoding="utf-8")
        run_cli(self.root, "init", "--answers", answers)
        path = self.root / ".openguildkit" / "mcp" / "ours.md"
        path.parent.mkdir(parents=True)
        path.write_text(instructions("drop_table"), encoding="utf-8")
        self.assertEqual(self.control()["status"], "instruction")
        shown = json.loads(self.cli("tools", "instructions", "ours", "--json").stdout)
        self.assertEqual(shown["host_rules"][0]["not_refused"], ["drop_table"])

    def test_issue_588_a_tool_name_is_exact_and_a_server_name_follows_claude_code(self):
        """Issue #588: a line that is not a tool name keeps the file incomplete; a dot of a server's name becomes _, and
        no rule names one tool of a server whose name holds __ or ends with _ (permissions page, 2026-12-08)."""
        values, problems = parse_instructions(instructions("`create_issue`", "Create an issue"))
        self.assertEqual(values["forbidden_tools"], ["create_issue", "Create an issue"])
        self.assertIn("'Create an issue', which is not a tool name", problems[0])
        self.assertEqual((claude_rule("my.server", "x"), claude_rule("a__b", "x"), claude_rule("a_", "x")),
                         ("mcp__my_server__x", None, None))
        answers = self.root / "answers.json"
        answers.write_text(json.dumps({"personal_data": "no", "name": "Portal", "host": "claude-code"}), encoding="utf-8")
        run_cli(self.root, "init", "--answers", answers)
        path = self.root / ".openguildkit" / "mcp" / "jira.md"
        path.parent.mkdir(parents=True)
        path.write_text(instructions("Create an issue"), encoding="utf-8")
        self.assertEqual(json.loads(self.cli("tools", "instructions", "jira", "--json").stdout)["state"], INCOMPLETE)


if __name__ == "__main__":
    unittest.main()
