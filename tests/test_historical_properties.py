"""Generated, finite regression properties over local data, without extra packages."""

import ast
import unittest
from itertools import product
from pathlib import Path

from openguildkit.git import split_names, unquote
from tests.support import load_script

ROOT = Path(__file__).resolve().parents[1]
DEMO = load_script(ROOT / "scripts" / "demo.py")
ERRORS = load_script(ROOT / "scripts" / "build_errors.py")
C_ESCAPES = {9: r"\t", 10: r"\n", 34: r"\"", 92: r"\\"}


def quoted_git_name(path: str) -> str:
    """An independent C-quoted representation of a name, as in older Git records."""
    return '"' + "".join(C_ESCAPES[byte] if byte in C_ESCAPES else
                         chr(byte) if 32 <= byte < 127 else f"\\{byte:03o}"
                         for byte in path.encode("utf-8")) + '"'


class HistoricalPropertiesTests(unittest.TestCase):
    def test_git_name_survives_both_listing_encodings(self):
        """Issue #458: a path with spaces or non-ASCII bytes must still match its original name."""
        prefixes = ("docs", "ressources locales", "équipe", "日本語", "coût 🏔", "e\u0301tude")
        stems = ("plan", "résumé", "日本", 'fiche "A"', r"plan\B", "a\tb\nc")
        suffixes = (".md", " 2026.json", " .txt")
        paths = []
        for prefix, stem, suffix in product(prefixes, stems, suffixes):
            name = f"{prefix}/{stem}{suffix}"
            paths.append(name)
            with self.subTest(name=name):
                # Git's non-NUL listing may leave printable plain ASCII names alone.
                listed = quoted_git_name(name)
                self.assertEqual(unquote(listed if "\\" in listed else name), name)
        self.assertEqual(split_names(b"\0".join(name.encode("utf-8") for name in paths) + b"\0"), paths)

    def test_diagnostic_template_preserves_source_spelling(self):
        """Issue #696: the error register preserves byte offsets, quotes, and nested formats."""
        prefixes = ("State: ", "État : ", "費用 : ", "🧭 : ")
        expressions = ("value", "task['id']", 'f"Task {task[\'id\']}"', "first or\n    second")
        conversions = ("", "!r", "!s")
        formats = ("", ":.2f", ":{width}.{precision}f")
        for label, field, conversion, format_spec in product(prefixes, expressions, conversions, formats):
            template = label + "{" + field + conversion + format_spec + "}"
            source = 'f"""' + template + '"""'
            with self.subTest(template=template):
                expression = ast.parse(source, mode="eval").body
                self.assertEqual(ERRORS._template(expression, source.encode("utf-8").split(b"\n")), template)

    def test_demo_tour_keeps_command_notes_separate_and_aligned(self):
        """Issue #583: a displayed command never runs into its description."""
        hosts = ("claude-code", "codex", "gemini-cli", "other")
        notes = ("Web interface not built.", "Interface déjà compilée.")
        paths = (Path("demo"), Path("support team") / "essai é")
        for host, install, guard, note, path in product(hosts, (True, False), ("observe", "enforce"), notes, paths):
            program = "openguildkit" if install else "python -m openguildkit"
            with self.subTest(host=host, install=install, guard=guard, note=note, path=path):
                tour = DEMO.tour(path, host, guard, note, install).splitlines()
                positions = []
                for action, expected in (("task list", "what each task waits for"),
                                         ("ui", "the same project in your browser")):
                    command = f"  {program} {action}"
                    matching = [line for line in tour if line.startswith(command)]
                    self.assertEqual(len(matching), 1)
                    suffix = matching[0][len(command):]
                    self.assertTrue(suffix.startswith(" "))
                    self.assertEqual(suffix.strip(), expected)
                    positions.append(matching[0].index(expected))
                self.assertEqual(positions[0], positions[1])
