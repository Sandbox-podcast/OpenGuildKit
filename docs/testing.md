# Testing

For: a developer who runs or adds tests.

The test suite uses `unittest` from the standard library and runs offline.
CI runs the standard suite on Linux, macOS and Windows with Python 3.11 and 3.15, four of the six combinations on a pull request (hosted macOS runners are scarce: [CONTRIBUTING.md](../CONTRIBUTING.md#open-a-pull-request) says what to do when one never comes).
A separate job runs the timed performance tests once per operating system on Python 3.15.
A published release is checked by `.github/workflows/release-check.yml`, not on each pull request: it installs the files attached to the release on Linux, macOS and Windows and upgrades a v0.16.1 project to it ([GOVERNANCE.md](../GOVERNANCE.md#releases), step 7).

```bash
python scripts/run_tests.py --jobs 4                          # everything, one process per test file, four at once
PYTHONPATH=src python -m unittest discover -s tests --durations 25   # everything in one process, slowest tests last
PYTHONPATH=src python -m unittest tests.test_robustness      # one kind
PYTHONPATH=src python -m unittest tests.e2e.test_concurrency.LockTests   # one class
```

`scripts/run_tests.py` runs each file `discover` finds as `python -m unittest tests.MODULE`, the largest files first, prints the whole output of a file that fails and exits 1 if any does; CI runs it with four processes, three on macOS (#451).
This page records no duration for it: read the step "Unit and end-to-end tests" of a CI run.

On Windows, set `PYTHONPATH` with `set PYTHONPATH=src` (cmd) or `$env:PYTHONPATH="src"` (PowerShell), or install the project with `python -m pip install -e .` and drop it.

## How the suite runs the CLI

`tests/support.py` runs the CLI for every test.
`run_cli` calls `main()` in the test process and returns the exit code and what the command printed, a few tens of milliseconds a command against some 350 ms for a new `python -m openguildkit` process; `CapturedCli` gives a test case `self.run_cli(...)` on its `self.root`, and `copy_initialized_project` sets up a project once per class and gives each test its own copy.
`tests/test_test_suite.py` fails when more than ten helpers of `tests/` run the CLI themselves instead.

A test starts a real process only when it needs one: the person typing at a pseudo-terminal (`CliTestCase.in_terminal`, which captures what the command shows), parallel writers and readers (`tests/e2e/test_concurrency.py`), a hash seed (`tests/test_determinism.py`, one process per seed), the stdio of a tool mock, the `openguildkit ui` server.
`CatalogTests` in `tests/e2e/test_cli_flow.py` keeps `subprocess_mode = True`, so the `python -m openguildkit` entry point stays tested end to end.
The example scripts of the field kit, the host rehearsal and the Documentalist replay run their commands through one `run()` function, which their tests replace with the in-process runner.

Child processes get `support.subprocess_environment()`: without `PYTHONDONTWRITEBYTECODE`, which made each of them compile the package again, and with `PYTHONPYCACHEPREFIX` in a temporary folder, so the bytecode stays out of the repository.

Git reads no configuration of the machine during the tests.
`tests/__init__.py` sets `GIT_CONFIG_GLOBAL` to the null device, `GIT_CONFIG_NOSYSTEM=1` and a test identity for the whole run, so a contributor's commit signing, hooks or name never reach a commit a test makes, and a test needs no `-c user.name=...` of its own.
`tests/test_test_suite.py` commits under a global configuration that signs with a key that does not exist.

## Kinds of tests

On 26 November 2026, the sixth audit measured 2 141 tests in 515 s in one process, under a load average of 7 to 9 (#451).
On 22 November 2026, on a laptop (Apple M1 Pro, macOS 26, Python 3.15.2) whose other applications kept the load average between 3.8 and 6.6: 1 218 tests in 279 s, 3 skipped (the time budgets); the one failure of that run, `test_a_component_path_with_spaces_works_in_the_check_shell`, needs a `python` command, which this laptop does not have.
On the same laptop and the same day, the suite took 636 s for 1 198 tests before #252, and 431 s for 1 202 tests after it.
A matrix job on GitHub Actions was not timed for this commit.
Each time below is the sum of its tests in an earlier run with `--durations 0` on the same laptop and the same day (1 205 tests in 283 s, before the last commits of #252's branch).

| Kind | Where | What it proves | Time |
| --- | --- | --- | --- |
| Setup and profile | `test_setup_questionnaire.py`, `test_setup_minor.py`, `test_proportionate_setup.py`, `test_sectors.py`, `test_first_run.py`, `test_detect_versions.py`, `test_detect_native.py`, `test_project_walk.py`, `test_project_checks.py`, `test_stack_patterns.py`, `test_patterns.py`, `test_components.py`, `test_profile_commands.py`, `test_monorepo_instructions.py`, `test_instruction_files.py`, `test_rule_plan.py`, `test_storage.py`, `test_clock.py`, `test_terminal.py`, `test_task_index.py`, `test_rule_decline.py` | `init` in a terminal and from answers, detection, sectors and norms a person confirms, the managed block of `AGENTS.md`, profile changes with who and why, atomic writes and the lock, the two clocks, the status index of the edit hook. | 15 s |
| Catalog and brains | `test_catalog_sources.py`, `test_error_codes_catalog.py`, `test_catalog_bundle.py`, `test_source_dates.py`, `test_catalog_format_doc.py`, `test_pack_rules.py`, `test_regulatory_packs.py`, `test_recorded_values.py`, `test_rule_checks.py`, `test_regulation_checks.py`, `test_machine_checks.py`, `test_brains.py`, `test_brain_knowledge.py`, `test_brain_selection.py`, `test_new_brains.py`, `test_lenses_and_methods.py`, `test_references.py`, `test_routing.py`, `test_coverage.py`, `test_pack_checks.py`, `test_chaosfolk.py`, `test_edition_watch.py`, `test_check_links.py`, `test_first_contribution.py`, `test_upgrades.py`, `test_org_catalog.py`, `test_org_policy.py`, `test_error_codes_org.py` | Every record and source of the bundled catalog, its one-file bundle for the wheel, the regulation packs, machine checks, each brain's lenses and knowledge, routing on a corpus of French and English briefs, the link check and the edition watch without network, a catalog that stops shipping a record. | 12 s |
| Tasks, reviews and decisions | `test_json_output.py`, `test_error_codes.py`, `test_error_codes_tasks.py`, `test_error_codes_results.py`, `test_error_codes_more.py`, `test_records.py`, `test_questions.py`, `test_relevance.py`, `test_pass_relevance.py`, `test_board_entries.py`, `test_deliberation.py`, `test_blockers.py`, `test_blocker_clearances.py`, `test_decision_brief.py`, `test_decision_text.py`, `test_decisions.py`, `test_decided_tasks.py`, `test_approval_lifecycle.py`, `test_task_abandon.py`, `test_brief_revision.py`, `test_rule_changes.py`, `test_results.py`, `test_closing_points.py`, `test_retro.py`, `test_chaosfolk_results.py`, `test_tasks_budget.py`, `test_task_intent.py`, `test_task_journeys.py`, `test_before_task_contract.py`, `test_tasks_domains.py`, `test_tasks_suggestions.py`, `test_task_list.py`, `test_task_weight.py`, `test_output_size.py`, `test_next_steps.py`, `test_clean_errors.py`, `test_sensitive.py`, `test_record_integrity.py`, `test_record_lifecycle.py`, `test_team_sharing.py`, `test_trace.py`, `test_git.py`, `test_projects.py`, `test_team_inventory.py`, `test_assumptions.py`, `test_environment_problems.py`, `test_owners.py` | The task from its questions to its closing: the rules that concern it, board entries and their evidence, deliberation, blockers, the decision brief, sealed and signed approvals (a departed approver included), rule changes, results, exported records as teammates and CI read them, clean errors, credentials and personal data in inputs, and what finding them costs: lines of 50 000 (credentials) and 200 000 characters (personal data) that make a regex backtrack pass in under 2 s, where a quadratic one took 10; the retrospective (`test_retro.py`, and `task retro` in `tests/e2e/test_task_retro.py`): each list with a case found and one absent, a finding counted from the minimum and not from one task fewer, a committee that brought nothing told from an exported record that cannot say it, each profile command it proposes accepted by the profile and run as written, no name of a person in what it prints, the project byte for byte unchanged with processes and connections refused, and the same bytes whatever the file order and hash seed. | 92 s |
| Guard and hosts | `test_guard.py`, `test_error_codes_guard.py`, `test_audit_log.py`, `test_managed_settings.py`, `test_hosts.py`, `test_host_research.py`, `test_hook_examples.py`, `test_written_host_controls.py`, `test_other_host.py`, `test_gemini_host.py`, `test_integrations.py`, `test_agent_instructions.py`, `test_host_scan.py`, `test_host_surfaces.py`, `test_dated_prompting.py`, `test_allow_list_scan.py`, `test_unhooked_hosts.py`, `test_sarif.py`, `test_sarif_commands.py` | `guard` in the edit hook and `guard --ci`, the settings, hooks and deny rules `host apply` writes, run as written through the shell, the installed skill and subagents; `host scan` on the instruction files and settings: each code with a case that must be found and one that must not, text a person writes every day (accents, no-break spaces, emoji) left alone, a line of a megabyte read in linear time, no credential in the output, and a project left unchanged with the network and process creation refused; the inventory of a trial repository with eight tools, two MCP servers and a permissive setting, the launches of `npx`, `uvx`, `pipx run`, `pnpm dlx` and `docker run` fixed or floating, the registry match, the agents.md claims with their source and day, the coverage of Claude Code and Codex compared with `host check`, and no secret of an environment, a header or an address in the output; the SARIF writer (`test_sarif.py`): the structure of its document checked without a schema library, the same bytes at every run whatever the order of the findings, stable fingerprints, no folder of the machine in the file; `check --format sarif` and `guard --ci --format sarif` (`test_sarif_commands.py`): each problem under its rule, file and level, the exit code and the standard error of the text form, and the refusal of `--format sarif` with `--json`; Gemini CLI (`test_gemini_host.py`): the hook input its documentation shows (and two composed from its field lists) refused in `enforce`, flagged in `observe` and let through under an approved task, the answers in its own format, the hook commands of `.gemini/settings.json` run through the shell, `host apply` idempotent and keeping the person's keys, `host check` and `host scan` before and after it, `GEMINI.md`, the examples of the README, and the other hosts unchanged; Cursor and GitHub Copilot (`test_unhooked_hosts.py`): the one line `host check` and `host scan` print when their files are present, with the hook pages and the day they were read, the exit code unchanged, no such rule without their files or in a task consultation, and both pages of documentation citing what was read; the advice on instructions written for older models (`test_dated_prompting.py`): each code with English and French lines that must be advised and lines that must not, code, front matter and the managed block left unread, a line of a megabyte in linear time, and a shouting project whose findings, exit code, `--strict` and SARIF are those of a clean one. | 35 s |
| After the decision | `test_delivered_review.py`, `test_task_dependencies.py`, `test_evidence_fingerprints.py`, `test_before_delivered_review.py`, `tests/fixtures/upgrade/before-delivered-review.json` | The boards' review of the delivered diff (#431), in a project in Git: refused before a revision is recorded and after the closing; the overview with one command per board; a board's brief with the diff limited to the files of the change, what the decision asked and the lens, cut with the `git diff` command that prints the rest; new files left out of Git named; a findings file refused with every problem at once, a `defer` on a line the change added refused; a blocking finding counted, kept open at the closing and exported; a review of an earlier revision kept open; a task without review closed and exported as before. Dependencies between tasks (#432): `task new --after` records them and says their status, refuses an unknown ID, the task itself and a cycle through a task deleted and created again; `task list` shows what each task waits for, `--json` gives `waiting_for`, `--ready` leaves out the tasks held back and the closed ones, a done dependency holds nothing back and a deleted one still does; the handoff says first what to deliver before; a task without `--after` is written and listed as before. Evidence fingerprints (#433): a file, a folder (its list of files) and a link; each state of an evidence; a changed evidence named by `task blockers` and `task list` until it is restored, kept open at the closing and exported with its state, while `guard --ci` stays silent; a file changed then restored leaves the closing as it was; a link never an open point; the fingerprint in the payload a person signs, and absent from an old clearance's payload; a named evidence of `task result` changed afterwards. A project written by the code of commit afb2d7f (a task closed after its blockers were cleared, its exported record, an approved task, a draft) prints what it printed then (but for `task blockers`, which says that its clearances have no fingerprint), and its record is exported again byte for byte. | 20 s |
| Short lane | `test_short_lane.py`, `tests/e2e/test_short_lane.py` | The short lane (#422): what a glob matches, what the lane never covers (rules, dependencies, the profile, agent instructions) and the board a path calls for; the lane off by default and turned on only by a person at a terminal, stricter without one; a task that declares its lane and paths, is refused outside them, takes the lane's answers and one board, keeps its blockers, its sealed approval (the lane and the paths are in the seal) and its export; the edit hook in `enforce` and `observe` on and off the paths, beside a task of the full path, and after the lane was narrowed or turned off; `task verify` and `task complete` on a file outside the paths, committed or not; `guard --ci` on a record whose files leave its paths, on a change that widens the lane it is judged by or turns it on for itself (the base revision's `light_paths` decide), and on a record of the full path as before; the size of the words the lane adds; two processes in other folders, with other hash seeds, get the same consultation, pass, decision brief, handoff, list and shown record, in any order of the paths; the page `docs/workflow.md` lists every file the code never covers; a project written by the code before the lane, whose commands print what they printed and whose approvals the lane voids none of; and, at a pseudo-terminal on a trial project with Git, one task from `task new --lane light` to `done`, its record and the CI check of it. | 20 s |
| Requester and approver | `test_requester.py` | RFC #445, off by default: `task new --requested-by` recorded in the task, the decision brief, the seal and the export, and a task without it sealed and exported with the fields of before; the option turned on and off only by a person at a terminal, never by the web page, outside the approval fingerprint and voiding no approval, left out of `profile export`; with it on, `task new` without a requester refused, an approval or a payload by the requester refused whatever the case and the spaces, by the signer's principal in a signed project, and for a task opened before the option; alert tasks named after the watch; `guard --ci` with the option at the base revision on a record approved by another person, by its requester after the change turned the option off, without a requester, and with a forged requester, and with the option off at the base; the size of the new messages; and a project written by an earlier release whose records name no requester, whose seals hold and whose export is written again byte for byte with the option off and on. | 10 s |
| Incident response and roles | `test_incident.py`, `test_roles.py` | #481, off by default: `profile set freeze on` stops the edit hook (even under an approved task) and `guard --ci` except for the change that lifts it, `max-approval-age` ends the cover of an old approval, a person lifts or loosens either at a terminal, and records written before them read as before. Roles by board (#475), off by default: a blocker is cleared, waived and a task approved only by the role of the board that raised it (local names, signed principals), `guard --ci` reads the roles of the base revision. | 5 s |
| Compliance evidence | `test_controls.py`, `test_evidence.py` | The registry of controls (#482): a clause is entered only with its source and the day it was read, each command, file and line a control cites is looked up in the code, and `docs/compliance.md` is the page its tables generate. `evidence export` writes a dossier with one line per exported decision and the state of its seal and signature, `evidence verify` exits 1 when a file changed, and nothing else in the project is written. | 8 s |
| Project MCP | `test_project_mcp.py` | A stdio client compares rule, task and check metadata with the CLI; the filtered task context returns the same four projections in one call after one task read, rejects unknown or duplicate sections and paths outside the selected project, returns only requested sections, stays read-only and keeps local details private, including when a profile or catalog file is linked outside `.openguildkit`. | 3 s |
| Tools and MCP mocks | `test_tools.py`, `test_error_codes_tools.py`, `test_tool_registry.py`, `test_tool_instructions.py`, `test_tool_rules.py`, `test_registry_pins.py`, `test_features.py`, `tests/e2e/test_tool_mocks.py` | The tool registry, the features and their options, the instructions file each live server needs, its acceptance at a terminal and the host rules of the tools it forbids, the connection plans for each host, and the mocks: an MCP client talks to each over stdio (handshake revisions, every tool), a project connects them, and the bundled demo plays an agent against them. | 7 s |
| Storybook | `test_storybook.py`, `test_storybook_extract.py` | Composition, imports, and local extraction without npm or network. | 2 s |
| Market and alerts | `test_market.py`, `test_alerts.py`, `test_alert_resolution.py`, `test_dependency_watch.py` | Market dossiers, their checks and watch; the alert register from scanner reports, reviews and resolutions; the scheduled dependency watch, its read-only scan and its pull request under the guard. | 8 s |
| Deliverables and documentation | `test_deliverables.py`, `test_publishing.py`, `test_portal_verification.py`, `test_doc_links.py`, `test_workflow_pages.py`, `test_exit_codes.py`, `test_profile_reference.py`, `test_doc_pages.py`, `test_settings_access.py`, `test_existing_harness.py`, `test_demo_script.py`, `tests/e2e/test_campaign_links.py` | Business deliverables, campaign links, the Documentalist export (the example replayed to its committed site), the share register and its comparison with a local stand-in for Documentalist's reader settings; the https address a message gives for a documentation page, and the heading it names; each exit code `docs/exit-codes.md` lists, replayed; the 28 fields of the profile in `docs/profile-reference.md` and `docs/project.schema.json`, with a small validator of the schema's keywords; the pages written for a reader (reader line, links, commands, troubleshooting messages, host coverage, support versions, threat model); each promise of `docs/existing-harness.md`: the parts that need no profile run without one and write what the page says, and `init`, `host apply` and `integrations` keep the instruction files, settings, hooks and subagents a team wrote. | 22 s |
| Web interface | `test_webui.py`, `test_error_codes_web.py`, `test_sample_project.py`; in `web/`: `npm test`, `npm run e2e`, `npm run e2e:project` | `test_webui.py`: the local server (host, origin, token, the acts left to a terminal, paths, uploads, concurrency, compression), on Linux, macOS and Windows with the rest of the suite. `test_sample_project.py`: `web/scripts/sample-project.py` prints its usage for `--help` and builds nothing for an argument that starts with a dash. `npm test` (Vitest): the demo's domain rules, the real mode's client and labels, the packaging script; Linux in CI. `npm run e2e` (Playwright, Chrome): the demo's journeys. `npm run e2e:project`: one journey per action of `openguildkit ui` on fresh sample projects, and two sweeps of every route with axe-core (desktop RPG, mobile Pro); both on Linux in CI (`web-e2e`). | 6 s (Python only) |
| End to end | `tests/e2e/test_cli_flow.py`, `test_admin_guide.py`, `test_board_passes.py`, `test_catalog_lock.py`, `test_export_ci.py`, `test_host_rehearsal.py`, `test_try_the_demo.py` | The CLI on a temporary project, from `init` to the handoff, with the request status example as fixture; the administration guide replayed on two Git repositories; the tour of `docs/try-the-demo.md` replayed on the demo portal, with each answer it quotes checked; `CatalogTests` through `python -m openguildkit`, the approval through a pseudo-terminal. | 31 s |
| Every command | `tests/test_error_forms.py`, `tests/e2e/test_more_commands.py`, `tests/e2e/test_task_retro.py`, `tests/test_cli_coverage.py`, `tests/test_cli_surface.py`, `tests/test_cli_errors.py`, `tests/test_completion_cli.py` | `task deliberate`, `respond`, `blockers`, `clear`, `waive`, `task retro`, `storybook compose` and `deliverable list` through the CLI. The coverage test walks the `argparse` tree and fails when a command, a group's action or a mode its positional argument selects (`market resume`, `host apply`, `docs share verify`) has no test that invokes it. `test_error_forms.py` holds the forms of errors and warnings: a missing file in words, one form for an unknown identifier, a warning on the error stream. `tests/test_cli_surface.py` reads the parser: every command has a description, no help page passes 80 columns, `--project` is accepted after the command. `tests/test_cli_errors.py` runs an error with and without `OPENGUILDKIT_DEBUG=1`: with it, the Python traceback comes on standard error before the one-line message of the CLI, of the edit hook or of a missing file named in words with its option; without it the output is the one of before, byte for byte. To find where an error comes from, run the command again with `OPENGUILDKIT_DEBUG=1` in front of it. `tests/test_completion_cli.py` has bash and zsh read the scripts of `openguildkit completion`, runs the bash function on typed words, and fails when `docs/cli.md`, which `python scripts/cli_reference.py` writes from the parser, is out of date. | 11 s |
| Output budget | `tests/test_command_output_budget.py` (the task path: `test_output_size.py`, `test_task_weight.py`) | Every command prints at most 10 000 bytes on an example project, or at most the ceiling of its listed exception; a command without an example, or without a reason for none, fails. See [Output budget](testing/output-budget.md). | 7 s (alone, 25 November 2026) |
| Concurrency | `tests/e2e/test_concurrency.py` | Real processes on one project: six `task pass` at once all succeed; parallel `task new`, `pass` and `submit` lose nothing; a duplicate task ID is refused once without overwrite; readers running during writes always see whole records; a writer waits for the lock, gives up after `OPENGUILDKIT_LOCK_TIMEOUT` with the usual message, and read commands never wait. Two clones each approve and export a task, then merge without conflict. | 13 s |
| Harness onboarding | `tests/test_onboarding.py`, `tests/test_onboarding_record.py`, `tests/e2e/test_onboarding.py`, `tests/e2e/test_onboarding_replay.py`, `tests/e2e/test_onboarding_observations.py`, `web/tests/project/journeys.test.ts`, `web/tests/project/views/setup.test.tsx`, `web/tests/project/views/launch.test.tsx`, `web/tests/project/views/first-steps.test.tsx`, `web/tests/e2e/project.spec.ts` | A draft resumes across processes and browser reloads, changed files invalidate the preview, and an interrupted deployment finishes or is abandoned before any write. A plan that weakens a protection needs a terminal. The page and the CLI find the same steps and blocks on the reference drafts of `tests/fixtures/onboarding/journeys.json`. Each host gets the same profile and files from browser and agent answers. The profile record follows every profile change; the launch page, dashboard and fleet view show the profile in force and time to first check. The Stripe journey needs no mouse. | Targeted |
| Determinism | `tests/test_determinism.py` | Two fresh projects in different folders, each played in a process with its own `PYTHONHASHSEED`, get byte-identical `AGENTS.md`, `CLAUDE.md`, profile, catalog lock, `catalog --json`, `recommend --json`, `preview --json`, routing, consultation, board pass, decision brief, deliberation request and `check --format sarif`. Only the random consultation ID is replaced before comparing. | 4 s |
| Robustness | `tests/test_robustness.py` | Seeded random and hostile values (wrong types, random Unicode, control characters, 200 000-character strings, 100 000 levels of nesting, removed keys) at each key of setup answers, task answers, reviews, board entries, deliberations, results, the profile, a task record and hook input. No traceback, errors start with `OpenGuildKit:` or, when they carry a code, `OpenGuildKit [OGK-AREA-NNN]:`, task records still load. These tests do not time anything: the cost of long lines is in `test_sensitive.py`. A small model-based test runs 120 random valid and invalid `task` commands and checks every record against a model of the statuses. | 21 s |
| Historical properties | `tests/test_historical_properties.py` | [Generated fixtures](testing/measured-improvements.md#historical-properties). | <1 s |
| Performance | `tests/test_performance.py`, `tests/test_catalog_load.py` | [Benchmarks, budgets and flags](testing/performance.md). | 2 s without timings |
| Upgrade | `tests/test_upgrade.py`, `tests/fixtures/upgrade/` | Projects written by v0.1.0 and v0.16.1 themselves (profile, instructions, ignore file, project lock, draft and approved tasks) pass `check`, `update`, `update --apply`, list and show their tasks, and continue a draft through consultation. | 1 s |
| Field kit | `tests/e2e/test_field_kit.py`, `examples/field-tests/` | The campaign file has its thirty testers and every brief is complete; the kit prepares every tester's folder and the teammates' shared repository; two teams that play the scripted part of each of the three scenarios get identical results; a missing report, unusable findings or a difference between teams is named and fails the collection; the person's stand-in approves at a pseudo-terminal. | 10 s |
| The repository itself | `test_architecture.py`, `test_dead_code.py`, `test_python_floor.py`, `test_release.py`, `test_release_artifacts.py`, `test_workflows.py`, `test_release_jobs.py`, `test_ci_jobs.py`, `test_install_script.py`, `test_entry_pages.py`, `test_personal_data_doc.py`, `test_product_docs.py`, `test_test_suite.py`, `test_doc_promises.py`, `test_doc_examples.py`, `test_agent_native.py`, `test_blame_ignore.py`, `test_repo_map.py`, `test_agent_cost.py`, `test_lint_ratchet.py` | Module and function sizes, no dead code, Python 3.11 syntax, one version everywhere and the wheel as CI builds it, pinned workflow actions, the one-line installers run against a fake release in a local folder (with fake pipx and uv; `install.ps1` only where `pwsh` is installed), a time limit on every job of the workflows and shipped templates, a label for every tracked file outside the root, the jobs CI puts on macOS and how its gate names a job no runner picked up and counts a skipped one as passed, then in `test_ci_jobs.py` the files each CI job reads (its path filter, run in temporary Git repositories), the matrix of a pull request, the log of a test job, the version files, the coverage workflow, the Dependabot configuration and the sample servers of the web journeys, READMEs and pages that follow the code (every module in [architecture](architecture.md), every test file in this table), one way to run the CLI in tests, boundaries the pages promise (the last day of a share, the observed finding high confidence needs, the 180 days of a market observation), and examples of the pages run as written (each `openguildkit references` search finds something; `tools scenario` after `tools apply --mock`), and the root `AGENTS.md`, under 4 KB, whose paths and commands exist, with each of the [conventions for agents](agents/conventions.md) giving its rule, reason, check and issue; the lint ratchet (see [Lint and types](#lint-and-types)): ruff and mypy counted per rule against a committed baseline, a count above it refused, a baseline that only goes down, and the pins CI installs; `.git-blame-ignore-revs` holds full SHAs, each under its reason, and GOVERNANCE.md says how a pull request of several issues merges. | 9 s |

The Node coordinator in `integrations/ci` has its own suite: `cd integrations/ci && npm test`.
`tests/e2e/test_export_ci.py` runs the Python side of the cases it shares with that suite.

## Lint and types

`ruff` (lint) and `mypy` (types) read their settings from `pyproject.toml`, at the versions pinned in its `[tool.lint_ratchet]` table (#501).
The code did not pass them when they were added: on 27 November 2026, ruff 0.17.6 found 417 findings in `src`, `tests`, `scripts`, `examples` and `.github/scripts`, and mypy 2.4.1 found 320 errors in 46 of the 65 modules of `src/openguildkit`.
`python scripts/lint_ratchet.py` counts them per rule and per tool and compares each count with `scripts/lint-baseline.json`.
A count above its baseline fails, and so does a rule the file does not list; a count below passes and says so.
`python scripts/lint_ratchet.py --update` writes the lower counts, refuses to write when one is higher, and creates the file when there is none.
Raising a count is a hand edit of the file, which a review sees.
A module of `src/openguildkit/` that `mypy_excluded` in `pyproject.toml` does not list must have no mypy error, so a new module is born clean; take a module off the list when its errors are fixed.
The `lint` job of `ci.yml` installs the two pinned tools and runs the script, and `contribution-checks` waits for it.
To run it by hand, `python -m pip install ruff==0.17.6 mypy==2.4.1`, or have `uvx` on the path.
To find a new finding among the old ones, run the tool on the files you changed: `ruff check FILE` or `mypy`.
`ruff format` is not part of it: `ruff format --check src scripts` would reformat 65 of their 72 files at the line length of `pyproject.toml`, so it is left to a pull request of its own.

## Size budgets

Now in [Size budgets](testing/size-budgets.md).

## Output budget

Now in [Output budget](testing/output-budget.md).

## Robustness: seeds and known crashes

The robustness tests use a fixed seed, so a failure names the seed, the command and the mutated key, and reproduces.
To explore, set another seed:

```bash
OPENGUILDKIT_FUZZ_SEED=7 PYTHONPATH=src python -m unittest tests.test_robustness
```

Every crash fails the run: none is tolerated.
A task record edited by hand is checked once when it is loaded, field by field, and a damaged one is reported as `Task record ID is damaged: FIELD ...` instead of crashing a later command.
The suite passes with the default seed and with seeds 1, 2 and 3 (`OPENGUILDKIT_FUZZ_SEED=N`).

## Performance numbers

Now in [Performance numbers](testing/performance.md).

## Field campaigns

The tests above check what the code does.
A field campaign checks what a team lives through: thirty autonomous agents each play a team that adopts OpenGuildKit with the documentation as their only help, on mocks, and report where they got stuck.
The kit, the thirty testers, the three scenarios played by several teams and each campaign's dated report are in [`examples/field-tests/`](../examples/field-tests/README.md).
The first campaign, on 21 November 2026, produced 341 findings grouped into 97 problems and the issues #149 to #180; its report is [`examples/field-tests/reports/2026-11-21.md`](../examples/field-tests/reports/2026-11-21.md).

A campaign is run by a person with an agent host, not by CI.
What CI runs is the part that needs no agent: `python examples/field-tests/field.py cohorts --out DIR` plays the scripted part of each scenario in several folders and fails when two of them differ.

## Rehearse the person's acts

Approving, waiving and clearing a blocker need a person at a terminal, so an agent cannot do them.
The tests drive them through a pseudo-terminal, on Linux and macOS:

- `python -m unittest tests.e2e.test_more_commands.WaiverCommandTests` repeats the waiver flow in a temporary project: an unauthorized person and a wrong confirmation are refused, then a valid waiver is recorded.
  A waiver needs a policy in the profile, `"waivers": {"allowed_by": ["CM"], "max_days": 30}`, and `task waive` needs `--by` (a name in `allowed_by`), `--reason`, `--scope` (what the waiver covers) and `--until` (YYYY-MM-DD, at most `max_days` ahead).
- `python -m unittest tests.e2e.test_more_commands.BlockerCommandTests` repeats clearing: refused without a terminal, cancelled by a wrong confirmation, recorded with the person's name, and a second clearing refused; in a project with signed approvals, the clearance is signed with a synthetic key.
- `python examples/host-validation/rehearse.py --project FOLDER` replays a whole task, the person's steps included.
- `python examples/host-validation/evaluate.py replay --repeat 3` measures two synthetic deliveries. The [evaluation protocol](../examples/host-validation/protocol.md) specifies how to compare live batches.

In a test written with `unittest`, patch `sys.stdin.isatty` to return true and `builtins.input` to return the typed task ID, as `tests/test_decision_brief.py` does.

## A fast check of what changed

`python scripts/check_fast.py` (optional `--base REF`, default `origin/main`) runs the tests that [docs/agents/map.json](agents/map.json) attaches to files changed since that revision, including the working tree.
A changed test runs itself.
A module of the package takes its tests; any other file or folder takes the tests and commands of its `paths` entry in the map, the longest folder first: the catalog under `src/openguildkit/registry/` runs its tests and validates the catalog, `web/` runs `npm run typecheck` and `npm test`, `integrations/ci/` runs the Node suite.
A changed file with no attached test is named and the command exits non-zero.
It first says how many test files it runs, then runs each in its own process, several at once (`scripts/run_tests.py`): the test named after a changed module first, then the tests that name it.
The first failure stops the run and is printed first.
After 30 seconds (`--budget`) nothing more starts and the files left are named on standard error; `--all` runs them all (#456).
`--plan PATH` or `--plan "task new"` prints the role, entry points and tests of a module, or the function of a command, and runs nothing.
A base that does not exist gives one line that names `--base`.
`OPENGUILDKIT_PERF=1 python -m unittest tests.test_agent_native.CheckFastTests` times a one-line change of the module with the most tests.
This does not replace the whole suite.

`python scripts/build_map.py` writes the map from the code and the tests (#502): the tests that import each module, the tests that name each fixture, and the `commands` section, one entry per terminal command with its function and line; each role comes from the first paragraph of the module's docstring and the table of [architecture](architecture.md#modules) is written from it; the documentation page and `paths` entries stay written by hand.
`--check` names each entry that differs from the committed file and exits 1; `tests/test_agent_native.py` fails the same way.

## What a local transcript cost

`python scripts/agent_cost.py TRANSCRIPT.jsonl` reads one Claude Code transcript on disk and prints totals only: input, cache and output tokens, turns, subagents, command wait, lines skipped, and a cost from the rates named in the script.
It prints no prompt and no tool result.
`python scripts/agent_cost.py SESSION_FOLDER` adds the files of `subagents/*.jsonl` to the main transcript and prints one line per file; `subagents` is the number of those files.
`--json` prints the whole report.
A message is counted once however many lines it fills.
Each model has its rate in `RATES`, and a model without one is named as `unpriced_model` and left out of the cost.
The wait is the time between a tool call and its result.
It does not measure a live session and it sends nothing.
`--task .openguildkit/tasks/ID.json` adds the four measures of that task: its cost once closed, the passes redone, the `insufficient-evidence` verdicts and the person's messages beyond their own acts; [measure a change of what the agent reads](testing/agent-measures.md) compares two commits with them (#599).

## Code coverage

`.github/workflows/coverage.yml` runs the whole suite under `coverage` (branches, and the processes the tests start), combines the measures and writes the percentage of each module of `src/openguildkit` in the summary of the run.
It fails when the package falls under 92 %, `guard.py` under 93 % or `hosts.py` under 95 %: one point under a measure of the whole suite on 28 November 2026, on macOS with Python 3.15.2 (93.3 %, 93.9 % and 96.1 %, branches included; #472).
Two tests failed under `coverage` in that run and pass without it: `TraceTests.test_importing_the_cli_does_not_load_the_traceback_module` of `tests/test_cli_errors.py` (`coverage` loads `traceback`) and `CheckCommandTests.test_a_check_command_that_could_not_run_in_three_tasks_comes_with_the_command_to_remove_it` of `tests/e2e/test_task_retro.py`; until they are fixed, the step that runs the tests fails before the report.
It runs on request only (Actions, Run workflow); making it a check of every pull request is a decision for the maintainers.
Do not confuse it with `scripts/coverage.py` and `docs/coverage.md`: they measure what the catalog covers (rules, sources, sectors), not which lines of the code a test runs.
The settings are in `[tool.coverage.run]` of `pyproject.toml`; the data goes to `build/coverage/`, which Git ignores.

## Not covered

- Windows behaviour is covered by CI only: the lock on Windows (`msvcrt.locking`) has not been run by hand, and the approval, waiver and authorization prompts are tested through a pseudo-terminal on Linux and macOS only.
- The concurrency tests run on one machine.
  A project on a network file system, where file locks may not hold, is not tested.
- No test runs an agent host (Claude Code, Codex, Gemini CLI) for real; host settings and hooks are tested through the files they read and the input they send.
- The robustness tests do not cover `.claude/settings.json`, `.codex/hooks.json`, market dossiers or the share register, whose known crashes are listed in #99.
- Performance is measured with up to 500 tasks and 200 packages, not with a project's full history over years.
- The output budget measures one example per form of a command: another option, or a project much larger than the example, can print more.
- Upgrade fixtures cover the first and the last release before the catalog lock; releases in between are not kept.

## Compare recorded skill evaluations

Write a scenario file that maps stable names to explicit checks, such as
`{"calculate":"total equals 12","format":"header is present"}`.
Each run records a distinct `variant`, the same non-empty `context` object (fixtures, host and setup held fixed)
and `trials` with `scenario`, `check`, `verdict` (`pass`, `fail` or `null`),
`interventions` and `seconds`. Leave unavailable measurements null.

```sh
python scripts/compare_skill_evaluations.py scenarios.json baseline.json candidate.json
```

The report exposes missing scenarios and changed checks alongside the verified rate and denominators
for each variant. Keep one variable under test. The comparator does not run agents or send traces.
`tests/test_skill_evaluations.py` covers the two synthetic scenarios.
