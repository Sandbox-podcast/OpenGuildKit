# Setup and first-use review

For: maintainers validating setup and first use on a test repository.

Baseline: `1cdf7481`, including the Express and Personalised paths shipped in #655. The [installation audit](installation-parameters.md) and its [parameter matrix](installation-parameters-matrix.md) record the current defaults and the changes proposed in #662. The screen text below remains a design to test against that audit.

## Questions by usage

Check these 17 fields against `openguildkit onboarding --questions --json` on a fresh repository.
“Ask” means part of the guided path, not a required answer. “Keep” means no dedicated step.
An earlier answer takes precedence over a default when changing paths. Review it before applying.

| Field | Individual | Team | Enterprise | Fresh draft or condition |
| --- | --- | --- | --- | --- |
| `name` | Edit if needed | Ask | Ask | Manifest or folder name. A blank name blocks review. |
| `sector` | Ask | Ask | Ask | General unless changed. Sector influences regulations. |
| `stack` | Keep | Ask | Ask | Only when no components are detected. |
| `components` | Keep | Ask | Ask | When detected, review these instead of the stack. |
| `roles` | Keep | Ask | Ask | No roles selected. |
| `personal_data` | Ask | Ask | Ask | Required. Uncertainty counts as yes. |
| `people_decisions` | Ask | Ask | Ask | Only for yes or uncertain personal data. Defaults to no. |
| `norms` | Ask | Ask | Ask | Each proposed regulation needs a decision. A refusal needs a name and a reason. |
| `patterns` | Keep | Keep | Ask | Omit to use recommendations. An explicit empty list would clear them. |
| `packs` | Keep | Keep | Ask | No extra packs beyond the recommended ones. |
| `boards` | Keep | Keep | Ask | Empty selection allows all boards to advise. |
| `research` | Keep | Keep | Ask | Project sources only. |
| `host` | Ask | Ask | Ask | Detection is a hint. The default is another agent or none. |
| `guard` | Keep | Ask | Ask | Observe: warn rather than block where supported. |
| `tools` | Keep | Ask | Ask | Detected tool names. No automatic connection. |
| `conventions` | Keep | Ask | Ask | None added. |
| `checks` | Optional in browser | Ask | Ask | No suggested command selected automatically. |

Replay each path with no personal data, then with an uncertain answer and a detected component.
Keep sector and host constant. Verify that only the second run asks about decisions affecting people and that each proposed regulation still needs an answer.
Change from Enterprise to Individual after choosing public research. The plan must still require terminal confirmation.
Repeat with a pinned organization policy: no usage choice can relax its minimums.

## Installation paths (#663)

| Screen | Proposed French copy and action | Check during replay |
| --- | --- | --- |
| Start | « Individuel », « Équipe » and « Entreprise ». When a draft exists, show « Reprendre » with its last saved step. | Start clean, interrupt after answering, then resume from a different entry point. Keep the saved answers and revision. |
| Individual (express) | Group project identity and detected environment in one screen. Review the sector and personal-data answer, then confirm the agent. Show each detected value and allow correction. | Count required decisions separately from field edits. If a legal or project-specific answer is still needed, show why before advancing. |
| Custom themes | Pick the settings to review. Show defaults and any retained answers in the final plan. | Keep one theme on its defaults and change another. The CLI and web should converge on the same resulting profile and plan. |
| Review | « Vérifier le plan ». For an existing repository, show what was found and what the plan will change. For an imported profile, show what comes from the team. | Review the plan before any project write. If a protection would be weakened, verify that the browser hands the command to the person's terminal. |

## Decisions after the audit (#660, #663)

