# Roadmap

For: anyone who decides whether to adopt OpenGuildKit or to contribute to it.

This page separates what exists from what is planned.
Open an issue to discuss or claim an item.

## Available

**Project setup**

- Questionnaire with detected components and versions, stack patterns by component, preview of the rules with their origin and scope, resolution of conflicting packs.
- Managed `AGENTS.md` block, catalog lock and explicit `openguildkit update`, host settings and hooks for Claude Code, Codex and Gemini CLI, board guard in the agent and in CI.
- Installable wheel with the agent skill, the board, market analyst and dependency watch subagents, and the web interface; the tests, the wheel and the web interface are checked in CI on Linux, macOS and Windows.
- Managed settings that an MDM deploys on every workstation (`openguildkit host managed`, [managed settings](managed-settings.md)), and an organization catalog pinned at a commit, off by default (`openguildkit org-catalog`, [organization catalog](catalog-format/organization-catalog.md)).

**Brains and consultation**

- Twenty-seven brains, one per discipline of a software publisher, each with specialists and what each verifies, evidence requests, challenges, decision criteria and a knowledge base of methods, packs and references.
- Adaptive questionnaire, routing tested on a corpus of French and English briefs, preview and adjustment of the brains, required reviews and delegation.
- One pass per brain (subagents or sequential), structured evidence, deliberation between brains, blockers cleared or waived, sealed and optionally signed approvals.
- A short lane for a change a person declares trivial, off by default ([short lane](workflow/short-lane.md)), and a freeze of the project during an incident, which a person lifts at a terminal (`openguildkit profile set freeze`, [incident response](workflow/incident-response.md)).
- Market dossiers and competitor watch, dependency alerts, ChaosFolk replays.

**Tooling**

- A tool registry of the company's tools and the MCP servers verified on each publisher's documentation, the tooling section of the setup, connection plans for Claude Code and Codex, and mocks: stand-in MCP servers with synthetic data, to rehearse a task without an account (`openguildkit tools`, [tools](tools.md)).

