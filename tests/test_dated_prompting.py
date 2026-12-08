"""host scan advises on instructions written for older models, kept apart from its findings (issue #596).

Words in capitals and generic caution, verification rituals, reasoning scaffolds and standing orders to delegate cost
output on current models for no gain. They come back as advice: the findings, the exit code, --strict and SARIF stay
those of a clean project, so a CI job that runs host scan --strict does not start failing.
"""

import json
import tempfile
import time
import unittest
from pathlib import Path

from openguildkit import surfaces
from openguildkit.agent_workflow import AGENT_WORKFLOW, RULE_PACKS_NOTE
from openguildkit.board_brief import READING_RULE
from openguildkit.consultation import entry_guide
from openguildkit.guard import NO_TASK
from openguildkit.project_instructions import BEGIN, END
from openguildkit.surface_text import dated_prompting
from tests.support import run_cli

REPO = Path(__file__).resolve().parents[1]
ADVICE_KEYS = {"code", "message", "path", "line", "excerpt"}
ADVISED = {
    "pressure-language": [
        "IMPORTANT: run the tests before you push.",
        "You MUST run the linter.",
        "NEVER push to main.",
        "Read the board, ALWAYS.",
        "This step is CRITICAL for the release.",
        "Tests are MANDATORY.",
        "**IMPORTANT** keep the changelog short.",
        "Be extra careful with migrations.",
        "Stay very cautious around the billing code.",
        "Ne pousse JAMAIS sur main.",
        "Lance TOUJOURS les tests.",
        "Cette étape est CRITIQUE pour la livraison.",
        "Le changelog est OBLIGATOIRE.",
        "IMPÉRATIF : relire la migration.",
        "Soyez particulièrement prudents avec les migrations.",
        "Sois très vigilante sur la facturation.",
    ],
    "verification-ritual": [
        "Double-check the version before you tag.",
        "Always double check the paths.",
        "Re-verify the build after each change.",
        "Reverify the output.",
        "Verify again that the tests pass.",
        "Verify your work before you answer.",
        "Check your work.",
        "Revérifie les chemins avant de livrer.",
        "Revérifiez la sortie.",
        "Vérifie deux fois la version.",
        "Vérifiez à nouveau le build.",
        "Vérifier encore les tests avant la fusion.",
        "Fais une double vérification des montants.",
    ],
    "reasoning-scaffold": [
        "Think step by step before you answer.",
        "Let's think step-by-step.",
        "Think out loud while you work.",
        "Think aloud.",
        "Take a deep breath and start.",
        "Show your reasoning in the answer.",
        "Show your thinking.",
        "Write out your reasoning first.",
        "Write down your thinking before the code.",
        "Put your plan in <thinking> tags.",
        "Use a <scratchpad> first.",
        "Start with <brainstorm>.",
        "Réfléchis étape par étape.",
        "Réfléchissez bien au problème étape par étape.",
        "Raisonne étape par étape avant de répondre.",
        "Raisonnez calmement, étape par étape.",
    ],
    "delegation-mandate": [
        "Always use subagents for research.",
        "You should always spawn a sub-agent to read the logs.",
        "Always delegate code review.",
        "Use one subagent per file.",
        "Spawn a subagent for each task.",
        "Start a new sub-agent for every module.",
        "Delegate every subtask.",
        "Delegate all reading to the explorer.",
        "For every task, launch a subagent.",
        "Lance un sous-agent par fichier.",
        "Utilise toujours un sous-agent pour la recherche.",
        "Toujours déléguer la revue.",
        "Délègue toujours les tests.",
        "Déléguez chaque tâche.",
        "Pour chaque tâche, lance un sous-agent.",
    ],
}
NOT_ADVISED = [
    "You must run the tests before you push.",
    "Never push to main.",
    "Always read the board first.",
    "Important: the board is read first.",
    "Il ne faut jamais pousser sur main.",
    "Lance toujours les tests.",
    "Set the level to `CRITICAL` in the logger.",
    "Use logging.CRITICAL for the alerts.",
    "Set NEVER = 0 in the enum.",
    "> [!IMPORTANT]",
    "| 1 | Accessibility | CRITICAL | `ux` |",
    "The guide is a MUST-READ.",
    'RFC 2119 defines "MUST" and "SHOULD".',
    "Be careful with migrations.",
    "Check the work of the build in CI.",
    "Verify the version before you tag.",
    "Vérifie la version avant le tag.",
    "The double-checked locking pattern is broken in old Java.",
    "Follow the release guide step by step.",
    "Suis le guide étape par étape.",
    "Think about the reader.",
    "Show the user the diff.",
    "Each subagent gets its own context window.",
    "Every subagent reads again what it needs.",
    "Always tell the subagent which files to read.",
    "Each time you delegate, name the files to read.",
    "A subagent helps when two pieces are separate.",
    "Chaque sous-agent relit ce dont il a besoin.",
    "Délègue à un sous-agent quand les morceaux sont séparés.",
    "Write `think step by step` nowhere and ``NEVER`` either.",
]


