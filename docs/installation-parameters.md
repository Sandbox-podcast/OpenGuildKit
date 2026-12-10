# Installation parameters audit

For: maintainers and designers of the setup paths, who decide what setup asks, what it deduces and what it leaves for later.

This page answers issue [#662](https://github.com/Sandbox-podcast/OpenGuildKit/issues/662).
It lists every parameter of the installation that pull request [#655](https://github.com/Sandbox-podcast/OpenGuildKit/pull/655) shipped: where it is set, what it does, what it weighs, and when a person should meet it.
It ends with a decision on where defaults, validation, display conditions, help and triggers live, and with the backlog of the lots of [#660](https://github.com/Sandbox-podcast/OpenGuildKit/issues/660):
[#663](https://github.com/Sandbox-podcast/OpenGuildKit/issues/663) for the express and personalised paths,
[#664](https://github.com/Sandbox-podcast/OpenGuildKit/issues/664) for the first useful action,
[#665](https://github.com/Sandbox-podcast/OpenGuildKit/issues/665) for the settings after setup,
[#666](https://github.com/Sandbox-podcast/OpenGuildKit/issues/666) for the settings proposed when they are needed,
and [#667](https://github.com/Sandbox-podcast/OpenGuildKit/issues/667) for the replays and the time to first use.

The page describes the setup code at commit `d08ce407`; the replays ran at `1cdf7481`, whose setup code is the same.
A proposal here changes nothing until one of those lots implements it.

## Findings

- The installation has 38 parameters in ten layers. Terminal `init` asks 17 questions. Express asks four questions, five when the project holds personal data, plus one step per regulation the answers bring, before its review. Ten protections of the profile are never asked at setup: `profile` commands set them afterwards.
- `init --answers` writes a profile that lowers protections without the confirmation at a terminal that `onboarding --apply` and the settings page require, and without an entry in the profile's history. A replay wrote the guard off, public research, a single board and the `agent-workflow` pack alone (S1).
- Express keeps no project check, even when the repository shows its test commands: `task verify` then runs nothing (F1).
- The host question keeps `other` as its default even when the repository holds a known host's files: the page only marks the detected host. A person who keeps the default gets no hook, while the express summary says the agent is warned (F2, U4).
- The organization's minimums are read by `check`, `guard --ci` and the `profile` commands, never during setup: a plan can be approved, then fall under them (S2).
- Defaults, conditions and groupings are written in Python and again in three web files. The [decision](#architecture-decision) makes one Python spec of the parameters their only source, published by `init --questions` and `onboarding --questions --json`.

## Method

### Sources

- Setup: `src/openguildkit/project_setup.py` (questions, defaults, completion of the answers), `setup_plan.py` (facts and the weakening of a plan), `onboarding_draft.py` and `onboarding_cli.py` (draft, steps, preview, apply, connect, verify), `onboarding_hosts.py` (human actions), `init_cli.py`.
- Changes after setup: `profile_cli.py`, `profile_edits.py`, `profile_changes.py` (the weakening comparison), `project_rules.py` (the fields that leave an approval standing), `webui.py` (the page's save).
- Machine and organization: `workstation.py`, `org_policy.py`, `hosts.py`.
- Web: `web/src/project/onboarding/` (journey, copy, express summary, fields, review) and `web/src/project/views/Blueprint.tsx` (settings).
- Documentation: `docs/project.schema.json`, the [profile reference](profile-reference.md), [onboarding](onboarding.md), the [admin guide](admin-guide.md), the [audit log](audit-log.md), the [organization catalog](catalog-format/organization-catalog.md), and the template `integrations/github/openguildkit-guard.yml`.

### Replays

The CLI ran from the checkout, in temporary repositories, on Windows.

1. Express in a repository with `.claude/` and a `package.json` (React, scripts `test` and `lint`). Steps: name, sector, personal data (yes), decisions about people, the `gdpr-personal-data` regulation, host, review. The preview planned 31 rules, 2 patterns, 1 regulation, 5 packs, 4 controls, 3 human actions, 22 files and no check, while the checks question of the same draft proposed `npm test` and `npm run lint`.
2. Express in an empty repository. Steps: name, sector, personal data (no), host (`other`), review. The plan: 9 rules, the packs `agent-workflow` and `secure-sdlc`, no pattern, no check, no hook.
3. `init --answers` without a terminal, with `{"personal_data": "no", "guard": "off", "research": "public-sources", "boards": ["design"], "packs": [], "replace_default_packs": true}`. Exit 0: 4 rules, guard off, public research, one board, the `agent-workflow` pack alone.
4. `init --answers` with a short lane on `src/**` and waivers allowed for 366 days. Exit 0: both written, no entry in the history. The same plan through `onboarding --apply` or the page is held for a person at a terminal.

### States and scales

- Operational: a setup path or a command sets it, validation checks it, and the code it governs reads it.
- Partial: it works, but one path drops the value or sets it without the checks the other paths make, or after setup only the page's raw editor changes it.
- Documented: a page describes it and a person sets it by hand.

An answers file can set any valid profile field (checked for the short lane and the waivers), and `init` compares the result with no safer plan.
That gap (S1) concerns every protection: the rows do not repeat it.

The column "Use (est.)" says how a setting is used and how often it is set or changed.
Its values come from the code paths and the replays, not from measurements: each one is an estimate that #667 validates.

Importance says how much of the harness's value depends on the setting.
Criticality says what a wrong value can break or expose: high for a law, a protection or a merge control, medium for the rules the agent gets, low for comfort.
Effort is low when the person confirms a proposal, medium when the choice needs knowledge of the project, and high when it needs another person, a legal opinion, keys or paths.

Reversibility uses these words:

- free: any path changes it, the page included;
- command: a `profile` command changes it and records the author and the reason;
- terminal: the protective direction is free, the other one is typed by a person at a terminal;
- raw editor: after setup, only the page's raw editor changes it;
- administrator: it is set outside the project.

"Voids approvals" means the change alters what an approval rests on (`project_rules.profile_fingerprint`): open tasks are consulted again.
The fields of `APPROVAL_NEUTRAL_FIELDS` leave approvals standing.

## Configuration layers

| Layer | Where it lives | Who sets it | How | Read by |
|---|---|---|---|---|
| Installer | A pipx or uv environment | Developer or administrator | `install.sh` with `--version X.Y.Z`, `install.ps1 -Version` ([install](install.md)) | The shell |
| Workstation policy | `/etc/openguildkit/config.json`, `%ProgramData%\OpenGuildKit\config.json`, `/Library/Application Support/OpenGuildKit/config.json` | Administrator | By hand or by MDM: `audit_log`, `no_profile` | The hooks and the audit log |
| Managed host settings | The host's managed settings | Administrator | `host managed --host HOST --os OS`, deployed by MDM | The agent host |
| Organization catalog and policy | A copy of the organization's catalog, pinned in `catalog.lock.json`; its `policy.json` | Security or platform team | `org-catalog` (`show`, `set`, `accept`, `policy`, `off`), `OPENGUILDKIT_ORG_CATALOG_<NAME>`, the root options `--policy-repo` and `--policy-commit`, `ci-check` | `check`, `guard --ci`, `profile`, `org-catalog`; not the setup |
| Project profile | `.openguildkit/project.json` | The team | Setup, `profile` commands, the settings page | Every command |
| Onboarding draft | `.openguildkit/work/onboarding.json` | The person setting up | The setup page, `onboarding --answer` | `onboarding` preview, apply, connect and verify |
| Host settings and skill | `.claude/settings.json`, `.codex/hooks.json` with the Codex rules and config, `.gemini/settings.json`, the skill folders | Developer | `onboarding --connect`, `host apply`, `integrations --host HOST` | The agent host |
| Tool connections | The host's MCP settings | Developer | `features enable`, `tools plan`, `tools apply` | The agent host |
| Environment | The process environment | Developer, CI | `OPENGUILDKIT_*` variables | The CLI |
| Web interface | `ui` options; `.openguildkit/work/ui-prefs.json` and the browser | Each person | `ui --port`, `--no-browser`, `--static`, `--stable-address`; the page's preferences | The page |

## Parameter matrix

The four tables share their rows: the number of a row is the same in each.
Rows 1 to 18 are the setup questions, rows 19 to 28 the protections no setup asks, rows 29 to 31 the setup path and the connection, and rows 32 to 38 the machine, the organization and the tooling.

### What each parameter is

| # | Parameter | Layer and source | State | Category | Effect | Benefit | Audience |
|---|---|---|---|---|---|---|---|
| 1 | `name` | Profile; question `name` | Operational | Identity | Names the project in the instructions, the page and the export | The person recognises the project | Everyone |
| 2 | `sector` | Profile; question `sector`, 11 sectors | Operational | Identity | Proposes the sector's patterns and regulations | Sector rules without browsing the catalog | Team lead |
| 3 | `stack` | Profile; question `stack`, proposed by `detect` | Partial: express never asks it, and after setup only the raw editor changes it | Identity | Selects the packs and patterns of each technology | Rules for the code the team writes | Developer |
| 4 | `components` | Profile; question `components`, detected from the manifests | Partial: no command changes it after setup, and `profile export` leaves the paths behind | Identity | Gives each part of a monorepo its stack; a pattern can be limited to some parts | Rules where they apply | Developer in a monorepo |
| 5 | `roles` | Profile; question `roles`, 27 roles | Operational | Team | Adds the patterns of the trades present to the preselection | Advice for design, data or legal work when the team does it | Team lead |
| 6 | `personal_data` | Profile; question `personal_data`, required; unsure reads as yes | Operational | Data and law | Proposes the data protection regulations and the question on decisions about people | Data protection duties when the project holds personal data | Team lead, data protection officer |
| 7 | `people_decisions` | Profile; asked when `personal_data` is yes; unsure reads as no | Operational | Data and law | Yes proposes `eu-ai-act-system` | AI Act duties for a system that decides about people | Product owner, compliance |
| 8 | Regulations | Profile `patterns` and `declined`; question `norms`, one step per regulation the answers bring | Operational | Data and law | A yes makes the regulation active; a no records who declined it and why | A decision on each law, with its author | Compliance lead |
| 9 | `patterns` | Profile; question `patterns`, 124 choices preselected from stack, sector and roles | Operational | Rules | Each pattern brings the packs of a practice | Practices that fit the project | Tech lead |
| 10 | `packs` | Profile; question `packs`, 133 choices; the answers key `replace_default_packs`, which `profile export` writes | Operational | Rules | Adds packs to the recommended ones, or replaces them | A rule the preselection missed | Tech lead |
| 11 | `boards` | Profile; question `boards`, 27 boards; empty means every board | Operational | Advice | Which boards advise a task | Fewer consultations, each relevant | Tech lead |
| 12 | `tools` | Profile; question `tools`, proposed from the repository; `features enable` adds one | Operational | Team | A business deliverable starts only with an approved tool; `tools plan` names their MCP servers | The agent works with the company's tools | Team lead |
| 13 | `host` | Profile; question `host`, 5 values | Operational | Agent | Which settings, hooks and instruction files the harness writes, and what `check` requires | The guard runs inside the agent | Developer |
| 14 | `guard` | Profile; question `guard` | Operational | Agent | The hooks bring the board before each change: `observe` warns, `enforce` refuses | No change outside an approved task, in `enforce` | Tech lead, security |
| 15 | `research` | Profile; question `research` | Operational | Advice | In `local-only`, a public search needs `task authorize`, and `host apply` turns off the web search of Codex | No project detail leaves in a search without a decision | Security, team lead |
| 16 | `conventions` | Profile; question `conventions` | Operational | Team | One-line rules the agent follows | House rules in the agent's instructions | Tech lead |
| 17 | `checks` | Profile; question `checks`, with the repository's commands under `proposed` | Partial: express drops the proposed commands | Verification | `task verify` runs each command, and each one is mandatory | A task is verified by the project's own tests | Developer |
| 18 | `resolutions` | Profile; answered at the review when two packs conflict | Partial: terminal `init` asks no choice, and no command changes it after setup | Rules | Which of two conflicting packs applies, and why | The agent gets no contradictory rules | Tech lead |
| 19 | `required_boards` | Profile; not asked at setup | Operational | Advice | These boards join every consultation | Security or legal sees every task | Security lead |
| 20 | `required_rules` | Profile; not asked at setup | Operational | Rules | These rules are asked of every task | A rule no task skips | Compliance lead |
| 21 | `ask_every_rule` | Profile; not asked at setup | Operational | Rules | Every rule is asked of every task | A complete review for an audit | Compliance lead |
| 22 | `declined_rules` | Profile; not asked at setup | Operational | Rules | One rule set aside while its pack stays | A rule that does not apply goes, with its author | Tech lead |
| 23 | `light_paths` | Profile; not asked at setup | Operational | Approval | The [short lane](workflow/short-lane.md) covers these paths | Small changes without the full task path | Tech lead |
| 24 | `restricted_paths` | Profile; not asked at setup | Partial: no option sets a path's class or boards | Agent | The edit hook refuses an edit in `enforce` and flags it in `observe`; `host apply` writes deny rules | Secrets and regulated folders closed to the agent | Security lead |
| 25 | `separate_requester` | Profile; not asked at setup | Operational | Approval | The requester of a task may not approve it ([requester and approver](workflow/requester-and-approver.md)) | Two people per change | Team lead, compliance |
| 26 | `approval` | Profile; not asked at setup | Operational | Approval | Local seals, or signed approvals with named approvers, a maximum age and [roles by board](workflow/roles-by-board.md) | Proof that a named person approved | Team lead, security |
| 27 | `waivers` | Profile; not asked at setup | Operational | Approval | Named people may waive a blocking point for a limited number of days | A dated exception with an author, instead of a bypass | Team lead |
| 28 | `frozen` | Profile; not asked at setup | Operational | Agent | The edit hook refuses every edit while the guard is on, and `guard --ci` every change but the one that lifts it ([incident response](workflow/incident-response.md)) | Stops the agent's changes during an incident | Incident lead |
| 29 | Setup path | Draft `express`, `topics` and `source`; `onboarding --import` | Operational on the page and in `onboarding`; terminal `init` has no express path | Setup | Which questions are asked | A working harness after few decisions | The person setting up |
| 30 | Host connection | Host settings, hooks and skill; `openguildkit` on the `PATH`; a new agent session; Codex trust | Operational for Claude Code, Codex and Gemini CLI; `other` and OpenCode get the instructions and the skill only | Connection | The hooks run the guard, and the skill teaches the agent the commands | The harness acts in the agent, not only in files | Developer |
| 31 | CI guard | `guard --ci` in the pull request checks; template `integrations/github/openguildkit-guard.yml` | Documented: setup lists it as a human action, and a person copies the template | Agent | Refuses a change that no approved task covers | Holds when the agent works outside the hooks | Team lead, DevOps |
| 32 | `no_profile` | Workstation policy | Operational | Machine | What the hooks do in a repository without a profile: allow, observe or refuse | Every repository of a machine meets the harness | IT administrator |
| 33 | Audit log | Workstation `audit_log`, or `OPENGUILDKIT_AUDIT_LOG` | Operational | Machine | Writes the guard's refusals and the acts of the people who approve, withdraw and change the rules, one event per line | Events a SIEM collects | Security officer, administrator |
| 34 | Managed host settings | `host managed` | Operational for Claude Code, Codex and Gemini CLI | Machine | A settings file deployed by MDM, which a developer cannot turn off | Hooks that stay on | IT administrator |
| 35 | Organization catalog and policy | `org-catalog`; `policy.json` with `minimum`, `required.packs` and `frozen`; the central export rule | Partial: read after setup, never during it | Organization | A floor every project meets, packs every project carries, a freeze of every repository | One rule set for every repository | Security or platform team |
| 36 | Installer | `install.sh`, `install.ps1`, through pipx or uv | Operational | Distribution | Which version is installed, and where | The same version everywhere | Developer, administrator |
| 37 | Environment variables | `OPENGUILDKIT_DEBUG`, `OPENGUILDKIT_JSON_ENVELOPE`, `OPENGUILDKIT_LOCK_TIMEOUT`, `OPENGUILDKIT_UI_KEY`, `OPENGUILDKIT_RELEASES_URL` | Operational; each is described on its own page, and no page lists them all | Diagnosis | The traceback first, the JSON envelope, the lock wait (0 to 3600 seconds), the page's key, the release source (tests only) | Diagnosis and automation without a profile setting | Maintainer, CI |
| 38 | Web interface | `ui` options; preferences | Operational | Interface | Port (7311), browser and address; mode, motion, shortcuts, remembered names, first steps | Comfort, and a name typed once | Everyone |

### How each parameter is set

"Express" and "Personalised" are the two paths of `onboarding`, on the page or in the terminal.
A theme is a chapter of the personalised path.

| # | Parameter | Terminal `init` | Express | Personalised | `init --answers` | After setup (CLI) | Settings page | Use (est.) |
|---|---|---|---|---|---|---|---|---|
| 1 | `name` | Asked; the folder name by default | Asked | Asked | The folder name when absent | None | Field | Set once, rarely renamed |
| 2 | `sector` | Asked; `general` by default | Asked | Asked | `general` when absent | `profile set sector` | Shown, not editable | Set once; changes with the market |
| 3 | `stack` | Asked; the detected stack proposed | Not asked: the detected stack | Asked when nothing is detected | Taken from the detected components | None | Shown, not editable | Every setup; grows with the repository |
| 4 | `components` | Asked; the detected ones proposed | Not asked: the detected components | Asked when some are detected | The detected ones, unless the answers give a stack | None | Raw editor | Monorepos; grows with the repository |
| 5 | `roles` | Asked | Not asked: none | Theme `equipe` | Key | `profile add role`, `profile remove role` | Raw editor | About one team in three; grows with the team |
| 6 | `personal_data` | Asked, required | Asked | Asked | Required | `profile set personal-data`; no is typed at a terminal | Raw editor | Every setup; rarely changed |
| 7 | `people_decisions` | Asked when personal data is yes | Same | Same | Left out when absent, which reads as no | `profile set people-decisions` | Raw editor | Projects with personal data |
| 8 | Regulations | Asked one by one | One step per regulation | Same | `norms`; a no needs `by` and `reason` | `profile adopt`, `profile decline` with `--by` and `--reason` | Shown in the decisions panel | When the answers bring one; rarely changed |
| 9 | `patterns` | Asked, 124 choices | The preselection | Theme `regles` | The preselection when absent | `profile adopt`, `profile decline` | Shown in the decisions panel | Rarely changed |
| 10 | `packs` | Asked, 133 choices | The recommended packs | Theme `regles` | Added to the recommended packs, or replacing them | `profile add pack`, `profile remove pack` | Raw editor | Rarely changed |
| 11 | `boards` | Asked, 27 boards | Every board | Theme `conseil` | Every board when absent | `profile add board`, `profile remove board` | Checkboxes | Narrowed by some teams |
| 12 | `tools` | Asked; the repository's tools proposed | The proposed tools | Theme `habitudes` | The proposed tools when absent | `profile add tool`, `features enable` | List | Grows in the first weeks |
| 13 | `host` | Asked; `other` by default, the detected host named | Asked; `other` by default, the detected host marked | Same as express | `other` when absent | `profile set host` | Select | Every setup; changes with the agent |
| 14 | `guard` | Asked; `observe` by default | `observe` | Theme `agent` | `observe` when absent | `profile set guard` | Select; lowering gives the terminal command | Raised once by the teams that adopt `enforce` |
| 15 | `research` | Asked; `local-only` by default | `local-only` | Theme `conseil` | `local-only` when absent | `profile set research` | Select; opening gives the terminal command | Rarely changed |
| 16 | `conventions` | Asked | None | Theme `habitudes` | Key | `profile add convention`, `profile remove convention` | List | Grows over months |
| 17 | `checks` | Asked; the proposed commands shown, none kept by default | Dropped | Theme `habitudes`; the proposed commands shown | None when absent; `init` prints the commands left out | `profile add check`, `profile remove check` | List; removal gives the terminal command | Most projects |
| 18 | `resolutions` | The conflict shown, no choice asked; `init` then stops with OGK-RULE-001 and writes nothing | Choice at the review | Choice at the review | Required when packs conflict (OGK-RULE-001) | None | Raw editor | When packs conflict |
| 19 | `required_boards` | Not asked | Not asked | Not asked | Accepted | `profile add required-board` | Checkboxes | Some teams |
| 20 | `required_rules` | Not asked | Not asked | Not asked | Accepted | `profile add required-rule` | List | Rare |
| 21 | `ask_every_rule` | Not asked | Not asked | Not asked | Accepted | `profile set ask-every-rule` | Raw editor | Rare: audits |
| 22 | `declined_rules` | Not asked | Not asked | Not asked | Accepted | `profile decline rule`, `profile adopt rule` | Raw editor | Some teams, after their first tasks |
| 23 | `light_paths` | Not asked | Not asked | Not asked | Accepted without the weakening check (replay 4) | `profile set light-paths` | Raw editor | Some teams |
| 24 | `restricted_paths` | Not asked | Not asked | Not asked | Accepted | `profile set restricted-paths`; class and boards by hand | Raw editor | Rare |
| 25 | `separate_requester` | Not asked | Not asked | Not asked | `true` accepted, `false` refused (OGK-PROJECT-024) | `profile set separate-requester` | Raw editor | Teams with two approvers |
| 26 | `approval` | Not asked | Not asked | Not asked | Accepted | `profile set approval`, `profile set max-approval-age`, `profile set approver-roles` | Shown, not editable | Rare |
| 27 | `waivers` | Not asked | Not asked | Not asked | Accepted without the weakening check (replay 4) | `profile set waivers` | List and days; widening gives the terminal command | Rare |
| 28 | `frozen` | Not asked | Not asked | Not asked | Accepted | `profile set freeze` | Raw editor | Incidents only |
| 29 | Setup path | 17 questions in a fixed order; no express path | Chosen on the welcome screen, or the `express` answer of `onboarding --answer` | Themes chosen, or the `topics` answer | Not applicable | `onboarding --import` of a `profile export` | Welcome screen | Every setup |
| 30 | Host connection | Not done: `init` prints `host apply` as the next step | `onboarding --connect` once the plan is approved | Same | Not done | `host apply`, `integrations --host HOST` | Not shown | Every setup with a hook host |
| 31 | CI guard | Not done; named for a host without a hook | Listed as a human action | Same | Not done | Copy the template | Not shown | Teams; rarely one person alone |
| 32 | `no_profile` | Not asked | Not asked | Not asked | Not applicable | The workstation file | Not shown | Organizations |
| 33 | Audit log | Not asked | Not asked | Not asked | Not applicable | The workstation file or the variable | Not shown | Organizations with a SIEM |
| 34 | Managed host settings | Not asked | Not asked | Not asked | Not applicable | `host managed`, then MDM | Not shown | Organizations |
| 35 | Organization catalog and policy | Not read | Not read | Not read | Not read | `org-catalog` | Not shown | Organizations |
| 36 | Installer | Before setup | Before setup | Before setup | Before setup | The installer, with another version | Not shown | Every installation and upgrade |
| 37 | Environment variables | Not asked | Not asked | Not asked | Not applicable | Set in the shell or the CI | Not shown | Diagnosis and CI |
| 38 | Web interface | `init --web` opens the setup page | The page | The page | Not applicable | `ui` options | Preferences | Every session on the page |

### What each parameter weighs

| # | Parameter | Importance | Criticality | Depends on | Detection | Reversibility | Impact of a change | Risk if missing | Effort |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `name` | Low | Low | Nothing | The folder name | Free (page field) | Approvals stand | None: the folder name serves | Low |
| 2 | `sector` | High | High | Nothing | None | Command; terminal when a regulation stops applying | Voids approvals | A regulated project misses its sector's rules and regulations | Medium |
| 3 | `stack` | High | Medium | `components` | The manifests | Raw editor | Voids approvals | No technology rule | Low when detected, medium otherwise |
| 4 | `components` | Medium | Medium | `stack` | The manifests | Raw editor | Voids approvals | Rules apply to the whole repository | Low when detected, medium in a monorepo |
| 5 | `roles` | Medium | Low | Nothing | None | Command | Voids approvals | Less advice for the trades present | Medium |
| 6 | `personal_data` | High | High | Nothing | None | Terminal for no | Voids approvals | Data protection duties left out | Medium |
| 7 | `people_decisions` | High with personal data | High | `personal_data` | None | Command; terminal when a regulation stops applying | Voids approvals | AI Act duties left out | High: may need a legal opinion |
| 8 | Regulations | High | High | `sector`, `personal_data`, `people_decisions`, `stack` | The catalog's conditions | Terminal to decline one after setup | Voids approvals | A law's rules left out without a decision | High: a legal decision, with an author and a reason for a no |
| 9 | `patterns` | Medium | Medium | `stack`, `sector`, `roles` | The preselection | Command; terminal to decline a regulation | Voids approvals | Fewer practices | High: 124 choices |
| 10 | `packs` | Medium | Medium; high for a regulation, security or AI pack | `patterns`, `stack` | The preselection | Terminal to remove a protective pack | Voids approvals | Missing rules | High: 133 choices |
| 11 | `boards` | Medium | Medium | Nothing | None | Terminal to remove the security or legal board | Voids approvals | None: every board advises | Medium: 27 boards |
| 12 | `tools` | Medium | Low | Nothing | The repository's files | Free | Approvals stand | A business deliverable waits for a tool | Low |
| 13 | `host` | High | High | Nothing | `.claude/`, `CLAUDE.md`, `.codex/`, `.gemini/`, `GEMINI.md`, `.opencode/`, `opencode.json` | Terminal for a host that enforces less | Approvals stand | No hook: the guard only reminds | Low |
| 14 | `guard` | High | High | `host` | None | Terminal to lower | Approvals stand | No board before a change | Low |
| 15 | `research` | Medium | High | Nothing | None | Terminal to open | Approvals stand | None: the default is the safe side | Low |
| 16 | `conventions` | Low | Low | Nothing | The instruction files show candidates | Free | Approvals stand | House rules absent from the instructions | Medium: writing them |
| 17 | `checks` | High | High | `stack` | The test and lint scripts of the manifests | Terminal to remove | Voids approvals | `task verify` runs nothing | Low when detected |
| 18 | `resolutions` | High when packs conflict | Medium | `packs`, `patterns` | The conflicts between the planned packs | Raw editor | Voids approvals | Setup stops (OGK-RULE-001) | Medium |
| 19 | `required_boards` | Medium | Medium | `boards` | None | Terminal to remove | Voids approvals | A sensitive task skips a board | Low |
| 20 | `required_rules` | Medium | Medium | `packs` | None | Terminal to remove | Voids approvals | A rule can be skipped | Medium |
| 21 | `ask_every_rule` | Low | Medium | Nothing | None | Terminal to turn off | Voids approvals | Only the rules that concern a task are asked | Low |
| 22 | `declined_rules` | Low | Medium | `packs` | None | Terminal to decline, free to adopt again | Voids approvals | Rules that do not apply stay asked | Medium |
| 23 | `light_paths` | Low | Medium | `guard` | The documentation folders | Terminal to widen | Approvals stand | Every change takes the full path | Low |
| 24 | `restricted_paths` | High where secrets live | High | `guard`, `host` | Paths named like secrets (no detector today) | Terminal to lift; class and boards by hand | Approvals stand | The agent reads and edits them | High: paths, class and boards |
| 25 | `separate_requester` | Medium | High in a team | `approval` | The number of approvers | Terminal either way | Approvals stand | One person requests and approves | Low |
| 26 | `approval` | Medium | High | Nothing | A signers file in the repository | Terminal for the mode, a new approver, a moved signers file and a higher age | Approvals stand | Local seals catch an accidental edit, not an agent that writes files | High: keys and a signers file |
| 27 | `waivers` | Low | High | `approval` | None | Terminal to widen | Approvals stand | No sanctioned exception | Medium: names and days |
| 28 | `frozen` | Low outside incidents | High | `guard` | None | Terminal to lift | Approvals stand | No quick way to stop the agent's edits | Low |
| 29 | Setup path | High | Low | Nothing | An exported profile | Free until apply | Not applicable | The person answers more questions than needed | Low |
| 30 | Host connection | High | High | `host`, `guard` | The host files; `openguildkit` on the `PATH` | Free: connect again | Not applicable | The harness exists only on paper | Low to medium: a new session, Codex trust |
| 31 | CI guard | High for a team | High | `approval`, the organization's policy | `.github/workflows/` | Free; branch protection decides | Not applicable | Changes no approved task covers reach the main branch | Medium: copy the template, protect the branch |
| 32 | `no_profile` | Low for a project | Medium | Nothing | Not applicable | Administrator | Not applicable | A repository without a profile runs unguarded | Low for the administrator |
| 33 | Audit log | Low for a project | Medium | Nothing | Not applicable | Administrator | Not applicable | No events for the SIEM | Low |
| 34 | Managed host settings | Medium in an organization | High | `host` | Not applicable | Administrator | Not applicable | A developer can turn the hooks off | Medium: MDM |
| 35 | Organization catalog and policy | High in an organization | High | Every protection | `OPENGUILDKIT_ORG_CATALOG_<NAME>` | Organization | A project under the floor fails `check` and CI | Projects drift apart | Medium for the platform team |
| 36 | Installer | High | Medium | Nothing | Not applicable | Free | Not applicable | Different versions across machines | Low |
| 37 | Environment variables | Low | Low; medium for `OPENGUILDKIT_RELEASES_URL` | Nothing | Not applicable | Free | Not applicable | Harder diagnosis | Low |
| 38 | Web interface | Low | Low | Nothing | Not applicable | Free | Not applicable | None | Low |

### Defaults, level and moment

The levels, moments and flags are defined [below](#levels-and-moments).

| # | Parameter | Current default | Proposed default | Level | Moment | Flags | Why |
|---|---|---|---|---|---|---|---|
| 1 | `name` | The folder name, asked as a step | The folder name, shown at the review | P2 | M1, review | Deducible | The folder gives it, and a step costs time for an answer the person rarely changes (U2) |
| 2 | `sector` | `general` | No recommended answer; `general` stays the default of an answers file | P0 | M1 | None | Only the person knows the market, and a `general` taken by default hides the sector's regulations |
| 3 | `stack` | The detected stack; empty otherwise | The detected stack; asked in express when nothing is detected | P2 | M1 when nothing is detected, M2 otherwise | Deducible, conditional | An empty repository gets no technology rule in express (F3) |
| 4 | `components` | The detected components | The same, shown at the review | P2 | M2 | Deducible | Only a monorepo needs to correct them |
| 5 | `roles` | None | None | P3 | M2, M4 | Deferrable | A missing role costs some advice, not a control |
| 6 | `personal_data` | None: required; unsure reads as yes | The same | P0 | M1 | None | Only the team knows, and unsure takes the safe side |
| 7 | `people_decisions` | `no`; unsure reads as no | No recommended answer; unsure reads as yes | P0 | M1 | Conditional | The AI Act turns on this answer, and unsure should take the safe side as it does for personal data (S3) |
| 8 | Regulations | Yes, for each regulation asked | The same, with the regulations of one cause in one step | P0 | M1 | Conditional | A legal decision belongs to a person, with an author and a reason for a no (U3) |
| 9 | `patterns` | The preselection | The same | P3 | M2 | Redundant | Stack, sector and roles already decide them (U5) |
| 10 | `packs` | The recommended packs and those of the patterns | The same | P3 | M2 | Redundant | As for the patterns |
| 11 | `boards` | Every board | The same | P3 | M2, M4 | Deferrable | Every board advises until the team narrows them |
| 12 | `tools` | The proposed tools | The same, shown at the review | P2 | M1 review, M4 | Deducible | The repository shows most of them, and a deliverable asks for the missing one |
| 13 | `host` | `other`, on purpose: a named host makes `check` require its settings | The detected host, preselected and confirmed in one action; `other` in an answers file | P1 | M1 | Deducible | The host decides whether a hook runs, and the person still names it (F2) |
| 14 | `guard` | `observe` | `observe`, or the organization's minimum when one applies | P2; P1 under an organization minimum | M2, M4 | Deferrable | `observe` never blocks the first session; `enforce` comes once the team has approved a first task |
| 15 | `research` | `local-only` | The same | P2 | M2, M4 | Deferrable | The safe side; a task that needs a public source asks for it |
| 16 | `conventions` | None | None; the candidates of the instruction files shown at the review | P3 | M2, M4 | Deferrable | House rules come with use |
| 17 | `checks` | None: the repository's commands are only shown | The repository's commands, run at `onboarding --verify` and kept when they pass | P1 | M1 review, M3 | Deducible | Without a check, `task verify` runs nothing (F1) |
| 18 | `resolutions` | None; required when packs conflict | The same; terminal `init` asks the choice | P1 | M1 review | Conditional | A conflict stops the setup, and the choice belongs to the team |
| 19 | `required_boards` | None | The same | P3 | M4 | Deferrable | Signal: a task in a sensitive area |
| 20 | `required_rules` | None | The same | P3 | M4 | Deferrable | Signal: an audit or an incident |
| 21 | `ask_every_rule` | Off | The same | P4 | M4 | Deferrable | Costly on every task; an audit asks for it |
| 22 | `declined_rules` | None | The same | P3 | M4 | Deferrable | Signal: a rule found not to apply on several tasks |
| 23 | `light_paths` | Off | The same | P3 | M4 | Deferrable | It widens what passes without a full task, so a person decides it at a terminal |
| 24 | `restricted_paths` | None | Paths named like secrets proposed at the review | P3 | M2, M4 | Deferrable, deducible | Closing a path is a decision, and a detector can propose it |
| 25 | `separate_requester` | Off | Off; proposed once a second person approves, or the organization's minimum | P3; P1 under an organization minimum | M4, M5 | Deferrable | It means nothing for a person alone |
| 26 | `approval` | Local seals | The same; signed under an organization minimum | P3; P1 under an organization minimum | M4, M5 | Deferrable | Keys and a signers file are heavy at setup |
| 27 | `waivers` | None | The same | P3 | M4 | Deferrable | Signal: a blocking point the team asks to waive |
| 28 | `frozen` | Off | The same | P4 | M4 | None | An incident action, never a setup question |
| 29 | Setup path | Both offered on the welcome screen; a draft started in the terminal asks every theme | Express, proposed on the welcome screen | P1 | M1 | None | The first decision, confirmed in one action; express aims at the two minutes of #667 |
| 30 | Host connection | After apply, with the human actions listed | The same, in the same session | P1 | M3 | None | A harness that is not connected protects nothing |
| 31 | CI guard | A human action | The workflow file proposed in the plan when the repository is on GitHub | P1 for a team, P3 for a person alone | M3, M4 | None | The only control that holds outside the hooks (S4) |
| 32 | `no_profile` | `allow` | The same | P4 | M0 | None | A machine policy, not a project setting |
| 33 | Audit log | Off | The same | P4 | M0 | None | The security team turns it on with its SIEM |
| 34 | Managed host settings | None | The same | P4 | M0 | None | Deployed by MDM |
| 35 | Organization catalog and policy | Not read at setup | Read at setup, with its floor shown in the preview | P4 for the project | M5 | None | Set once for every repository; setup shows its effect (S2) |
| 36 | Installer | The latest release | The same | P4 | M0 | None | It comes before setup |
| 37 | Environment variables | Unset | The same; one table lists them | P4 | M0 | None | Diagnosis; six pages describe them today (U8) |
| 38 | Web interface | Port 7311; the browser opens | The same | P4 | M4 | None | Comfort |

## Levels and moments

### Levels

- P0: asked in every path where it applies, and only the person's answer counts: express never takes a default in its place. Only the person knows it, and a wrong or missing answer leaves a law or a control out. Sector, personal data, decisions about people, the regulations.
- P1: in every path as a proposal from the repository or the plan, confirmed in one action. A verified, connected harness needs it. The setup path, host, checks, the resolution of a conflict, the host connection, and the CI guard for a team.
- P2: shapes the rules and has a good default or a detection. Express keeps the default and shows it at the review; the personalised path asks it. Name, stack, components, tools, guard, research.
- P3: an expert choice or a team practice. The personalised path asks it, or it comes up after setup when a project signal shows the need. Roles, patterns, packs, boards, conventions, required boards and rules, declined rules, short lane, restricted paths, separate requester, approval, waivers.
- P4: administration, diagnosis or comfort, with no setup question. Every rule asked, freeze, the workstation policy, the audit log, managed host settings, the organization, the installer, the environment variables, the web interface.

With these levels, the welcome screen proposes express, and express asks the sector, personal data, decisions about people when personal data is yes, and the regulations the answers bring.
It proposes the host and the checks for confirmation, asks the choice of a conflict when there is one, and shows the P2 values at the review.

### Moments

- M0, before setup: the administrator of the machine.
- M1, express: the steps every setup goes through, the review included.
- M2, personalised: the themes the person opens.
- M3, connect and verify: once the plan is approved, in the same session.
- M4, after setup: when a project signal shows the need (#666), or in the settings (#665).
- M5, organization: once for every repository, outside the project.

### Questions to remove, deduce or defer

- Redundant, because other answers decide them: `patterns` and `packs`.
- Deducible, so shown instead of asked: `name`, `stack`, `components`, `tools`, `host`, `checks`, and proposed `restricted_paths`.
- Deferrable, so asked when the need appears: `roles`, `boards`, `guard`, `research`, `conventions` and every protection of rows 19 to 27.
- Conditional, so asked only when another answer makes them matter: `people_decisions`, the regulations, `resolutions`, and `stack` in express when nothing is detected.

### Triggers

These signals would bring a setting up after setup.
They are hypotheses for #666.

| Signal in the project | Setting proposed |
|---|---|
| A new manifest, or a folder with its own manifest | `stack`, `components` |
| A test or lint script added to a manifest | `checks` |
| A task that touches `.env`, keys or a folder named like secrets | `restricted_paths` |
| A second person who approves tasks | `separate_requester`, signed `approval` |
| The first task approved and verified | `guard` raised to `enforce` |
| A blocking point the team asks to waive | `waivers` |
| Several tasks that touch only documentation | `light_paths` |
| A rule a board finds not to apply on several tasks | `declined_rules` |
| A pull request merged while the repository has no CI guard | The CI guard |
| A tool a task names that the profile lacks | `tools` |

## Preconfigured profiles

None exists today. These five are hypotheses for #666 and #667 to validate with people.

| Profile | For | What it presets | To validate |
|---|---|---|---|
| Solo prototype | One developer, no personal data | Express; guard `observe`; the repository's checks; every board; no CI guard | That one person accepts `observe` and the proposed checks without reading them |
| Product team | A team that ships a web product | Express; the repository's checks; the CI guard proposed; a separate requester once a second person approves | That a team wants the CI guard at setup rather than in its first steps |
| Personal data | A product with user accounts | Personal data yes; the data protection regulation; restricted paths proposed for secrets; research `local-only` | That paths named like secrets can be proposed without false positives |
| Regulated | A sector with regulations, or an organization with a policy | The sector's regulations; the organization's floor (`enforce`, signed approvals, a separate requester); the security and legal boards required | That setup can find the organization's policy (S2) |
| Second repository of a team | A team that already set up one repository | `onboarding --import` of a `profile export` | That what the export leaves behind (checks, component paths) is what the person expects to type again |

## Architecture decision

### Context

Three paths write a profile: terminal `init`, `init --answers`, and `onboarding` from the page or the terminal.
The settings page saves it after setup.
What each parameter needs is spread over these places:

| Concern | Where it lives today |
|---|---|
| Defaults | The question defaults in `project_setup.py`; `complete_answers`, which fills seven of them; `RECOMMENDED` in `web/src/project/onboarding/copy.ts`; the summary `KEPT` in `express.tsx`, written by hand; the fallbacks of `Blueprint.tsx` |
| Detection | `detect`, `setup_plan.detected_host`, the proposed checks, the proposed tools |
| Validation | `validate_profile` and the setup errors in Python; field checks in the web |
| Display conditions | The `when` of the questions; `onboarding_draft.onboarding_steps`; `ESSENTIAL`, `CHAPTER_OF` and `applies()` in `journey.ts`, where `applies()` knows only `personal_data` |
| Help | `help`, `examples` and `unsure` of the questions in English; the French text of the web |
| Weakening | `profile_changes.weakening_changes` and `setup_plan.FACTS` |
| Effect on approvals | `project_rules.APPROVAL_NEUTRAL_FIELDS` |
| Command and screen after setup | `profile_cli.py`, the [profile reference](profile-reference.md) written by hand, `Blueprint.tsx` |
| Triggers | None |

The copies already disagree: the host default ignores the detection that `detected_host` documents as the default, the express summary promises a guard that warns when no hook can, and the settings page gives a first waiver 30 days that `profile set waivers` requires a person to state.

### Decision

One declarative parameter spec in Python, for example `src/openguildkit/setup_spec.py`, becomes the source of truth.
For each parameter it holds:

- the id, the profile field and the layer;
- fact or protection, and the comparison that says whether a change weakens it;
- the default, and the detector that proposes a value: manifests, host files, test scripts, tools;
- the condition as data (a field, an operator and values), which Python and the web evaluate the same way;
- the level, the moment, the chapter, and whether express asks it, keeps it or shows it at the review;
- the help in English; the web keys its French text by the same id;
- whether a change voids approvals;
- the command after setup, the settings screen that shows it, and whether `profile export` carries it;
- the triggers that bring it up after setup.

| Concern | Source of truth after the decision |
|---|---|
| Defaults | The spec; `init --questions` and `onboarding --questions --json` publish them, and the web reads them |
| Detection | The detectors the spec names; their result is published with the questions |
| Validation | `validate_profile` stays the authority; the web checks for comfort and the server refuses |
| Display conditions | The spec's conditions, evaluated by one function in Python and one in the web, both tested on `tests/fixtures/onboarding/journeys.json` |
| Help | English in the spec; French in the web, keyed by id, with a test that each id has its text |
| Weakening | The spec's comparisons, run by every path that writes a profile |
| Effect on approvals | Derived from the spec |
| Command and screen after setup | Named in the spec; a test checks the profile reference and the settings screens (#665) against it |
| Triggers | Named in the spec, read by the first steps (#664) and the proposals (#666) |

Three rules come with it:

- Every path that writes a profile runs the same comparison. Terminal `init` and `init --answers` compare the plan with the baseline of `setup_plan.plan_weakens`, as `onboarding` does, and hold a weakening plan for a person at a terminal.
- The organization's minimums become a layer of the plan. When an organization catalog is known, the preview shows its floor and refuses a plan under it. This needs a way to find the policy before the profile exists: `OPENGUILDKIT_ORG_CATALOG_<NAME>` names the catalog today, and the workstation policy could name it too.
- `tests/fixtures/onboarding/journeys.json` gains the replays of this page: express with a detected host and test scripts, an empty repository, and an answers file that lowers a protection. #667 replays them.

### Consequences

- A new question, default or condition becomes one entry of the spec and its test.
- The web drops `RECOMMENDED`, `KEPT`, `CHAPTER_OF`, `ESSENTIAL` and the special case of `applies()`. It keeps its French text.
- `weakening_changes` reads its comparisons from the spec, and its current tests stay as they are.
- The spec is large: it must hold within the byte budget of `tests/byte_budget.json`, with its data apart from its code if needed.

### Alternatives rejected

- `docs/project.schema.json` as the source. It describes the shape of a profile, not questions, detectors, conditions or moments. Extending it with private keywords would leave two validators to agree.
- The web as the source. The CLI and the answers files would depend on the web build, and the terminal paths would lose the rules.
- Keeping the copies with tests that compare them. Acceptable as the first step of #663, with a test that `RECOMMENDED` equals the published defaults, but not as the end state: each new parameter would still be written three times.

## Backlog

Priority: high for a gap that breaks a promise of #660 or leaves a protection without its check, medium for a gap that costs time or advice, low for the rest.

### Security

| ID | Gap | Evidence | Proposal | Priority | Lot |
|---|---|---|---|---|---|
| S1 | `init --answers` writes a profile that lowers protections without the confirmation at a terminal that `onboarding --apply` and the page require, and without an entry in the history | Replays 3 and 4; `init_cli.init` runs no `plan_weakens` | Run the comparison of `plan_weakens` in terminal `init` and `init --answers`; hold a weakening plan for a person at a terminal; record the setup in the history | High | #663 |
| S2 | The organization's minimums are not read during setup: a plan can be approved, then fall under them in `check` and `guard --ci` | `org_policy` is read by `check`, `guard`, `profile` and `org-catalog` only | Show the floor in the preview and refuse a plan under it | High | #663, #665 |
| S3 | A no to personal data or to decisions about people carries no author and no reason, while a declined regulation does; unsure about decisions about people reads as no | The unsure answers of `project_setup.py`; the default `no` of `people_decisions` | Unsure reads as yes for both; a no records `by` and `reason` as a declined regulation does | Medium | #663 |
| S4 | The CI guard, the only control that holds outside the hooks, is left as a human action that nothing follows up | `onboarding_hosts.human_actions`; no command writes the workflow | Propose the workflow file in the plan when the repository is on GitHub; the first steps show it until it is in place | Medium | #664, #666 |

### Functional

| ID | Gap | Evidence | Proposal | Priority | Lot |
|---|---|---|---|---|---|
| F1 | Express drops the test commands the repository shows, so `task verify` runs nothing | Replay 1: `npm test` and `npm run lint` proposed, no check planned | Express keeps the proposed commands; `onboarding --verify` runs them and keeps those that pass | High | #663 |
| F2 | The host defaults to `other` even when the repository holds one host's files. `_host_question` keeps it on purpose, since a named host makes `check` require its settings, while the docstring of `detected_host` says the detected host is the default. The page marks the detected host and the terminal names it, but a person who keeps the default gets no hook | `project_setup._host_question`, `choiceBadge` in `fields.tsx` | Preselect the detected host on the page and in the terminal, where the person confirms it; an answers file without a host keeps `other` | High | #663 |
| F7 | Defaults, conditions and groupings are written in Python and again in `copy.ts`, `journey.ts` and `express.tsx` | [Context](#context) | The parameter spec | High | #663 |
| F3 | An empty repository gets no stack question in express, so no technology rule | Replay 2: 9 rules, no pattern | Ask the stack in express when nothing is detected | Medium | #663 |
| F4 | No command changes `stack`, `components` or `resolutions` after setup | [Profile reference](profile-reference.md) | Profile commands for them, or `detect` with a previewed write | Medium | #665 |
| F5 | Terminal `init` asks 17 questions in a fixed order with no express path, and a pack conflict ends in OGK-RULE-001 after the confirmation, with nothing written | `init_cli.init`, `_confirm_rule_plan` | Terminal `init` follows the steps of `onboarding`, express by default, and asks the choice of a conflict | Medium | #663 |
| F8 | `applies()` of the web evaluates only `personal_data`: a question with another condition would show in every path | `web/src/project/onboarding/journey.ts` | Evaluate the spec's conditions | Medium | #663 |
| F6 | `profile export` leaves the check commands and the component paths behind, so a second repository types them again | [Admin guide](admin-guide.md) | Export them as proposals that the import shows for confirmation | Low | #665 |
| F9 | The settings page gives a first waiver 30 days, which `profile set waivers` requires a person to state, and its host choice "Non défini" removes the field | `Blueprint.tsx` | Take the defaults from the spec; no host choice that removes the field | Low | #665 |

### UX

| ID | Gap | Evidence | Proposal | Priority | Lot |
|---|---|---|---|---|---|
| U1 | After setup, the page shows the sector, the stack and the approval mode without letting the person change them, and leaves roles, packs, personal data, decisions about people, every rule asked, the short lane, the separate requester, the freeze, the approval age, the approver roles, the restricted paths, the declined rules and the resolutions to the raw editor | `Blueprint.tsx` | Settings screens built from the spec, with the weakening rule of the page's save | High | #665 |
| U4 | The express summary is written by hand and wrong in two cases: it says the agent is warned when the host is `other` and no hook runs, and it says there is no check while the repository proposes some | `KEPT` in `express.tsx` | Build the summary from the plan | High | #663 |
| U3 | One step per regulation | Replay 1 | Group the regulations of one cause in one step, with a yes or a no for each | Medium | #663 |
| U5 | The personalised path lists 124 patterns and 133 packs | The `patterns` and `packs` questions | Show the preselection with its reasons, and the full list behind a search | Medium | #663 |
| U6 | The workstation policy and the organization catalog are invisible at setup | No step or review line names them | The review names them when they apply | Medium | #663, #665 |
| U2 | Express asks the project name as a step, although the folder gives it | Replays 1 and 2 | Show it at the review | Low | #663 |
| U7 | The frequency estimates of this page are not measured | Column "Use (est.)" | Measure them in the replays of #667 | Low | #667 |
| U8 | The environment variables are described on six pages and listed on none | `OPENGUILDKIT_DEBUG`, `OPENGUILDKIT_LOCK_TIMEOUT` and the others | One table in the [troubleshooting](troubleshooting.md) page | Low | #665 |

### Order

1. S1 in #663: one weakening check on every path, contained in `init_cli.py` and `setup_plan.py`.
2. F1, F2 and U4 in #663: checks and host from the detection, and the express summary from the plan.
3. The parameter spec (F7, F8) in #663: first a test that the web's copies equal the published defaults, then the copies removed.
4. S2 in #663 and #665.
5. U1, F4 and F9 in #665, from the spec.
6. S4 and the triggers in #664 and #666.
7. #667 measures the estimates of this page and the two targets: a working harness in 2 minutes, a first useful action in 5.

## Limits

- No person took part. The levels, moments and frequencies come from the code and four replays.
- The web pages were read in the source, not driven in a browser.
- The organization layer was read in the code, not replayed with an organization catalog.
- The replays ran on Windows only.
