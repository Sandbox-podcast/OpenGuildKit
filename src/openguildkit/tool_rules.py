"""The host rules that refuse the MCP tools an instructions file forbids by name: a deny rule mcp__SERVER__TOOL in
Claude Code's project settings, and disabled_tools in the server's table of the OpenGuildKit block of Codex (#588).

The Forbidden tools section of .openguildkit/mcp/SERVER.md lists them. host apply writes the Claude Code rules and
records in tools.json the ones it added, so that it removes those, and only those, once a tool leaves the list;
tools apply and host apply write the Codex lists with the block. While a live server's instructions changed since a
person accepted them (#589), the rules already written for it stay. Pages read on READ: CLAUDE_PAGE, CODEX_PAGE.

Entry: CLAUDE_PAGE, CODEX_PAGE, claude_rule, forbidden_tools, apply_claude_rules, codex_disabled, rules_control,
server_rules
Tests: tests/test_tool_rules.py
"""

import re
from pathlib import Path

from .hosts import CLAUDE_SETTINGS_FILE, CODEX_CONFIG_FILE, claude_denied
from .project import STATE_DIR
from .storage import project_lock, write_json
from .tool_connections import MANIFEST, codex_tables, read_manifest
from .tool_instructions import CHANGED, FOLDER, SERVER_NAME, TOOL_NAME, connection_states, read_instructions

CLAUDE_PAGE = "https://code.claude.com/docs/en/permissions#mcp"
CODEX_PAGE = "https://developers.openai.com/codex/config-reference"
READ = "2026-12-08"
# The deny rules of .claude/settings.json that host apply added for forbidden tools, in tools.json.
OWNED = "claude_deny_rules"
ONLY_THE_TOOL = ("Only the MCP tool is refused: the same service reached another way, such as a shell command or its "
                 "API, is not.")


def _server_name(server: str) -> str:
    """The server's name as Claude Code writes it in a tool's name: a character other than a letter, a digit, _ or -
    becomes _ (my.server is my_server)."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", server)


def claude_rule(server: str, tool: str) -> str | None:
    """The deny rule of one tool of a server, or None when the permissions page gives no rule for one tool of it: a
    name that holds __ or ends with _ reads as another server's."""
    name = _server_name(server)
    return None if "__" in name or name.endswith("_") else f"mcp__{name}__{tool}"


def forbidden_tools(state: Path) -> dict[str, list[str]]:
    """The tools each instructions file forbids by name, by server, complete or not: refusing them is never less safe."""
    folder, found = state / FOLDER, {}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else ():
        if SERVER_NAME.fullmatch(path.stem):
            names = [name for name in read_instructions(state, path.stem)["forbidden_tools"] if TOOL_NAME.fullmatch(name)]
            if names:
                found[path.stem] = names
    return found


def _changed_servers(state: Path) -> set[str]:
    return {key for key, value in connection_states(state).items() if value == CHANGED}


def _owned(manifest: dict) -> set[str]:
    """The rules host apply added; only an MCP rule counts, so that an edit of tools.json removes no other rule."""
    rules = manifest.get(OWNED, [])
    return {rule for rule in rules if isinstance(rule, str) and rule.startswith("mcp__")} if isinstance(rules, list) else set()


def _wanted_claude(state: Path, owned: set[str]) -> tuple[set[str], list[str]]:
    """The deny rules the files ask for, with those written for a server whose instructions changed, and the tools no
    rule can name."""
    wanted, unnamed = set(), []
    for server, names in forbidden_tools(state).items():
        for name in names:
            rule = claude_rule(server, name)
            if rule:
                wanted.add(rule)
            else:
                unnamed.append(f"{server}/{name}")
    changed = {_server_name(key) for key in _changed_servers(state)}
    return wanted | {rule for rule in owned if (rule.split("__") + [""])[1] in changed}, unnamed


def apply_claude_rules(root: Path, deny: list) -> None:
    """host apply: add a deny rule for each forbidden tool, and remove the ones it added for a tool no longer listed;
    a rule the team wrote stays, even when a file lists its tool."""
    state = root / STATE_DIR
    with project_lock(state):
        manifest = read_manifest(state)
        owned = _owned(manifest)
        wanted, _ = _wanted_claude(state, owned)
        deny[:] = [rule for rule in deny if rule in wanted or rule not in owned]
        added = [rule for rule in sorted(wanted) if rule not in deny]
        deny.extend(added)
        now = sorted(owned & wanted | set(added))
        if now != sorted(owned):
            manifest[OWNED] = now
            if not now:
                del manifest[OWNED]
            write_json(state / MANIFEST, manifest)


