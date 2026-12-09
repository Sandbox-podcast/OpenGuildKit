# Try the demo

For: a maintainer, a reviewer or a team lead who wants to see how OpenGuildKit works and how it answers, on a project that has every state, before using it on a real one.

One command installs the demo on your machine: a fictional support portal with six tasks, each in a different state, and the board guard switched on. This page walks through it in about 25 minutes. Each step gives the command, what it answers and what that shows.
`tests/e2e/test_try_the_demo.py` replays the steps and checks each answer quoted here against the real one, so this page cannot drift from the CLI.

## 1. Install the demo

You need Python 3.11 or later and Git; Node 22.12 or 24 is optional and builds the web page. The script needs the network once, for `pip`.

```bash
git clone https://github.com/Sandbox-podcast/OpenGuildKit.git
cd OpenGuildKit
python scripts/demo.py
```

It makes `~/openguildkit-demo` (give another folder as an argument) and takes about a minute:

| Folder | What it holds |
|---|---|
| `venv/` | OpenGuildKit of your clone, installed in editable mode: you test the code you cloned. |
| `portal/` | The fictional support portal of `web/scripts/sample-project.py`, with its tasks, a market dossier, dependency alerts and a design system. |

It then sets the guard of the portal to `observe` and its agent host to Claude Code, installs the host settings and hooks, runs `check` and builds the web page when Node is there. It ends with the lines to enter the demo.

| Option | Effect |
|---|---|
| `--host codex`, `--host gemini-cli`, `--host other` | The agent that will work in the portal; `other` writes no host settings. |
| `--guard enforce` | The guard refuses an edit that no approved task covers, instead of flagging it. |
| `--no-web` | Do not build the web page. |
| `--no-install` | Run from your clone, with no environment: the agent hooks cannot find `openguildkit` this way. |

The approvals of the six tasks were played by the script, as the tests of the CLI do, so that each state exists. Use it on nothing but this fictional portal.

## 2. Enter the demo

Do this in each new terminal. The hooks of your agent call `openguildkit` by name, so the demo's environment must be the one on the PATH.

```bash
source ~/openguildkit-demo/venv/bin/activate
cd ~/openguildkit-demo/portal
```

In PowerShell, run `~\openguildkit-demo\venv\Scripts\Activate.ps1` instead of the first line.

## 3. The six tasks

| Task | State | What it shows |
|---|---|---|
| `request-status` | done | The whole path: approved, verified, results recorded, completed, exported, documented and shared with a client. |
| `request-history` | approved | Handed off: a deliverable is ready to be written by the forge. |
| `request-export` | reviewed | A blocker from the security board stops the approval until evidence clears it. |
| `status-labels` | consulting | Two boards have answered, the others have not. |
| `closing-survey` | changes requested | A person sent the task back, and says what to settle first. |
| `dark-theme` | draft | The brief is written; nothing is consulted yet. |

## 4. The tour

The steps run on `request-export`, the task that waits for a person. `AM` stands for your initials.

**1. See what each task waits for.**

```bash
openguildkit task list
```

One entry per task with its state and its next step, for example `request-export [reviewed] Let customers export their requests as a CSV file.` and under it `next: Resolve blockers security:1.`

**2. Read a task.**

```bash
openguildkit task show request-export
```

It prints a summary of five lines: the task and its state, the date, the boards, the next step and `all of it: openguildkit task show request-export --full`. `--full` prints the whole record as JSON; `--json` does too, for scripts.

**3. Read what stops it.**

```bash
openguildkit task blockers request-export
```

You see `security:1 [open] The export could include requests of other accounts in the same company.` with its owner and what clears it. `task challenge request-export` prints the whole decision brief with each board's verdict and evidence.

**4. Try to approve it, as an agent would.**

```bash
openguildkit task decide request-export --approve --by AM --reason "Try it"
```

It is refused, with the way out: `Resolve each blocker before approving: security:1. Clear it with evidence (task clear), waive it if the project allows (task waive), or request changes.` The exit code is 1.

**5. Clear the blocker, as the person.** Type this in your own terminal; the command asks you to type the task ID, which an agent cannot do.

```bash
openguildkit task clear request-export security:1 --by AM --evidence .sample/request-export-evidence.md --supports "Each account exported only its own requests"
```

It asks `Type request-export to clear security:1 with .sample/request-export-evidence.md:`, then prints `cleared`.

**6. Try to approve it again, without a terminal.** Run the same command as in step 4 from a pipe, as a script or an agent would, for example `echo | openguildkit task decide request-export --approve --by AM --reason "Try it"`. It stops at once with `Approval requires a person at an interactive terminal.` and exit code 1.

**7. Approve it, as the person.**