- Features: twenty purposes a team covers with a tool, each with a lead tool and three alternatives, turned on or off with who and why (`openguildkit features`, [features](tools.md#features)).

- A [local project MCP server](tools.md#read-an-openguildkit-project-through-mcp) for active rule references, recorded task status and check outcomes.

**Web interface**

- `openguildkit ui`: a local web interface on 127.0.0.1 over the same commands, which leaves every decision of a person to their terminal ([interface d'un projet réel](../web/docs/interface-projet.md)).
- The Arsenal (Fonctionnalités in the Pro style) shows the features as cards and asks who decides and why before it turns an option on or off.

**After the decision**

- Results and checks before a task is done, task list and follow-up links, decision export for pull requests.
- Documentation export for Documentalist and a share register, business deliverables (campaign brief, landing page, product one-pager, case study, architecture decision record, newsletter, social media plan, press release, webinar, pricing page, competitive battle card, release announcement, support article) and tagged campaign links, Storybook composition and extraction.
- An audit log of the guard's refusals and the people's approvals for a SIEM, off by default (`openguildkit audit`, [audit log](audit-log.md)), and an evidence dossier of a period for an auditor (`openguildkit evidence`, [evidence dossier](compliance.md#the-evidence-dossier)).

**Testing the product with teams**

- A field kit that prepares thirty simulated testers, plays the scripted part of three scenarios with several teams and collects their reports ([field tests](../examples/field-tests/README.md)); a host validation scenario replayed in CI and in Claude Code and Codex sessions ([host validation](../examples/host-validation/README.md)).

**Catalog**

- Rule packs, patterns, references with editions and links to the rules that apply them, regulation packs (GDPR, DORA, NIS2, AI Act, Cyber Resilience Act), a weekly link check, a verification date on every source and a weekly edition watch.
- Sectors that preselect their regulation patterns for the person to confirm or decline: financial services, insurance, healthcare, public sector, e-commerce, education, critical infrastructure, aerospace, automotive and software publishers, with EU packs.
  Aerospace carries EASA Part-IS and the process controls around DO-178C and DO-326A, automotive UN Regulations No 155 and No 156.
- A first national layer for France on top of the EU packs: health data hosting, RGAA accessibility, public sector security, cookies and trackers, and e-invoicing.
- Stack patterns with a detection of the manifest, among them Rust (`Cargo.toml`), Go (`go.mod`), C and C++ (`CMakeLists.txt`, `meson.build`), Kotlin servers on Ktor, Symfony, Svelte and SvelteKit, React Native and Expo, Flutter (`pubspec.yaml`), dbt, Apache Airflow, and Elixir with Phoenix (`mix.exs`), next to the web, mobile and cloud stacks.

## Next

- Finish the Codex validation of [#23](https://github.com/Sandbox-podcast/OpenGuildKit/issues/23): the reports of 28 November 2026 show a disagreement between five boards and, in a live session, the hooks and rules that `host apply` writes for Codex; the board entries were written by the main agent, so the disagreement with board passes given to subagents is still to show.
  What is left is in the [host validation scenario](../examples/host-validation/README.md#what-the-reports-show-for-issue-23).
- National packs for other countries than France, more sectors, and more stacks. #268 asks to rank them from the pilot.

## How items move up

An item moves to "Next" when someone volunteers to own it and a steward of the domain agrees with the scope (see [GOVERNANCE.md](../GOVERNANCE.md)).
Schema changes go through an RFC issue first.
Open issues track the work in progress.

## Proposed project views

These proposals share task identity and evidence. The CLI and web should read the same records. The project keeps working when a host or evidence source is unavailable. The first implementation should use a local CSV export fixture from [feature planning #788](https://github.com/Sandbox-podcast/OpenGuildKit/issues/788) and add a view only when its input records can explain every displayed value.

### Roadmap

[Issue #789](https://github.com/Sandbox-podcast/OpenGuildKit/issues/789) adds initiatives, features, versions and dated milestones. Use stable IDs for these records and refer to task IDs from features. A roadmap edit moves the relationship without recreating the task or changing its approval. A version totals the union of its task IDs. Show closed with reservations separately and keep the published version status independent of progress. Include undated work in a planning queue and make list and timeline views offer the same edit and filter controls at the keyboard.

### Plan and schedule

[Issue #790](https://github.com/Sandbox-podcast/OpenGuildKit/issues/790) uses the dependency graph and readiness from the existing workflow. Show dependency readiness separately from the permission to start under the approved plan. Calculate a dependency-only lower bound using the longest path through an acyclic graph. With durations A=1, B=3, C=2 and D=1, two available agents and no nonworking days, the fixture yields five days via A, B and D. If one agent is assigned to both B and C, flag the overlap and avoid presenting the lower bound as a delivery date. Missing estimates leave the graph readable and dates unavailable. Compare a draft schedule against the approved revision before saving changes.

### Agent activity

[Issue #792](https://github.com/Sandbox-podcast/OpenGuildKit/issues/792) distinguishes an assignment from an observed start. Retain the source, observation time and event ID for each activity record. Replaying the same event ID and payload leaves totals unchanged. The same ID with conflicting payloads is an inconsistency to report. Preserve the accepted observation and flag the conflict for review. Track observed progress separately from verification evidence. A disconnected host leaves the last observation visible and current activity unknown. Show measured usage at its recorded scope. Only estimate cost when the rate and currency are available. A task-level usage total cannot be apportioned to individual agents without individual observations.

### Project audit

[Issue #793](https://github.com/Sandbox-podcast/OpenGuildKit/issues/793) proposes a defensive summary of configured checks, project diagnostics and evidence. Record the scope, sources, revision and collection time. Distinguish missing, unreadable and stale evidence from a check failure. A passing test run alone yields no coverage percentage. Compare findings only across comparable scopes and sources. A vanished source marks a finding unverified until there is evidence of correction. Link a proposed corrective task to its finding and show the current verification on return. Keep evidence references and report limits in the export.

### Delivery indicators

[Issue #794](https://github.com/Sandbox-podcast/OpenGuildKit/issues/794) counts distinct tasks against the approved plan revision. An added task changes the denominator and shows which version introduced it. Derive throughput from completed tasks per period and median lead time from their opening and closing times. Each count links to its source tasks and carries its units, date and calculation. Forecasts show the observed period and assumptions or explain why the sample is insufficient. Risks link to their underlying blocker or alert. Give each chart a keyboard-accessible table.

### Acceptance fixture

Use one project with the CSV plan and another empty project. An empty scope shows that there are no tasks to count and does not display a delivery percentage. In the CSV fixture, A and B complete, C runs separately and D waits on B and C. Attach a shared task to two features, replay an agent event, make an audit report unavailable and add one task in an approved amendment. Check for one count per task, unchanged usage after replay, an unverified finding and a visible change from 2/4 to 2/5. Then move a feature to another version and verify that both version totals update. Browser journeys should cover keyboard access, revision comparison, filtered source links and publication status.
