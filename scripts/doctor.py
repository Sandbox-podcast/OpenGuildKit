"""Say in one line per problem what this workstation lacks to work on OpenGuildKit.

    python scripts/doctor.py

Checks Python against requires-python, Git, Node against web/package.json, npm, the origin/main revision that
scripts/check_fast.py compares with, and web/node_modules. Exits 0 when nothing is missing, 1 otherwise.
"""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 - INTENTIONAL(#520): the one line an older Python gets
    raise SystemExit(f"OpenGuildKit needs Python 3.11 or later; this is Python {sys.version_info[0]}.{sys.version_info[1]}. "
                     "Run it with python3.11 or newer.")

import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _output(command: list[str], cwd: Path) -> str | None:
    """What a command prints, or None when it is missing or fails."""
    executable = shutil.which(command[0])
    if executable is None:
        return None
    try:
        result = subprocess.run([executable, *command[1:]], cwd=cwd, capture_output=True, text=True,
                                timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def probe(root: Path = ROOT) -> dict:
    """The versions and revisions this machine has: None for what is missing."""
    return {
        "python": f"{sys.version_info[0]}.{sys.version_info[1]}",
        "git": _output(["git", "--version"], root),
        "node": _output(["node", "--version"], root),
        "npm": _output(["npm", "--version"], root),
        "origin/main": _output(["git", "rev-parse", "--verify", "--quiet", "origin/main^{commit}"], root),
    }


def _numbers(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text))


def supports_node(version: str, engines: str) -> bool:
    """The web manifest lists stable releases as ^major.minor.patch alternatives (positive majors)."""
    if not re.fullmatch(r"v?[0-9]+\.[0-9]+\.[0-9]+", version):
        return False
    current = _numbers(version)
    for branch in engines.split("||"):
        if re.fullmatch(r"\^[1-9][0-9]*\.[0-9]+\.[0-9]+", branch.strip()):
            floor = _numbers(branch)
            if current[0] == floor[0] and current >= floor:
                return True
    return False


def problems(found: dict, root: Path = ROOT) -> list[str]:
    """One line per missing tool or wrong version."""
    lines = []
    floor = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["requires-python"]
    if _numbers(found["python"]) < _numbers(floor):
        lines.append(f"Python {found['python']}: OpenGuildKit needs Python {floor.removeprefix('>=')} or later.")
    if not found["git"]:
        lines.append("git is not on PATH: install Git.")
    node = (root / ".nvmrc").read_text(encoding="utf-8").strip()
    if not found["node"]:
        lines.append(f"node is not on PATH: install Node {node} (.nvmrc) for web/ and integrations/ci/.")
    else:
        engines = json.loads((root / "web" / "package.json").read_text(encoding="utf-8"))["engines"]["node"]
        if not supports_node(found["node"], engines):
            lines.append(f"Node {found['node'].lstrip('v')}: web/ needs {engines}. CI uses Node {node} (.nvmrc).")
    if not found["npm"]:
        lines.append("npm is not on PATH: it comes with Node.")
    if found["git"] and not found["origin/main"]:
        lines.append("origin/main is unknown: run git fetch origin main, or give scripts/check_fast.py --base HEAD.")
    if not (root / "web" / "node_modules").is_dir():
        lines.append("web/node_modules is missing: run cd web && npm ci --ignore-scripts.")
    return lines


def main() -> int:
    found = problems(probe())
    for line in found:
        print(f"doctor: {line}")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
