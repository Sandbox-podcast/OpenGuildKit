# Build and deploy a project harness

For: a team lead configuring a repository, or an agent guiding that person through setup.

Open the guided page with `openguildkit init --web`, or ask your coding agent to set up OpenGuildKit. Both begin with the repository's detected settings and share a resumable draft. Use the complete path to review every choice.

## Express setup in the browser

1. **Answer the questions.** Enter the project name, sector, data and agent. Review each proposed regulation on the same screen. Remaining settings keep their defaults.
2. **Confirm the plan.** Review the rules and files, resolve any conflicting packs and confirm installation. OpenGuildKit applies the plan, installs the agent settings and runs the project checks in sequence. Reopen the setup to resume an interrupted installation or retry after fixing a reported problem.
3. **Send your first request.** Copy the request into a new agent session at the repository root. In Codex, trust the project and review the hooks if prompted. The project check verifies the installed settings. Checking the skill from the agent and sharing the configuration through Git are available on the last screen.

## Start or resume in an agent

If the agent does not have the OpenGuildKit skill, install it once with `openguildkit integrations --user --host HOST`. Use `codex`, `claude-code` or `opencode`. Other hosts that load Agent Skills from `.agents/skills` can use `other`. Start a session in the project and ask to set up or resume OpenGuildKit. The skill uses these commands.

| What the person wants | Command |
| --- | --- |
| See the current question or deployment stage | `openguildkit onboarding --json` |
| Record an answer and advance | `openguildkit onboarding --answer FIELD --value VALUE --revision REV --json` |
| Answer for a proposed regulation | `openguildkit onboarding --answer norm:ID --value yes --revision REV --json`. A refusal uses a JSON object with `answer: no`, `by` and `reason`. |
| Read the whole questionnaire | `openguildkit onboarding --questions --json` |
| Review planned files, requirements and host coverage | `openguildkit onboarding --preview --json` |
| Apply the exact plan after the person confirms it | `openguildkit onboarding --apply PLAN --json` |
| Connect the host, verify the project and check the installed skill | `openguildkit onboarding --connect --json`, then `--verify --json`, then `--probe --json` from the agent. |

`REV` is the latest draft revision. Another session's edits require reading the draft again. `PLAN` is the preview's confirmation identifier. It changes if the approved answers, the generated plan or a file it touches changes. Review the current plan in that case. An interrupted apply uses its original confirmation. Reopen `init --web` during deployment to continue at the saved stage. Once the reference check passes, open the project dashboard with `openguildkit ui`.

OpenCode loads the project skill from `.agents/skills` and instructions from `AGENTS.md`. The current integration does not install an OpenCode edit hook. The setup shows which controls depend on the CI or on a person's decision. See the [host coverage guide](host-coverage.md).

## Reuse a team profile

From the source repository, save `openguildkit profile export` as an answers file. In the new repository, choose **Importer un profil d’équipe** in the guided page or run `openguildkit onboarding --import PATH --revision REV --json`. Review the imported settings and settle any local questions before applying. The deployed identifier and the optional source fingerprint appear in the launch page and `openguildkit projects --surfaces --json`.

### Compare two deployments

Run `openguildkit projects repo-a repo-b --team-profile team-profile.json` with the reference file from `openguildkit profile export`. Add `--json` for a report that omits settings values and host configuration details.

The team fingerprint is the hash of the supplied answers. The imported fingerprint comes from each repository's onboarding receipt. The deployed project fingerprint records the project profile at onboarding, and the current fingerprint comes from `.openguildkit/project.json`. The two can differ after a local profile change. A missing receipt leaves the imported and deployed fingerprints unknown.

The comparison lists differences for the portable fields present in the team file. Review each difference in the project's profile. Host control status comes from the same checks as `host check` on this workstation. Run the diagnostic command in the report for the cause of a missing control.

Agents can record an environment problem with `openguildkit task report-environment TASK --phase implementation --kind access-refused --cause "The repository account cannot read the test service"`. Use `task show TASK --full` for the recorded causes. The team profile inventory lists the tasks, phases and incident types, including for tasks that remain open.

## Verify the four entry points

Use a project with a pre-existing `AGENTS.md` and an empty comparison project. In each of Codex, Claude Code and OpenCode, start the express path, confirm the name and sector, close the session before the personal data question, and open a fresh session in the same folder. Confirm that the name is present and the data question comes next. Finish the answers, inspect and approve the preview, connect the host, and run the reference check from its installed skill. The probe reports the host, and the draft records the project and host check results. Reuse an exported team profile in the comparison project and verify its source fingerprint.

For the browser leg, start the same project with `init --web`. After recording the name, close the page or clear browser storage and reopen it. The draft must still resume. A command in the terminal can update the same draft before reopening the page. After approving the plan, reload in the launch stage and verify that the connection progress is retained. The [automated test commands](testing.md) cover the project and host contracts with a separate CLI process and the guided page in Playwright. For a live run, record the installed host version, time to the first successful check and any manual intervention.
