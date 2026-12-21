"""Collects local project evidence and suggested checks without invoking project tools.

Entry: local_inventory, inventory_lines
Tests: tests/test_detect_inventory.py
"""

import re
import stat
from pathlib import Path

from .detect import MAX_DEPTH, walk
from .detect_manifest import MAX_MANIFEST_BYTES
from .errors import OgkError
from .project_checks import MANIFESTS, PYTHON_MANIFESTS, npm_script
from .sensitive import looks_like_credential
from .storage import parse_json, read_json

_MANIFESTS = {*MANIFESTS, *PYTHON_MANIFESTS, "composer.json", "Gemfile", "project.godot", "Makefile",
              "CMakeLists.txt", "meson.build", "pubspec.yaml", "Package.swift", "mix.exs", "Dockerfile"}
_INSTRUCTIONS = {"AGENTS.md", "CLAUDE.md", "GEMINI.md", "CONTRIBUTING.md", ".editorconfig", "copilot-instructions.md"}
_CI = {".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile", ".circleci/config.yml"}
# Never emit script bodies, arbitrary keys, shell arguments, workflow expressions or repository prose.
_SCRIPT = r"(?:test|lint|e2e|check|typecheck|build|verify|qa|integration|smoke|unit)(?:[:-]\w{1,28}){0,4}"
_COMMAND = re.compile(rf"(?:(?:npm|pnpm|yarn|bun) (?:run )?{_SCRIPT}|python -m (?:pytest|unittest discover(?: -s tests)?)"
                      r"|pytest|cargo test|go test \./\.\.\.|dotnet test|mvn test|gradle test)", re.ASCII)
_CHECKS = {"pytest.ini": "python -m pytest", "Cargo.toml": "cargo test", "go.mod": "go test ./...",
           "pom.xml": "mvn test", "build.gradle": "gradle test", "build.gradle.kts": "gradle test"}
_HISTORY = ".git/logs/HEAD"
_OID = rb"(?:[a-f0-9]{40}|[a-f0-9]{64})"
_TEST = re.compile(r"(?:test_(.+)\.py|(.+)_test\.(?:go|py)|(.+)\.(?:test|spec)\.[cm]?[jt]sx?)")


def _ordinary(path: Path, *, directory: bool = False) -> bool:
    """Refuse symlinks, Windows reparse points, special files and hard-linked inputs."""
    try:
        info = path.lstat()
    except OSError:
        return False
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    return stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def _inventory_bytes(path: Path, *, tail: bool = False) -> bytes | None:
    try:
        with path.open("rb") as stream:
            if tail:
                stream.seek(max(0, stream.seek(0, 2) - 16_384))
                return stream.read(16_384)
            data = stream.read(MAX_MANIFEST_BYTES + 1)
            return data if len(data) <= MAX_MANIFEST_BYTES else None
    except OSError:
        return None


def _local_history(root: Path) -> dict:
    """HEAD transitions, not a commit graph. Do not follow a worktree pointer or expose people or messages."""
    source = root / _HISTORY
    heads: list[str] = []
    if _ordinary(root / ".git", directory=True) and _ordinary(source.parent, directory=True) and _ordinary(source):
        data = _inventory_bytes(source, tail=True) or b""
        for line in reversed(data.splitlines()):
            found = re.match(_OID + rb" (" + _OID + rb") ", line)
            if found and found[1].strip(b"0"):
                heads.append(found[1].decode("ascii"))
            if len(heads) == 5:
                break
    return {"source": _HISTORY, "recent_heads": heads, "status": "partial" if heads else "unavailable"}


def _source_kind(scope: str, name: str) -> str | None:
    if name in _MANIFESTS or name.endswith((".csproj", ".sln")):
        return "manifest"
    if name in _INSTRUCTIONS:
        return "instructions"
    if name in ("README.md", "README.rst", "README"):
        return "readme"
    if (scope == ".github/workflows" and name.endswith((".yml", ".yaml"))) or (Path(scope) / name).as_posix() in _CI:
        return "ci"
    if _TEST.fullmatch(name):
        return "test"
    return None


