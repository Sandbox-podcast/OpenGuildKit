"""Time the CLI commands that run most often, and print the times as a table and as JSON.

    python scripts/bench.py [--repeat N] [--dependencies FILES] [--json]

Each command runs as a real process, as an agent or a hook runs it, in projects
built in a temporary folder: the request status example (guard off), the same
project with 500 tasks of which 5 are approved (guard enforce), that project
again inside a Git repository whose commit the approvals record, a project of
500 tasks closed and exported as the normal path leaves them, a web project
in a Git repository with 5 000 source files whose node_modules holds FILES files
(50 000 by default), a monorepo of 200
packages, a Git repository whose base revision holds 200 exported decision
records, for guard --ci, and a folder of 30 copies of the example project for
`projects`. The project of closed tasks also holds one reviewed task, whose
decision brief (task challenge) compares its checks with the last approval.
The edit hook runs with the payloads of Claude Code, Codex and Gemini CLI. Python caches the bytecode in that folder, as an installed package
does, even when PYTHONDONTWRITEBYTECODE is set. The time of each command is the
median of N runs; "x start" divides it by the time of openguildkit --version,
and "x python" by a bare interpreter start, so the figure stays comparable
between a fast laptop and a slow CI runner.
The report says whether the commands read the bundled catalog from
registry/catalog.bundle.json, as the wheel ships it: run
python scripts/build_catalog_bundle.py first to time what a team installs.
tests/test_performance.py runs the same measures with budgets, with a smaller
node_modules: the walk never enters it, which a test checks on its own.
"""

import argparse
import contextlib
import io
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
sys.path.insert(0, str(SOURCE))

from openguildkit.cli import main as openguildkit_main  # noqa: E402 - INTENTIONAL(#522): after sys.path is set above
from openguildkit.decisions import check_decision_seal, seal  # noqa: E402 - INTENTIONAL(#522): after sys.path is set above
from openguildkit.storage import read_json, write_json  # noqa: E402 - INTENTIONAL(#522): after sys.path is set above
from openguildkit.tasks import write_task  # noqa: E402 - INTENTIONAL(#522): after sys.path is set above

EXAMPLE = ROOT / "examples" / "request-status"
TASK = "request-status"
TASKS = 500
APPROVED = 5
PACKAGES = 200
MERGED = 200
FLEET = 30
CHALLENGED = "challenged"  # the reviewed task of the project of closed tasks
DEPENDENCY_FILES = 50_000
SOURCE_FILES = 5_000  # in the web project, outside node_modules: a bug consult looks for the code its brief names
BUG_BRIEF = ("The status page crashes: `renderStatus()` returns the wrong label in src/app.ts and `missingHelper()` "
             "is never called.")
GIT_IDENTITY = ("-c", "user.name=Bench", "-c", "user.email=bench@example.test", "-c", "commit.gpgsign=false")
ENV = {
    **{key: value for key, value in os.environ.items() if key != "PYTHONDONTWRITEBYTECODE"},
    "PYTHONPATH": os.pathsep.join(filter(None, [str(SOURCE), os.environ.get("PYTHONPATH")])),
    "PYTHONIOENCODING": "utf-8",
    "PYTHONUTF8": "1",
}


def cli(project: Path, *args, stdin: str = "") -> float:
    """Run one command and return its wall time in seconds; a failure stops the benchmark."""
    command = [sys.executable, "-m", "openguildkit", "--project", str(project), *map(str, args)]
    started = time.perf_counter()
    result = subprocess.run(command, input=stdin, capture_output=True, text=True, encoding="utf-8", env=ENV,
                            timeout=600)
    elapsed = time.perf_counter() - started
    # All measured guard scenarios expect success. Exit 2 can also mean invalid arguments.
    if result.returncode:
        raise RuntimeError(f"openguildkit {' '.join(map(str, args))} exited {result.returncode}: {result.stderr}")
    return elapsed


def interpreter() -> float:
    """Wall time of a bare interpreter start, the floor under every command."""
    started = time.perf_counter()
    subprocess.run([sys.executable, "-c", "pass"], check=True, env=ENV, timeout=600)
    return time.perf_counter() - started


