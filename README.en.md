<p align="center">
  <img src="assets/brand/logo.png" alt="Open Guild Kit" width="460">
</p>

<p align="center"><a href="README.md">Version française</a></p>

OpenGuildKit is an open source framework for teams that build with AI agents. Choose the rules your agents should follow and get reviews from the disciplines affected by a change before you approve it.

It is a command-line tool in Python with no runtime dependency, a catalog of rules and review boards, and a local web interface. It calls no model: your coding agent writes the reviews, with its own tools for the research you authorize. OpenGuildKit selects the boards, checks and records what they return, and waits for a person to approve in a terminal before it gives the agent the implementation brief.

https://github.com/user-attachments/assets/ae3503b5-bae0-4e2b-975c-862af2ee83a6

## What you get

- **Rules your agents read.** A questionnaire turns your stack, your sector and the regulations you meet into rule packs, named in `AGENTS.md` by rule ID and pinned in a lock file. The catalog holds more than 120 rule packs, more than 100 patterns (stacks, work methods, regulations) and more than 500 references.
- **A board of 27 brains.** One per discipline of a software publisher, from security to legal and finance. The brains a change concerns review it separately, then answer each other's objections.
- **A decision that stays yours.** You approve, request changes or withdraw an approval in your own terminal. The approval is sealed, and a project can require it signed.
- **A guard in the agent and in CI.** Hooks for Claude Code, Codex and Gemini CLI bring the board to the agent on every request and can refuse an edit that no approved task covers. A CI check requires the decision record in each pull request, whatever the agent.
- **A record of each decision.** The decision, its evidence and the files it covers are committed with the work. You can find them from a file, gather them for an auditor or export them to a SIEM.
- **A local web interface.** The same project in your browser, on 127.0.0.1, over the same commands.

Every change follows the same loop:

```mermaid
flowchart TB
    S["Set up the project"] --> R["Profile and rules in AGENTS.md"]
    R --> B["Scope a task with the agent"]
    B --> V["Review through the relevant boards"]
    V --> D{"You decide"}
    D -- request changes --> B
    D -- approve --> H["Implementation brief with scope and checks"]
```

## Start here

Pick the first line that matches what you want, then follow the steps in order. Each one says what you should see. You need Python 3.11 or later and Git; Node 22.12 or 24 is optional and only builds the web page.

