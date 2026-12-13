# Setup replay results

For: maintainers who validate the setup and the first use, and who repeat the replays after each lot of [#660](https://github.com/Sandbox-podcast/OpenGuildKit/issues/660).

[Issue #667](https://github.com/Sandbox-podcast/OpenGuildKit/issues/667) stays open for [observed sessions](#time-one-observed-session). The [installation audit](installation-parameters.md) lists the parameters the scenarios touch. The protocol and the scenario table come from the [setup and first-use review](onboarding-first-use-review.md).

## After #713 and #717: 13 December 2026

**38 expected results, 2 not applicable.** These are scripted checks, not 38 users or 38 successful installations. On the product at `2ad6419a` with this revision of the replay script, a harness requires both the project and host checks to pass. A first request means a recorded and readable **draft**, not a useful result. Each duration runs from setup start. Ranges include only reached milestones.

| Scenario | Answers / technical decisions | Verified (s) | Draft (s) | What happened |
|---|---:|---:|---:|---|
| `fresh-express` | 4 / 1 | 8.67 to 10.21 | 11.38 to 12.99 | All five passed on the first attempt. |
| `expert-personalised` | 9 / 6 | 13.25 to 13.38 | 16.08 to 16.20 | All five detected the existing test script. |
| `team-profile` | 1 / 0 | 6.32 to 6.66 | 9.49 to 9.80 | All five kept the source and matched its planned files. |
| `interrupted` | 4 / 1 | 10.59 to 11.16 | 13.92 to 14.17 | All five kept the answers and resumed at `q:personal_data`. |
| `recoverable-error` | 4 / 1 | 8.87 to 9.01 | 11.90 to 12.08 | Three refused the edited file, named it and verified on retry. OpenCode and other have no settings file. |
| `terminal-approval` | 6 / 2 | Not reached | Not reached | All five refused without a terminal and wrote no profile. |
| `no-connector` | 4 / 1 | 9.76 to 9.83 | 12.61 to 12.72 | Only OpenCode and other reached both milestones. The three hooked hosts reported the missing CLI. |
| `determinism` | Not scored | Not timed | Not timed | Each host verified twice with matching plan, profile and file hashes. |

- **CLI:** Windows 11 build 26300, Python 3.14.0, Node 24.12.0. Run `python scripts/onboarding_replay.py --json --host HOST` for each of `claude-code`, `codex`, `gemini-cli`, `opencode` and `other`. Five processes ran concurrently with temporary homes and disposable repositories. This run measures the fixtures under load, not a speed change against older runs. The test PATH had no live agent binaries.
- **Reading the JSON:** `matches_expectation` is `true` for the expected outcome, including a required refusal, `null` for an inapplicable fixture and `false` for a regression. The script exits 1 on any mismatch. An unreached time is `null`. A retry is never a first-attempt success.
- **Web:** Chrome 158.0.8127.109, Playwright 1.65.2. After building `web/`, `npm run e2e:project -- --grep "setup|deferred"` passed all four cases: guided setup, Claude Code Express with simulated terminal interaction, Codex Express keyboard recovery and a deferred setting. Node resolved the per-run `ogk-<24 hex digits>.localhost` names to loopback locally.
- **Still unmeasured:** No participant or live agent took part. Neither the two-minute Express target nor five minutes to the first useful change is established. Abandonment, unaided setting discovery, real approval and human recovery remain unknown.

## Original baseline conditions

| Item | Value |
|---|---|
| Commit | `b9d43448` (`main` on 11 December 2026) |
| System | Windows 11 (10.0.26300) |
| Python, Node, npm | 3.14.0, 24.12.0, 11.19.0 (the lockfile of `web/` installed with this npm; see [the lockfile with npm 10](#the-web-lockfile-with-npm-10)) |
| Browser | Google Chrome (`PW_CHANNEL` default `chrome`), Playwright 1.65 |
| Host versions | Claude Code 2.1.341. Codex, OpenCode and Gemini CLI are not installed here. |
| Fixture | A disposable repository holding one line of `AGENTS.md`; the expert replay adds a `package.json`. No secret, no customer data. |
| Client | Automated simulation: separate `openguildkit` processes and a Playwright browser. No live agent session and no person. |

All durations below are the script's. They leave out reading, thinking, the agent's answer time and the browser's human pace. They are not a user's time and must not be compared with the targets as if they were.

## What was run

| Replay | Command | Result |
|---|---|---|
| CLI end-to-end, four hosts and team profile | `PYTHONPATH=src python -m unittest tests.e2e.test_onboarding` | 2 tests passed in 29.8 s. |
| Web journeys, guided setup, Express with Claude Code, Express with Codex | `cd web && npm run build && npx playwright test -c playwright.project.config.ts project.spec.ts -g setup` | 3 passed in 17.7 s. |
| The whole project interface | `npm run e2e:project` (48 tests) | 27 passed, 3 failed, 18 not run once a failure stopped the run. Run again without the failing test: the 37 other tests of `project.spec.ts` passed. |
| The scenario replay | `python scripts/onboarding_replay.py` (all scenarios, five hosts) | See below. |

The three failures (`project-sweep.spec.ts` in Pro style on desktop and mobile, and "says a refusal in French by its code") come from the environment: Playwright's `route.fetch` runs in Node, which cannot resolve `ogk-….localhost` on this Windows machine (`getaddrinfo ENOTFOUND`). The refusal test then finds no dialog. The same tests passed their RPG variants, which do not call `route.fetch`. This is not a setup regression, but it means this machine cannot confirm those three.

### The web lockfile with npm 10

`npm ci --ignore-scripts` passed with npm 11 (Node 24). The author of the baseline reported that npm 10 under Node 22 rejects the lockfile, and that is reproduced here with `npx npm@10 ci --dry-run`: `npm ci` can only install packages when your package.json and package-lock.json are in sync, and it lists `@typescript/native@7.1.0-dev…` and its eight platform packages as missing. The lockfile pins `@typescript/native` to `typescript@7.0.2`. Three packages declare it as an optional peer with the range `>=7.1.0-dev.20261009.1 || >=7.1.0-beta <7.1.0-dev`, which `7.0.2` does not satisfy. npm 11 leaves that unsatisfied optional peer alone; npm 10 tries to add a prerelease and finds the lockfile out of sync. `web/package.json` allows Node `^22.12.0 || ^24.0.0` and does not name an npm version, so Node 22 with its bundled npm 10 cannot install. Workaround: `npx npm@11 ci --ignore-scripts`. A durable fix is for the maintainers: pin the peer's range with an `overrides` entry, or name an npm version in `engines`.

## Scenario results

The replay is `scripts/onboarding_replay.py` (`--json` is the default output; `--host` and `--scenario` narrow it). It records step names, durations, counts and hashes, never the content of a file. "Questions" counts `--answer` calls. "Technical decisions" counts the answers that are not identity (name, sector, personal data): for Express, the host.

| Scenario | Replayed | Result on the current version |
|---|---|---|
| Fresh repository, Express | Yes, five hosts | Verified in 3.1 to 4.5 s of script time; the product's own `seconds_to_first_check` reads 3 to 4 s. 5 questions, 1 technical decision, first attempt succeeded on every host. |
| Existing repository, expert (every chapter) | Yes, five hosts | 9 questions, 6 technical decisions, verified in 4.5 to 6.4 s. Choosing only the chapters `projet` and `regles` asked nothing more than Express on this fixture, so the replay uses every chapter. |
| Imported team profile | Yes, five hosts | 1 question (the name), 0 technical decisions, verified in 2.1 to 2.7 s. The import records its source, and the plan's files equal the source repository's. |
| Interrupted installation | Yes, five hosts | After two saved answers a new process reads the same draft (same revision and answers) and resumes at `q:personal_data`. It then finishes at the first attempt. An interrupted apply (kill during write) was not replayed. |
| Recoverable error | Yes, three hosts with a host file (Claude Code, Codex, Gemini CLI) | Editing the host file after the preview makes `--connect` refuse with `OGK-ONBOARDING-028`, naming the file and the value to accept; retrying with it takes 0.3 to 2.9 s and verification passes. OpenCode and `other` write no host settings file: not applicable. |
| Terminal approval | Yes, five hosts | Declining the GDPR regulation lists `regulation gdpr-personal-data no longer active` in `weakens`, `needs_terminal` is true with a command, and `--apply` without a terminal fails with `OGK-ONBOARDING-025` and writes no profile. The web journey "hands a profile change that weakens a protection to the terminal" passed. |
| No connector | Yes, five hosts | With no `openguildkit` command on `PATH`, Claude Code, Codex and Gemini CLI finish `--connect` but verification does not pass: their hooks cannot run the command. OpenCode and `other` pass: they need no hook. The preview already says so under `human_actions` (`path`). |
| Same choices, same result | Yes, five hosts | Two empty repositories with the same answers give the same plan fingerprint and the same hashes for the profile, `AGENTS.md`, `CLAUDE.md` and each host file, on every host. The browser snapshot against the agent path is `tests.e2e.test_onboarding`. |

Per host, script time to a verified harness stays between 2 and 7 s; the spread between runs (for instance 3.6 s to 7.9 s for the same Express path on `other`) is the machine's, so repeat a run before reading a difference of one or two seconds into it.

## Replay after #663 to #666

Ran all eight scenarios for five hosts on `2325ba74`, with Windows 11, Python 3.14.0 and Node 24.12.0. The CLI simulated the hosts' settings and hooks. This session could not find the Claude Code, Codex or OpenCode binaries on PATH. The hosted web journeys passed on this commit ([GitHub Actions](https://github.com/Sandbox-podcast/OpenGuildKit/actions/runs/48765530527)).

| Scenario | Result on `2325ba74` |
|---|---|
| Fresh repository, Express | All five verified on the first attempt. Five questions and one technical decision. The script took 4.7 to 6.5 s to verify the harness and 5.6 to 7.4 s to record the first request. |
| Existing repository, expert | All five verified on the first attempt. Nine questions and six technical decisions. Verification took 6.6 to 7.0 s. |
| Imported team profile | All five plans matched the source. One question and zero technical decisions. Verification took 3.0 to 3.1 s. |
| Interrupted installation | All five retained their draft and resumed at the personal data question. Each finished on the first attempt. |
| Recoverable error | The three hosts that write settings each reported the changed file. The retry succeeded and verification passed in all three cases. |
| Terminal approval | All five required a terminal. The call without one was refused before writing the profile. |
| No connector | The three hosts with hooks did not pass verification without the CLI on PATH. Both hosts without hooks passed. |
| Same choices, same result | All five produced matching plans and files on the two runs with the same answers. |

These script timings report the time to create a first task draft. The two-minute and five-minute targets still need an observed person using a live host.

## Replay after #665 and #666

Ran all eight scenarios for five hosts on `9b530512` (`main` after the settings page of [#665](https://github.com/Sandbox-podcast/OpenGuildKit/issues/665)). The same CLI is used by the recommendations integration of [#666](https://github.com/Sandbox-podcast/OpenGuildKit/issues/666) (#685), which changes only the web page. Windows 11, Python 3.14.0, Node 24.12.0, Claude Code 2.1.341. Codex and OpenCode are not installed, so their files and checks are simulated as before.

| Scenario | Result on `9b530512` |
|---|---|
| Fresh repository, Express | All five verified on the first attempt. Five questions and one technical decision, as before. 5.0 to 7.1 s to a verified harness, 5.9 to 8.0 s to the first request. |
| Existing repository, expert | All five verified on the first attempt. Nine questions and six technical decisions. 7.0 to 7.1 s. |
| Imported team profile | All five plans matched the source. One question and zero technical decisions. 3.1 to 3.3 s. |
| Interrupted installation | All five kept their draft in a new process and resumed at `q:personal_data`. |
| Recoverable error | Claude Code, Codex and Gemini CLI each named the edited file (`OGK-ONBOARDING-028`). The retry passed in 0.5 s, then verification passed. Not applicable to OpenCode and `other`. |
| Terminal approval | All five refused the plan without a terminal (`OGK-ONBOARDING-025`), wrote no profile and gave the terminal command. |
| No connector | Same as before: the three hosts with hooks fail verification without the CLI on `PATH`. OpenCode and `other` pass. |
| Same choices, same result | All five produced the same plan and files on two runs. |

The setup asks the same questions as before #665 and #666: five for Express, nine for the expert path. Those lots added ways to find and change a setting after setup. They did not move any question out of it. So the hypothesis of #666, that a recommendation at the moment of need saves a decision at installation, is not shown yet. It needs a setup question moved to a recommendation, then this table again. The time to find a setting without documentation is still a measure that needs a person ("Cannot be replayed here").

## Express and first request on 12 December 2026 (#663, #664)

On Windows 11 build 26320 with Python 3.12.7 and Node 22.20.0, replayed fresh Express on `c4850871` and all eight cases on `88ad701e` with `python scripts/onboarding_replay.py --json`. Five configurations per row. The three Chromium journeys for guided setup, Claude Code and Codex passed, including keyboard recovery and reaching the first request before sharing. Browser confirmation used a fixture. No live agent or participant took part.

| Scenario | Before on this machine | After |
|---|---|---|
| Fresh Express | Five answers, one technical decision. Verified in 5.09–6.13 s. | Four answers including the choice of Express. The three remaining questions cover sector, personal data and host. One technical decision. All five verified on the first attempt in 3.86–4.75 s and recorded a draft in 4.56–5.54 s from start. |
| Existing repository, expert | — | Nine answers, six technical decisions. All five verified in 6.03–7.33 s. |
| Team profile | — | All five retained the source and matched its plan. One answer, zero technical decisions. |
| Interrupted | — | All five kept the draft across processes and resumed at `q:personal_data`. |
| Edited host file | — | Three refusals named the file (`OGK-ONBOARDING-028`). All three retries verified. No host file for OpenCode or other. |
| Weakened protection | — | All five returned the terminal command and refused to write a profile without approval (`OGK-ONBOARDING-025`). |
| No CLI on PATH | — | Three hosts with hooks failed verification. OpenCode and other passed. |
| Determinism | — | All five produced matching plans and files on repeat runs. |

The detected name removes one answer. These times include concurrent test activity. Use the [README exercise](onboarding-first-use-review.md#first-useful-action-664) to measure the two targets with a newcomer. Stop the second timer when they see the change and the check verdict. The draft time above only measures task creation.

## First useful result

The automated replay cannot measure it. An observer can [time an actual session](#time-one-observed-session). "First useful result" in [#664](https://github.com/Sandbox-podcast/OpenGuildKit/issues/664) is an agent doing the first request in a session, which needs a live agent and a person. The replay records a proxy under a separate name, `first_request_recorded`: the first request becomes a task draft (`task new`, then `task show`), 0.5 to 1.5 s after verification. It tells that the repository accepts a first request, nothing about its usefulness. Claude Code is installed here but its model call would need an account and a person at the keyboard, so no live session was played. Codex and OpenCode are not installed.

## Original comparison against the targets

| Target | Script time | Reading |
|---|---|---|
| Express under 2 minutes | 3 to 5 s | Met by a wide margin on script time, but the time a person spends reading the five questions and the plan is not in it, and neither is the install of the agent. Only an observed session can say whether two minutes hold. |
| First value under 5 minutes | Not measured | Needs the live session above. |

## Cannot be replayed here

| Case | Cause |
|---|---|
| First useful result with the agent | A live session of Claude Code, Codex or OpenCode with a person. |
| Codex and OpenCode with their real binaries | Not installed on this machine; the replay covers their files and checks only. A Codex session also needs the project trusted and its hooks reviewed in its own screens. |
| User time, abandonment, finding a setting without documentation | They need observed people. The automated replay did not observe them. An unknown count is not zero. |
| Terminal approval typed by a person | The replay proves the refusal without a terminal; the typing needs a TTY and a person. |
| The three web tests that need `route.fetch` | The host name `*.localhost` does not resolve in Node on this Windows machine. |
| Web install under Node 22 | npm 10 rejects the lockfile (see above). |

## Original follow-up notes

- Repeat `python scripts/onboarding_replay.py` and the web journeys after [#663](https://github.com/Sandbox-podcast/OpenGuildKit/issues/663) and [#664](https://github.com/Sandbox-podcast/OpenGuildKit/issues/664), which are still open, on the same fixture, and add the result after the ones above.
- The CLI cannot accept the preselected patterns: `--answer patterns --value null` is refused (`OGK-ONBOARDING-032`) and `[]` means none, which weakens the plan. In the complete path an agent must either send the list or stop at that question. The replay records such a question in `questions_without_a_sendable_default`.
- A Codex file that sets `web_search` to anything but `disabled` is refused with `OGK-HOST-007` and asks the person to edit it: that error is not recovered by `--connect CHANGES`.

## Automated checkpoint on `c4850871` (#667)

Ran `python scripts/onboarding_replay.py` on Windows 11 build 26300, Python 3.14.0, Node 24.12.0. Temporary home and repository, no agent binary or installed OpenGuildKit on the test PATH. The CLI shim was present except in the no-connector case. This is the main branch before [#686](https://github.com/Sandbox-podcast/OpenGuildKit/pull/686), not a measurement of that change.

| Scenario | Script evidence across the five host configurations |
|---|---|
| Fresh Express | 5/5 verified at the first attempt, 5 answers and 1 technical decision. Verification / draft in seconds from start: Claude Code 7.726 / 8.681, Codex 5.151 / 6.083, Gemini CLI 5.408 / 6.358, OpenCode 5.397 / 6.354, other 5.460 / 6.490. |
| Expert / team / interrupted | Expert: 9 answers, 6 technical decisions. Import: 1 answer, 0 technical decisions, 5/5 retained source and matched its planned files. All 5 interruptions kept the draft and resumed at `q:personal_data`. |
| Error / terminal | All three applicable retries verified after `OGK-ONBOARDING-028` (0.529–0.591 s); OpenCode and other have no settings file to edit. All 5 weakened plans requested terminal approval and wrote no profile without it. |
| No connector | The verify command exited 0 in all 5 cases. The actual check failed for Claude Code, Codex and Gemini CLI, and passed for OpenCode and other. Read the verdict, not the process exit code. |
| Repeatability | Matched the plan fingerprint and generated file hashes including the profile in both runs for each host. |

The [web job on the same revision](https://github.com/Sandbox-podcast/OpenGuildKit/actions/runs/48845425256/job/150196456439) passed 50 project tests on Ubuntu, Python 3.15.2, Node 24.22.3, Playwright 1.65.2, Chrome channel (browser build unknown). This is CI evidence, not a local browser session. **No participants or live agents were timed. Neither human target has a measured outcome.**

## Comparing future replays

From the next checkpoint, the script counts every command in the target repository through the passing verification, including questionnaire discovery, draft reads and a team profile import. It excludes any later reference probe from that first interval. The first request interval uses the same start and includes the probe, creation and retrieval of the draft. Earlier results above used a subset of steps for setup and included the probe: rerun both revisions with the same timing method before comparing them. A failed verification no longer starts a draft, and an unreached milestone has a null time.

## Time one observed session

Use a disposable fixture, no real data, and an already compatible setup. In a separate terminal on the revision under test, an observer runs:

```sh
python scripts/onboarding_replay.py --observe --host codex --scenario fresh-express
```

Choose one host and scenario per run. Repeat with `claude-code` and `opencode`, both in the host and through the web UI. The observer enters actual versions, or `unknown`; choose browser `none` for the host alone. This mode does not start any agent, install anything or record free text. Prompts go to stderr; stdout holds one JSON report.

1. Press Enter when the person opens setup, then when verification passes. The second interval **does not restart**. Include reading, decisions, recovery and agent time.
2. On the [first useful action](onboarding-first-use-review.md#first-useful-action-664), press Enter only when the person sees both the requested change and a passing check. A draft is not enough. At either milestone, enter `blocked` for an unresolved obstacle or `abandoned` if the person decides to stop. Never count an interrupted setup that later resumes as abandonment.
3. Count answers and technical decisions as above. Record whether setup worked first time, recovered after an error, failed or never reached an attempt. Ask the person to find the test settings without documentation; use `untested` if not attempted.

Report completions, blocks and abandonments per host separately. A missing milestone is `null`, never zero or a success. Only fresh Express is scored against **<120 s**. First value is **<300 s from opening setup**. Keep observed results apart from automated times.

### Compare observed sessions

Save each observer JSON report separately, including blocked and abandoned sessions. Then combine the local reports
without running a replay or an agent:

```sh
python scripts/onboarding_observations.py reports/codex-express-01.json reports/codex-express-02.json
```

The summary groups by revision, operating-system family, host and version, browser and version, and scenario.
It reports outcomes, where sessions stopped, question and decision counts, recovery, unaided setting discovery,
and medians across **measured** milestones only. Each target shows the cohort size, measured hits and misses,
and sessions without a timing. A session ending before first value is not a measured miss or a success. Report
its stop separately and show both the measured and cohort counts. Compare these targets only for sessions run in
an already compatible environment as described above; the script cannot certify that condition or user population.
Do not compare a median alone across cohorts or machines. The two-minute target does not apply outside fresh
Express, and exactly 120 or 300 seconds does not meet the respective target. The summary omits input file names,
free text and device-specific platform details. It rejects scripted replays and inconsistent reports. A report with
an unknown revision is not evidence about a named release. Keep raw reports local and use test data only.