def example_project(folder: Path, guard: str = "off") -> Path:
    folder.mkdir(parents=True)
    profile = {**json.loads((EXAMPLE / "profile.json").read_text(encoding="utf-8")), "guard": guard}
    write_json(folder / "profile.json", profile)
    cli(folder, "init", "--answers", folder / "profile.json")
    return folder


def in_process(project: Path, *args, typed: str | None = None) -> str:
    """Run one command in this process, typing at a terminal when typed is given; return its output."""
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.ExitStack() as stack:
        stack.enter_context(contextlib.redirect_stdout(stdout))
        stack.enter_context(contextlib.redirect_stderr(stderr))
        if typed is not None:
            stack.enter_context(patch("sys.stdin", io.StringIO()))
            stack.enter_context(patch("sys.stdin.isatty", return_value=True))
            stack.enter_context(patch("builtins.input", return_value=typed))
        code = openguildkit_main(["--project", str(project), *map(str, args)])
    if code:
        raise RuntimeError(f"openguildkit {' '.join(map(str, args))} failed: {stderr.getvalue().strip()}")
    return stdout.getvalue()


def approve(project: Path, task_id: str) -> None:
    """Consult the example task, record the example review and approve it, as a person at a terminal does."""
    reviewed(project, task_id)
    in_process(project, "task", "decide", task_id, "--approve", "--by", "CE", "--reason", "Agreed",
               typed=task_id)


def git(project: Path, *args) -> None:
    subprocess.run(["git", "-C", str(project), *GIT_IDENTITY, *args], check=True, capture_output=True, timeout=600)


def many_tasks(folder: Path, in_git: bool = False) -> Path:
    """The example project with TASKS records: APPROVED approved, then drafts and consulted copies by halves.

    In a Git repository, each approval records the commit, and every edit hook checks that it is still in the history.
    """
    project = example_project(folder, guard="enforce")
    if in_git:
        git(project, "init", "-q")
        (project / "src").mkdir()
        (project / "src" / "app.py").write_text("print('app')\n", encoding="utf-8")
        git(project, "add", "-A")
        git(project, "commit", "-qm", "Start")
    for index in range(APPROVED):
        approve(project, f"approved-{index}")
    cli(project, "task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
    cli(project, "task", "consult", TASK, "--answers", EXAMPLE / "answers.json")
    tasks = project / ".openguildkit" / "tasks"
    consulted = json.loads((tasks / f"{TASK}.json").read_text(encoding="utf-8"))
    draft = {key: consulted[key] for key in ("schema_version", "brief", "created_at")}
    for index in range(TASKS - APPROVED - 1):
        task_id = f"task-{index:04d}"
        record = {**consulted, "id": task_id} if index % 2 else {**draft, "id": task_id, "status": "draft", "rounds": []}
        write_json(tasks / f"{task_id}.json", record)
    return project


def merged_records(folder: Path) -> Path:
    """A Git repository whose base revision, HEAD~2, holds MERGED exported decision records, then a change of one
    file with its own record, as guard --ci checks a pull request on a repository with a long history. The merged
    records are copies of one export under MERGED task IDs: guard --ci reads them without checking their seals."""
    project = example_project(folder, guard="enforce")
    git(project, "init", "-q")
    (project / "src").mkdir()
    app = project / "src" / "app.py"
    app.write_text("print('app')\n", encoding="utf-8")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "Start")
    approve(project, "merged")
    app.write_text("print('merged')\n", encoding="utf-8")
    exported = project / in_process(project, "task", "export", "merged").strip()
    record = json.loads(exported.read_text(encoding="utf-8"))
    exported.unlink()
    for index in range(MERGED):
        write_json(exported.with_name(f"merged-{index:03d}.json"), {**record, "task": f"merged-{index:03d}"})
    git(project, "add", "-A")
    git(project, "commit", "-qm", "Merged records")
    approve(project, TASK)
    app.write_text("print('status')\n", encoding="utf-8")
    git(project, "commit", "-qam", "Work")
    git(project, "add", in_process(project, "task", "export", TASK).strip())
    git(project, "commit", "-qm", "Record")
    return project