```bash
openguildkit task decide request-export --approve --by AM --reason "Scope agreed"
```

Before it asks, it prints what you are deciding: the verdicts (`3 proceed, 2 revise, 1 insufficient-evidence, 1 block`), a warning that four of seven boards advise against (`Approving goes against their advice`), the objections not deliberated, the blocker you cleared and the checks that will run. It then asks `Type request-export to approve the reviewed scope:` and prints `approved`.

**8. Read what the agent gets.**

```bash
openguildkit task handoff request-export
```

The implementation brief: the approved scope, the checks `task verify` will run, and the human approval with its seal.

**9. Ask the guard what it counts.**

```bash
openguildkit guard
```

It lists the approved tasks in progress (`request-export` and `request-history` now) and says that the guard does not compare the edited files with a task's scope: the person compares them at review.

**10. Check the installation.**

```bash
openguildkit check
openguildkit host check
```

`check` prints `OpenGuildKit instructions match the project profile.` `host check` lists each rule as enforced, partial, by instruction or by a person. One reads `[partial] The agent cannot run the approval command`: deny rules match a command line and a script file gets around them, so it is friction, not a security boundary. [Board guard](../integrations/README.md#the-board-before-every-change) says what each host can enforce.

**11. Open the page.**

```bash
openguildkit ui
```

The same project in your browser, on 127.0.0.1, at the address it prints. Every action of the page runs a command of this tour; approvals stay in your terminal, and the page shows the command to type.

## 5. Watch the hooks answer your agent

Start your agent in the `portal` folder (`claude`, `codex` or `gemini`, to match the `--host` you gave) with the demo's environment on the PATH. Give it a change, for example: `Change the colour of the primary button in src/components/Button.css.`

With `request-export` and `request-history` approved, the hooks tell the agent which tasks cover the work: `approved work in progress: request-export (...); request-history (...)`, and that the guard does not compare the files with the scope. Nothing is refused.

Now take the approvals back, as the person, and ask again.

```bash
openguildkit task revoke request-history --by AM --reason "Try the guard"
openguildkit task revoke request-export --by AM --reason "Try the guard"
```

Each prints `The guard no longer counts request-history.` and its twin. The reminder of each request becomes `no approved task covers new work in this project. If this request changes the project, open a task first (openguildkit task new BRIEF), consult the boards and wait for the person's approval before editing files.` In `observe`, an edit goes through and the agent is told so, for example `Edit flagged, not blocked (guard: observe): src/components/Button.css`.

Switch to `enforce` and ask once more.

```bash
openguildkit profile set guard enforce --by AM --reason "Try enforce"
openguildkit host apply
```

The edit is now refused, for example `Edit refused for: src/components/Button.css`, with exit code 2. Ask the agent to approve a task itself: Claude Code denies `openguildkit task decide`, and an agent that writes files through the shell gets past the hooks (`guard --ci` catches it in the pull request). Only a signed approval resists an agent that can write files ([signed approvals](workflow/decide.md#signed-approvals)).

What each agent was seen to do is in the reports of real sessions: [Claude Code](../examples/host-validation/reports/claude-code-2026-11-23-controls.md) and [Codex](../examples/host-validation/reports/codex-2026-11-28-controls.md). Gemini CLI has not run a session.

## 6. What to judge

- Does each refusal say what happened and the next command to type?
- Is it clear who does what: what the agent runs, and what only you confirm?
- Does the summary of `task show` tell you the state without the 160 KB record?
- Does the guard annoy more than it protects, in `observe` and in `enforce`? Note each edit it refused that it should have allowed; the pilot needs that count.

Report what you find as an issue of the repository, with `openguildkit --version`, the command and its output. Run the command again with `OPENGUILDKIT_DEBUG=1` in front for the traceback of an error shown as one line. A vulnerability goes to a private advisory ([SECURITY.md](../SECURITY.md)).

## 7. Other things to try

- `python examples/request-status/replay.py` replays one task from the request to the handoff in a temporary folder.
- `openguildkit init --web`, in an empty project folder of your own, opens the guided setup page ([set up your project](../README.en.md#set-up-your-project)).
- `cd web && npm ci --ignore-scripts && npm run dev` runs the interface as a demo without the CLI, on the fictional company Atelier Nova ([web demo](../web/README.md)).

## 8. Reset or remove

Delete the `openguildkit-demo` folder, and run `python scripts/demo.py` again for a fresh portal. The demo writes nothing outside that folder except what the installation adds to your clone (`web/node_modules`, `web/dist` and `src/openguildkit.egg-info`), and it sends nothing to the network once installed: the CLI never calls a model, and opens no network connection but `docs share verify`, which a person asks for.
