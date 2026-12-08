"""The instructions file of each MCP server: what the agent may do there, what it never does and what it asks the
person first; `tools instructions` lists, shows and writes them, and `tools apply` refuses a live server without them.

Each file is .openguildkit/mcp/SERVER.md, committed with the project and named after the server as the host knows it:
the `key` tools apply records in tools.json, or the name in the project's MCP settings. Purpose, Allowed and Forbidden
are required and keep no PLACEHOLDER; Ask first and Notes are optional. The managed block of AGENTS.md tells the agent
to read them with `openguildkit tools instructions SERVER` before it calls a server (#572).

Entry: FOLDER, SECTIONS, PLACEHOLDER, instructions_path, parse_instructions, read_instructions, render_file,
starting_file, write_instructions, check_live_instructions, plan_instructions, instructions_line, run_instructions
Tests: tests/test_tool_instructions.py
"""

import re
from pathlib import Path

from . import lazy_re
from .errors import OgkError
from .sensitive import credential_kind, redact_credentials
from .storage import print_json, project_lock, read_json, write_text
from .tool_connections import read_manifest

FOLDER = "mcp"
PLACEHOLDER = "[to fill]"
# Each section: its JSON key, its heading in the file, whether it is required, and whether it lists items.
SECTIONS = (
    ("purpose", "Purpose", True, False),
    ("allowed", "Allowed", True, True),
    ("forbidden", "Forbidden", True, True),
    ("ask_first", "Ask first", False, True),
    ("notes", "Notes", False, False),
)
READY, INCOMPLETE, MISSING = "ready", "incomplete", "missing"
# A server's name as a file name: what registry IDs and most MCP settings use.
SERVER_NAME = lazy_re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
# The agent reads the file before each server it calls: bounded like the rest of what it reads.
MAX_FILE = 32_000
MAX_ITEMS = 30
MAX_ITEM = 400
MAX_TEXT = 2_000
_HEADING = lazy_re.compile(r"##[ \t]+(.+?)[ \t]*#*[ \t]*")
_BULLET = lazy_re.compile(r"(?:[-*+]|\d{1,3}[.)])[ \t]+(.*)")
_COMMENT = lazy_re.compile(r"<!--.*?-->", re.S)
_BY_TITLE = {title.casefold(): key for key, title, _, _ in SECTIONS}
_TITLES = ", ".join(title for _, title, _, _ in SECTIONS)
GUIDE = ("<!-- The agent reads this file before it calls the server, with openguildkit tools instructions {key}. "
         "Allowed: what it may do there. Forbidden: what it never does. Ask first: what it asks the person before "
         "doing. One item per line. -->")
EXAMPLES = {
    "purpose": "Why the team connects this server, such as: cite the support tickets of project SUP in reviews.",
    "allowed": "What the agent may do there, such as: search and read the issues of project SUP.",
    "forbidden": "What the agent never does there, such as: create, edit, move or delete an issue.",
    "ask_first": "What the agent asks the person before doing, such as: add a comment to an issue. Remove this "
                 "section if nothing applies.",
}


def instructions_path(state: Path, key: str) -> Path:
    if not isinstance(key, str) or not SERVER_NAME.fullmatch(key):
        raise OgkError("OGK-TOOLS-042", f"{str(key)[:64]!r} cannot name an instructions file: use the server's name, "
                       "with letters, digits, dots, hyphens or underscores, starting with a letter or a digit.")
    return state / FOLDER / f"{key}.md"


def _instructions_file(key: str) -> str:
    return f".openguildkit/{FOLDER}/{key}.md"


def _items(lines: list[str]) -> list[str]:
    """One item per bullet; an indented line continues the item above it."""
    items: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        bullet = _BULLET.fullmatch(stripped)
        if bullet:
            items.append(bullet.group(1).strip())
        elif items and line[:1].isspace():
            items[-1] = f"{items[-1]} {stripped}"
        else:
            items.append(stripped)
    return [item for item in items if item]