The [matrix](installation-parameters-matrix.md) and [audit findings](installation-parameters.md#order) give the reasons for these choices.

1. Keep the sector because it changes the rules proposed. Ask about personal data because the repository cannot establish the answer. Keep the host choice because it changes files and controls. Ask about decisions affecting people only when personal data applies. Each proposed regulation still needs a decision. A refusal requires a reason, a named person and terminal confirmation.
2. Use the manifest or folder name in Express (U2). A corrected name survives interruption, remains editable and is shown again in the plan. A blank name still blocks review. The personalised path keeps the name question and the recommended base for unselected themes. Check saved or imported values in the plan.
3. Offer detected commands as optional choices (F1). Running an unfamiliar repository command requires judgment. Show the commands chosen or explicitly say that no project test will run. Read guard and hook availability from the plan (U4). The guided path checks a pinned organization policy on preview, application and recovery (S2).
4. Continue with the first request, then the [settings](settings-access.md) and [recommendations](contextual-recommendations.md). Keep the proposal to change automatic host selection (F2), the standalone terminal questionnaire (F5), the shared parameter specification (F7/F8), and any automatic execution of detected commands separate. The [replay results](onboarding-replay-results.md) track measurements still needed from people.

## First useful action (#664)

Use a disposable local repository with a small status command and a failing regression test for a missing status value. Send the first request with the installed agent, follow the ordinary review and decision flow, change the command within the accepted scope and run the test. The result is a passing test and observed status output. Record the task's relevant rule or check and where its result is shown. The installation audit found that Express keeps no project check by default. Record that outcome in the baseline, and identify any test run directly by the operator separately from a check run by the harness. No external connector or account is required by this fixture.

| Project state | Primary action | Evidence |
| --- | --- | --- |
| Ready | « Lancer ma première tâche » | Profile installed and project verification passed. Open the first request from the launch page or the Royaume. |
| Check failed | « Voir le contrôle à corriger » | Show the recorded finding and its file. After the fix, allow the person to rerun verification from the same step. |
| Human decision pending | « Voir la décision attendue » | Show the reported action and who must take it. For terminal approval, surface the existing command. |

The launch page offers a smaller exercise on an empty test repository. Choose « Essayer avec le README » and give the message to the agent. Record the time when the participant sees both the README change and the verdict of `openguildkit check`. Ask them to identify a checked rule, open the contract in Quêtes and find the test settings without documentation. Count an unanswered decision or a failed check as a stop. Creating a draft alone does not count.

A verified manual setup opens the first task from the launch page without first choosing an agent; after submitting a brief, it opens the Conseil questionnaire. A failed or outdated setup check takes the launch page back to verification or diagnostics before offering an agent request. The manual path creates a draft, not an implemented result.

The Royaume now puts the first task ahead of optional sharing. A missing host control opens Intendance. A reviewed task waiting for the person opens its Conseil even if a different task was delivered. Help and settings remain available in « Premiers pas ».

## Finding a setting after setup (#665)

| Surface today | What to check with an existing profile |
| --- | --- |
| Blueprint | Find an item deferred during setup, identify its effective value and source, then open the change preview. |
| Intendance | Check the profile and project-level configuration. Confirm the constraint and responsible role when an option is locked. |
| Arsenal | Find the current feature or tool status and its available action. Check the effect before and after the action. |
| CLI `profile` | Compare the effective value and change preview with the interface. Check which operations expose the diff, a reset or a prior value. |

Proposed setting row: label, effective value, origin, status and available action. Show active, recommended default, customised, disabled, unconfigured, out of scope or blocked as appropriate. For a locked row, use « Défini par ton organisation » and show the applicable rule. For a pending change, use « Voir les effets » before the existing confirmation. Verify reset and history actions individually before offering them.

## Recommendations during use (#666)

| Trigger | Benefit and destination | Suppress when |
| --- | --- | --- |
| A person opens a relevant tool that is unavailable | « Configurer cet outil » opens its existing Arsenal entry and explains what the tool would enable. | The tool is already available, irrelevant to the task, or restricted by the profile. |
| A team repeatedly corrects the same project convention | « Ajouter une convention » opens the existing profile workflow and explains which future work it will guide. | The convention is already recorded or the project does not allow the change. |

Use « Voir le réglage », « Plus tard » and « Ne plus me le proposer ». Replaying the same applicable context should surface a deferred recommendation again via a deliberate return to it. A dismissed recommendation stays hidden across sessions. Opening a setting leaves its normal preview and authorisation in place.

## Baseline and replay (#667)

Record the Git commit, OS, Python and browser or host version, fixture, and whether the client is a live session or an automated simulation. Start timing when the compatible environment opens setup. Record setup completion when the harness has passed verification, then record first value separately when the first request produces its observable result. Track required answers, technical decisions, interruptions, first-attempt outcomes, recovery and whether settings can be found unaided. Report against two minutes to verified Express and five minutes to first value. Keep only fixture data, elapsed times and aggregate outcomes.

| Scenario | Replay on the same fixture |
| --- | --- |
| Fresh repository, no connector | Complete Express and run the first useful action. |
| Existing repository, expert | Choose Enterprise and compare detected rules and host configuration with the plan. |
| Team profile | Import the exported fixture profile, verify its provenance and compare plans for identical inputs on each host. |
| Interrupted installation | Stop after a saved answer and resume through another entry point. |
| Recoverable error | Create a safe mismatch in a fixture host file, diagnose it and retry the reported stage. |
| Terminal approval | Preview a weakened protection and verify that the real user must confirm it in their terminal. |

Use the [setup guide](onboarding.md) for the manual protocol. The automated baseline is `tests.e2e.test_onboarding` for CLI and host fixtures and `web/tests/e2e/project.spec.ts` for browser flows. Script duration measures the harness used for the test. Record user elapsed time only from an observed session.


## Observed baseline

### Windows replay on 2026-12-17 (#753)

On the branch based on `1e181716` with the plan comparison changes, Python 3.12.7 ran both `tests.e2e.test_onboarding` cases in 50.030 seconds. This measures the test runner only.

`python examples/host-validation/rehearse.py` completed scoped passes for product, engineering, QA, marketing and security. The security objection to product remained open (zero resolved). The agent could not clear it. Evidence was insufficient and approval remained false. The Windows replay stopped before a terminal decision. No completion or closure is credited.

The local Codex CLI reported 0.153.4. Claude Code and OpenCode were absent from PATH. The replay used prepared inputs and launched no host. It contributes zero of the twelve live comparison sessions and cannot establish that a host lacks delegation. Browser observation, first-use timing, the README change and the unaided return to a deferred setting still require a participant.

### Earlier baseline

The two CLI end-to-end tests passed on Windows with Python 3.12.7 in 58.870 seconds total. Their scripted fixtures exercise Codex, Claude Code, OpenCode and Gemini CLI configuration, draft resumption between entry points, and team profile reuse. They use host fixtures and do not launch live agents. No user timing, first useful result, or live terminal approval was measured by these tests.