def closed_tasks(folder: Path) -> Path:
    """The example project with TASKS tasks closed and exported, the records the normal path leaves: one task taken
    the whole way, its record copied under the other IDs with the seal of each ID, and each copy exported."""
    folder.mkdir(parents=True)
    profile = json.loads((EXAMPLE / "profile.json").read_text(encoding="utf-8"))
    write_json(folder / "profile.json", {**profile, "checks": []})
    in_process(folder, "init", "--answers", folder / "profile.json")
    first = "closed-0000"
    approve(folder, first)
    in_process(folder, "task", "verify", first)
    checks = [{"check": item["id"], "status": "not-applicable", "reason": "Out of scope.", "owner": "Camille"}
              for item in json.loads(in_process(folder, "task", "checks", first, "--json")) if item["kind"] == "rule"]
    criteria = [{"criterion": "Users only see their own requests.", "status": "met",
                 "evidence": "tests/test_access.py"}]
    write_json(folder / "result.json", {"pull_request": "https://github.com/example/portal/pull/7", "checks": checks,
                                        "criteria": criteria})
    in_process(folder, "task", "result", first, "--file", folder / "result.json")
    in_process(folder, "task", "complete", first, "--by", "Camille", typed=first)
    in_process(folder, "task", "export", first)
    tasks = folder / ".openguildkit" / "tasks"
    record = read_json(tasks / f"{first}.json")
    payload = check_decision_seal(record)
    for index in range(1, TASKS):
        task_id = f"closed-{index:04d}"
        write_task(tasks / f"{task_id}.json", {**record, "id": task_id, "decision": {
            **record["decision"], "seal": seal({**payload, "task": task_id})}})
        in_process(folder, "task", "export", task_id)
    reviewed(folder, CHALLENGED)
    return folder


def reviewed(project: Path, task_id: str) -> None:
    """Consult the example task and record the example review: its decision waits for a person."""
    in_process(project, "task", "new", "--file", EXAMPLE / "brief.md", "--id", task_id)
    in_process(project, "task", "consult", task_id, "--answers", EXAMPLE / "answers.json")
    template = json.loads(in_process(project, "task", "template", task_id))
    write_json(project / "review.json", {"consultation_id": template["consultation_id"],
                                         **json.loads((EXAMPLE / "review.json").read_text(encoding="utf-8"))})
    in_process(project, "task", "review", task_id, "--file", project / "review.json")


def web_project(folder: Path, dependencies: int) -> Path:
    """The example project in a Git repository, with a front end of SOURCE_FILES source files and a node_modules of
    that many files, as npm install leaves it (Git ignores it)."""
    project = example_project(folder)
    (project / "src").mkdir()
    (project / "src" / "app.ts").write_text("export function renderStatus() { return 'open'; }\n", encoding="utf-8")
    for index in range(SOURCE_FILES - 1):
        module = project / "services" / f"svc-{index // 100:02d}"
        module.mkdir(parents=True, exist_ok=True)
        (module / f"file_{index}.ts").write_text(f"export function render{index}() {{ return {index}; }}\n",
                                                 encoding="utf-8")
    (project / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "Start")
    for index in range(dependencies):
        package = project / "node_modules" / f"pkg-{index // 50:04d}" / "lib"
        package.mkdir(parents=True, exist_ok=True)
        (package / f"file-{index % 50}.js").write_text("module.exports = {};\n", encoding="utf-8")
    answers = json.loads((EXAMPLE / "answers.json").read_text(encoding="utf-8"))
    write_json(project / "bug-answers.json", {**answers, "kind": "bug"})
    return project


def monorepo(folder: Path) -> Path:
    """PACKAGES packages over three levels, each with a manifest and a few source files."""
    folder.mkdir(parents=True)
    for index in range(PACKAGES):
        package = folder / ("apps" if index % 2 else "packages") / f"group-{index % 10}" / f"pkg-{index:03d}"
        (package / "src").mkdir(parents=True)
        if index % 3:
            (package / "package.json").write_text(json.dumps({
                "name": f"pkg-{index}", "dependencies": {"react": "^18.3.1", "next": "14.2.0"},
                "devDependencies": {"typescript": "5.6.3", "vitest": "2.1.0"}}), encoding="utf-8")
        else:
            (package / "pyproject.toml").write_text(
                f'[project]\nname = "pkg-{index}"\ndependencies = ["fastapi>=0.110", "psycopg>=3.1"]\n', encoding="utf-8")
        for name in ("index.ts", "util.ts", "README.md"):
            (package / "src" / name).write_text("export {};\n", encoding="utf-8")
        (package / "node_modules" / "ignored").mkdir(parents=True)
    return folder