def _text(lines: list[str]) -> str:
    text = "\n".join(line.rstrip() for line in lines).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def parse_instructions(text: str) -> tuple[dict, list[str]]:
    """The sections of an instructions file, and what keeps them from being complete."""
    bodies: dict[str, list[str]] = {}
    problems, current = [], None
    for line in _COMMENT.sub("", text).splitlines():
        heading = _HEADING.fullmatch(line.rstrip())
        if heading:
            title = heading.group(1)
            current = _BY_TITLE.get(title.casefold())
            if current is None:
                problems.append(f"Unknown section {title[:60]}: the sections are {_TITLES}.")
            elif current in bodies:
                problems.append(f"The section {title} appears twice: keep one.")
            else:
                bodies[current] = []
            continue
        if current is not None:
            bodies[current].append(line)
    values: dict = {}
    for key, title, required, listed in SECTIONS:
        body = bodies.get(key)
        value = _items(body or []) if listed else _text(body or [])
        values[key] = value
        if required and not value:
            problems.append(f"The section {title} is {'missing' if body is None else 'empty'}.")
        if any(PLACEHOLDER in item for item in (value if listed else [value])):
            problems.append(f"The section {title} still holds {PLACEHOLDER}: write the team's own words in its place"
                            + ("." if required else ", or remove the section."))
        if listed and len(value) > MAX_ITEMS:
            problems.append(f"The section {title} lists more than {MAX_ITEMS} items.")
        if listed and any(len(item) > MAX_ITEM for item in value):
            problems.append(f"An item of {title} is longer than {MAX_ITEM} characters: split it.")
        if not listed and len(value) > MAX_TEXT:
            problems.append(f"The section {title} is longer than {MAX_TEXT} characters.")
    return values, problems


def _empty() -> dict:
    return {key: [] if listed else "" for key, _, _, listed in SECTIONS}


def read_instructions(state: Path, key: str) -> dict:
    """A server's instructions as its file holds them: the sections, the state (ready, incomplete or missing) and what
    keeps them incomplete. A credential in the file is masked and makes it incomplete."""
    path = instructions_path(state, key)
    found = {"path": _instructions_file(key), **_empty()}
    if path.is_symlink():
        return {**found, "state": INCOMPLETE, "problems": ["The file is a symbolic link: write the instructions in the file itself."]}
    if not path.is_file():
        return {**found, "state": MISSING, "problems": []}
    if path.stat().st_size > MAX_FILE:
        return {**found, "state": INCOMPLETE, "problems": [f"The file is larger than {MAX_FILE} bytes."]}
    text = path.read_text(encoding="utf-8", errors="replace")
    values, problems = parse_instructions(redact_credentials(text))
    kind = credential_kind(text)
    if kind:
        problems.insert(0, f"The file holds what looks like {kind}: remove it, a credential stays in each person's environment.")
    return {**found, **values, "state": INCOMPLETE if problems else READY, "problems": problems}


def render_file(key: str, values: dict) -> str:
    """The file for these sections, in the order of SECTIONS; an optional section left empty is not written."""
    lines = [f"# Instructions for the MCP server {key}", "", GUIDE.format(key=key), ""]
    for name, title, required, listed in SECTIONS:
        value = values.get(name) or ([] if listed else "")
        if not value and not required:
            continue
        lines += [f"## {title}", "", *([f"- {item}" for item in value] if listed else [value]), ""]
    return "\n".join(lines).rstrip() + "\n"


