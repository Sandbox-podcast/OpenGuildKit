# OpenGuildKit in Sillage

For: a team that runs its coding agents in Sillage and wants the board and the guard there too.

[Sillage](https://github.com/MarlBurroW/sillage) is an open source workspace (MIT) that drives six coding agents with the user's own accounts: Claude Code, Codex, OpenCode, Grok Build, Antigravity and GitHub Copilot CLI. It runs each vendor's CLI with its own settings and permission flow, so OpenGuildKit works there as in a terminal, within the limits below.
What this page says was read on 2026-12-08 in Sillage's repository and in the Claude Agent SDK 0.3.337 that Sillage uses. No Sillage session was run.

## Set up a project

1. Set up OpenGuildKit in the repository (`openguildkit init`), then open the folder in Sillage. Sillage then picks its `repo` instruction mode, because the folder holds `AGENTS.md`, and the agents read the OpenGuildKit block themselves. In the `sillage` mode, Sillage hides `AGENTS.md` and `CLAUDE.md` from every agent and the block never reaches them: switch an existing project back to the repository file from its instructions panel.
2. Install the skill where each agent of Sillage looks for it. Claude Code reads `.claude/skills`; Codex, Grok Build, Antigravity and Copilot CLI read `.agents/skills`; OpenCode reads both. A conversation continued with another agent finds the skill either way.

   ```bash
   openguildkit integrations --host claude-code
   openguildkit integrations --host other
   ```

3. Run `openguildkit host apply` for the host of the profile, `claude-code` or `codex`, as in a terminal, then commit the files it lists.
4. Optional: add OpenGuildKit's read-only MCP server in the MCP servers section of the project page, so that every agent of the project reads the profile, the rules, the tasks, their next command and their blockers. Command `openguildkit`, arguments `--project /absolute/path/to/the/repository mcp`. It reads the folder you name, not the worktree of a session.

## What holds

- **Claude Code.** Sillage starts it through the Agent SDK without `settingSources`. The SDK then loads the user, project and local settings, including the `.claude/settings.json` where `host apply` writes the hooks and the deny rules.
- **Codex.** Sillage starts `codex app-server` in the conversation's folder and shows the hooks Codex runs. Codex reads a project's `.codex/` settings only once the project is trusted.
- **OpenCode, Grok Build, Antigravity, Copilot CLI.** OpenGuildKit writes no hook for them: the skill, `AGENTS.md` and `guard --ci` hold, as for any other agent.
- **Whatever the agent.** `guard --ci` checks each pull request in CI, outside Sillage.

[Host coverage](host-coverage.md) carries the two rows of a session started by Sillage, `not established` until a session is run.

## The decision stays with the person

Sillage's agents read the terminals of its panel (`read_terminal`) and have no tool to type in them. The person types `task decide`, `task clear` or `task authorize` in a terminal of the panel, from a computer or from a phone.
An agent can run a command in a panel terminal through a project action (`register_action`, `run_action`), as its own shell already can: a local approval only detects accidental edits, and signed approvals stay the protection when the agent must not be able to approve ([board guard](../integrations/README.md#the-board-before-every-change)).

An answer to a Sillage decision request (`request_decision`) or to a permission prompt goes back to the agent: it never approves a task. The skill tells the agent to send a notification (`notify_user`) when a task waits on the person.

## Worktrees

Sillage can start a session in a worktree of its own. OpenGuildKit keeps the task records in `.openguildkit/tasks/`, which Git ignores, so a worktree does not see the tasks of the repository folder, nor the reverse. In a linked worktree, `task list`, a task ID that is not found and the guard's refusal name the repository folder and how many task records it holds ([#574](https://github.com/Sandbox-podcast/OpenGuildKit/issues/574)).
Run a task from `task new` to `task export` in one checkout, and type each decision with `--project` set to that checkout:

```bash
openguildkit --project /absolute/path/to/the/worktree task decide ID --approve --by CM
```

The decision record that `task export` writes is committed on the session's branch, so it outlives the worktree.

## Not established

- Whether the Claude Code hooks run in a Sillage session as in a terminal.
- Whether Codex reads `.codex/hooks.json` and `.codex/rules/` in a Sillage session, which depends on Codex trusting the project.
- The cost of the hooks on the machines Sillage targets. Its specification rules out, for its own use, a hook that starts a process per event on a four-core machine; OpenGuildKit's hooks start one per prompt and per edit, and nobody measured them there.

## Sources

- Sillage, read 2026-12-08: `README.md`, `docs/sillage-md.md`, `docs/skill-library.md`, `docs/mcp.md`, `docs/api.md`, `docs/SPEC.md`, `apps/server/src/agents/claude/runner.ts`, `apps/server/src/agents/codex/runner.ts` and `apps/server/src/mcp/sillage-mcp.mjs`.
- Claude Agent SDK 0.3.337, `sdk.d.ts`, the `settingSources` option.
- A deeper integration (cards of the board, board passes on several vendors, schedules, skill source) is an open proposal: [#576](https://github.com/Sandbox-podcast/OpenGuildKit/issues/576).