def codex_disabled(state: Path, keys, tables: dict) -> dict[str, list[str]]:
    """The disabled_tools of each server of the Codex block: the tools its file forbids, with those its table already
    lists while its instructions changed since a person accepted them."""
    forbidden, changed = forbidden_tools(state), _changed_servers(state)
    disabled = {}
    for key in keys:
        names = list(forbidden.get(key, []))
        earlier = tables.get(key, {}).get("disabled_tools", []) if isinstance(tables.get(key), dict) else []
        if key in changed and isinstance(earlier, list):
            names += [name for name in earlier if isinstance(name, str) and name not in names]
        if names:
            disabled[key] = names
    return disabled


def _codex_setup(root: Path, state: Path) -> tuple[dict, set[str]]:
    """The tables of .codex/config.toml, and the servers tools apply wrote there."""
    managed = {item["key"] for item in read_manifest(state)["connections"] if item["host"] == "codex"}
    return codex_tables(root), managed


def _codex_gaps(tables: dict, key: str, names: list[str]) -> list[str]:
    table = tables.get(key)
    listed = table.get("disabled_tools", []) if isinstance(table, dict) else []
    return [name for name in names if not isinstance(listed, list) or name not in listed]


def _claude_control(root: Path, state: Path, named: str) -> tuple[str, str]:
    wanted, unnamed = _wanted_claude(state, _owned(read_manifest(state)))
    missing = sorted(wanted - claude_denied(root))
    detail = f"{CLAUDE_SETTINGS_FILE.as_posix()} denies them ({named})"
    detail += f"; missing: {', '.join(missing)}." if missing else "."
    if unnamed:
        detail += f" No rule can name {', '.join(unnamed)}: they stay instructions ({CLAUDE_PAGE})."
    return ("missing" if missing else "enforced"), detail


def _codex_control(root: Path, state: Path, forbidden: dict, named: str) -> tuple[str, str]:
    tables, managed = _codex_setup(root, state)
    gaps = [key for key, names in forbidden.items() if _codex_gaps(tables, key, names)]
    missing, left = [key for key in gaps if key in managed], [key for key in gaps if key not in managed]
    detail = f"{CODEX_CONFIG_FILE.as_posix()} lists them as disabled_tools of the servers tools apply wrote ({named})"
    detail += f"; missing for {', '.join(missing)}." if missing else "."
    if left:
        detail += (f" OpenGuildKit did not write {', '.join(left)} there: add disabled_tools to their tables yourself "
                   f"({CODEX_PAGE}).")
    status = "missing" if missing else "instruction" if left else "enforced"
    return status, detail + " Codex reads it only once the project is trusted."


def rules_control(root: Path, host: str) -> dict | None:
    """host check: whether the host refuses each tool the instructions files forbid; None when none forbids one."""
    state = root / STATE_DIR
    forbidden = forbidden_tools(state)
    if not forbidden:
        return None
    named = "; ".join(f"{server}: {', '.join(names)}" for server, names in forbidden.items())
    if host == "claude-code":
        status, detail = _claude_control(root, state, named)
    elif host == "codex":
        status, detail = _codex_control(root, state, forbidden, named)
    else:
        status, detail = "instruction", f"OpenGuildKit writes no rule for this host: they stay instructions ({named})."
    return {"id": "mcp-tools", "title": "The MCP tools the instructions forbid by name are refused", "status": status,
            "detail": f"{detail} {ONLY_THE_TOOL}"}


def _claude_fix(key: str, project_host: str | None) -> str:
    if claude_rule(key, "tool") is None:
        return f"no rule names one tool of a server called {key} ({CLAUDE_PAGE})"
    if project_host == "claude-code":
        return "openguildkit host apply writes their deny rules"
    return f"write mcp__{_server_name(key)}__TOOL in the deny list of {CLAUDE_SETTINGS_FILE.as_posix()}"


def server_rules(root: Path, state: Path, row: dict, project_host: str | None) -> list[dict]:
    """tools instructions SERVER: for each host the project or the server names, the forbidden tools it refuses, those
    it does not, and what would make it refuse them."""
    key, names = row["key"], row["forbidden_tools"]
    found = []
    for host in sorted({*row["hosts"], *([project_host] if project_host else [])}) if names else ():
        refused: list[str] = []
        if host == "claude-code":
            denied = claude_denied(root)
            refused = [name for name in names if claude_rule(key, name) in denied]
            fix = _claude_fix(key, project_host)
        elif host == "codex":
            tables, managed = _codex_setup(root, state)
            if key not in tables:
                continue
            refused = [name for name in names if name not in _codex_gaps(tables, key, names)]
            fix = ("openguildkit host apply or tools apply writes them as disabled_tools" if key in managed
                   else f"add disabled_tools to the table of {key} in {CODEX_CONFIG_FILE.as_posix()} ({CODEX_PAGE})")
        else:
            fix = "OpenGuildKit writes no rule for this host"
        found.append({"host": host, "refused": refused, "not_refused": [name for name in names if name not in refused],
                      "next": fix})
    return found
