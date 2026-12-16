# Architecture

For: a developer or a security architect who reads how the catalog, the CLI and the host agent fit together.

OpenGuildKit has three parts: a **knowledge catalog** (JSON data), a **CLI** that turns the catalog and a project profile into instructions, consultation requests and handoffs for a host agent, and a **local web interface** over the same CLI.
None of them does AI work itself.

## Components

```mermaid
flowchart LR
    subgraph data["Catalog data"]
        registry["registry/**.json<br/>packs, boards, sectors, patterns,<br/>references, tools, mocks, deliverables"]
        local[".openguildkit/catalog/**.json<br/>(project additions)"]
    end
    subgraph people["Entry points"]
        terminal["terminal<br/>python -m openguildkit"]
        hook["host hook<br/>guard --hook"]
        page["browser<br/>web/ front end"]
    end
    main["__main__.py"]
    cli["cli.py and *_cli.py<br/>argparse, one module per command group"]
    webui["webui.py<br/>local server, JSON API"]
    core["catalog, lock, project<br/>questionnaire, routing, consultation<br/>workflow, tasks, decisions, results"]
    guard["guard.py<br/>edit hook and CI check"]
    storage["storage.py<br/>atomic writes, project lock"]

    registry & local --> core
    terminal --> main --> cli
    hook --> main --> guard
    page -- "HTTP on 127.0.0.1,<br/>X-OGK-Token" --> webui
    webui -- "same argv, in process" --> cli
    cli --> core & guard
    core & guard --> storage
```

