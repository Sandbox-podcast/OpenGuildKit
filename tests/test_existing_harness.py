"""docs/existing-harness.md: each part works alone, and OpenGuildKit leaves the harness a team built in place.

Issue #573: a team with its own instruction files, hooks, subagents and CI found nowhere which parts it could take
alone, nor what OpenGuildKit keeps of what it wrote. The page says it; these tests hold each of its promises.
"""

import contextlib
import io
import json
import re
import shlex
import tempfile
import unittest
from pathlib import Path

from openguildkit.cli import command_parser
from openguildkit.storage import write_json
from tests.support import CapturedCli

REPO = Path(__file__).resolve().parents[1]
PAGE = REPO / "docs" / "existing-harness.md"
NORMS = {"cyber-resilience-act-product": {"answer": "no", "by": "LH", "reason": "Test project"},
         "iso-27001-certification": {"answer": "no", "by": "LH", "reason": "Test project"}}
TEAM_HOOK = {"matcher": "Bash", "hooks": [{"type": "command", "command": "./team-hook.sh"}]}
TEAM_PROMPT_HOOK = {"hooks": [{"type": "command", "command": "./team-context.sh"}]}


def page_rows() -> list[list[str]]:
    """The rows of the table of parts, each cell stripped."""
    section = PAGE.read_text(encoding="utf-8").split("## The parts\n", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in section.splitlines() if line.startswith("| ") and not line.startswith("| Part ")]
    return [[cell.strip() for cell in row.strip("|").split(" | ")] for row in rows]


def page_commands() -> list[list[str]]:
    """Each openguildkit command line of the page's bash blocks, without the program name or a redirection."""
    commands = []
    for block in re.findall(r"```bash\n(.*?)```", PAGE.read_text(encoding="utf-8"), re.DOTALL):
        for line in block.splitlines():
            if line.startswith("openguildkit "):
                words = shlex.split(line, comments=True)[1:]
                cut = next((i for i, word in enumerate(words) if word in ("<", ">", "|", "&&")), len(words))
                commands.append(words[:cut])
    return commands


