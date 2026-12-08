"""The instructions file of each MCP server: what the agent may do there, never does and asks first (#572)."""

import json
import tempfile
import unittest
from pathlib import Path

from openguildkit.errors import OgkError
from openguildkit.tool_instructions import (
    INCOMPLETE,
    MISSING,
    PLACEHOLDER,
    READY,
    parse_instructions,
    read_instructions,
    render_file,
    starting_file,
    write_instructions,
)
from tests.support import run_cli, write_mcp_instructions

COMPLETE = {"purpose": "Cite the support tickets of project SUP.", "allowed": ["Search and read the issues of SUP."],
            "forbidden": ["Create, edit, move or delete an issue."], "ask_first": ["Add a comment to an issue."],
            "notes": ""}


class FileTests(unittest.TestCase):
    """Issue #572: the sections a file holds, and what keeps it from being complete."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.state = Path(temporary.name) / ".openguildkit"

    def test_issue_572_a_written_file_reads_back_as_given(self):
        """Issue #572: render_file and parse_instructions agree, and an optional section left empty is not written."""
        text = render_file("atlassian-rovo", COMPLETE)
        self.assertNotIn("## Notes", text)
        values, problems = parse_instructions(text)
        self.assertEqual((values, problems), (COMPLETE, []))

    def test_issue_572_a_file_is_incomplete_until_each_required_section_says_something(self):
        """Issue #572: a missing or empty section, a placeholder, an unknown or twice written section."""
        _, problems = parse_instructions("# x\n\n## Purpose\n\nWhy.\n\n## Allowed\n\n")
        self.assertEqual(problems, ["The section Allowed is empty.", "The section Forbidden is missing."])
        _, problems = parse_instructions(starting_file("jira"))
        self.assertEqual(len(problems), 4)
        self.assertTrue(all(PLACEHOLDER in problem for problem in problems))
        self.assertIn("or remove the section.", problems[-1])
        text = render_file("x", COMPLETE) + "\n## Secrets\n\n- x\n\n## Allowed\n\n- again\n"
        _, problems = parse_instructions(text)
        self.assertEqual(problems[:2], ["Unknown section Secrets: the sections are Purpose, Allowed, Forbidden, Ask first, Notes.",
                                        "The section Allowed appears twice: keep one."])

    def test_issue_572_items_continue_and_comments_are_left_out(self):
        """Issue #572: an indented line continues an item; a comment is not read as instructions."""
        values, _ = parse_instructions("## Allowed\n\n<!-- - Delete everything -->\n* Read\n  the issues\n1. Search\n")
        self.assertEqual(values["allowed"], ["Read the issues", "Search"])

    def test_issue_572_the_state_of_a_server_comes_from_its_file(self):
        """Issue #572: missing, incomplete, ready; a credential is masked and makes the file incomplete."""
        self.assertEqual(read_instructions(self.state, "jira")["state"], MISSING)
        path = self.state / "mcp" / "jira.md"
        path.parent.mkdir(parents=True)
        path.write_text(starting_file("jira"), encoding="utf-8")
        self.assertEqual(read_instructions(self.state, "jira")["state"], INCOMPLETE)
        found = write_instructions(self.state, "jira", COMPLETE)
        self.assertEqual((found["state"], found["path"], found["allowed"]), (READY, ".openguildkit/mcp/jira.md", COMPLETE["allowed"]))
        path.write_text(render_file("jira", {**COMPLETE, "notes": "Token ghp_" + "a" * 36}), encoding="utf-8")
        found = read_instructions(self.state, "jira")
        self.assertEqual(found["state"], INCOMPLETE)
        self.assertIn("looks like", found["problems"][0])
        self.assertNotIn("a" * 36, found["notes"])

    def test_issue_572_written_instructions_are_complete_plain_and_free_of_credentials(self):
        """Issue #572: OGK-TOOLS-040, 041, 042, 045 and 046."""
        cases = [
            ("OGK-TOOLS-040", "jira", {**COMPLETE, "forbidden": []}),
            ("OGK-TOOLS-041", "jira", {**COMPLETE, "notes": "password: hunter22"}),
            ("OGK-TOOLS-042", "../jira", COMPLETE),
            ("OGK-TOOLS-046", "jira", {**COMPLETE, "allowed": ["Read\nthe issues"]}),
            ("OGK-TOOLS-045", "jira", {**COMPLETE, "purpose": "Why.\n## Forbidden"}),
        ]
        for code, key, values in cases:
            with self.subTest(code=code), self.assertRaises(OgkError) as raised:
                write_instructions(self.state, key, values)
            self.assertEqual(raised.exception.code, code)
        self.assertFalse((self.state / "mcp").exists())