| You want to | Go to |
|---|---|
| See OpenGuildKit work in two minutes | [2. See it work](#2-see-it-work) |
| Test it as a maintainer or a reviewer, on a project that has a task in every state | [3. Test it in the demo project](#3-test-it-in-the-demo-project) |
| Use it on your own repository | [4. Set up your project](#4-set-up-your-project) |
| Work with Claude Code, Codex, Gemini CLI or another agent | [5. Work with your agent](#5-work-with-your-agent) |
| Install it on every workstation of a team | [6. Install it for a team](#6-install-it-for-a-team) |

### 1. Get the code

```bash
git clone https://github.com/Sandbox-podcast/OpenGuildKit.git
cd OpenGuildKit
python -m pip install -e .
```

Check the install with `openguildkit --version`. If your shell does not find the command, run `python -m openguildkit --version` instead, or install into a virtual environment that you activate first.

### 2. See it work

```bash
python examples/request-status/replay.py
```

A fictional support portal wants its customers to see the status of their requests. The script creates a temporary project, runs every step with prepared reviews and prints the boards it selected, with the reason for each. In a terminal it asks your name, lets you approve by typing the task ID and prints the handoff the agent receives; without a terminal it stops before the decision and prints the two commands to run yourself. [What to look at](examples/request-status/README.md#what-to-look-at)

### 3. Test it in the demo project

```bash
python scripts/demo.py
```

One command makes `~/openguildkit-demo` in about a minute: OpenGuildKit of your clone in its own environment, a fictional support portal with six tasks in six states, the guard on `observe`, the settings of Claude Code (`--host codex` or `--host gemini-cli` for another agent) and the web page when Node is installed. The [tour](docs/try-the-demo.md) then shows what each command answers, how a blocked task is cleared and approved, and how the hooks react when your agent edits. Delete the folder when you are done.

### 4. Set up your project

From your own repository:

```bash
openguildkit init --web
```

A guided page asks the setup questions one per screen, says why each one is asked and shows the rules your answers bring. Nothing is written before you confirm the plan. Without a browser, `openguildkit init` asks the same questions in the terminal. [Set up your project](#set-up-your-project) describes both.

### 5. Work with your agent

```bash
openguildkit integrations --host claude-code
```

Use `--host codex` or `--host gemini-cli` for the other two, and `--host other` for any agent that reads the Agent Skills folder `.agents/skills/`. It copies the skill into the project and, for Claude Code, three subagents: the board, the market analyst and the dependency watch. In your agent, from the project folder, write `With OpenGuildKit, frame this request with me, consult the board, then wait for my decision before changing the code:` followed by your request. The agent scopes the task and plays each board, then stops: you approve in your own terminal, and only then does it implement. [The board before every change](integrations/README.md#the-board-before-every-change) says what the hooks refuse.

### 6. Install it for a team

For a team, install a [GitHub release](https://github.com/Sandbox-podcast/OpenGuildKit/releases) on each workstation instead. The installer downloads the wheel, checks its SHA-256 against the release's `SHA256SUMS.txt` and only then installs it with pipx, or uv when pipx is missing. Name the version, `X.Y.Z` here, as the releases page shows it without its `v`:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/Sandbox-podcast/OpenGuildKit/releases/download/vX.Y.Z/install.sh | sh -s -- --version X.Y.Z
```

The shorter line takes the latest stable release. A release of the `pilot` channel is a pre-release, which GitHub never serves as the latest: while every published release is one, this line answers 404.

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/Sandbox-podcast/OpenGuildKit/releases/latest/download/install.sh | sh
```

OpenGuildKit is not on PyPI. By hand, the same wheel installs with pipx (`pipx install ./openguildkit-X.Y.Z-py3-none-any.whl`) or uv (`uv tool install ./openguildkit-X.Y.Z-py3-none-any.whl`). [Install a GitHub release](docs/install.md) gives the Windows line, the manual download and hash check, and the agent files.

## Web interface

`openguildkit ui` opens your project in the browser, on 127.0.0.1: tasks by state, the board consultation and each brain's pass, reviews and blockers, checks and results, dependency alerts, market dossiers, deliverables, tools and MCP servers, documentation exports and shares. Every action runs a CLI command. Approvals, waivers and other decisions that need a person stay in your terminal: the page shows the command to type. The wheel of a release ships the built interface; in a clone, build it once with `cd web && npm ci --ignore-scripts && npm run build`. [Project interface](web/docs/interface-projet.md)

The same interface runs as a demo without the CLI, from a clone (`cd web && npm ci --ignore-scripts && npm run dev`); the wheel does not ship it. Explore Atelier Nova, a fictional software company, and follow a change from project rules and expert reviews through a human decision, a deliverable and its checks. As in the product, Approve and Refuse show the command a person types in their terminal; the demo then simulates it. Its roles and its approvals of each deliverable version exist only in the demo. The demo simulates external services and stores changes in your browser. [Run the web demo](web/README.md).

## The board of brains

Each discipline of a software publisher has a brain: software development, front-end, back-end, security, DevOps, QA, performance, product, design, data and AI, marketing, communication, sales, partnerships, customer support, customer success, finance, procurement, legal and compliance, HR, internal IT, localisation, developer relations and documentation, trust and safety, project management, operations and executive leadership. A brain brings specialist lenses with what an expert of each verifies, the evidence it asks for, the objections it raises, its decision criteria and the methods, rule packs and standards of its discipline.

For every change, OpenGuildKit convenes the brains it concerns. Each one reviews the task separately, the brains answer each other's objections, and you decide with their verdicts, evidence and remaining disagreements in front of you. `openguildkit brains` lists them; `openguildkit brains --id legal` shows what one knows. A company completes a brain with a file in `.openguildkit/catalog/boards/`, or adds its own with `openguildkit brains --new ID`. [Specialist brains](docs/brains.md)

## Set up your project

From your own repository, launch the interactive questionnaire. It asks your stack, sector, roles and personal data, then each norm they imply (GDPR, DORA, NIS 2...) with the reason it is proposed, for you to keep or decline one by one; then the other patterns, extra rule packs (added to the recommended ones), boards, the tools the company works with, the agent host and the board guard. Every prompt shows what Enter keeps, except the required question on personal data, which waits for an answer. The two long lists, patterns and packs, print only what Enter keeps: type `list` to see the others. In an existing repository, `openguildkit detect` proposes your components and versions first, and each pattern applies to the component where its technologies are used.

```bash
openguildkit detect
openguildkit init
openguildkit preview
openguildkit host apply
openguildkit check
```

With Claude Code, Codex or Gemini CLI as the agent host, `check` fails until `host apply` has installed the host settings and hooks: run it first. With another agent, skip it; it writes nothing for that host.

### Without a terminal

In a script or from your agent, `openguildkit init --questions` prints the questionnaire as JSON and `openguildkit init --answers answers.json` reads the answers from a file. The file must answer `personal_data` (`yes`, `no` or `unsure`, which proposes the laws on personal data): without it, `init` writes nothing and names the question. With `yes` or `unsure`, it must also answer `norms`, one entry for each norm the project meets, such as `"norms": {"gdpr-personal-data": "yes"}`: the first refusal prints the line to paste.

### In your browser

Run `openguildkit init --web`, or ask Codex, Claude Code or OpenCode to set up OpenGuildKit. Both start with the same project draft and questionnaire. A guided page asks the same questions one per screen, grouped by theme (the project, the team, data and the law, the rules, the board, the agent and its guard, the team's habits), says why each one is asked and what the default keeps, and shows the rules your answers bring as you answer. A short path asks only what has no safe default: the name, the sector, personal data, each proposed norm and the agent host. Nothing is written before you confirm the plan of `preview`; the page then runs `init --answers`, connects the agent (`host apply`, `integrations`, `host check`), runs `check`, lists the files to commit and writes your first request to the agent. You can resume in a new session or switch between the browser and an agent. Read the current step with `openguildkit onboarding --json`. `openguildkit ui` opens the same page on a project without a profile. [Start or resume onboarding](docs/onboarding.md).

### A second repository like the first

Run `openguildkit profile export > answers.json` in the first and `openguildkit onboarding --import answers.json --revision 0` in the second, or import the file in the guided page, which records the team profile it came from: the same patterns, packs, boards, guard and conventions. People's names, the history of changes, the signers file, component paths and check commands stay behind, and a setting that names a person or lowers a protection is typed again by the person at a terminal there; the export prints each one ([reuse the profile](docs/workflow/following-the-work.md#reuse-the-profile-in-another-repository)).

### What `init` writes

`init` saves the profile in `.openguildkit/project.json` and writes a managed block in `AGENTS.md`: the task workflow, the project's decisions and each rule pack with the IDs of its rules, whose text a board pass or `openguildkit task brief ID --pack PACK` prints. It adds an import to `CLAUDE.md` for Claude Code, and `GEMINI.md` for Gemini CLI. Commit them with `.openguildkit/` (Git already ignores its local folders) and the host settings `host apply` wrote (`.claude/`, `.codex/` or `.gemini/`): without them, `check` fails in every other clone and in CI. [Install the agent skill](integrations/) to answer the questionnaire in your agent and run tasks from the conversation.

The catalog records in force are pinned in `.openguildkit/catalog.lock.json`: after upgrading OpenGuildKit, `openguildkit update` shows the date of the installed catalog (the day its sources were last checked), how many records changed and what would change, and `openguildkit update --apply` adopts it. It then prints the next steps that apply, such as `openguildkit host apply` for your agent host and `openguildkit tools plan ...` for the tools the registry knows.

To change the profile later (adopt or decline a regulation, add a check, change the host or the guard), use `openguildkit profile`: it records who, when and why, and rewrites `AGENTS.md` ([patterns](docs/patterns.md#change-the-profile-after-setup)).

### The board guard

A new project starts with `"guard": "observe"`: once `host apply` has installed the hooks, the board is brought to the agent on every request and an edit without an approved task is flagged, not blocked. Projects created before keep the mode they have (`off` when the profile does not say). With `"guard": "enforce"`, the board is not optional: host hooks remind the agent on every request, refuse file edits through the agent's edit tools until a task is approved, and a CI check requires the approved decision in each pull request. Writes through the shell do not go through the hooks; the CI check catches them. A local approval only detects accidental edits: use signed approvals when the agent must not be able to approve for you. [Board guard](integrations/README.md#the-board-before-every-change)

## A task from request to closing

Every change follows the same path, from the request to the closing. The agent runs the commands and plays the boards. You answer the questions, decide, and confirm in your own name what is yours to confirm, in your own terminal. The [task workflow](docs/workflow.md) details each step, and the [glossary](docs/glossary.md) explains the product's words in English and French.

**1. Open and scope the task.**

```bash
openguildkit task new "Show signed-in customers the status of their support requests" --id request-status
openguildkit task questions request-status
openguildkit task questions request-status --answers answers.json --follow-ups
openguildkit task route request-status --answers answers.json
openguildkit task consult request-status --answers answers.json
```

- `task new` opens the task with your request, the brief, in your own words.
- `task questions` prints the questionnaire: the agent asks you the kind of work, the areas it affects, the data involved and the research allowed.
- `task questions --answers --follow-ups` gives only the follow-up questions your answers call for and the points still open.
- `task route` shows the boards it would select and why, without recording anything. Only you add or remove a board, with a reason.
- `task consult` records your answers and prepares a short consultation: the task, the project scope, one line per board. To consult a task again with the answers it already holds, after a change request, a rebase or a change of rules, run `task consult ID --reuse-answers`: it needs no terminal.

A minimal `answers.json` gives one choice ID per question of `task questions`. `concerns` names the topics that bring their own specialists (money, AI, decisions about people, credentials), or `none`:

```json
{
  "kind": "feature",
  "surface": "customer",
  "data": "personal",
  "research": "local",
  "concerns": ["none"],
  "context": "Signed-in customers see the status of their own support requests."
}
```

The follow-up questions add their answers to the same file under their own IDs: `outcome` (what someone can see or measure once the work is done), `affected` (who notices the change) and, for a decision, `options`.

The JSON files these steps name (the answers, one entry per board, the deliberation, the result) are working files. Write them in `.openguildkit/work/`, not at the project root: Git ignores that folder, and the board guard lets the agent write there before any approval.

**2. Consult the boards.**

```bash
openguildkit task pass request-status security --mode subagent
openguildkit task submit request-status --file security.json
openguildkit task progress request-status
openguildkit task review request-status --summary "Where the boards agree, where they differ, and the next step"
openguildkit task deliberate request-status
openguildkit task respond request-status --file deliberation.json
openguildkit task challenge request-status
```

- `task pass` gives one board, and only that board, what it needs. The agent runs it for each board, often with one subagent per board.
- `task submit` records the board's review. A malformed review is refused with the list of all its problems.
- `task progress` says which boards have returned their review.
- `task review` assembles the reviews with the summary the agent writes.
- `task deliberate` lists the objections between boards that disagree. With `task respond`, each board maintains, amends or concedes. When no board objects to another, `task deliberate` says so: skip `task respond`.
- `task challenge` prints the decision brief the agent shows you: verdicts, objections, blockers and the checks that could change the decision.

**3. Decide.** `task clear`, `task decide` and `task revoke` are yours. The agent proposes the evidence, but it never runs these commands for you.

```bash
openguildkit task blockers request-status
openguildkit task clear request-status security:1 --evidence tests/test_access.py --supports "Cross-account access is refused" --by CM
openguildkit task decide request-status --approve --by CM --reason "Read-only scope agreed with support"
openguildkit task decide request-status --request-changes --by CM --reason "Include the empty state in scope"
openguildkit task revoke request-status --by CM --reason "Support moves the portal to another team"
```

- `task blockers` lists the blockers the boards set, with their owner and what clears them.
- `task clear` clears a blocker with evidence, a project file or a link. A blocker of phase `verification` is a condition of approval: you approve first, and clear it once the code exists.
- `task decide --approve` shows the decision brief and asks you to type the task ID. The approval is sealed.
- `task decide --request-changes` sends the task back to scoping, and its history is kept.
- `task revoke` withdraws an approval when the work is abandoned or a condition of the approval cannot be met: the task goes back to changes requested, and the guard stops covering its edits. When the decision was already exported, run `task export` again and commit the record: it then carries the withdrawal.
- `--by` takes your initials or your team handle, not your full name: it is copied into files the team commits, and an approval keeps it under its seal ([personal data](docs/personal-data.md)).

**4. Deliver and close.**

```bash
openguildkit task handoff request-status
openguildkit task verify request-status
openguildkit task result request-status --template > result.json
openguildkit task result request-status --file result.json
openguildkit task complete request-status
git add -A && git commit -m "Show each request's status"
openguildkit task export request-status
git add .openguildkit/decisions && git commit -m "Decision record of request-status"
```

- `task handoff` gives the agent the implementation brief: the approved scope and the rules in force. The agent delivers that scope only.
- `task verify` runs the project's checks and records their results. Before any `task result`, it counts the rules to report rather than listing them: the template lists them.
- `task result --template` asks only the rules that concern the task. The others are listed as not concerned, with the reason. A criterion is `met` or `not-met`; a rule is `passed`, `failed`, `skipped` or `not-applicable`.
- `task result --file` records the result the agent filled in. A malformed result is refused with the list of all its problems, each under its entry (`criteria[1]`, `checks[2]`). The owner of each named evidence (record of processing activities, DPIA decision) provides it: the result names the document and who provided it. When the result declares not applicable a data protection, security or AI rule that the task's answers select (the GDPR rules for personal data), `task complete` lists each one and the person who closes the task confirms them at a terminal (`--by`, then retyping the task ID). One evidence cited for the passed rules of three packs or more is flagged, and the task then closes with reservations.
- `task complete` closes the task as `done` when nothing is left open, or as `done-with-reservations` with the open points, the most serious first. `task show --closing` prints them again, and `task new --follows` opens a linked task to take them up.
- Commit the work before `task export`: the record lists the files Git tracks that changed since the approval, and the pull request check requires each changed file in it. `task export` names the new files Git does not track yet, which no record covers.
- `task export` writes the decision record; commit it in the same pull request. After `task revoke`, `task export` writes the withdrawal into the record, and the check then refuses it.

## Browse the catalog

```bash
openguildkit catalog
openguildkit references
openguildkit patterns --role project-management
openguildkit patterns --role hr
openguildkit patterns --id python-fastapi-postgresql
openguildkit brains --id product
```

`catalog` lists the packs, boards and sectors you can use in a project, with the packs each sector preselects (aerospace, automotive, critical infrastructure, e-commerce, education, financial services, healthcare, insurance, public sector, software publishers). The [reference index](docs/references.md) provides summaries and source links. Rule packs contain the instructions and checks that `AGENTS.md` names by rule ID and a task prints in full. Each pattern says when it applies and which packs it brings ([patterns](docs/patterns.md)).

`openguildkit recommend` shows the patterns your project's stack, sector and roles preselect, and the packs they bring. `openguildkit guard --ci` and `openguildkit check` check a pull request in CI ([the board before every change](integrations/README.md#the-board-before-every-change)). `openguildkit ci-check` is the example of a central rule: it evaluates one rule, `export-link-expiry`, read from a policy repository ([example](examples/export-expiry/README.md)).

## Beyond the task

The same CLI follows the work, feeds the boards and answers a security review. Each line shows one command of its page, which says what the command needs and what it prints.

**Follow the work**

| You want to | Command | Page |
|---|---|---|
| See what each task waits for | `openguildkit task list` | [Inspecting a task](docs/workflow.md#inspecting-a-task) |
| Take a small change through one board, without the questionnaire, once a person turned the short lane on | `openguildkit task new "Fix a typo in the guide" --lane light --paths docs/guide.md` | [Short lane](docs/workflow/short-lane.md) |
| Have each board review the diff a task delivered, before it closes | `openguildkit task diff-review request-status` | [Delivered diff review](docs/workflow/delivered-diff-review.md) |
| Find the decisions that cover a file | `openguildkit trace src/app.py` | [From a file to its decisions](docs/workflow/from-a-file-to-its-decisions.md) |
| Read what the closed tasks left to learn | `openguildkit task retro --all` | [Retrospective](docs/workflow/retrospective.md) |
| See several projects at a glance | `openguildkit projects ~/code` | [Several projects](docs/workflow/several-projects.md) |
| Refuse every edit of the agents during an incident | `openguildkit profile set freeze on --by CM --reason "Model compromised"` | [Incident response](docs/workflow/incident-response.md) |

**Feed the boards and deliver**

| You want to | Command | Page |
|---|---|---|
| Import a scanner report and review its alerts | `openguildkit alerts import audit.json` | [Dependency alerts](docs/alerts.md) |
| List the competitor pages due for review | `openguildkit market due --all` | [Market dossiers](docs/market.md) |
| Start a business deliverable from an approved task | `openguildkit deliverable list` | [Deliverables](docs/deliverables.md) |
| Inventory the components of a React application | `openguildkit storybook extract --src src` | [Storybook](docs/storybook.md) |
| Export the documentation of completed tasks | `openguildkit docs export --tasks request-status --output docs-site --version 1.0` | [Documentation](docs/documentation.md) |
| Connect the company's tools through their MCP servers | `openguildkit tools recommend` | [Tools](docs/tools.md) |
| Turn a tool on or off for the project | `openguildkit features list` | [Features](docs/tools.md#features) |
| Let an MCP client read the project's rules and tasks | `openguildkit --project . mcp` | [Project MCP server](docs/tools.md#read-an-openguildkit-project-through-mcp) |

**Security and compliance**

| You want to | Command | Page |
|---|---|---|
| See what each host and surface enforces | `openguildkit host check --matrix` | [Host coverage](docs/host-coverage.md) |
| Scan the files an agent reads | `openguildkit host scan` | [Host scan](docs/host-scan.md) |
| Produce the settings file an MDM deploys | `openguildkit host managed --host claude-code --os macos` | [Managed settings](docs/managed-settings.md) |
| Require signed approvals | `openguildkit profile set approval signed --signers .openguildkit/allowed_signers --approver CM --by CM --reason "Enforce mode"` | [Signed approvals](docs/workflow/decide.md#signed-approvals) |
| Send the findings of `check` to code scanning | `openguildkit check --format sarif` | [SARIF](docs/sarif.md) |
| Verify the audit log, off by default, before a SIEM collects it | `openguildkit audit verify` | [Audit log](docs/audit-log.md) |
| Gather the decisions of a period for an auditor | `openguildkit evidence export --output evidence-2026-q4 --since 2026-10-01` | [Evidence dossier](docs/compliance.md#the-evidence-dossier) |
| Follow the catalog of your organization | `openguildkit org-catalog show` | [Organization catalog](docs/catalog-format/organization-catalog.md) |

`openguildkit sync` rewrites the managed block of `AGENTS.md` from the profile, and `openguildkit completion zsh` (or `bash`) prints the script that completes the commands in your shell. The [command reference](docs/cli.md) lists every command and option.

## Take only the parts you need

Your agents may already have their instruction files, hooks, subagents, orchestrator and CI checks. Each part of OpenGuildKit works alone and leaves what you wrote in place: `catalog`, `detect`, `host scan` and `host managed` need no profile and write nothing; `init` writes only between its markers in `AGENTS.md` and `CLAUDE.md`; `host apply` adds its hooks and deny rules next to yours; `integrations` keeps a subagent of yours that has the name of one of its own. With `"host": "other"` and `"guard": "off"`, you get the rules in `AGENTS.md` and a `check` for CI, and no setting of any agent. [Take only the parts you need](docs/existing-harness.md) lists each part, what it needs and writes, and the usual combinations.

## Status and limits

- **Alpha.** OpenGuildKit is in its 0.x series, with one maintainer. Every published release is a pre-release of the `pilot` channel, and only the latest one receives fixes ([support policy](docs/support.md)).
- **Where it runs.** CI runs the tests on Linux, macOS and Windows, with Python 3.11 and 3.15.
- **What the guard holds.** OpenGuildKit cannot stop an agent from using its tools. The hooks cover the file-edit tools of Claude Code, Codex and Gemini CLI on a workstation, not a write by the shell, and not every surface of each host. `guard --ci` is the check that holds whatever the agent ([host coverage](docs/host-coverage.md), [threat model](docs/threat-model.md)).
- **What an approval proves.** A local approval detects an accidental edit. Only a signed approval resists an agent that can write files.
- **What the catalog is.** The packs help a team ask the right questions. They are not an audit, and the evidence dossier states no conformity ([controls and frameworks](docs/compliance.md)).

## Documentation

The [documentation index](docs/README.md) lists every page under the reader it is written for: administrator, security reviewer, developer and agent, contributor.

- [Install a GitHub release](docs/install.md) and [changelog](CHANGELOG.md)
- [Administration guide](docs/admin-guide.md), [project profile reference](docs/profile-reference.md) and [troubleshooting](docs/troubleshooting.md)
- [Command reference](docs/cli.md) and [error codes](docs/errors.md)
- [Exit codes of the commands, for a CI job or a script](docs/exit-codes.md)

- [Run an executable catalog rule in CI](examples/export-expiry/README.md)
- [Coordinate pull request checks across GitHub Actions and Jenkins](integrations/ci/README.md)
- [Original export-expiry prototype and Windows restart verifier](integrations/ci/prototype/README.md)

- [Specialist brains and decision briefs](docs/brains.md)
- [Market dossiers and competitor watch](docs/market.md)
- [Dependency alerts and vulnerability watch](docs/alerts.md)
- [Scan the files an agent reads, and list the agent tools and MCP servers of a project](docs/host-scan.md)
- [SARIF output of `check` and `guard --ci` for code scanning](docs/sarif.md)
- [Business deliverables from approved tasks](docs/deliverables.md)
- [Project Storybook, company design system and extraction](docs/storybook.md)
- [Project documentation and sharing with Documentalist](docs/documentation.md)
- [Tools of the company stack, their MCP servers and mocks](docs/tools.md)
- [Stack matching and work methods](docs/patterns.md)
- [Optional ChaosFolk end-to-end replays](integrations/chaosfolk/)

- [Threat model](docs/threat-model.md) and [what each host and surface enforces](docs/host-coverage.md)
- [Managed settings an MDM deploys](docs/managed-settings.md) and [audit log for a SIEM](docs/audit-log.md)
- [Controls, the frameworks they may answer and the evidence dossier](docs/compliance.md)
- [Support and deprecation policy](docs/support.md) and [security policy](SECURITY.md)

- [Glossary of the product's words, in English and French](docs/glossary.md)
- [Personal data the tool records, and how to replace a name](docs/personal-data.md)
- [Architecture](docs/architecture.md) and [task workflow](docs/workflow.md)
- [Contributing](CONTRIBUTING.md), [your first contribution](docs/first-contribution.md), [catalog format](docs/catalog-format.md) and [testing](docs/testing.md)
- [Catalog coverage](docs/coverage.md), [roadmap](docs/roadmap.md) and [governance](GOVERNANCE.md)
- [Code of conduct](CODE_OF_CONDUCT.md) and [MIT license](LICENSE)