def fleet(folder: Path) -> Path:
    """FLEET copies of the example project side by side, as a lead's code folder holds them."""
    first = example_project(folder / "p00")
    for index in range(1, FLEET):
        shutil.copytree(first, folder / f"p{index:02d}")
    return folder


def edit_hook(project: Path, host: str = "claude") -> str:
    """The input of the edit hook of Claude Code (Edit), Codex (apply_patch) or Gemini CLI (write_file)."""
    if host == "codex":
        return json.dumps({"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "cwd": str(project),
                           "tool_input": {"command": "*** Begin Patch\n*** Update File: src/app.py\n@@\n-print('app')\n"
                                                     "+print('status')\n*** End Patch\n"}})
    if host == "gemini":
        return json.dumps({"hook_event_name": "BeforeTool", "tool_name": "write_file", "cwd": str(project),
                           "tool_input": {"file_path": str(project / "src" / "app.py"), "content": "print('status')\n"}})
    return json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Edit", "cwd": str(project),
                       "tool_input": {"file_path": str(project / "src" / "app.py")}})


def scenarios(base: Path, dependencies: int = DEPENDENCY_FILES) -> list[tuple[str, callable]]:
    """(name, run) pairs; each run returns the wall time of one command."""
    plain = example_project(base / "plain")
    big = many_tasks(base / "many-tasks")
    closed = closed_tasks(base / "closed-tasks")
    in_git = many_tasks(base / "many-tasks-git", in_git=True)
    web = web_project(base / "web", dependencies)
    repo = monorepo(base / "monorepo")
    merged = merged_records(base / "merged-records")
    projects = fleet(base / "fleet")
    counter = iter(range(10 ** 6))

    def fresh_init():
        folder = base / "init" / str(next(counter))
        folder.mkdir(parents=True)
        return cli(folder, "init", "--answers", EXAMPLE / "profile.json")

    def consult():
        task_id = f"consult-{next(counter)}"
        cli(plain, "task", "new", "--file", EXAMPLE / "brief.md", "--id", task_id)
        return cli(plain, "task", "consult", task_id, "--answers", EXAMPLE / "answers.json")

    def consult_bug():
        task_id = f"bug-{next(counter)}"
        cli(web, "task", "new", BUG_BRIEF, "--id", task_id)
        return cli(web, "task", "consult", task_id, "--answers", web / "bug-answers.json")

    def init_monorepo():
        shutil.rmtree(repo / ".openguildkit", ignore_errors=True)
        for name in ("AGENTS.md", "CLAUDE.md"):
            (repo / name).unlink(missing_ok=True)
        return cli(repo, "init", "--answers", EXAMPLE / "profile.json")

    return [
        ("python -c pass", interpreter),
        ("start (--version)", lambda: cli(plain, "--version")),
        ("catalog --json", lambda: cli(plain, "catalog", "--json")),
        ("init", fresh_init),
        ("task consult", consult),
        (f"task consult, bug, {SOURCE_FILES} source files", consult_bug),
        (f"task list ({TASKS} tasks)", lambda: cli(big, "task", "list")),
        (f"check ({TASKS} tasks)", lambda: cli(big, "check")),
        (f"task list ({TASKS} closed tasks)", lambda: cli(closed, "task", "list")),
        (f"check ({TASKS} closed tasks)", lambda: cli(closed, "check")),
        (f"task challenge ({TASKS} closed tasks)", lambda: cli(closed, "task", "challenge", CHALLENGED)),
        ("references search", lambda: cli(plain, "references", "security")),
        (f"guard --hook pre-edit ({TASKS} tasks)", lambda: cli(big, "guard", "--hook", "pre-edit", stdin=edit_hook(big))),
        (f"guard --hook pre-edit, Codex ({TASKS} tasks)",
         lambda: cli(big, "guard", "--hook", "pre-edit", stdin=edit_hook(big, "codex"))),
        (f"guard --hook pre-edit, Gemini CLI ({TASKS} tasks)",
         lambda: cli(big, "guard", "--hook", "pre-edit", stdin=edit_hook(big, "gemini"))),
        (f"guard --hook pre-edit (Git, {APPROVED} approvals)",
         lambda: cli(in_git, "guard", "--hook", "pre-edit", stdin=edit_hook(in_git))),
        ("guard --hook pre-edit, guard off", lambda: cli(plain, "guard", "--hook", "pre-edit", stdin=edit_hook(plain))),
        (f"guard --hook prompt ({TASKS} tasks)", lambda: cli(big, "guard", "--hook", "prompt", stdin="{}")),
        (f"detect (monorepo, {PACKAGES} packages)", lambda: cli(repo, "detect", "--json")),
        (f"init (monorepo, {PACKAGES} packages)", init_monorepo),
        (f"guard --ci ({MERGED} records on the base)", lambda: cli(merged, "guard", "--ci", "--base", "HEAD~2")),
        (f"projects --surfaces ({FLEET} projects)", lambda: cli(projects, "projects", projects, "--surfaces", "--json")),
    ]


