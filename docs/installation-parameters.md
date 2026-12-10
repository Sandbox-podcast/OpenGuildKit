# Installation parameters audit

For: maintainers and designers of the setup paths, who decide what setup asks, what it deduces and what it leaves for later.

This page answers issue [#662](https://github.com/Sandbox-podcast/OpenGuildKit/issues/662).
It lists every parameter of the installation that pull request [#655](https://github.com/Sandbox-podcast/OpenGuildKit/pull/655) shipped, and its [parameter matrix](installation-parameters-matrix.md) says, for each one, where it is set, what it does, what it weighs, and when a person should meet it.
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
4. `init --answers` with a short lane on `src/**` and waivers allowed for 366 days. Exit 0: both written, and no entry in the history. `onboarding --apply` and the settings page, by contrast, hold a weakening change for a person at a terminal.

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

The [parameter matrix](installation-parameters-matrix.md) has one row for each of the 38 parameters, in four tables:

- what it is: source, state, category, effect, benefit and audience;
- how each path sets it, with an estimate of its use;
- what it weighs: importance, criticality, dependencies, detection, reversibility, impact of a change, risk if missing and effort;
- its current and proposed default, its level, its moment and its flags.

Rows 1 to 18 are the setup questions, rows 19 to 28 the protections no setup asks, rows 29 to 31 the setup path and the connection, and rows 32 to 38 the machine, the organization and the tooling.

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
- Deferrable, so asked when the need appears: `roles`, `boards`, `guard`, `research`, `conventions` and the protections of rows 19 to 27 of the [matrix](installation-parameters-matrix.md).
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
| U7 | The frequency estimates of this page are not measured | The "Use (est.)" column of the [matrix](installation-parameters-matrix.md#how-each-parameter-is-set) | Measure them in the replays of #667 | Low | #667 |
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