def starting_file(key: str, tool: dict | None = None, server: dict | None = None) -> str:
    """A file to fill in: each section holds the placeholder and an example, under what the registry knows of the
    server, in a comment the agent reads as facts, not as instructions."""
    text = render_file(key, {name: [f"{PLACEHOLDER} {example}"] if listed else f"{PLACEHOLDER} {example}"
                             for name, _, _, listed in SECTIONS if (example := EXAMPLES.get(name))})
    if tool is None or server is None:
        return text
    from .tools import review_facts  # The registry's facts; tools.py is the larger import.
    facts = review_facts(tool, server)
    lines = [f"From the OpenGuildKit registry, read on {server['verified']} at {server['source']}:",
             f"Covers: {facts['covers']}", f"Access: {facts['access']}", f"Read-only mode: {facts['read_only']}"]
    comment = "<!-- " + "\n".join(line.replace("--", "-") for line in lines) + " -->"
    head, _, rest = text.partition("\n\n")
    return f"{head}\n\n{comment}\n\n{rest}"


def write_instructions(state: Path, key: str, values: dict) -> dict:
    """Write a server's instructions from their sections, once they are complete and read back as given."""
    path = instructions_path(state, key)
    given: dict[str, list[str] | str] = {}
    for name, title, _, listed in SECTIONS:
        value = values.get(name) or ([] if listed else "")
        if listed:
            if any("\n" in item or "\r" in item for item in value):
                raise OgkError("OGK-TOOLS-046", f"An item of {title} holds a line break: give one item per option.")
            given[name] = [item.strip() for item in value if item.strip()]
        else:
            given[name] = _text(str(value).splitlines())
    text = render_file(key, given)
    kind = credential_kind(text)
    if kind:
        raise OgkError("OGK-TOOLS-041", f"The instructions hold what looks like {kind}. Remove it: a credential stays in "
                       "each person's environment, never in a file.")
    parsed, problems = parse_instructions(text)
    if parsed != given:
        raise OgkError("OGK-TOOLS-045", "The instructions would not read back as written: a line of Purpose or Notes "
                       "starts with ## or holds a comment marker. Reword it.")
    if problems:
        raise OgkError("OGK-TOOLS-040", "The instructions are not complete. " + " ".join(problems))
    write_text(path, text)
    return read_instructions(state, key)


def check_live_instructions(state: Path, plan: list[dict]) -> None:
    """Refuse a plan whose live servers lack complete instructions, before anything is asked or written."""
    gaps = []
    for item in plan:
        if "skipped" in item or item["mode"] != "live":
            continue
        found = read_instructions(state, item["key"])
        if found["state"] == MISSING:
            gaps.append(f"{item['key']}: write them with openguildkit tools instructions {item['key']} --init, "
                        f"then fill {found['path']}")
        elif found["state"] == INCOMPLETE:
            gaps.append(f"{item['key']}: complete {found['path']} ({found['problems'][0]})")
    if gaps:
        raise OgkError("OGK-TOOLS-038", "Each live MCP server needs its instructions before it is connected: what the "
                       "agent may do there, what it never does and what it asks first. " + "; ".join(gaps) + ".")


def plan_instructions(state: Path, plan: list[dict]) -> None:
    """Add to each planned server the path and the state of its instructions."""
    for item in plan:
        if "skipped" not in item:
            found = read_instructions(state, item["key"])
            item["instructions"] = {"path": found["path"], "state": found["state"], "required": item["mode"] == "live"}


def instructions_line(item: dict) -> str | None:
    """The plan's line about a server's instructions."""
    found = item.get("instructions")
    if not found:
        return None
    if found["state"] == READY:
        return f"Instructions: {found['path']}, ready."
    if not found["required"]:
        return "Instructions: none, optional for a mock." if found["state"] == MISSING else \
            f"Instructions: {found['path']}, incomplete: openguildkit tools instructions {item['key']} says why."
    if found["state"] == MISSING:
        return (f"Instructions: missing. Write them before apply: openguildkit tools instructions {item['key']} --init, "
                f"then fill {found['path']}.")
    return f"Instructions: {found['path']}, incomplete: openguildkit tools instructions {item['key']} says why."