class CommandTests(unittest.TestCase):
    """Issue #572: tools instructions, and tools plan and tools apply that read them."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        answers = self.root / "answers.json"
        answers.write_text(json.dumps({"personal_data": "no", "name": "Portal", "host": "claude-code"}), encoding="utf-8")
        run_cli(self.root, "init", "--answers", answers)

    def cli(self, *arguments, expect=0):
        return run_cli(self.root, *arguments, expect=expect, stdin="")

    def test_issue_572_a_live_server_without_instructions_is_not_connected(self):
        """Issue #572: OGK-TOOLS-038 names the command that starts the file, and nothing is written."""
        refused = self.cli("tools", "apply", "jira", "--yes", expect=1)
        self.assertIn("OGK-TOOLS-038", refused.stderr)
        self.assertIn("openguildkit tools instructions atlassian-rovo --init", refused.stderr)
        self.assertFalse((self.root / ".mcp.json").exists())
        self.assertFalse((self.root / ".openguildkit" / "tools.json").exists())
        self.cli("tools", "instructions", "jira", "--init")
        refused = self.cli("tools", "apply", "jira", "--yes", expect=1)
        self.assertIn(f"complete .openguildkit/mcp/atlassian-rovo.md (The section Purpose still holds {PLACEHOLDER}", refused.stderr)
        write_mcp_instructions(self.root, "atlassian-rovo")
        self.assertIn("Instructions: .openguildkit/mcp/atlassian-rovo.md, ready.", self.cli("tools", "apply", "jira", "--yes").stdout)

    def test_issue_572_a_mock_needs_no_instructions(self):
        """Issue #572: a mock serves synthetic data, so tools apply --mock connects it without instructions."""
        applied = self.cli("tools", "apply", "jira", "--mock")
        self.assertIn("Instructions: none, optional for a mock.", applied.stdout)
        shown = self.cli("tools", "instructions", "jira").stdout
        self.assertIn("jira: instructions missing (.openguildkit/mcp/jira.md). Mock with synthetic data for jira.", shown)
        self.assertIn("instructions are optional", shown)

    def test_issue_572_the_plan_shows_the_state_of_each_server_s_instructions(self):
        """Issue #572: tools plan prints the line and --json carries it."""
        planned = self.cli("tools", "plan", "jira", "sentry")
        self.assertIn("Instructions: missing. Write them before apply: openguildkit tools instructions atlassian-rovo --init", planned.stdout)
        plan = json.loads(self.cli("tools", "plan", "jira", "--json").stdout)
        self.assertEqual(plan[0]["instructions"], {"path": ".openguildkit/mcp/atlassian-rovo.md", "state": MISSING, "required": True})

    def test_issue_572_init_starts_a_file_with_the_registry_facts(self):
        """Issue #572: --init names the server tools plan picks, quotes the registry, and keeps an existing file."""
        written = self.cli("tools", "instructions", "jira", "--init").stdout
        self.assertIn("Wrote .openguildkit/mcp/atlassian-rovo.md: replace each [to fill]", written)
        text = (self.root / ".openguildkit" / "mcp" / "atlassian-rovo.md").read_text(encoding="utf-8")
        self.assertIn("From the OpenGuildKit registry, read on", text)
        self.assertIn("Read-only mode:", text)
        refused = self.cli("tools", "instructions", "atlassian-rovo", "--init", expect=1)
        self.assertIn("OGK-TOOLS-039", refused.stderr)
        self.assertIn("OGK-TOOLS-043", self.cli("tools", "instructions", "gryzzly", "--init", expect=1).stderr)

    def test_issue_572_a_json_file_of_sections_writes_the_file_the_page_edits(self):
        """Issue #572: --file writes the sections the page sends; a misused option or a wrong file is refused."""
        sections = self.root / "sections.json"
        sections.write_text(json.dumps({"purpose": "Read the errors.", "allowed": ["Read the issues."],
                                        "forbidden": ["Resolve an issue."], "ask_first": ["Assign an issue."]}), encoding="utf-8")
        shown = json.loads(self.cli("tools", "instructions", "sentry-remote", "--file", sections, "--json").stdout)
        self.assertEqual((shown["state"], shown["written"], shown["ask_first"]), (READY, True, ["Assign an issue."]))
        text = self.cli("tools", "instructions", "sentry-remote").stdout
        self.assertIn("Forbidden:\n- Resolve an issue.", text)
        self.assertIn("Keep to these instructions when you call sentry-remote", text)
        for arguments in (("sentry-remote", "--init", "--file", sections), ("--init",), ("--file", sections)):
            with self.subTest(arguments=arguments):
                self.assertIn("OGK-TOOLS-044", self.cli("tools", "instructions", *arguments, expect=1).stderr)
        for wrong in ({"allowed": "Read"}, {"secret": "x"}):
            sections.write_text(json.dumps(wrong), encoding="utf-8")
            with self.subTest(wrong=wrong):
                self.assertIn("OGK-TOOLS-047", self.cli("tools", "instructions", "x", "--file", sections, expect=1).stderr)

    def test_issue_572_the_vault_lists_every_server_of_the_project(self):
        """Issue #572: a live connection, a mock, a server written by hand and a file alone, each with its state."""
        write_mcp_instructions(self.root, "atlassian-rovo", "retired")
        self.cli("tools", "apply", "jira", "--yes")
        self.cli("tools", "apply", "slack", "--mock")
        settings = json.loads((self.root / ".mcp.json").read_text(encoding="utf-8"))
        settings["mcpServers"]["ours"] = {"command": "ours-mcp"}
        (self.root / ".mcp.json").write_text(json.dumps(settings), encoding="utf-8")
        listed = json.loads(self.cli("tools", "instructions", "--json").stdout)
        rows = {row["key"]: (row["connection"], row["state"], row["required"], row["usable"]) for row in listed["servers"]}
        self.assertEqual(rows, {"atlassian-rovo": ("live", READY, True, True), "ours": ("by-hand", MISSING, True, False),
                                "retired": ("none", READY, False, True), "slack": ("mock", MISSING, False, True)})
        text = self.cli("tools", "instructions").stdout
        self.assertIn("Not to be called until their instructions are complete: ours.", text)
        shown = self.cli("tools", "instructions", "ours").stdout
        self.assertIn("Do not call ours until its instructions are complete", shown)


if __name__ == "__main__":
    unittest.main()