def advice(text: str, relative: str = "AGENTS.md") -> list[tuple[str, int | None]]:
    return [(item["code"], item["line"]) for item in dated_prompting(relative, text)]


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class MatchingTests(unittest.TestCase):
    def test_each_code_matches_its_english_and_french_examples(self):
        """Issue #596: instructions written for older models were read for three security codes and nothing else."""
        for code, examples in ADVISED.items():
            for text in examples:
                with self.subTest(code=code, text=text):
                    self.assertEqual(advice(f"# Rules\n\n{text}\n"), [(code, 3)])

    def test_ordinary_sentences_that_look_alike_are_not_advised(self):
        """Issue #596: lower case, a capital at a sentence start, a mention in quotes or in code are not pressure."""
        for text in NOT_ADVISED:
            with self.subTest(text=text):
                self.assertEqual(advice(f"{text}\n"), [])

    def test_each_item_has_its_message_path_line_and_an_excerpt(self):
        (item,) = dated_prompting(".claude/skills/a/SKILL.md", "Intro.\nNEVER push to main.\n")
        self.assertEqual(set(item), ADVICE_KEYS)
        self.assertEqual((item["path"], item["line"], item["excerpt"]),
                         (".claude/skills/a/SKILL.md", 2, "NEVER push to main."))

    def test_each_message_says_what_to_do_instead(self):
        lever = {"pressure-language": "effort", "verification-ritual": "test", "reasoning-scaffold": "effort",
                 "delegation-mandate": "decide"}
        for code, examples in ADVISED.items():
            (item,) = dated_prompting("AGENTS.md", examples[0] + "\n")
            with self.subTest(code=code):
                self.assertIn(lever[code], item["message"])
        messages = {dated_prompting("AGENTS.md", examples[0])[0]["message"] for examples in ADVISED.values()}
        self.assertEqual(len(messages), 4)

    def test_code_front_matter_and_the_managed_block_are_not_read(self):
        """Issue #596: a fenced block, an inline code span, the routing text of front matter and the block OpenGuildKit
        writes are not instructions a person wrote for the agent."""
        text = ("---\n"
                "description: IMPORTANT - use this skill for every release.\n"
                "---\n"
                "Run `NEVER` and ``think step by step`` as written.\n"
                "```bash\n"
                "echo IMPORTANT\n"
                "```\n"
                "~~~\n"
                "Double-check the output.\n"
                "~~~\n"
                f"{BEGIN}\n"
                "NEVER push to main.\n"
                f"{END}\n"
                "NEVER push to main.\n")
        self.assertEqual(advice(text), [("pressure-language", 14)])
        self.assertEqual(advice(text, "CLAUDE.md"), [("pressure-language", 14)])

    def test_a_first_line_of_dashes_that_is_never_closed_is_not_front_matter(self):
        self.assertEqual(advice("---\nNEVER push to main.\n"), [("pressure-language", 2)])

    def test_a_file_lists_25_lines_of_a_code_and_counts_the_rest(self):
        items = dated_prompting("AGENTS.md", "NEVER push.\n" * 30)
        self.assertEqual(len(items), 26)
        self.assertEqual((items[-1]["code"], items[-1]["line"]), ("pressure-language", None))
        self.assertIn("5 more lines", items[-1]["message"])

    def test_an_excerpt_that_looks_like_a_credential_is_replaced(self):
        token = "ghp_" + "a1B2c3D4" * 4
        (item,) = dated_prompting("AGENTS.md", f"ALWAYS push with {token}.\n")
        self.assertEqual(item["excerpt"], "[redacted]")

    def test_a_line_of_a_megabyte_is_read_in_linear_time(self):
        for name, text in (("capitals", "NEVER " * 170_000), ("ticks", "`" * 1_000_000), ("spans", "`a ``b " * 150_000),
                           ("words", "think always each a " * 50_000), ("french", "réfléchis bien " * 70_000),
                           ("tasks", "for each task, " * 70_000), ("letters", "a" * 1_000_000),
                           ("cells", "|" + "x" * 1_000_000), ("table", "| NEVER " * 150_000)):
            with self.subTest(line=name):
                started = time.monotonic()
                dated_prompting("AGENTS.md", text + "\n")
                self.assertLess(time.monotonic() - started, 10)


class ScanTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def project(self, name: str, files: dict) -> Path:
        root = self.root / name
        for relative, text in files.items():
            write(root, relative, text)
        return root

    def test_config_files_are_not_read_for_advice_and_advice_is_sorted_like_findings(self):
        root = self.project("p", {".mcp.json": '{"mcpServers": {}, "note": "ALWAYS double-check"}',
                                  ".claude/skills/a/SKILL.md": "---\nname: a\n---\nNEVER guess.\n",
                                  "AGENTS.md": "Run.\nThink step by step.\nNEVER guess.\n"})
        result = surfaces.scan(root)
        self.assertEqual([(item["path"], item["line"], item["code"]) for item in result["advice"]],
                         [(".claude/skills/a/SKILL.md", 4, "pressure-language"), ("AGENTS.md", 2, "reasoning-scaffold"),
                          ("AGENTS.md", 3, "pressure-language")])
        self.assertEqual(result["findings"], [])

    def test_the_scripts_of_a_skill_are_read_for_findings_and_not_for_advice(self):
        root = self.project("scripts", {".claude/skills/a/sync.py": "# IMPORTANT: keep in sync with the board.\n",
                                        ".claude/skills/a/run.sh": "# NEVER run this twice.\n",
                                        ".claude/skills/a/SKILL.md": "IMPORTANT: keep in sync with the board.\n",
                                        ".gemini/commands/review.toml": 'prompt = "Think step by step."\n'})
        advised = sorted(item["path"] for item in surfaces.scan(root)["advice"])
        self.assertEqual(advised, [".claude/skills/a/SKILL.md", ".gemini/commands/review.toml"])

    def test_a_shouting_claude_md_is_advised_and_scans_like_a_clean_one(self):
        """Issue #596: advice never changes the findings, the exit code, --strict or SARIF, so a CI job that runs
        host scan --strict does not start failing."""
        shouting = self.project("shouting", {"CLAUDE.md": "IMPORTANT: run the tests.\nYou MUST double-check the "
                                                          "build.\nThink step by step.\nAlways use subagents.\n"})
        clean = self.project("clean", {"CLAUDE.md": "Run the tests.\n"})
        reports = {}
        for root in (shouting, clean):
            reports[root.name] = json.loads(run_cli(root, "host", "scan", "--json", expect=None).stdout)
            self.assertEqual(run_cli(root, "host", "scan", expect=None).returncode,
                             run_cli(clean, "host", "scan", expect=None).returncode)
            self.assertEqual(run_cli(root, "host", "scan", "--strict", expect=None).returncode,
                             run_cli(clean, "host", "scan", "--strict", expect=None).returncode)
        self.assertEqual(reports["shouting"]["findings"], reports["clean"]["findings"])
        self.assertEqual(reports["clean"]["advice"], [])
        self.assertEqual([(item["code"], item["line"]) for item in reports["shouting"]["advice"]],
                         [("pressure-language", 1), ("pressure-language", 2), ("verification-ritual", 2),
                          ("reasoning-scaffold", 3), ("delegation-mandate", 4)])
        self.assertTrue(all(set(item) == ADVICE_KEYS for item in reports["shouting"]["advice"]))
        sarif = [run_cli(root, "host", "scan", "--format", "sarif", expect=None).stdout for root in (shouting, clean)]
        self.assertEqual(sarif[0], sarif[1])

    def test_the_text_lists_the_advice_apart_from_the_findings_and_only_when_there_is_some(self):
        shouting = self.project("shouting", {"AGENTS.md": "IMPORTANT: run the tests.\nNEVER push.\nThink aloud.\n"})
        out = run_cli(shouting, "host", "scan", "--strict", expect=0).stdout
        self.assertIn("found 0 findings.", out)
        self.assertIn("Advice on instructions written for older models (not findings", out)
        self.assertIn("  pressure-language x2  AGENTS.md:1", out)
        self.assertIn("  reasoning-scaffold x1  AGENTS.md:3", out)
        self.assertLess(out.index("Advice on"), out.index("pressure-language"))
        clean = run_cli(self.project("clean", {"AGENTS.md": "Run the tests.\n"}), "host", "scan", expect=0).stdout
        self.assertNotIn("Advice", clean)


