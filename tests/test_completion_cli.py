"""Shell completion and the reference of the commands, both written from the parser (issue #499)."""

import argparse
import ntpath
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

from openguildkit.cli import command_parser
from openguildkit.completion_cli import reference, script
from tests.support import run_cli
from tests.test_cli_surface import options, walk

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "cli_reference.py"
PAGE = ROOT / "docs" / "cli.md"


def shell_run(executable: str, text: str, *, syntax: bool = False) -> subprocess.CompletedProcess:
    """Never pass a Windows path or translate LF to CRLF on a Unix shell's standard input."""
    flags = ["--noprofile", "--norc"] if Path(executable).stem.lower() == "bash" else ["-f"]
    if syntax:
        flags.append("-n")
    return subprocess.run([executable, *flags, "-s"], input=text.replace("\r\n", "\n").encode("utf-8"),
                          capture_output=True, timeout=60, check=False)


def interpreters(shell: str) -> list[str]:
    """The Windows WSL launcher may exist without a Linux installation. Probe it and Git Bash separately."""
    paths = [shutil.which(shell)]
    if sys.platform == "win32" and shell == "bash":
        if root := os.environ.get("SystemRoot"):
            launcher = Path(root) / "System32" / "bash.exe"
            if launcher.is_file():
                paths.append(str(launcher))
        if git := shutil.which("git"):
            bundled = Path(git).parent.parent / "bin" / "bash.exe"
            if bundled.is_file():
                paths.append(str(bundled))
    working = []
    seen = set()
    for path in paths:
        if not path or os.path.normcase(path) in seen:
            continue
        seen.add(os.path.normcase(path))
        try:
            if shell_run(path, "exit 0\n").returncode == 0:
                working.append(path)
        except (OSError, subprocess.TimeoutExpired):
            continue  # Only skip a failed startup probe. Real completion failures must still surface.
    return working


def completed(executable: str, text: str, body: str) -> list[str]:
    done = shell_run(executable, body.replace("source FILE; ", f"\n{text}\n") + "\n")
    if done.returncode:
        raise AssertionError(f"{executable}: {done.stderr.decode('utf-8', errors='replace')}")
    return done.stdout.decode("utf-8").split()


class ScriptTests(unittest.TestCase):
    def test_the_command_prints_a_script_for_each_shell(self):
        """Issue #499: `openguildkit completion` was an invalid choice, 94 commands had no completion."""
        for shell, printed in (("bash", run_cli(ROOT, "completion", "bash").stdout),
                               ("zsh", run_cli(ROOT, "completion", "zsh").stdout)):
            with self.subTest(shell=shell):
                self.assertEqual(printed, script(shell, command_parser()))
                self.assertIn("openguildkit", printed)

    def test_the_shell_reads_the_scripts_without_error(self):
        """Issue #697: Unix shells cannot open a temporary file named with Windows backslashes."""
        for shell in ("bash", "zsh"):
            for executable in interpreters(shell):
                with self.subTest(executable=executable):
                    checked = shell_run(executable, script(shell, command_parser()), syntax=True)
                    self.assertEqual((checked.returncode, checked.stderr), (0, b""))
                    self.assertNotEqual(shell_run(executable, "if then\n", syntax=True).returncode, 0)

    def test_issue_697_absent_shell_and_windows_line_endings(self):
        """Issue #697: the shell's input must be UTF-8 bytes with LF, not platform text."""
        with (patch.object(shutil, "which", return_value=None), patch.object(Path, "is_file", return_value=False),
              patch.object(subprocess, "run") as run):
            self.assertEqual(interpreters("bash"), [])
            run.assert_not_called()
            shell_run("bash", "echo été\r\n")
            self.assertEqual(run.call_args.kwargs["input"], "echo été\n".encode())

    def test_issue_697_probes_each_windows_bash_once_in_either_path_order(self):
        """Issue #697: one broken launcher must not hide a working Bash, even when Git is first."""
        wsl = str(Path("Windows") / "System32" / "bash.exe")
        git = str(Path("Git") / "bin" / "bash.exe")
        outcomes = (0, 1, OSError("cannot start"), subprocess.TimeoutExpired("bash", 60))
        for order, first, second in product(((wsl, git), (git, wsl)), outcomes, outcomes):
            found = {"bash": order[0].removesuffix(".exe") + ".EXE", "git": str(Path("Git") / "cmd" / "git.exe")}
            results = [subprocess.CompletedProcess([], rc) if isinstance(rc, int) else rc for rc in (first, second)]
            with (self.subTest(order=order, first=first, second=second), patch.object(sys, "platform", "win32"),
                  patch.dict(os.environ, SystemRoot="Windows"), patch.object(Path, "is_file", return_value=True),
                  patch.object(os.path, "normcase", ntpath.normcase), patch.object(shutil, "which", side_effect=found.get),
                  patch.object(subprocess, "run", side_effect=results) as run):
                working = interpreters("bash")
                self.assertEqual([call.args[0][0].lower() for call in run.call_args_list], [p.lower() for p in order])
                self.assertEqual([p.lower() for p in working],
                                 [p.lower() for p, rc in zip(order, (first, second), strict=True) if rc == 0])

    def test_bash_offers_the_actions_options_and_values_of_the_command_typed(self):
        shells = interpreters("bash")
        if not shells:
            self.skipTest("no working bash")
        for executable in shells:
            with self.subTest(executable=executable):
                self.check_bash_offers(executable)

    def check_bash_offers(self, executable):
        text = script("bash", command_parser())

        def offered(*words: str, current: str = "") -> list[str]:
            typed = " ".join(["openguildkit", *words, current])
            return completed(executable, text, f"source FILE; COMP_WORDS=({typed}); COMP_CWORD={len(words) + 1}; _openguildkit; "
                                           'printf "%s\\n" "${COMPREPLY[@]}"')

        self.assertEqual(offered("task", current="pa"), ["pass"])
        self.assertIn("decision-payload", offered("task"))
        self.assertEqual(sorted(set(offered("host")) & {"check", "apply", "scan"}), ["apply", "check", "scan"])
        self.assertEqual(offered("check", current="--for"), ["--format"])
        self.assertEqual(offered("check", "--format"), ["text", "sarif"])
        # An option and its value before the command are not read as commands.
        self.assertEqual(offered("--project", "somewhere", "task", current="li"), ["list"])
        # The options that may follow any command.
        self.assertIn("--project", offered("task", "list"))

    def test_zsh_reads_the_same_words_as_bash(self):
        shells = interpreters("zsh")
        if not shells:
            self.skipTest("no working zsh")
        text = script("zsh", command_parser())
        self.assertEqual(completed(shells[0], text, "compdef() { :; }; source FILE; _openguildkit_candidates check --format"),
                         ["text", "sarif"])
        self.assertIn("pass", completed(shells[0], text, "compdef() { :; }; source FILE; _openguildkit_candidates task"))
        # `path` is tied to PATH in zsh: a function that makes it local loses every command.
        self.assertIn("catalog", completed(shells[0], text, "compdef() { :; }; source FILE; _openguildkit_candidates"))

    def test_every_command_of_the_parser_is_in_the_script(self):
        text = script("bash", command_parser())
        missing = [" ".join(path) for path, _ in walk(command_parser()) if path and f"'{' '.join(path)}')" not in text
                   and f"\n    {' '.join(path)})" not in text]
        self.assertEqual(missing, [])