def _declared_scripts(data: bytes, source: str) -> list[tuple[str, str]] | None:
    package = parse_json(data, source)
    scripts = package.get("scripts", {})
    if not isinstance(scripts, dict):
        return None
    declared = package.get("packageManager")
    manager = declared.partition("@")[0] if isinstance(declared, str) else ""
    runner = manager if manager in {"pnpm", "yarn", "bun"} else "npm"
    return [(f"{runner} run {name}", f"Named script: scripts.{name}") for name in sorted(scripts)
            if re.fullmatch(_SCRIPT, name, re.ASCII) and not looks_like_credential(name) and npm_script(scripts, name)]


def _ci_directories(lines: list[str]) -> list[str | None]:
    """Recognize literal workflow, job and step hints, regardless of indentation width or key order."""
    parents: list[tuple[int, str, int]] = []
    contexts = []
    directories = {}
    for number, line in enumerate(lines, 1):
        text = line.lstrip()
        if not text or text.startswith("#"):
            contexts.append((0, 0))
            continue
        # A YAML list can begin at the same indentation as its key (steps:\n- run: ...).
        # Put its marker between the parent key and any fields in the list item.
        listed = text == "-" or text.startswith("- ")
        depth = 2 * (len(line) - len(text)) + int(listed)
        while parents and depth <= parents[-1][0]:
            parents.pop()
        if listed:
            parents.append((depth, "-", number))
            text = text[1:].lstrip()
        job = parents[1][2] if len(parents) >= 2 and parents[0][1] == "jobs" else 0
        start = 2 if job else 0
        scope = parents[start:start + 2]
        keys = [key for _, key, _ in scope]
        step = scope[1][2] if keys == ["steps", "-"] else 0
        contexts.append((job, step))
        key, sep, value = text.partition(":")
        if not sep:
            continue
        value = value.strip()
        if key == "working-directory" and len(parents) == start + 2 and (step or keys == ["defaults", "run"]):
            directories[step or job] = value.strip("'\"").removeprefix("./")
        if not value or value.startswith(("#", "|", ">")):
            parents.append((2 * (len(line) - len(text)), key, number))
    return [directories.get(step or job, directories.get(job, directories.get(0, "."))) for job, step in contexts]


def _mentioned_checks(data: bytes, kind: str, folder: str) -> list[tuple[str, str, str | None]]:
    """Recognize only stand-alone lines, not embedded prose or shell fragments."""
    result = []
    lines = data.decode("utf-8-sig").splitlines()
    directories = _ci_directories(lines) if kind == "ci" else [folder] * len(lines)
    for line, text in enumerate(lines, 1):
        command = text.strip().removeprefix("- ").removeprefix("$ ")
        if kind == "ci":
            command = command.removeprefix("run: ").strip("'\"")
        else:
            command = command.strip("\x60")
        if _COMMAND.fullmatch(command) and not looks_like_credential(command):
            result.append((command, f"Command mentioned on line {line}", directories[line - 1]))
    return result


def _suggestions(path: Path, source: str, kind: str, folder: str) -> list[tuple[str, str, str | None]] | None:
    if path.name in _CHECKS:
        return [(_CHECKS[path.name], f"Conventional test command for {path.name}", folder)]
    if kind not in {"readme", "ci"} and path.name != "package.json":
        return []
    data = _inventory_bytes(path)
    if data is None:
        return None
    if path.name == "package.json":
        scripts = _declared_scripts(data, source)
        return None if scripts is None else [(command, reason, folder) for command, reason in scripts]
    return _mentioned_checks(data, kind, folder)


def _include_folder(folder: Path, name: str) -> bool:
    if name.startswith(".") and name not in {".github", ".circleci"}:
        return False
    return name.isprintable() and not looks_like_credential(name) and _ordinary(folder / name, directory=True)


def _candidate_source(folder: Path, name: str, kind: str | None) -> bool:
    if not kind and Path(name).suffix not in {".py", ".go", ".js", ".ts", ".tsx", ".jsx"}:
        return False
    if name.startswith(".") and name not in {".gitlab-ci.yml", ".editorconfig"}:
        return False
    return name.isprintable() and not looks_like_credential(name) and _ordinary(folder / name)