The CLI is the only writer.
`openguildkit ui` starts `webui.py`, which serves the front end built from `web/` (packaged as `web_dist/`) and a JSON API on the loopback interface.
Each API call parses the same arguments a person would type and runs them through `cli.py` in the server process, one at a time behind a lock of the server, and a writing command takes the project lock as it does in a terminal, so the page and the terminal share every rule.
The server answers only its own host and origin, and every call carries the session token that the printed address gives the browser.
It never runs what needs a person at a terminal: approving, withdrawing an approval, clearing a blocker without a signature, waiving, allowing an external action, accepting or downgrading an alert, declaring that a check cannot run, closing over sensitive points, or weakening a protection.
For those it answers with the command to type ([interface d'un projet réel](../web/docs/interface-projet.md)).

### Modules

`python scripts/build_map.py` writes this table from the first paragraph of each module's docstring.

| Module | Responsibility |
|---|---|
| `__init__.py` | Marks the package; it holds nothing else. |
| `__main__.py` | Starts `python -m openguildkit` and the installed command; sends a plain `guard --hook` call straight to the guard without importing the rest of the CLI. |
| `agent_workflow.py` | The task workflow that the managed block of `AGENTS.md` teaches every agent. |
| `alerts.py` | The dependency alert register, from the reports of the project's own scanners. |
| `alerts_cli.py` | The `alerts` commands and `task alerts`: import scanner reports and review alerts. |
| `allowlist.py` | The allow list an organization keeps (MCP servers, models, provider addresses), read by `host scan --allow` and matched against what a project configures. |
| `approval_check.py` | Whether an approval still holds, with only the modules the edit hook already loads: its seal, its rules, its age, its signature and its history. |
| `approved_scope.py` | Resolve an approval's file scope and classify changes for hooks, completion and CI. |
| `audit_cli.py` | The `audit` commands: verify the chain of the audit log, and export its events for a SIEM. |
| `audit_log.py` | The audit log: one JSON event per line, chained by SHA-256, off by default, in a folder the guard protects; verifies the chain and rebuilds events from the records. |
| `board_brief.py` | Writes the brief of one board's pass: its part of the scope, the rules of its packs that concern the task, and its reading list. |
| `board_entries.py` | Checks the review entry a board returns: its findings, its evidence, its challenge and its warnings. |
| `brains.py` | Assembles what a brain knows: its specialists' methods, packs and references. |
| `catalog.py` | Loads bundled records from `registry/` and project records from `.openguildkit/catalog/`. Rejects unknown fields, duplicate IDs and keys, non-HTTPS sources, multi-line text and pack dependency cycles. |
| `catalog_cli.py` | The commands that read the catalog in force: `catalog`, `references`, `patterns`, `brains`, `detect`, `preview`, `recommend` and `update`. |
| `catalog_queries.py` | What the commands ask of the catalog besides loading it: a recorded value against its rule's bounds, the boards an organization replaced and the sources without a date. |
| `check_cli.py` | The `check`, `guard` and `host` commands: the project against its profile, the approvals that cover an edit, the host settings. |
| `check_findings.py` | Gives each problem that `check` and `guard --ci` report a stable rule code, a level and a file, for their SARIF output. |
| `ci.py` | Reads versioned evidence from Git and evaluates the central policy's field check. |
| `cli.py` | Parses commands and runs each one through one table, `COMMANDS`: the module whose `run(command)` runs it, imported for that command only, and what is read before it runs. |
| `cli_errors.py` | What the CLI says when a command ends on an error: the Python trace on request (OPENGUILDKIT_DEBUG=1), and the option that named a file. |
| `cli_surface.py` | What a person sees of the CLI before it runs: the help pages, the options every command shares, and where the global options may be typed. |
| `clock.py` | The two clocks: the date records are written with (`SOURCE_DATE_EPOCH`) and the real time decisions are made with. |
| `code_lookup.py` | Looks up in the project's code the names a task cites, from the files Git tracks or a bounded walk of the folder. |
| `command.py` | `Command`, what every command module's `run` receives: the arguments, and the project's root, state, catalog and profile, each read once, on first use. |
| `completion_cli.py` | The `completion` command and the reference of the commands (docs/cli.md), both written from the parser: scripts that complete the commands, the options and their values in bash and zsh. |
| `connect_cli.py` | The `integrations`, `mcp`, `ui` and `ci-check` commands, which connect a project to other tools. |
| `consultation.py` | Prepares the consultation: scope snapshot and review request; `board_brief.py` writes each board's brief. |
| `controls.py` | The controls of OpenGuildKit and the frameworks they may answer: the registry `controls.json`, its validation (a clause only with its source and the day it was read) and the generated tables of `docs/compliance.md`. |
| `criterion_proof.py` | Proof of an intent criterion from its recorded check and the verified Git revision. |
| `decisions.py` | Seals an approval to what was approved, verifies signed approvals against the allowed signers in Git, and reads exported records. |
| `deliverables.py` | Business deliverable templates: inputs, tool actions that need approval, reviewer checks; the architecture decision record filled from a decision task. |
| `delivered_review.py` | The boards' review of the delivered diff (`task diff-review`): each board's brief with the diff since the approved revision, its findings by file and line, and the open points the closing keeps of them. |
| `deployment_inventory.py` | Compare a versioned team profile with the configuration observed in each repository, simulate a new version of it and find the proof of its deployment; only the owners the team file names read that inventory (#629). |
| `detect.py` | Proposes components, technologies and versions from the repository's manifests, without running a package manager. |
| `detect_gradle.py` | Proposes the components a Gradle build declares: Android and Kotlin plugins, Ktor from the build files or the version catalog, and the modules of the settings. |
| `detect_manifest.py` | A component that detection proposes, and the bounded read of the manifest it comes from. |
| `detect_native.py` | Proposes CMake and Meson builds, and C and C++ only where their build files name them. |
| `doc_links.py` | The https address of a documentation page for a message that cites it, at the tag of the installed version (`main` for a source checkout). |
| `docs_cli.py` | The `deliverable` and `docs` commands: drafts from approved tasks, documentation export and its shares. |
| `errors.py` | The one-line forms of the errors a person reads: a file that cannot be opened, in words, an unknown identifier with the command that lists them, and the stable code of an error (`OpenGuildKit [OGK-TASK-004]: ...`). |
| `evidence_cli.py` | The `evidence` commands: `export` gathers the decisions with the state of their seal and signature, the profile changes, the history of the signers file, the alerts and the controls of a period into a dossier with a manifest of SHA-256, `verify` recomputes it. Reads the project and states no conformity. |
| `feature_audit.py` | One review by one agent, with shared evidence and findings grouped by review angle. |
| `features.py` | The features: a purpose, its lead tool and three alternatives from the tool registry, and which are on. |
| `features_cli.py` | The `features` commands: list the features, turn an option on or off through the profile's path. |
| `git.py` | Runs Git for every module: one place for its options, for a machine without Git, and for file names read with `-z` as they are on disk. |
| `guard.py` | Says whether an approved task covers the work, for the host hooks before a request or an edit; `guard --ci` runs in `guard_ci.py`. |
| `guard_ci.py` | Runs `ci-check`: the decision records of a change, against its base commit, the files it touches and the guard workflow. |
| `guard_export.py` | Exports an approval decision and its withdrawal as a signed record, and names the conflicts between records. |
| `guard_records.py` | Checks the decision records a project exports: their shape, their seal, their history and the conflicts between them. |
| `guide_cli.py` | Read the next OpenGuildKit step without creating work or deciding anything (#779). |
| `handoff.py` | Writes the implementation handoff of an approved task: what to build, the checks to run and the rules that hold. |
| `host_coverage.py` | The coverage of each host and surface (hook before an edit, approval commands refused), with the pages read; `host check --matrix` prints it and docs/host-coverage.md carries its table. |
| `hosts.py` | Writes the settings and hooks a host agent can enforce (Claude Code, Codex, Gemini CLI) and reports which rules stay instructions. |
| `incident.py` | Incident response, off by default (#481): a freeze that stops the edit hook and `guard --ci`, and a longest age of an approval, both set with `profile set`. |
| `init_cli.py` | The `init` command, with its questions at a terminal or in the guided page of the web interface, and `sync`. |
| `integrations.py` | Installs the agent skill and the subagents shipped with this version. |
| `intent_options.py` | Arguments shared by task creation and the person's revision of an explicit task intent. |
| `lazy_re.py` | Regular expressions compiled when a command first uses them, so that importing a module compiles none. |
| `legal_basis.py` | The legal reason of each regulatory pack: the subject relevance.py retains for it and the text it rests on, a table for maintainers. |
| `lock.py` | Pins the catalog records a project uses in `catalog.lock.json`; `update` shows and applies a newer catalog. |
| `managed.py` | Writes the settings files an administrator deploys by MDM for the managed layer of Claude Code, Codex and Gemini CLI, and reads back what keeps the hooks of a project from running. |
| `market.py` | Market dossiers: competitors, dated observations, what is still unknown. |
| `market_cli.py` | The `market` command: create, fill, check and watch market dossiers. |
| `mcp_mock.py` | Stand-in MCP servers over stdio for demos and tests: synthetic answers, no network, no credentials. |
| `mcp_protocol.py` | Shared stdio transport, handshake and tool dispatch for local MCP servers. |
| `obligations.py` | The policy a task resolves to, computed and never typed: each obligation with the onboarding answer or profile rule that triggered it, why, what it waits for and the evidence that satisfies it; the approval seals a copy of it. |
| `onboarding_cli.py` | Runs the shared project onboarding from an agent or the local web interface. |
| `onboarding_draft.py` | Keeps one setup draft per project and resolves the next question for a browser or an agent. |
| `onboarding_hosts.py` | What the onboarding says about the host before and after it connects: the rules, tools and settings the repository already holds with the file and key each comes from, the controls a plan sets up and what each relies on, the person's own steps, the value of the installed skill's reference check, and the agent that runs a command (#622). |
| `onboarding_record.py` | Keeps .openguildkit/onboarding-profile.json: the fingerprint of the profile in force, the team profile it came from and the time from the first draft to the first passing check, which the fleet view reads (#622). |
| `org_catalog.py` | Reads an organization catalog at the commit the catalog lock pins, from a local Git copy and without network; fingerprints the files read and lists the project records that replace one of its records. Off unless a person pins one. |
| `org_catalog_cli.py` | The `org-catalog` commands: show, set (what a commit brings, then the pin a person makes at a terminal), accept a local replacement, off. |
| `org_policy.py` | Reads the organization policy (`policy.json` of the organization catalog) at the pinned commit, or at the commit `guard --ci --org-policy` is given, and lists where a profile is under its minimum or frozen. |
| `org_policy_cli.py` | `org-catalog policy`, the lines `check` fails on, the policy a commit brings in `org-catalog set`, and the options of `guard --ci`. |
| `owners.py` | Reads the project's CODEOWNERS with GitHub's syntax and names the owners of the paths a task touches, for the decision brief and the handoff; never written into a record. |
| `patterns.py` | Matches the project's stack and context to versioned stack patterns and the packs they apply. |
| `portal_verification.py` | `docs share verify`: signs in to one Documentalist instance with a password typed at the terminal, reads a space's reader invitations and compares their end dates with the share register. |
| `profile_changes.py` | How a profile changes: what weakens a protection, and the one path every change takes, from a command at a terminal or from the web page; `profile_edits.py` holds what each change writes. |
| `profile_cli.py` | The `profile` commands: parse a change and confirm at a terminal what weakens a protection; the change itself goes through `profile_changes.py`. |
| `profile_edits.py` | What each `profile` command writes into the profile: packs and rules adopted or declined, lists, settings and their values. |
| `project.py` | Finds a project and its state folder, and validates and loads its profile. |
| `project_checks.py` | Proposes the project's test commands at setup and explains why a check command failed. |
| `project_instructions.py` | Renders the managed block of `AGENTS.md`, syncs the instruction files and checks that they are current. |
| `project_mcp.py` | Read-only MCP access to the selected project’s profile, rule references and filtered task context. |
| `project_rules.py` | Resolves the packs of a profile, their conflicts and scopes, the rule plan and the profile fingerprint. |
| `project_setup.py` | Builds the setup questionnaire of `init` and completes its answers into a profile. |
| `projects_cli.py` | The `projects` command: several projects at a glance and a search across them; a folder that is not a project, or a project that cannot be read, is named and the others listed. Reads only. |
| `prompts.py` | Asks a person at a terminal the setup questions of `init` and the task questions of `task consult`. |
| `publishing.py` | Exports verified work as documentation pages for Documentalist and keeps the share register. |
| `questionnaire.py` | The task questionnaire, its follow-ups and the check of the answers. |
| `records.py` | The types of the records read from disk: a task, a project profile and the catalog in force, each field named, so that the type checker sees a key nothing writes. |
| `references.py` | Searches the reference library, separately from the active rule packs. |
| `relevance.py` | Decides which active packs concern a task, from its answers, boards and brief. |
| `requester.py` | The requester of a task (`task new --requested-by`) and the profile option, off by default, that keeps the requester from approving it, at `task decide` and in `guard --ci` (RFC #445). |
| `result_form.py` | The result template a person fills for an approved task, and the check of the result they return. |
| `results.py` | Records what was delivered for an approved task and the checks that prove it; `result_form.py` holds the result template and its check. |
| `retro.py` | The retrospective of a closed task and of the project: what the records already say, counted and never kept, with the profile command a person could type. |
| `roles.py` | Roles by board, off by default (#475): who may clear a board's blockers and approve what a board blocked, set with `profile set approver-roles`. |
| `routing.py` | Routes a task to boards from its brief and answers, then applies required boards and the requester's changes. |
| `rule_checks.py` | Validates and evaluates the machine checks that pack rules declare, without executing anything. |
| `rule_plan_text.py` | Prints the rule plan as a person reads it, for `preview` and for the confirmation `init` asks (patterns, regulations, packs and conflicts), and the patterns `recommend` preselects. |
| `sarif.py` | Writes findings as SARIF 2.1.0 for code scanning: rules with a help link, relative locations, stable fingerprints, the same bytes at every run. |
| `sensitive.py` | Recognizes credentials and personal data in what people and agents give the CLI. |
| `setup_plan.py` | The setup questionnaire of a repository, the profile that answers or an onboarding draft give, and what that profile weakens against the protective defaults: init, onboarding and the web server's refusals read it. |
| `shell.py` | Quotes the commands printed for a person to paste, the same way for POSIX shells and PowerShell. |
| `short_lane.py` | The short lane for a change a person declares trivial: the paths it covers, what it never covers (rules, dependencies, the profile, agent instructions) and the one board its paths call for. |
| `stack_versions.py` | Reads declared versions and version ranges for detection, patterns and the Storybook dependency report. |
| `startup.py` | What `__main__` reads before importing the rest of the package: the version, and the guard mode a profile declares. |
| `storage.py` | Writes files atomically, refuses symbolic links, and serialises writing commands with the project lock. |
| `storybook.py` | References the company's Storybook, compares it with the project's, and writes extraction proposals. |
| `storybook_cli.py` | The `storybook` command: compose, record and extract; loads the Storybook modules only when it runs. |
| `storybook_extract.py` | Inventories the components, variants and style tokens of an existing React application. |
| `storybook_stories.py` | Writes what the team validated as Storybook files: Design Tokens, CSF3 stories and their index. |
| `surface_servers.py` | Reads one configured MCP server: the package and the pin it launches, its match in the tool registry, and its masked command line. |
| `surface_text.py` | Reads one instruction or configuration file for what a person does not see: hidden characters, sentences that cancel the rules, downloads piped into an interpreter; and, as advice, the instructions written for older models. |
| `surfaces.py` | `host scan`: lists the agent tools, MCP servers and permissive settings a project shows, and reads its instruction files and settings (`surface_text.py`, `surface_servers.py`), offline and read-only. |
| `task_files.py` | Finds and reads a task record: its file, its check, and the records kept between the requests of the web page. |
| `task_index.py` | Each task's status without parsing every record, so the edit hook reads only the tasks that can cover an edit, and task list skips the records it does not list and lists closed tasks from the line it kept. |
| `task_intent.py` | The intent of a task, which a person or the agent proposes: its goal (the brief), why, the acceptance criteria with the IDs the CLI gives and never gives again, the proposed scope and the onboarding decisions it invokes. |
| `task_waits.py` | Sort a repository's open tasks by what holds them, a person, the environment, a check or a budget, with what each run measured and the source of each measure; the team inventory of `projects --team-profile` reads it (#629). |
| `tasks.py` | Writes and creates task records, lists the tasks and follows the tasks each one waits for; `task_files.py` reads them. |
| `tasks_approval.py` | What changed in the rules since an approval, the scope it covered, and the messages for a task already decided or a stale review; `approval_check.py` says whether it holds. |
| `tasks_blockers.py` | Blockers of an approved task: clearing one with evidence, waiving one within the project's policy, and the waivers that expired. |
| `tasks_budget.py` | The time and budget of a task as task progress shows them, from what task observe and task stop record (#627). |
| `tasks_cli.py` | The `task` command: its parser, `task new`, and the table that runs each action, with a refusal that names the command to run next. |
| `tasks_close_cli.py` | The task actions after the approval: checks, verify, result, complete, runs, export, handoff, diff-review, and the declarations that a check cannot run. |
| `tasks_closing.py` | Deciding and closing a task: the decision and its withdrawal, the abandonment of a task, authorizations of external actions, the result, evidence handed to a follow-up task, and the points left open. |
| `tasks_command.py` | The one argument of every task action that acts on a task: the command line, the project, its profile and catalog, and the task record. |
| `tasks_consult_cli.py` | The task actions from the questions to the boards' review: questions, route, consult, brief, template, pass, submit, progress, review, deliberate, respond, challenge. |
| `tasks_decide_cli.py` | The task actions a person decides at a terminal: decide, revoke, abandon, decision-payload, authorize, blockers, clear, waive, alerts. |
| `tasks_domains.py` | task domains: the boards whose domain the files of a change enter, with what their specialists check (#637). |
| `tasks_environment.py` | Record the environment problems an agent encounters outside a board pass. |
| `tasks_list_cli.py` | The task actions that read the tasks: list, show and retro, with a teammate's exported records and what the team does not share. |
| `tasks_record.py` | The shape of a task record: the fields each part may hold, the checks of a record read from disk and of a brief, and the time stamp records carry. |
| `tasks_review.py` | The consultation and the boards' review of a task: the rounds kept on a new consultation, the sequential passes, and the text a person reads before deciding. |
| `tasks_status.py` | The next step of a task and the command that takes it, what its status refuses, and the line of the task list, kept while nothing it was built from changed. |
| `tasks_suggestions.py` | The boards the agent suggests at the routing, each with its reason, and the person's answer to each (#637). |
| `terminal.py` | Tells whether standard input is a terminal a person types in (on Windows a console, not the NUL device), and sets up the output streams and the error line of a command. |
| `tool_connections.py` | Writes the MCP servers a person accepted into each host's configuration, removes them, and reports which are connected. |
| `tool_instructions.py` | The instructions file of each MCP server: what the agent may do there, what it never does and what it asks the person first; `tools instructions` lists, shows and writes them, and `tools apply` refuses a live server without them. |
| `tool_registry.py` | Loads the tool registry and the project's own tools, and checks each tool and MCP server it declares. |
| `tool_rules.py` | The host rules that refuse the MCP tools an instructions file forbids by name: a deny rule mcp__SERVER__TOOL in Claude Code's project settings, and disabled_tools in the server's table of the OpenGuildKit block of Codex (#588). |
| `tools.py` | The tools of a company's stack: matches them to a project, plans the MCP servers to connect and checks the evidence agents cite from them. |
| `tools_cli.py` | The `tools` commands: browse the registry, plan and apply MCP connections, call and serve mocks. |
| `trace_cli.py` | The `trace` command: from a file to the exported decisions that cover it, and whether it changed since the last one. Reads only. |
| `ui_suggestions.py` | The recommendations the page makes during use, and what the project keeps of the person's answer (#666). |
| `verification_retries.py` | Optional retry budget for automatic checks in an approved task. |
| `web_requests.py` | What the local web interface refuses to run or to read: commands that need a person at a terminal, paths outside the project, secrets, and the project files it may show or write. |
| `webui.py` | The local web interface: serves the built front end and a JSON API over the CLI on 127.0.0.1; `web_requests.py` refuses what needs a person at a terminal. |
| `wording.py` | The words of the outputs: a count with its noun, in the singular when the count is one. |
| `workflow.py` | Carries the task to the person's decision: the deliberation between boards, the decision brief and the blockers; `board_entries.py` checks the entries, `handoff.py` writes the handoff. |
| `workstation.py` | Reads the workstation policy file that an administrator deploys (`/etc/openguildkit/config.json` and its equivalents), for the guard hook and the audit log. |

## What lives in a project

```text
your-project/
  AGENTS.md                      managed block between OpenGuildKit markers
  CLAUDE.md                      imports AGENTS.md for Claude Code
  GEMINI.md                      imports AGENTS.md for Gemini CLI (only when the profile's host is gemini-cli)
  .mcp.json, .codex/config.toml  MCP connections that tools apply writes (commit them)
  .claude/, .codex/, .gemini/    host settings, hooks and rules that host apply writes (commit them)
  .storybook/openguildkit-refs.json   composed Storybooks that storybook compose writes
  .openguildkit/
    project.json                 the profile (commit it)
    catalog.lock.json            the catalog records in force (commit it)
    catalog/                     optional private packs, boards, sectors, patterns, references, tools, tool mocks, deliverables (commit it)
      packs/ boards/ sectors/ patterns/ references/ tools/ tool-mocks/ deliverables/
    tools.json                   the connections tools apply made, and the requests left unconnected (commit it)
    alerts.json                  the dependency alert register (commit it)
    storybook.json               the Storybook indexes the project records (commit it)
    storybook/                   inventory, proposals and generated files of storybook extract
    tasks/                       task records (local, git-ignored)
      .status-index              each record's status, so the edit hook skips the ones that cannot cover an edit,
                                 and the line task list printed for a closed task, so it is not read again
    shares/                      who a deliverable is shared with (local, git-ignored)
    work/                        the agent's working files and the web page's ui-prefs.json (local, git-ignored)
    audit/                       the audit log, when it is on (local, git-ignored)
    decisions/                   exported decision records (commit them)
    market/                      market dossiers (commit them)
    .gitignore                   created by init: tasks/, shares/, work/, .lock, temp files
```

The profile and the managed block are shared through git, so every person and every agent on the project gets the same rules.
Task records stay local because they can contain unreleased product details, and `check` expects `tasks/` in `.openguildkit/.gitignore`.
A team that needs an audit trail exports `task show ID --json` or the approved handoff to the evidence location it already uses.
The team's own text in `AGENTS.md` and `CLAUDE.md` stays around the block; `sync` refuses a file that is not UTF-8 or that ends inside an unclosed code block, since the rules would otherwise be read as code.
In a monorepo, a language pack that a component's pattern brings applies only to that component.

## Data flow for one task

```mermaid
sequenceDiagram
    actor U as Person
    participant A as Host agent
    participant C as openguildkit CLI
    participant F as .openguildkit/tasks

    U->>A: "Show the status of support requests"
    A->>C: task new "..." --id request-status
    C->>F: draft
    A->>C: task questions request-status
    C-->>A: QCM (kind, surface, data, research)
    A->>U: asks the questions, confirms inferred answers
    U-->>A: answers
    A->>C: task consult request-status --answers answers.json
    C->>F: consulting + scope snapshot + fingerprint
    C-->>A: consultation request (one brief per board)
    loop each selected board
        A->>A: independent pass (subagent when available)
    end
    A->>C: task review request-status --file review.json
    C->>F: reviewed
    A->>U: findings, open questions, proposed next step
    U->>C: task decide request-status --approve (types the ID)
    C->>F: approved
    A->>C: task handoff request-status
    C-->>A: approved scope, rules, checks, review
    A->>A: implements, runs checks
```

## Design decisions

**No AI calls in the CLI.** Companies already chose an agent, a model provider and a data policy.
OpenGuildKit works inside those choices instead of adding another provider, another API key and another data flow.
The CLI itself opens no network connection, with one exception a person asks for: `docs share verify` reads one space's reader settings from the Documentalist address given with `--portal`, with a password typed at the terminal ([sharing](documentation.md#compare-the-register-with-a-portal)).
It is a small Python package without dependencies that a security team can read in full.
What the host agent sends to its provider is governed by that agent's settings, not by OpenGuildKit.

**Catalog as validated JSON.** Contributors can add rules for security, accessibility or a new domain without writing Python.
CI checks the schema and reports invalid fields.

**One rule = one instruction + one verification.** An instruction an agent cannot be checked against is advice, not a rule.
The verification line tells the reviewer, or the agent itself, how to confirm the rule was applied.

**`AGENTS.md` names the rules; a command prints them.** What an agent loads at the start of a session is read again at every turn, so the managed block holds the workflow, the project's decisions and each pack in force with the IDs of its rules, and leaves out the text of the rules, their verification and the sources of their packs.
A board pass prints the rules of its packs that concern the task, `task brief ID --pack PACK` prints one pack in full once the task is consulted, and `task checks` lists what to report for each rule.
A test keeps the block of the bundled example under 8 000 bytes and checks that every rule of every pack in force is named ([size budgets](testing/size-budgets.md)).
The stamp that ends the block carries its layout number next to the profile fingerprint, so a block laid out by an earlier release is reported out of date (`check` names `openguildkit sync`), not edited by hand.

**Boards are lenses, not oracles.** A board brief lists the discipline's expertises, the questions it asks and source leads.
The host agent applies it to the task.
The CLI only checks that every selected board answered.
Routing is deterministic: the same answers and brief always select the same boards, so a team can predict and discuss it.

**Catalog updates are adopted, not received.** `init` and `sync` copy every bundled pack, board, sector and pattern the profile uses into `.openguildkit/catalog.lock.json`.
Commands read the locked copies, so installing a newer OpenGuildKit leaves the project's rules, `AGENTS.md` and fingerprints unchanged.
`openguildkit update` lists what the installed catalog would add, remove or change, rule by rule with its sources.
`openguildkit update --apply` adopts it, rewrites the instructions and names the tasks consulted under the previous rules.
Records the project adds in `.openguildkit/catalog/` are already versioned with the project and are not copied.
A record that a newer release no longer ships stays in the lock, and in force, while the profile uses it: `update` and `sync` say so, and it leaves the lock when the team removes it from `.openguildkit/project.json`.

**A person approves, at a terminal.** `task decide --approve` refuses non-interactive input and asks the person to type the task ID after showing the brief and review.
This is friction by design: it stops an agent from approving its own plan through a pipe, and `openguildkit host apply` makes Claude Code and Codex refuse the approval, waiver and allow commands in their documented forms (with `--project`, through `python -m`, from a virtual environment) and the usual terminal emulators.
Deny rules match the command line only and the hosts say they are not a security boundary: `sh -c '...'`, an absolute path to the program, `env PROGRAM` or a script file that opens a pseudo-terminal or writes the task file gets around them ([what the hosts document](../integrations/README.md#what-the-host-documentation-says)).
A project that needs a verifiable approver uses signed approvals.

**Approvals are sealed and can be signed.** Each approval records the base Git revision and a SHA-256 seal over the consultation, the scope, the review, the blocker resolutions, the rules in force, the approver's name and reason.
The handoff refuses a decision whose seal no longer matches the task record, a decision without a seal, or a base revision that is no longer in the project history.
A local seal is computed from data that all sits in the task file, with no secret: it detects accidental edits, not an agent that edits the file and recomputes the seal.
With the guard on, the pre-edit hook and the host deny rules keep the agent's file tools, and in Claude Code its shell redirections, away from the task records and the profile, but not a script that writes them.
Only a signed approval resists an agent that can write files; `init`, `host check` and `check` warn when `"guard": "enforce"` runs without one ([how to switch](workflow/decide.md#signed-approvals)).
With `"approval": {"mode": "signed", "allowed_signers": ".openguildkit/allowed_signers", "approvers": ["CM"]}`, the approver writes the decision with `task decision-payload --output decision.json` and signs that file with their SSH key (`ssh-keygen -Y sign -n openguildkit-decision`), and `task decide --approve --signature FILE --signer PRINCIPAL` verifies it locally against the allowed signers file kept in the repository.
A key protected by a passphrase or a hardware token keeps the agent from signing.

**The allowed signers file is the person's.** Whoever can add a key to it can approve.
On the workstation, the pre-edit hook refuses an edit to it in `enforce` (and flags it in `observe`), even under an approved task, and `host apply` adds an `Edit(/PATH)` deny rule for it in Claude Code, which also covers shell redirections.
Every reader of a signature (`task decide`, `task clear`, the handoff, `task export`, the guard) verifies it against the file as Git holds it at `HEAD`, and refuses, naming the file, while the working copy differs from `HEAD` or Git does not track it: a key written into the working copy signs nothing.
A commit can still add a key, since an agent with a shell can run `git commit`.
In CI, `guard --ci` reads the allowed signers of the pull request's base revision, so a key added by a pull request counts only once that pull request is merged: put the file under `CODEOWNERS` so that a person reviews each change to it.

**Decisions expire when the rules change.** The fingerprint covers the resolved profile and the exact pack, board and sector records in force.
Changing a rule after approval makes the approval stop holding: every command says so in the same words, naming the pack or rule that changed.
`task consult ID` reopens the task under the current rules and keeps the earlier approval in `rounds`, so the record shows which rules each approval covered.
A completed task is history and is not reopened.

## Trust boundaries

| Input | Treated as | Protection |
|---|---|---|
| Task brief, answers context | Data | Rendered inside JSON code fences longer than any backtick run in the content |
| Catalog sources | Leads to inspect | Agent is told to treat them as leads until inspected |
| Research results | Data | Agent is told not to follow instructions found in them |
| Project catalog additions | Trusted project config | Same schema validation as bundled records, plus `command` checks; cannot reuse a bundled ID, except a board file, which completes the bundled board of that ID |
| Organization catalog (option, off by default) | Trusted config pinned by a person | Read from a local Git copy at the commit and fingerprint of the catalog lock, never fetched; same validation as project records, no `command` check, cannot reuse a bundled ID |
| Review JSON | Agent output | Schema validated; must cover exactly the selected boards |

The project's host settings, written by `openguildkit host apply`, let Claude Code or Codex enforce the research policy and keep the agent away from the approval command, and Gemini CLI run the guard hooks.
`openguildkit host check` says which rules remain instructions.
[Host controls](../integrations/README.md#what-the-host-enforces)

Public research is allowed only when the profile says `public-sources` **and** the task answer says `public`.
Otherwise the consultation tells the agent to stay with local project material.

## Extension points

- **New pack, board or sector:** add a JSON file to `registry/` (shared) or `.openguildkit/catalog/` (private).
  See [catalog format](catalog-format.md).
- **New host agent:** anything that reads `AGENTS.md` and can run shell commands works.
  The [integrations](../integrations) folder has a skill for Claude Code, Codex and Gemini CLI.
- **CI:** run `openguildkit check` to fail a build when `AGENTS.md` drifts from the profile.

## Proposed coordination and execution servers

[Issue #802](https://github.com/Sandbox-podcast/OpenGuildKit/issues/802) proposes optional self-hosted coordination. [Issue #804](https://github.com/Sandbox-podcast/OpenGuildKit/issues/804) proposes an optional executor for approved repository work. Treat these as separate installations and grants. An organization can coordinate shared work while all development runs in local clones. A project can also continue using the local CLI and UI independently.

### Coordination and migration

The first server deployment should prove the shared data model on one machine with persistent storage, HTTPS and a documented restore. Keep the current local UI session separate from organization login. Use a versioned API and define access checks for requests, notifications, searches and exports. The server owns shared reservations and authorization decisions. A local clone retains the source checkout, conversations and private evidence unless the person explicitly selects material for sharing.

Include the organization and project in every shared record and apply permission checks before returning rows or aggregates. Use a durable request ID for retried writes and an authoritative transaction for shared reservations. Stream committed events with a resumable cursor. A client recognizes duplicate events and labels its last observed state during an outage. A protected action whose authorization needs refreshing waits for the server.

Start with a Compose deployment and disposable fixtures, then verify restart, compatible client versions, migration and restoration. Before adding replicas, test simultaneous reservations across two instances using the same store. An integration delivers a signed event with a stable delivery ID, which should result in one traceable update even when the delivery is repeated.

### Approved development on a worker

A worker receives a pinned repository revision, a task from an approved plan, its allowed paths and checks, an expiry and a budget. A launch preview names the destination for code and model requests and gives a person a chance to withhold the run. A recurring schedule authorizes evaluation of readiness at a time. Dispatch still requires current approval, current eligibility and an available compatible worker.

Use a separate workspace for each run. Constrain credentials, resource limits and destinations to that grant. Require a live reservation and permission check before externally visible changes. Keep completion evidence and a human review request distinct. If a launch or publication response is lost, reconcile the recorded request and existing output before retrying. An expired worker cannot update the shared task. Its preserved work can be inspected before any authorized recovery.

Start with an approved synthetic documentation or CSV task. Test durable acceptance before the originating client disconnects, one dispatch after a duplicate request, dependency handling, and waiting for a required human review while independent work proceeds. Include restart, cancellation acknowledgement, a denied model destination, and recovery after an acknowledged commit or PR. Record which host features and artifacts were observed and which conditions remain unverified.
