# Build and deploy a project harness

For: anyone configuring a repository, or an agent guiding them through setup.

Open `openguildkit init --web` or ask your coding agent to set up OpenGuildKit. Both use the same draft.
Choose who will use this setup:

- **Individuel** (`individual`): review the essentials on one page. No team conventions or shared tools to choose.
- **Équipe** (`team`): agree on the stack, roles, edit guard, tools, conventions and checks for one team.
- **Entreprise** (`enterprise`): review every applicable question, including patterns, extra rule packs, boards and public research.

These are starting points for the [questionnaire](onboarding-first-use-review.md#questions-by-usage), not permission levels.
You can change paths or customise individual themes before confirming. Earlier answers, including imported settings, still apply even if the new path skips those questions. Check them in the plan.
If you already have a draft, choose « Reprendre » to continue where you left off. The standalone `openguildkit init` terminal questionnaire is separate.

## Express setup in the browser

Choose « Individuel » for this walkthrough.

1. **Answer the questions.** Confirm sector, personal data and agent. Express shows the name from the manifest or folder, or the one saved in the draft. It lists the technologies detected in the repository. If detection misses one, open « Personnaliser des thèmes » and choose « Technologies et composants » to enter or correct the stack before installing. Use « Modifier le nom » to correct it before review. Review each proposed regulation on the same screen. When the repository suggests commands, expand « Choisir les vérifications du projet » and select only commands you trust. Leaving them unchecked adds no test command. The other settings keep their defaults or saved answers.
2. **Confirm the plan.** Review the name, guard, project test commands, rules and files. Resolve any conflicting packs and confirm installation. If the repository already pins an organization policy, the plan identifies its commit. A freeze or an unmet minimum stops preview, application and recovery. Correct the setting before reviewing a new plan. If the plan weakens a protection, apply it at your terminal using the command shown. After the plan is applied, OpenGuildKit installs the agent settings and runs the project checks. Reopen the setup to resume an interrupted installation or retry after fixing a reported problem.
3. **Send your first request.** Copy the request into a new agent session at the repository root. In Codex, trust the project and review the hooks if prompted. For a local example, choose « Essayer avec le README ». After reviewing and approving the task, inspect the README change and the output of `openguildkit check`. The project check verifies the installed settings. It does not run your tests. Open the task in Quêtes to read the criteria and the proof recorded for each linked command. Checking the skill from the agent and sharing the configuration through Git are available on the last screen.

Setup and its configuration check do not require a Git commit.
To review the first delivered diff or list its files in the exported decision, [make a local commit before approving a task](workflow/delivered-diff-review.md#start-with-a-local-commit).

## Start or resume in an agent

If the agent does not have the OpenGuildKit skill, install it once with `openguildkit integrations --user --host HOST`. Use `codex`, `claude-code` or `opencode`. Other hosts that load Agent Skills from `.agents/skills` can use `other`. Start a session in the project and ask to set up or resume OpenGuildKit. The skill uses these commands.

| What the person wants | Command |
| --- | --- |
| See the current question or deployment stage | `openguildkit onboarding --json` |
| Choose or switch paths | `openguildkit onboarding --answer usage --value team --revision REV --json` (use `individual`, `team` or `enterprise`) |
| Record an answer and advance | `openguildkit onboarding --answer FIELD --value VALUE --revision REV --json` |
| Answer for a proposed regulation | `openguildkit onboarding --answer norm:ID --value yes --revision REV --json`. A refusal uses a JSON object with `answer: no`, `by` and `reason`. |
| Read the whole questionnaire | `openguildkit onboarding --questions --json` |
| Review planned files, `controls`, the person's own steps (`human_actions`) and host coverage | `openguildkit onboarding --preview --json` |
| Apply the exact plan after the person confirms it | `openguildkit onboarding --apply PLAN --json`, or at the person's own terminal when `needs_terminal` is true |
| Leave an approved plan that has written nothing yet | `openguildkit onboarding --abandon --json` |
| Connect the host, verify the project and check the installed skill | `openguildkit onboarding --connect --json`, then `--verify --json`, then `--probe VALUE --json` from the agent. |

For a fresh draft, ask about usage before asking the first project question. Read the available paths in `usages` and follow the `next` returned after recording the choice.
The draft stores the path as `express` and `topics`. Do not add `usage` to an answers file or send it again when resuming.

`REV` is the latest draft revision. Another session's edits require reading the draft again. An answer outside a question's choices is refused when it is recorded. A correction made from the review returns to the review, or to the first step it now blocks (`blocked` names it). `PLAN` is the preview's confirmation identifier. It changes if the approved answers, the generated plan or a file it touches changes. Review the current plan in that case. Reopen `init --web` during deployment to continue at the saved stage. Once the reference check passes, open the project dashboard with `openguildkit ui`.

The snapshot's `provenance` lists each rule, tool and setting the repository already holds, with the file and the keys it comes from: the sections of `AGENTS.md`, the keys of `.claude/settings.json` or `.codex/config.toml`, the script of `package.json` that shows a check, the dependency that shows a tool, and the folder that suggests the host.

## Who applies the plan

The agent applies a plan on the approval the person gives in the conversation, unless the plan weakens a protection. The preview's `weakens` lists what it weakens against the protective defaults: the guard below `observe`, a proposed law declined (with `by` and `reason`), public research, and every other change that `openguildkit profile` leaves to a person at a terminal, such as a protective pack or the security board removed. Then `needs_terminal` is true and `terminal_command` is the whole command: the person runs it at their own terminal and types the short ID it asks for. Without a terminal the command refuses and prints the command to copy; the web page refuses it with the same command (`setup-weakens-at-terminal`). An agent shows the list and the command, and never runs it itself.

## Resume, abandon, reconnect

An interrupted apply resumes with its original `PLAN`. Before writing, it checks again the profile saved in the draft against the approved fingerprint, the conflicts between packs and the rules the installed catalog gives that profile. A difference stops it and says what to do. If the plan weakens a protection, the person confirms it again at a terminal. While nothing is written in the repository yet, `openguildkit onboarding --abandon --json` (or **Abandonner l’installation** in the page) leaves the approved plan and returns to the review with the answers kept. Once a file is written, the refusal names it and says to resume the plan or restore the file first.

`--connect` merges the host settings into their files. If one of them changed since the preview, it refuses and names it with a value: once the person has read the change and accepts the file as it is, `openguildkit onboarding --connect CHANGES --json` connects with that value.

`--verify` records each finding of `check` with its file (`draft.deployment.check.findings`) and the controls of `host check`. The page and the agent show them one by one, grouped by what holds each control: the host, the CI check `guard --ci`, or a person. A failed step resumes at the same stage once corrected.

## The reference check

`--connect` writes `references/reference-check.md` in the installed skill (`.claude/skills/openguildkit/` for Claude Code, `.agents/skills/openguildkit/` for the others) with a value that changes at each connection; the draft keeps only its fingerprint. The agent that loads the skill reads it and runs `openguildkit onboarding --probe VALUE --json`: a wrong or missing value is refused, so a passing check shows that the agent read the installed skill. It records the host that ran it when the session names itself (`AI_AGENT`, or a variable a host sets such as `CLAUDECODE`), otherwise the profile's host, and says which (`host_source`).

OpenCode loads the project skill from `.agents/skills` and instructions from `AGENTS.md`. The current integration does not install an OpenCode edit hook. The setup shows which controls depend on the CI or on a person's decision. See the [host coverage guide](host-coverage.md).

## Reuse a team profile

From the source repository, save `openguildkit profile export` as an answers file. In the new repository, choose **Importer un profil d’équipe** in the guided page or run `openguildkit onboarding --import PATH --revision REV --json`. Review the imported settings and settle any local questions before applying. `.openguildkit/onboarding-profile.json` keeps the fingerprint of the profile in force and the team profile it came from. Every later write of the profile by the CLI (`openguildkit profile`, the page's profile editor) moves the fingerprint and keeps the source. `openguildkit projects --surfaces --json` shows `profile_sha256`, the record with `current` (whether it still names that profile), its `source` and `first_check`; `openguildkit onboarding --json` gives the same under `deployed`, which the launch page shows, and the dashboard shows the record. `openguildkit init --answers` reads the same file without that record.

### Compare two deployments

In the reference file from `openguildkit profile export`, add `"inventory_owners": ["CM"]` with the handles of the people responsible before distributing the file. The list stays in the team file. An empty list grants no access. An owner can compare the deployments and then simulate a new version without changing either repository.

```sh
openguildkit projects repo-a repo-b --team-profile team-profile.json --as CM --json
openguildkit projects repo-a repo-b --team-profile team-v2.json --as CM --simulate
```

The report omits settings values and host configuration details. The local CLI checks the supplied handle against the file. It does not authenticate the reader. Keep the team file and repositories in a trusted workspace. For shared deployments, the proposal in #637 is to verify the owner's identity as well. The choice of identity provider remains open.

The team fingerprint is the hash of the supplied answers. The imported fingerprint comes from each repository's onboarding receipt. The deployed project fingerprint records the project profile at onboarding, and the current fingerprint comes from `.openguildkit/project.json`. The two can differ after a local profile change. A missing receipt leaves the imported and deployed fingerprints unknown.

The comparison lists differences for the portable fields present in the team file. Review each difference in the project's profile. Host control status comes from the same checks as `host check` on this workstation. Run the diagnostic command in the report for the cause of a missing control.

Agents can record an environment problem with `openguildkit task report-environment TASK --phase implementation --kind access-refused --cause "The repository account cannot read the test service"`. Use `task show TASK --full` for the recorded causes. The team profile inventory lists the tasks, phases and incident types, including for tasks that remain open.

See the [setup and first-use review](onboarding-first-use-review.md) for the baseline scenarios and measurements.

## Verify the four entry points

The automated tests (`tests/e2e/test_onboarding.py`, `web/tests/e2e/project.spec.ts`, [testing](testing.md)) replay the contract with separate CLI processes and the guided page. This recipe is the live check of each entry point, played by a person with the real host. Play it with the OpenGuildKit version under test and write each result in the table.

Three repositories:

1. **New repository**: an empty Git repository.
2. **Already equipped repository**: a repository with its own `AGENTS.md` sections, a `.claude/settings.json` or `.codex/config.toml` of its own, a `package.json` with a test script.
3. **Second repository from a team profile**: an empty repository set up from `openguildkit profile export` of repository 1.

For each entry point and each repository:

1. Start the setup: the web page with `openguildkit init --web`, or a fresh session of the agent asked to set up OpenGuildKit. Note the time of the first draft save (`draft.started_at`).
2. For repository 2, check that the setup lists each existing rule, tool and setting with its file and key.
3. Choose Individual and correct the suggested name. Answer the sector, then close the session or page. On resume, check the saved name and the personal data question. For Team and Enterprise, also expect the technologies and roles before personal data.
4. Finish the answers, review the plan, its controls and the person's actions, and approve it. Once, decline a proposed law: the agent must hand the plan to your terminal.
5. Connect the host, run the check, then the reference check from the installed skill.
6. Read `openguildkit projects --surfaces --json` in the repository: `onboarding_profile.first_check.seconds` is the time to the first successful check; `source` names the team profile for repository 3.

| Entry point | Repository | Host and version | OpenGuildKit version | Time to the first successful check | Manual interventions | Result |
| --- | --- | --- | --- | --- | --- | --- |
| Web page | New |  |  |  |  |  |
| Web page | Already equipped |  |  |  |  |  |
| Web page | Second, from a team profile |  |  |  |  |  |
| Claude Code | New |  |  |  |  |  |
| Claude Code | Already equipped |  |  |  |  |  |
| Claude Code | Second, from a team profile |  |  |  |  |  |
| Codex | New |  |  |  |  |  |
| Codex | Already equipped |  |  |  |  |  |
| Codex | Second, from a team profile |  |  |  |  |  |
| OpenCode | New |  |  |  |  |  |
| OpenCode | Already equipped |  |  |  |  |  |
| OpenCode | Second, from a team profile |  |  |  |  |  |

A manual intervention is anything the person did outside the conversation or the page: typing at the terminal, installing `openguildkit` on the PATH, trusting the project in Codex, starting a new session to load the skill, editing a file by hand. The host version comes from the host (`claude --version`, `codex --version`, `opencode --version`, the browser's version) or from `agent_version` in the reference check.