def _known_servers(root: Path, state: Path, tools: dict) -> dict[str, dict]:
    """Every server the project knows: connected by tools apply, written in its MCP settings, or only described."""
    from .surfaces import discover  # host scan's reader of each MCP settings file a project can hold

    rows: dict[str, dict] = {}

    def row(key: str) -> dict:
        return rows.setdefault(key, {"key": key, "modes": set(), "hosts": set(), "covers": set(), "files": set()})

    for item in read_manifest(state)["connections"]:
        entry = row(item["key"])
        entry["modes"].add(item["mode"])
        entry["hosts"].add(item["host"])
        entry["covers"].update(item.get("covers", [item["tool"]]))
    for server in discover(root, None, tools)["mcp_servers"]:
        entry = row(server["name"])
        entry["hosts"].add(server["host"])
        entry["files"].add(server["file"])
    folder = state / FOLDER
    if folder.is_dir():
        for path in folder.glob("*.md"):
            if SERVER_NAME.fullmatch(path.stem):
                row(path.stem)
    return rows


def _vault_row(state: Path, row: dict) -> dict:
    modes = row["modes"]
    connection = "live" if "live" in modes else "mock" if modes else "by-hand" if row["files"] else "none"
    required = connection in ("live", "by-hand")
    if SERVER_NAME.fullmatch(row["key"]):
        found = read_instructions(state, row["key"])
    else:
        found = {"path": None, "state": MISSING, **_empty(), "problems": [
            "This name cannot name a file: rename the server with letters, digits, dots, hyphens or underscores."]}
    return {"key": row["key"], "connection": connection, "required": required,
            "usable": not required or found["state"] == READY, "hosts": sorted(row["hosts"]),
            "covers": sorted(row["covers"]), "files": sorted(row["files"]), **found}


def _resolve(name: str, tools: dict, rows: dict[str, dict]) -> tuple[str, dict | None, dict | None]:
    """The server a name means, with its tool and registry server when known: a server of the project by that name,
    the one connected for a tool, the server tools plan picks for TOOL or TOOL/SERVER, or a server not set up yet."""
    from .tools import choose_server, resolve_tool

    typed, slash, server_id = name.partition("/")
    tool_id = None
    if name not in rows:
        try:
            tool_id = resolve_tool(typed, tools)
        except ValueError:
            pass
    if tool_id is None:
        instructions_path(Path(), name)
        return name, None, None
    tool = tools[tool_id]
    connected = sorted(key for key, row in rows.items() if tool_id in row["covers"] and "live" in row["modes"])
    if not slash and len(connected) == 1:
        server = next((item for item in tool["servers"] if item["id"] == connected[0]), None)
        return connected[0], tool if server else None, server
    server = choose_server(tool, server_id.strip().casefold() or None, community=True)
    if server is None:
        raise OgkError("OGK-TOOLS-043", f"{tool_id} has no MCP server on record. Name the server as your MCP settings "
                       "do: openguildkit tools instructions SERVER --init.")
    return server["id"], tool, server


def _usage(args) -> None:
    problem = ("--init writes a starting file and --file writes the sections: give one of them."
               if args.init and args.file else "Name the server to write: openguildkit tools instructions SERVER."
               if (args.init or args.file) and not args.server else None)
    if problem:
        raise OgkError("OGK-TOOLS-044", problem)


def _sections_file(path: Path) -> dict:
    """The sections --file gives: a JSON object of SECTIONS' keys, a list of texts or a text each."""
    data = read_json(path)
    names = {name: listed for name, _, _, listed in SECTIONS}
    if any(
        name not in names or not (isinstance(value, list) and all(isinstance(item, str) for item in value)
                                  if names[name] else isinstance(value, str)) for name, value in data.items()
    ):
        raise OgkError("OGK-TOOLS-047", f"{path.name} must hold a JSON object of sections: purpose and notes as texts, "
                       "allowed, forbidden and ask_first as lists of texts.")
    return data