class ReferenceTests(unittest.TestCase):
    def test_the_page_lists_every_command_and_every_option_with_its_help(self):
        """Issue #499: nothing listed the 94 commands and 361 options; 8 options were written in no page."""
        for path, parser in walk(command_parser()):
            if not path:
                continue
            with self.subTest(command=" ".join(path)):
                text = (PAGE.parent / "cli" / f"{path[0]}.md").read_text(encoding="utf-8")
                heading = f"{'#' * (len(path) + 1)} {' '.join(path)}\n"
                self.assertIn(heading, text)
                section = text.partition(heading)[2].split("\n#", 1)[0]
                self.assertIn(parser.description, section)
                for action in options(parser):
                    self.assertIn(f"`{action.option_strings[0]}", section)
                    self.assertIn((action.help or "").split(". ")[0][:40], section)

    def test_a_new_option_changes_the_reference(self):
        small = argparse.ArgumentParser(prog="openguildkit", description="Small.")
        commands = small.add_subparsers(dest="command", metavar="COMMAND")
        leaf = commands.add_parser("go", help="Go there.")
        before = reference(small)
        leaf.add_argument("--fast", help="Do not stop.")
        after = reference(small)
        self.assertNotIn("--fast", before)
        self.assertIn("`--fast FAST`: Do not stop.", after)

    def test_the_page_is_current_and_a_stale_one_fails(self):
        """Issue #591: the generated reference outgrew a single page."""
        def run(page: Path) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, "-I", str(SCRIPT), "--check", "--page", str(page)],
                                  capture_output=True, text=True, check=False)

        self.assertEqual(run(PAGE).returncode, 0, run(PAGE).stderr)
        with tempfile.TemporaryDirectory(prefix="ogk-page-") as folder:
            stale = Path(folder) / "cli.md"
            shutil.copyfile(PAGE, stale)
            shutil.copytree(PAGE.parent / "cli", stale.parent / "cli")
            self.assertEqual(run(stale).returncode, 0)
            command = stale.parent / "cli" / "task.md"
            command.write_text(command.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            failed = run(stale)
            self.assertEqual(failed.returncode, 1)
            self.assertIn(f"{command} is out of date", failed.stderr)

    def test_check_reports_a_page_left_behind_after_a_command_is_removed(self):
        with tempfile.TemporaryDirectory(prefix="ogk-page-") as folder:
            index = Path(folder) / "cli.md"
            shutil.copyfile(PAGE, index)
            shutil.copytree(PAGE.parent / "cli", index.parent / "cli")
            obsolete = index.parent / "cli" / "old-command.md"
            obsolete.write_text("# Old command\n", encoding="utf-8")
            check = subprocess.run([sys.executable, "-I", str(SCRIPT), "--check", "--page", str(index)],
                                   capture_output=True, text=True, check=False)
            self.assertEqual(check.returncode, 1)
            self.assertIn(f"{obsolete} no longer corresponds to a command", check.stderr)


if __name__ == "__main__":
    unittest.main()
