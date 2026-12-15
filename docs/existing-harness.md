# Take only the parts you need

For: a team whose agents already have a harness (instruction files, hooks, subagents, an orchestrator, CI checks) and that wants some parts of OpenGuildKit without replacing what it built.

OpenGuildKit is a set of parts that work alone.
Each part is one or a few commands of the same CLI, reads and writes its own files, and leaves yours in place.
Take one, see what it brings, add another later.
`tests/test_existing_harness.py` holds each promise of this page.

## The parts

| Part | What it gives | Needs a profile | What it writes | Start with |
|---|---|---|---|---|
| Catalog | Rule packs, each rule with its instruction and its verification; the boards (`brains`), stack patterns (`patterns`) and references (`references`) | No | Nothing | `openguildkit catalog --json` |
| Detection | The components, technologies and versions the manifests declare | No | Nothing | `openguildkit detect --json` |
| Scan of what agents read | Hidden characters, sentences that cancel the rules, MCP servers and permissive settings in the instruction files and agent settings ([host scan](host-scan.md)) | No | Nothing | `openguildkit host scan` |
| Managed settings | The file an MDM deploys for Claude Code, Codex or Gemini CLI ([managed settings](managed-settings.md)) | No | Nothing, or the folder you name | `openguildkit host managed --host claude-code --os macos` |
| Skill and subagents | The task workflow as an Agent Skill, and Claude Code subagents for a board pass, a market dossier and the dependency watch | No | `.claude/skills/` and `.claude/agents/`, or `.agents/skills/` | `openguildkit integrations --host other` |
| Rules in `AGENTS.md` | A profile, the packs it brings pinned in a lock, and a managed block in `AGENTS.md` that names them | It writes one | `.openguildkit/project.json`, `.openguildkit/catalog.lock.json`, a block in `AGENTS.md` and in `CLAUDE.md` | `openguildkit init` |
| Board review and decision | A task scoped, reviewed by the boards it concerns, approved by a person at a terminal, then a handoff ([workflow](workflow.md)) | Yes | `.openguildkit/tasks/`, git-ignored | `openguildkit task new "BRIEF" --id ID` |
| Hooks of the agent | A reminder on each request and a check before each edit, for Claude Code, Codex or Gemini CLI | Yes | Hooks and deny rules in the agent's project settings | `openguildkit host apply` |
| CI check | Each pull request carries the decision that covers it, and the managed block matches the profile | Yes | Nothing | `openguildkit guard --ci --base origin/main`, `openguildkit check` |
| Project MCP server | Read-only access to the profile, the rules, the tasks and the checks, for any MCP client ([tools](tools.md#read-an-openguildkit-project-through-mcp)) | Yes | Nothing | `openguildkit --project . mcp` |

The other parts run only when someone calls them: dependency alerts, market dossiers, Storybook, deliverables, the documentation export, the evidence dossier.
The audit log and the organization catalog stay off until a person turns them on.
The [documentation index](README.md) has a page for each.

## What stays as it is

- **Your instruction files.** `init` and `sync` write only between `<!-- BEGIN OPENGUILDKIT -->` and `<!-- END OPENGUILDKIT -->` in `AGENTS.md` and `CLAUDE.md`, and in `GEMINI.md` when the host is Gemini CLI. The text before and after the block stays as you wrote it.
- **Your Claude Code settings.** `host apply` adds its hooks to the lists of `.claude/settings.json` and its rules to `permissions.deny`. Your hooks and your deny rules stay, in their order.
- **Your Codex settings.** `host apply` adds its hooks to `.codex/hooks.json` and writes its rules in a file of its own, `.codex/rules/openguildkit.rules`. In `.codex/config.toml` it adds one line, `web_search = "disabled"`, when the research policy is `local-only`, and keeps your keys and your MCP servers.
- **Your Gemini CLI settings.** `host apply` adds its hooks next to yours and keeps the keys you wrote in `.gemini/settings.json` ([Gemini CLI](../integrations/README.md#gemini-cli)).
- **Your skills and subagents.** `integrations` keeps a file you changed, and a file of yours that has the name of one of its own, unless you pass `--force`. Its files are the folder `openguildkit` of the skills and, for Claude Code, `guild-board.md`, `market-analyst.md`, `dependency-watch.md` and `guide-master.md`: rename yours to have both.

## What changes, and when

- **`enforce` refuses edits your harness may expect.** With `"guard": "enforce"`, the edit hook refuses an edit that no approved task covers, and an edit of the files the guard relies on, the agent's own settings among them (`.claude/settings.json`, `.claude/settings.local.json`, `.codex/config.toml`, `.codex/hooks.json`, `.codex/rules/`, and `.gemini/settings.json` when the host is Gemini CLI). Start with `observe`, which flags the same edits without refusing them.
- **`init` writes `CLAUDE.md` whatever the host.** It holds one import of `AGENTS.md`. Commit it even if nobody uses Claude Code: without it `check` fails, and `check --json` names the file.
- **Managed hooks only.** When the organization's managed settings of Claude Code say `allowManagedHooksOnly`, no hook of a project runs, OpenGuildKit's included: `host check` says so, and `host managed` writes the file that runs them from the managed layer.
- **The managed block carries the task workflow.** With the guard `off`, nothing reminds the agent of it and nothing checks an edit; the agent follows it only as far as it follows `AGENTS.md`.

## Combinations

### Your agent, your instructions, OpenGuildKit's rules

Answer `"host": "other"` and `"guard": "off"`, then:

```bash
openguildkit init --answers answers.json
openguildkit check
```

`init` writes the profile, the lock and the managed block, and no setting of any agent.
`AGENTS.md` names each pack in force with the IDs of its rules.
`openguildkit catalog --json` prints the text of every rule, in the versions the lock pins, for a harness that builds its own context.
Run `openguildkit check` in CI: it fails when the block no longer matches the profile.

### Your orchestrator, OpenGuildKit's boards

Leave the skill out and drive the task from your own code: each step is one command.
The answers and the board entries go in as JSON files; the questions and the progress come out as JSON, each brief as Markdown for an agent.

```bash
openguildkit task new "Show the status of support requests" --id request-status
openguildkit task questions request-status
openguildkit task consult request-status --answers answers.json
openguildkit task pass request-status security --mode subagent
openguildkit task submit request-status --mode subagent --file security.json
openguildkit task review request-status --summary "One blocker on access control."
```

`task pass` prints what one board needs; give it to one of your subagents and submit the entry it returns.
`task progress ID --json` lists the passes left.
The person approves with `openguildkit task decide ID --approve` at a terminal, then `task handoff ID` prints the approved scope, rules and checks for your implementer.
[Exit codes](exit-codes.md) says what each code of a command means.

### Your hooks, OpenGuildKit's guard

`host apply` adds its hooks next to yours.
If a dispatcher script of yours runs every hook, call the guard from it instead: pass it the hook input on standard input and return its exit code.

```bash
openguildkit guard --hook pre-edit < hook-input.json
```

In `enforce` it exits with 2 and prints the reason on standard error when no approved task covers the edit; in `observe` it exits with 0 and flags the edit to the agent.
[The board before every change](../integrations/README.md#the-board-before-every-change) gives the input it reads.

### Your CI, OpenGuildKit's checks

`openguildkit guard --ci --base BASE` runs in any CI, whatever agent wrote the change, and [`integrations/github/openguildkit-guard.yml`](../integrations/github/openguildkit-guard.yml) is the template for GitHub Actions.
`openguildkit check --format sarif` sends its findings to code scanning ([SARIF](sarif.md)).

### Only an audit of what your agents read

`openguildkit host scan` needs no profile, runs offline and writes nothing.
`openguildkit host scan --json` gives each finding with its file and line, for a CI job.

### Your own rules

Add packs and boards of your own in `.openguildkit/catalog/` ([catalog format](catalog-format.md)), or pin your organization's catalog, read from a local Git copy at the commit a person chose ([organization catalog](catalog-format/organization-catalog.md)).
They pass the same validation as the bundled records, and a pack cannot take the ID of a bundled pack; a board of yours with the ID of a bundled board completes it.