def local_inventory(root: Path) -> dict:
    """Discover facts without selecting or executing a check; separate command from its working directory."""
    sources: list[dict] = []
    checks, unreadable = [], []
    modules: dict[str, list[str]] = {}
    visited = set()
    for folder, parts, files, folders in walk(root, MAX_DEPTH):
        folders[:] = [name for name in folders if _include_folder(folder, name)]
        scope = "/".join(parts) or "."
        visited.add(scope)
        for name in files:
            path = folder / name
            kind = _source_kind(scope, name)
            if not _candidate_source(folder, name, kind):
                continue
            source = path.relative_to(root).as_posix()
            if not kind:
                modules.setdefault(path.stem, []).append(source)
                continue
            sources.append({"kind": kind, "source": source})
            try:
                proposals = _suggestions(path, source, kind, scope)
            except ValueError:
                proposals = None
            if proposals is None:
                unreadable.append(source)
                continue
            for command, reason, cwd in proposals:
                checks.append({"command": command, "source": source, "reason": reason, "origin": kind,
                               "scope": command.split()[-1] if command.startswith(("npm ", "pnpm ", "bun ", "yarn ")) else "test",
                               "cwd": cwd, "status": "not_run",
                               "confidence": "declared" if name == "package.json" else "inferred"})
    for check in checks:
        if check["cwd"] not in visited:
            check["cwd"] = None  # Do not expose dynamic or out-of-project paths from CI.
    for item in sources:
        if item["kind"] == "test":
            match = _TEST.fullmatch(Path(item["source"]).name)
            if match:
                stem = next(value for value in match.groups() if value)
                item["possible_modules"] = modules.get(stem, [])
    return {"sources": sources, "checks": checks, "unreadable": unreadable, "history": _local_history(root)}


def defer_checks(report: dict, path: Path) -> dict:
    """Keep unknown directories visible. Only render evidence from this scan."""
    data = read_json(path)
    fields = ("source", "cwd", "command")
    rows = data.get("defer")
    if data.keys() != {"defer"} or not isinstance(rows, list) or not all(
        isinstance(row, dict) and row.keys() == set(fields)
        and all(isinstance(row[k], str) and row[k].strip() for k in fields) for row in rows
    ):
        raise OgkError("OGK-CATALOG-111", "Supply a defer list with source, cwd and command strings for each check.")
    decisions = {tuple(row[k] for k in fields) for row in rows}
    active: list[dict] = []
    deferred: list[dict] = []
    for check in report["checks"]:
        key = tuple(check[k] for k in fields)
        (deferred if key in decisions else active).append(check)
    matched = {tuple(check[k] for k in fields) for check in deferred}
    return {**report, "checks": active, "deferred": deferred, "unmatched_decisions": len(decisions - matched)}


def inventory_lines(report: dict) -> list[str]:
    lines = ["Local inventory. No checks selected or run. Confirm working directories and commands before use."]
    for item in report["sources"]:
        lines.append(f"{item['kind']}: {item['source']}")
        for path in item.get("possible_modules", []):
            lines.append(f"  Possible match by file name: {path}")
    for source in report["unreadable"]:
        lines.append(f"Unavailable: {source} (invalid, unreadable or oversized)")
    for check in report["checks"]:
        lines.append(f"Not run: {check['command']} (in {check['cwd'] or 'unknown directory'}; {check['confidence']}) "
                     f"[{check['source']}: {check['reason']}]")
    if "deferred" in report:
        lines.append(f"Deferred: {len(report['deferred'])}. Unmatched decisions: {report['unmatched_decisions']}.")
        for check in report["deferred"]:
            lines.append(f"Deferred, not run: {check['command']} (in {check['cwd']}) "
                         f"[{check['source']}: {check['reason']}]")
    history = report["history"]
    lines.append(f"Recent local HEAD positions ({history['status']}) [{history['source']}]: "
                 + ", ".join(history["recent_heads"]))
    return lines
