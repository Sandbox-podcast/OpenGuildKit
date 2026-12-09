"""Install the OpenGuildKit demo in one folder of this machine, and say what to try first.

    python scripts/demo.py [DIR] [--host claude-code|codex|gemini-cli|other] [--guard observe|enforce]
                           [--no-web] [--no-install]

DIR (default: ~/openguildkit-demo) must be empty or missing. The script makes two folders there:

    venv/    OpenGuildKit of this checkout, installed in editable mode: you test the code you cloned
    portal/  the fictional support portal of web/scripts/sample-project.py, with six tasks in six different states

It then sets the agent host and the board guard of the portal, installs the host settings and hooks, runs `check`,
builds the web interface when Node is there, and prints the tour. The tour is docs/try-the-demo.md.
Approvals need a person at a terminal: the sample script plays that person for its own fixture tasks only, so that
every state exists. Never use this on a real project; delete DIR when you are done.
"""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 - INTENTIONAL(#520): the one line an older Python gets
    raise SystemExit(f"OpenGuildKit needs Python 3.11 or later; this is Python {sys.version_info[0]}.{sys.version_info[1]}. "
                     "Run it with python3.11 or newer.")

import argparse
import os
import shutil
import subprocess
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTS = ("claude-code", "codex", "gemini-cli", "other")
AGENT_COMMANDS = {"claude-code": "claude", "codex": "codex", "gemini-cli": "gemini"}


def bin_folder(demo: Path) -> Path:
    """Where the environment keeps its commands: Scripts on Windows, bin elsewhere."""
    return demo / "venv" / ("Scripts" if os.name == "nt" else "bin")


def run(command: list, *, cwd: Path | None = None, env: dict | None = None) -> str:
    """What a command prints; a failure stops the demo with the command and the end of its messages."""
    result = subprocess.run([str(word) for word in command], cwd=cwd, env=env, capture_output=True, text=True, errors="replace", check=False)
    if result.returncode:
        tail = "\n".join((result.stderr or result.stdout).strip().splitlines()[-12:])
        raise SystemExit(f"{' '.join(str(word) for word in command)}\nexited with {result.returncode}:\n{tail}")
    return result.stdout


def step(text: str) -> None:
    print(f"- {text}", flush=True)


def environment(demo: Path, install: bool) -> tuple[Path, dict]:
    """The interpreter that builds the sample, and the environment that runs the CLI: the demo's own, or this one's."""
    env = dict(os.environ)
    if not install:
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(ROOT / "src"), env.get("PYTHONPATH")]))
        return Path(sys.executable), env
    step(f"Installing OpenGuildKit of this checkout in {demo / 'venv'} (needs the network, takes about a minute)")
    venv.create(demo / "venv", with_pip=True)
    python = bin_folder(demo) / ("python.exe" if os.name == "nt" else "python")
    run([python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-e", ROOT])
    env["PATH"] = str(bin_folder(demo)) + os.pathsep + env.get("PATH", "")
    env.pop("PYTHONPATH", None)
    return python, env


def cli(portal: Path, env: dict, install: bool, python: Path, *words: str) -> str:
    """Run one command of the CLI on the portal, as the person at the terminal would."""
    command = ["openguildkit"] if install else [python, "-m", "openguildkit"]
    return run([*command, "--project", portal, *words], env=env)


def equip(portal: Path, env: dict, install: bool, python: Path, host: str, guard: str) -> None:
    """Set the guard and the host, write the host settings, and fail when `check` does not pass."""
    reason = ["--by", "Demo", "--reason", "Try the board guard in the demo"]
    cli(portal, env, install, python, "profile", "set", "guard", guard, *reason)
    if host == "other":
        return
    cli(portal, env, install, python, "profile", "set", "host", host, *reason)
    if install:  # The hooks call `openguildkit` by name: without the environment on the PATH the setting reads missing.
        cli(portal, env, install, python, "host", "apply")
        cli(portal, env, install, python, "check")


def build_web(env: dict) -> str:
    """Build the web interface once, when Node is there; the text says what happened."""
    web = ROOT / "web"
    if (web / "dist" / "index.html").is_file():
        return "The web interface is already built."
    npm = shutil.which("npm")
    if npm is None:
        return "Node is missing: `openguildkit ui` will say how to build the page (Node 22.12 or 24, then npm ci and npm run build in web/)."
    step("Building the web interface (npm ci, npm run build; about a minute)")
    run([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=web, env=env)
    run([npm, "run", "build"], cwd=web, env=env)
    return "The web interface is built."


def tour(demo: Path, host: str, guard: str, web_note: str, install: bool) -> str:
    """The lines printed at the end: where things are, how to enter the demo, what to open next."""
    program = "openguildkit" if install else "python -m openguildkit"
    agent = AGENT_COMMANDS.get(host)
    # The widest command sets the column, so `python -m openguildkit task list` keeps a space before its note.
    width = max(28, len(program + " task list") + 2)
    activate =(f"{bin_folder(demo) / 'Activate.ps1'}   (PowerShell; in cmd: {bin_folder(demo) / 'activate.bat'})"
                if os.name == "nt" else f"source {bin_folder(demo) / 'activate'}")
    lines = [
        f"The demo is in {demo}",
        f"  portal/  the fictional support portal: six tasks in six states, the guard in `{guard}`, the host `{host}`",
        "  venv/    OpenGuildKit of this checkout" if install else "  OpenGuildKit runs from this checkout (no environment was made)",
        f"  {web_note}",
        "",
        "Each time you come back, enter the demo from a terminal:",
        f"  {activate}" if install else f"  set PYTHONPATH to {ROOT / 'src'}",
        f"  cd {demo / 'portal'}",
        "",
        "Then:",
        f"  {program + ' task list':<{width}}what each task waits for",
        f"  {program + ' ui':<{width}}the same project in your browser",
    ]
    if agent:
        lines.append(f"  {agent:<{width}}your agent, in this folder: the hooks answer before it edits")
    lines += ["", f"The tour, with what each command answers: {ROOT / 'docs' / 'try-the-demo.md'}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dir", metavar="DIR", nargs="?", default=str(Path.home() / "openguildkit-demo"),
                        help="an empty or missing folder (default: ~/openguildkit-demo)")
    parser.add_argument("--host", choices=HOSTS, default="claude-code", help="the agent that will work in the portal")
    parser.add_argument("--guard", choices=("observe", "enforce"), default="observe",
                        help="observe flags an edit without an approved task; enforce refuses it")
    parser.add_argument("--no-web", action="store_true", help="do not build the web interface")
    parser.add_argument("--no-install", action="store_true", help="run from this checkout, without a virtual environment")
    args = parser.parse_args(argv)
    demo = Path(args.dir).expanduser().resolve()
    if demo.exists() and any(demo.iterdir()):
        raise SystemExit(f"{demo} is not empty. Pick an empty folder, or delete it first.")
    demo.mkdir(parents=True, exist_ok=True)
    install = not args.no_install
    python, env = environment(demo, install)
    step("Building the sample project (six tasks, a market dossier, alerts and a design system)")
    run([python, ROOT / "web" / "scripts" / "sample-project.py", demo / "portal"], env=env)
    step(f"Setting the guard to {args.guard} and the host to {args.host}")
    equip(demo / "portal", env, install, python, args.host, args.guard)
    web_note = "The web interface is not built (--no-web)." if args.no_web else build_web(env)
    print("\n" + tour(demo, args.host, args.guard, web_note, install))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