def _print_vault(rows: list[dict]) -> None:
    for row in rows:
        where = ", ".join(row["covers"]) or ", ".join(row["files"]) or "instructions file only"
        if row["connection"] == "mock" and row["state"] == MISSING:
            where += " (optional for a mock)"
        print(f"{row['key']:<24} {row['connection'].replace('-', ' '):<8} {row['state']:<11} {where}")
    if not rows:
        print("No MCP server in this project and no instructions file. Before you connect one, write its instructions: "
              "openguildkit tools instructions TOOL --init.")
        return
    print(f"{len(rows)} server{'s' if len(rows) > 1 else ''}. Show one: openguildkit tools instructions SERVER")
    waiting = [row["key"] for row in rows if not row["usable"]]
    if waiting:
        print(f"Not to be called until their instructions are complete: {', '.join(waiting)}. Write them with the "
              "person: openguildkit tools instructions SERVER --init")


def _print_server(row: dict) -> None:
    label = {"live": "Live server", "mock": "Mock with synthetic data", "by-hand": "Server written by hand in "
             + ", ".join(row["files"]), "none": "No MCP server of this name in the project"}[row["connection"]]
    covers = f" for {', '.join(row['covers'])}" if row["covers"] else ""
    print(f"{row['key']}: instructions {row['state']} ({row['path']}). {label}{covers}.")
    for problem in row["problems"]:
        print(f"- {problem}")
    if row["state"] == READY:
        for name, title, _, listed in SECTIONS:
            if row[name]:
                print(f"{title}:" + ("".join(f"\n- {item}" for item in row[name]) if listed else f" {row[name]}"))
        print(f"Keep to these instructions when you call {row['key']}: do what Allowed lists, never what Forbidden "
              "lists, and ask the person before what Ask first lists.")
    elif row["required"]:
        step = (f"openguildkit tools instructions {row['key']} --init, then fill the file" if row["state"] == MISSING
                else f"complete {row['path']} as the lines above say")
        print(f"Do not call {row['key']} until its instructions are complete. Write them with the person: {step}.")
    elif row["connection"] == "mock":
        print("A mock serves synthetic data: instructions are optional. Change nothing in a tool during a review.")


def run_instructions(args, root: Path, state: Path, tools: dict) -> int:
    """tools instructions: the instructions of every server, of one, or write them."""
    _usage(args)
    rows = _known_servers(root, state, tools)
    if not args.server:
        listed = [_vault_row(state, rows[key]) for key in sorted(rows, key=str.casefold)]
        if args.json:
            print_json({"folder": f".openguildkit/{FOLDER}", "servers": listed})
        else:
            _print_vault(listed)
        return 0
    key, tool, server = _resolve(args.server.strip(), tools, rows)
    row = rows.get(key) or {"key": key, "modes": set(), "hosts": set(), "covers": set(), "files": set()}
    if tool is not None and not row["covers"]:
        row["covers"] = {tool["id"]}
    sections = _sections_file(args.file) if args.file else {}
    if args.init or args.file:
        with project_lock(state):
            path = instructions_path(state, key)
            if args.init:
                if path.exists() or path.is_symlink():
                    raise OgkError("OGK-TOOLS-039", f"{_instructions_file(key)} exists. Edit it, or delete it to start "
                                   "again from a new file.")
                write_text(path, starting_file(key, tool, server))
            else:
                write_instructions(state, key, sections)
    shown = _vault_row(state, row)
    if args.json:
        print_json({**shown, **({"written": True} if args.init or args.file else {})})
        return 0
    if args.init:
        print(f"Wrote {shown['path']}: replace each {PLACEHOLDER} with the team's own words, then check it with "
              f"openguildkit tools instructions {key}.")
        return 0
    if args.file:
        print(f"Wrote {shown['path']}. The agent reads it before it calls {key}.")
    _print_server(shown)
    return 0