def files_of(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


class Harness(CapturedCli, unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def init(self, **answers):
        answers = {"name": "harness", "sector": "software-publisher", "personal_data": "no", "norms": NORMS, **answers}
        write_json(self.root / "answers.json", answers)
        return self.run_cli("init", "--answers", self.root / "answers.json")


class PartsAloneTests(Harness):
    def test_every_part_the_page_says_needs_no_profile_runs_without_one_and_writes_what_it_says(self):
        (self.root / "package.json").write_text('{"name": "shop", "dependencies": {"react": "^19.0.0"}}\n')
        rows = [row for row in page_rows() if row[2] == "No"]
        self.assertEqual([row[0] for row in rows], ["Catalog", "Detection", "Scan of what agents read",
                                                    "Managed settings", "Skill and subagents"])
        for part, _, _, writes, start in rows:
            with self.subTest(part=part):
                before = files_of(self.root)
                self.run_cli(*shlex.split(re.search(r"`openguildkit ([^`]+)`", start).group(1)))
                if writes.startswith("Nothing"):
                    self.assertEqual(files_of(self.root), before)
                else:
                    self.assertTrue((self.root / ".agents" / "skills" / "openguildkit" / "SKILL.md").is_file())
        self.assertFalse((self.root / ".openguildkit").exists())

    def test_the_catalog_gives_each_rule_its_instruction_and_its_verification(self):
        catalog = json.loads(self.run_cli("catalog", "--json")[0])
        rules = [rule for pack in catalog["packs"].values() for rule in pack["rules"]]
        self.assertGreater(len(rules), 100)
        self.assertEqual([rule["id"] for rule in rules if not rule["instruction"] or not rule["verification"]], [])

    def test_the_parts_said_to_need_a_profile_refuse_without_one(self):
        for row in page_rows():
            if row[2] == "Yes" and "task new" not in row[4] and "mcp" not in row[4]:
                with self.subTest(part=row[0]):
                    words = shlex.split(re.findall(r"`openguildkit ([^`]+)`", row[4])[-1])  # guard --ci needs Git first.
                    self.assertIn("No OpenGuildKit project found", "".join(self.run_cli(*words, code=1)))

    def test_every_command_the_page_shows_is_accepted_by_the_cli(self):
        self.assertGreaterEqual(len(page_commands()), 9)
        for words in page_commands():
            with self.subTest(command=" ".join(words)), contextlib.redirect_stderr(io.StringIO()):
                command_parser().parse_args(words)

    def test_the_page_names_every_file_integrations_writes_for_claude_code(self):
        self.run_cli("integrations", "--host", "claude-code")
        agents = sorted(path.name for path in (self.root / ".claude" / "agents").glob("*.md"))
        self.assertEqual(agents, ["dependency-watch.md", "guild-board.md", "market-analyst.md"])
        section = PAGE.read_text(encoding="utf-8").split("**Your skills and subagents.**", 1)[1].split("\n", 1)[0]
        for name in agents:
            self.assertIn(f"`{name}`", section)
        self.assertEqual(sorted(path.name for path in (self.root / ".claude" / "skills").iterdir()), ["openguildkit"])


class LeftInPlaceTests(Harness):
    def test_init_and_sync_keep_the_team_text_around_the_block(self):
        (self.root / "AGENTS.md").write_text("# Team rules\n\nRun make test before a commit.\n", encoding="utf-8")
        (self.root / "CLAUDE.md").write_text("# House style\n\nShort commit titles.\n", encoding="utf-8")
        self.init(host="other", guard="off")
        with (self.root / "AGENTS.md").open("a", encoding="utf-8") as agents:
            agents.write("\n## After the block\n\nAsk before deleting a branch.\n")
        self.run_cli("sync")
        agents = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(agents.startswith("# Team rules\n\nRun make test before a commit.\n"))
        self.assertTrue(agents.endswith("<!-- END OPENGUILDKIT -->\n\n## After the block\n\nAsk before deleting a branch.\n"))
        self.assertEqual(agents.count("<!-- BEGIN OPENGUILDKIT -->"), 1)
        claude = (self.root / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertTrue(claude.startswith("# House style\n\nShort commit titles.\n"))
        self.assertIn("@AGENTS.md", claude)
        self.run_cli("check")

    def test_host_apply_keeps_the_team_hooks_and_deny_rules_of_claude_code(self):
        settings = self.root / ".claude" / "settings.json"
        write_json(settings, {"hooks": {"PreToolUse": [TEAM_HOOK], "UserPromptSubmit": [TEAM_PROMPT_HOOK]},
                              "permissions": {"deny": ["Read(.env)"]}, "model": "team-choice"})
        self.init(host="claude-code", guard="observe")
        self.run_cli("host", "apply", code=None)  # 1 when openguildkit is not on this machine's PATH.
        written = json.loads(settings.read_text(encoding="utf-8"))
        self.assertEqual(written["hooks"]["PreToolUse"][0], TEAM_HOOK)
        self.assertEqual(written["hooks"]["UserPromptSubmit"][0], TEAM_PROMPT_HOOK)
        commands = [hook["command"] for group in written["hooks"]["PreToolUse"] for hook in group["hooks"]]
        self.assertIn("openguildkit guard --hook pre-edit", commands)
        self.assertEqual(written["permissions"]["deny"][0], "Read(.env)")
        self.assertEqual(written["model"], "team-choice")

    def test_host_apply_keeps_the_team_codex_hooks_keys_and_mcp_servers(self):
        codex = self.root / ".codex"
        codex.mkdir()
        (codex / "config.toml").write_text('model = "team-model"\n\n[mcp_servers.team]\ncommand = "team-mcp"\n')
        write_json(codex / "hooks.json", {"hooks": {"PreToolUse": [TEAM_HOOK]}})
        self.init(host="codex", guard="observe")
        self.run_cli("host", "apply", code=None)
        config = (codex / "config.toml").read_text(encoding="utf-8")
        self.assertIn('model = "team-model"\n', config)
        self.assertIn('[mcp_servers.team]\ncommand = "team-mcp"\n', config)
        self.assertIn('web_search = "disabled"', config)
        hooks = json.loads((codex / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        self.assertEqual(hooks[0], TEAM_HOOK)
        self.assertEqual(len(hooks), 2)

    def test_integrations_keeps_a_team_subagent_that_has_the_name_of_one_of_its_own(self):
        board = self.root / ".claude" / "agents" / "guild-board.md"
        board.parent.mkdir(parents=True)
        board.write_text("Our own board.\n", encoding="utf-8")
        output, _ = self.run_cli("integrations", "--host", "claude-code")
        self.assertIn(".claude/agents/guild-board.md: kept", output)
        self.assertEqual(board.read_text(encoding="utf-8"), "Our own board.\n")
        self.run_cli("integrations", "--host", "claude-code", "--force")
        self.assertNotEqual(board.read_text(encoding="utf-8"), "Our own board.\n")

    def test_rules_only_writes_no_setting_of_any_agent_and_passes_check(self):
        self.init(host="other", guard="off")
        self.run_cli("check")
        for folder in (".claude", ".codex", ".gemini", ".agents"):
            self.assertFalse((self.root / folder).exists(), folder)
        self.assertEqual(json.loads((self.root / ".openguildkit" / "project.json").read_text())["guard"], "off")


class DispatcherTests(Harness):
    def edit_input(self):
        return json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Edit",
                           "tool_input": {"file_path": str(self.root / "app.py")}})

    def test_a_dispatcher_of_the_team_gets_2_and_the_reason_in_enforce(self):
        self.init(host="claude-code", guard="enforce")
        _, error = self.run_cli("guard", "--hook", "pre-edit", stdin=self.edit_input(), code=2)
        self.assertIn("Edit refused for: app.py", error)

    def test_a_dispatcher_of_the_team_gets_0_and_a_flag_in_observe(self):
        self.init(host="claude-code", guard="observe")
        output, _ = self.run_cli("guard", "--hook", "pre-edit", stdin=self.edit_input())
        self.assertIn("Edit flagged, not blocked", output)


if __name__ == "__main__":
    unittest.main()
