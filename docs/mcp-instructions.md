# MCP server instructions

For: an administrator who connects an MCP server, the person who accepts what the agent may do there, and the agent that calls it.

A server reaches company data, and the agent needs to know what it may do there.
The project's own read-only MCP tools and their overlap with host tools are listed in the [harness tool inventory](harness-tool-inventory.md).
Each MCP server of a project has an instructions file, `.openguildkit/mcp/SERVER.md`, committed with the project and named after the server as the host knows it (`atlassian-rovo`, not `jira`).
It holds these sections:

| Section | Holds | Required |
|---|---|---|
| `## Purpose` | Why the team connects the server | Yes |
| `## Allowed` | What the agent may do there, one item per line | Yes |
| `## Forbidden` | What the agent never does there, one item per line | Yes |
| `## Forbidden tools` | The exact names of the server's tools the host refuses, one per line: see [Tools the host refuses](#tools-the-host-refuses) | No |
| `## Ask first` | What the agent asks the person before doing, one item per line | No |
| `## Notes` | Anything else the agent should know | No |

```bash
openguildkit tools instructions jira --init      # starts .openguildkit/mcp/atlassian-rovo.md
openguildkit tools instructions atlassian-rovo   # what the agent reads before it calls the server
openguildkit tools instructions                  # every server of the project and the state of its instructions
```

`--init` takes a tool, `TOOL/SERVER` or a server name, picks the server `tools plan` would, and writes a file to fill in: each section holds `[to fill]` and an example, under what the registry knows of the server (what it covers, its access, its read-only mode).
The instructions are complete once Purpose, Allowed and Forbidden say something and no `[to fill]` is left.
A file over 32 KB, a section the table does not name, or what looks like a credential (the shapes of [Credentials](tools.md#credentials)) keeps them incomplete.
`--file FILE` writes the file from a JSON object of the same sections (`purpose`, `allowed`, `forbidden`, `forbidden_tools`, `ask_first`, `notes`), and refuses instructions that are not complete: the Forge writes them this way.

`tools apply` refuses a live server whose instructions are missing or incomplete, before it asks for a yes, and names the command that starts the file.
A mock needs none: it serves synthetic data.
`tools instructions` also lists the servers written by hand in the project's MCP settings (`.mcp.json`, `.codex/config.toml`, `.cursor/mcp.json`, `.vscode/mcp.json`, `.gemini/settings.json`) and the instructions files of servers not set up yet.
Its JSON gives, per server, `connection` (`live`, `mock`, `by-hand` or `none`), `state` (`ready`, `changed`, `incomplete` or `missing`), `required` and `usable`.
In an initialized project, `host scan` reports each server of these settings that is not usable as a warning, `mcp-without-instructions`, in its text, JSON and SARIF output, with the command to type ([host scan](host-scan.md#mcp-servers)).

The managed block of `AGENTS.md` tells the agent to run `openguildkit tools instructions SERVER` before it calls a server, to keep to it, to leave alone a server it says not to call, and to write the instructions with the person before connecting a new server.
Each board's brief repeats it next to the connected tools.
These are instructions, not a lock: the host refuses only the tools that Forbidden tools names, as the next sections say.
Give the account or the token only the permissions the instructions allow.

## A person accepts each change

Anyone who can write the project, the agent included, can edit an instructions file once its server is connected.
So `tools apply` records, with each live connection in `.openguildkit/tools.json`, the SHA-256 of the instructions file it connected the server with.
Line endings are read as `\n`, so a Windows checkout gives the same digest.

When the file no longer matches, its state is `changed`: in `tools instructions`, in its JSON, in `tools plan` and in `tools status`, whose JSON gives `instructions` for each live connection.
`openguildkit tools instructions SERVER` then still prints the sections, and tells the agent to ask the person before it calls the server.

```bash
openguildkit tools instructions atlassian-rovo --accept   # at the person's own terminal
```

`--accept` prints the file's sections, asks the person to type the server's name, and records the digest of what they read with each live connection of the server.
Without a terminal it is refused (`OGK-TOOLS-048`), as `task decide` is, and the web interface sends it to the terminal.
It refuses a server that is not connected live (`OGK-TOOLS-049`), instructions that are not complete (`OGK-TOOLS-050`), and a file that changed while the person was reading it (`OGK-TOOLS-051`).
Running `tools apply` again never accepts a changed file: it keeps the digest a person accepted.

A live connection recorded before the digests existed has none: its instructions read as `changed`, with "No person has accepted this file yet", until a person accepts them once with `--accept`.
A mock and a server written by hand in the MCP settings have no recorded connection to accept.

## Tools the host refuses

`## Forbidden tools` lists tools of the server by their exact name, such as `createJiraIssue`, one per line; a name in backquotes is read without them.
A name holds letters, digits, hyphens and underscores, at most 64 characters; a line that is not a name keeps the instructions incomplete.
OpenGuildKit does not know a real server's tools: a connected session of the host lists them, and the file names them as the server does.
A section `## Forbidden` written in words stays an instruction.

| Host | What refuses a forbidden tool | Written by |
|---|---|---|
| Claude Code | A deny rule `mcp__SERVER__TOOL` in `.claude/settings.json`; a character of the server's name other than a letter, a digit, `_` or `-` becomes `_` | `host apply` |
| Codex | `disabled_tools` in the server's table of the OpenGuildKit block of `.codex/config.toml` | `tools apply` and `host apply` |
| Other hosts | Nothing: the forbidden tools stay instructions | |

`host apply` records in `.openguildkit/tools.json` (`claude_deny_rules`) the deny rules it added, and removes one only when its tool leaves every list: a rule the team wrote in the settings stays, even for a tool a file names.
While a live server's instructions read as `changed`, `host apply` adds the rules of new tools and keeps those of tools that left the list, until a person accepts the file.
`host check` controls these rules (`mcp-tools`), and `check` fails while one is missing, as for the other host settings.
`tools instructions SERVER` says, for the project's host and each host the server is set up for, which forbidden tools it refuses and which stay instructions, with what would make it refuse them (`host_rules` in its JSON).

Claude Code's [permissions page](https://code.claude.com/docs/en/permissions#mcp), read on 2026-12-08, gives `mcp__SERVER__TOOL` for one tool and says a rule for a server whose name holds `__` or ends with `_` must take the whole server: no rule is written for one tool of such a server.
Codex's [configuration reference](https://developers.openai.com/codex/config-reference), read on the same day, gives `disabled_tools` as the deny list of `mcp_servers.<id>`, applied after `enabled_tools`.
OpenGuildKit writes it only in the tables of its own block; for a server the team wrote in `.codex/config.toml`, add `disabled_tools` to its table.
Codex reads the project's configuration only once the project is trusted.
A rule refuses the MCP tool only: the same service reached another way, a shell command or its API, is not refused.

## In the web interface

The Forge's Consignes MCP tab lists every server with the state of its instructions, shows them section by section, starts a file and writes it.
A changed file shows as Modifiées, and its Accepter au terminal button gives the command to type.
The Outils interdits field edits Forbidden tools, and each server says which of them its hosts refuse.