def _validate_counts(repeat: int, dependencies: int) -> None:
    if repeat < 1:
        raise ValueError("--repeat must be at least 1")
    if dependencies < 0:
        raise ValueError("--dependencies must be at least 0")


def measure(repeat: int = 3, dependencies: int = DEPENDENCY_FILES) -> dict:
    """Median seconds per scenario, the runs, and the ratio to the start time."""
    _validate_counts(repeat, dependencies)
    base = Path(tempfile.mkdtemp(prefix="ogk-bench-")).resolve()
    ENV["PYTHONPYCACHEPREFIX"] = str(base / "bytecode")
    try:
        results = {}
        for name, run in scenarios(base, dependencies):
            run()  # warm the file cache and the bytecode
            runs = [run() for _ in range(repeat)]
            results[name] = {"median": statistics.median(runs), "runs": runs}
        start, floor = results["start (--version)"]["median"], results["python -c pass"]["median"]
        for item in results.values():
            item["x_start"], item["x_python"] = item["median"] / start, item["median"] / floor
        return results
    finally:
        shutil.rmtree(base, ignore_errors=True)


def catalog_bundle() -> bool:
    """Whether the commands read the bundled catalog from registry/catalog.bundle.json, as the wheel ships it, rather
    than from its record files, as a checkout without the bundle does."""
    from openguildkit import catalog

    return catalog._read_bundle(catalog.registry_folder()) is not None


def report(results: dict) -> dict:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(terse=True),
        "catalog_bundle": catalog_bundle(),
        "results": {name: {"median_s": round(item["median"], 3), "x_start": round(item["x_start"], 1),
                           "x_python": round(item.get("x_python", 0), 1)} for name, item in results.items()},
    }


def table(results: dict) -> str:
    width = max(map(len, results))
    lines = [f"{'command':<{width}}  median s  x start  x python", f"{'-' * width}  --------  -------  --------"]
    lines += [f"{name:<{width}}  {item['median']:8.3f}  {item['x_start']:7.1f}  {item.get('x_python', 0):8.1f}"
              for name, item in results.items()]
    lines.append("Bundled catalog read from registry/catalog.bundle.json, as the wheel ships it." if catalog_bundle()
                 else "Bundled catalog read from its record files: no up-to-date registry/catalog.bundle.json, which "
                      "the wheel ships (python scripts/build_catalog_bundle.py).")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repeat", type=int, default=5, help="Runs per command (minimum 1, default 5).")
    parser.add_argument("--dependencies", type=int, default=DEPENDENCY_FILES,
                        help=f"Files in the web project's node_modules (minimum 0, default {DEPENDENCY_FILES}).")
    parser.add_argument("--json", action="store_true", help="Print only the JSON report.")
    args = parser.parse_args()
    try:
        _validate_counts(args.repeat, args.dependencies)
    except ValueError as error:
        parser.error(str(error))
    results = measure(args.repeat, args.dependencies)
    if not args.json:
        print(table(results))
        print()
    print(json.dumps(report(results), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