class ShippedTextTests(unittest.TestCase):
    """What OpenGuildKit itself gives agents to read stays free of what it advises against in a project."""

    def assertNoAdvice(self, name: str, text: str):
        found = dated_prompting(name, text)
        self.assertEqual([(item["line"], item["code"], item["excerpt"]) for item in found], [], name)

    def test_the_skill_the_agents_and_their_installed_copies_get_no_advice(self):
        files = [*sorted((REPO / "src" / "openguildkit" / "agent_files").rglob("*.md")),
                 *sorted((REPO / "integrations" / "skills").rglob("*.md")),
                 *sorted((REPO / "integrations" / "claude-code" / "agents").glob("*.md")),
                 REPO / "AGENTS.md", *sorted((REPO / "docs" / "agents").glob("*.md"))]
        self.assertGreater(len(files), 20)
        for path in files:
            with self.subTest(path=path.relative_to(REPO).as_posix()):
                self.assertNoAdvice(path.relative_to(REPO).as_posix(), path.read_text(encoding="utf-8"))

    def test_the_managed_block_the_pass_brief_and_the_hook_messages_get_no_advice(self):
        texts = {"AGENTS.md workflow": AGENT_WORKFLOW, "rule packs note": RULE_PACKS_NOTE, "reading rule": READING_RULE,
                 "entry guide": "\n".join(entry_guide()), "prompt hook": NO_TASK}
        for name, text in texts.items():
            with self.subTest(text=name):
                self.assertNoAdvice("brief.md", text)

    def test_the_rules_and_the_boards_of_the_catalog_get_no_advice(self):
        registry = REPO / "src" / "openguildkit" / "registry"
        paths = sorted([*(registry / "packs").rglob("*.json"), *(registry / "boards").rglob("*.json")])
        self.assertGreater(len(paths), 100)
        for path in paths:
            strings = []
            stack = [json.loads(path.read_text(encoding="utf-8"))]
            while stack:
                value = stack.pop()
                if isinstance(value, dict):
                    stack.extend(value.values())
                elif isinstance(value, list):
                    stack.extend(value)
                elif isinstance(value, str):
                    strings.append(value)
            with self.subTest(path=path.relative_to(REPO).as_posix()):
                self.assertNoAdvice("rules.md", "\n".join(strings))


class DocumentationTests(unittest.TestCase):
    def test_the_page_of_host_scan_names_each_code_and_says_advice_leaves_the_exit_code_alone(self):
        page = (REPO / "docs" / "host-scan.md").read_text(encoding="utf-8")
        start = page.index("## Advice on instructions written for older models")
        section = page[start:page.index("\n## ", start + 1)]
        self.assertLess(start, page.index("## What it does not prove"))
        for code in ADVISED:
            with self.subTest(code=code):
                self.assertIn(f"`{code}`", section)
        for words in ("exit code", "`--strict`", "SARIF", "`advice`", "effort"):
            self.assertIn(words, section)


if __name__ == "__main__":
    unittest.main()
