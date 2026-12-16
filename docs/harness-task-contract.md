# Task contracts for the harness

For: maintainers designing the next task workflow.

This proposal depends on the team onboarding model and the phased harness roadmap. It defines what each surface reads, where the guard makes its decision and what the first end-to-end fixtures must prove.

## Task intent and obligations

[Issue #623](https://github.com/Sandbox-podcast/OpenGuildKit/issues/623) proposes a versioned task contract with a goal, rationale, stable acceptance criterion IDs, proposed action scope and references to onboarding decisions. Keep task intent, resolved policy and execution evidence as separate records. A task author can propose the first record. The harness resolves the second from the trusted profile and catalog. The third accumulates as work proceeds.

Resolve each obligation to its ID, trigger, reason, prerequisites and satisfying evidence. Use the same projection in CLI JSON, the web interface and the agent skill. An unknown fact only blocks a step that needs it. For example, an unanswered client-data question can block approval of a customer export while leaving read-only inspection available. A routine change under an existing policy can go directly to its applicable checks. Both paths go through the same completion check.

Read the local task contract with `openguildkit task obligations ID --json`. Its intent lists the goal and criteria. Each obligation reports its trigger, state, prerequisites and expected evidence.

Open an explicit intent with `openguildkit task new "Show the request status" --criterion "Each customer sees only their own requests"`. Repeat `--criterion` to add criteria. The task page offers the same option and reads the obligation projection on demand. A person changes the intent with `openguildkit task revise ID --add-criterion TEXT --by INITIALS --reason WHY` and confirms the task ID at their terminal. A changed goal, proposed scope or invoked decision requires a fresh consultation. A changed criterion renews the approval. The result template uses the stable criterion IDs.

Use the current task reader and profile fingerprint as migration boundaries. Read existing tasks with the existing lifecycle and preserve old decision payloads byte for byte. If issue #618 adds an `abandoned` state, preserve it as a terminal outcome with its history and the person's recorded decision. An abandoned task does not count as a successful completion. Preview obligations for a new contract before adoption. When a profile or intent change alters the approved scope or required controls, show which decision needs renewal. Preserve compatible evidence whose inputs still match.

## Start a task from OpenSpec

Preview a local OpenSpec directory before creating a draft. The preview lists each criterion with its
file and line, alongside scenarios that need clarification. It reads Requirements, ADDED and MODIFIED
sections with structured GIVEN or WHEN and THEN steps. Review the source revision and copy it to
`--confirm` only when the proposed criteria are ready.

```sh
python scripts/import_openspec_task.py openspec/changes/report
python scripts/import_openspec_task.py openspec/changes/report --project . --id report --goal "Show the report" --confirm SOURCE_REVISION
```

The draft uses the usual task contract and records the source digest in its rationale. Repeating the
same import with the same task ID leaves the draft unchanged. A different source revision requires
explicit task revision. Imported criteria are pending work and carry no execution evidence.

## Feature plans

[Issue #788](https://github.com/Sandbox-podcast/OpenGuildKit/issues/788) groups several task contracts under one request. Only the read-only preview is available today.

### Preview a local plan (A1, shipped in [#816](https://github.com/Sandbox-podcast/OpenGuildKit/pull/816))

In an initialized project, run `openguildkit task preview-plan --file tests/fixtures/feature-plan.json` with the [CSV export example](../tests/fixtures/feature-plan.json). The CLI reads JSON and returns stable task IDs, scopes and dependency stages: `a`, then `b` and `c` in parallel, then `d`. Duplicate IDs, unknown references and cycles produce a diagnostic. The preview always reports `authorized: false`. It never saves a plan, creates tasks, approves work or starts an agent.

### Propose and approve a revision (A2, proposed)

The host proposes a draft with stable plan and task IDs, dependencies, expected results, criteria, checks and suggested agents. Show why work is blocked and name an available host capability for each suggested assignment. The person can edit the proposal and override assignments before approval.

Validate the whole dependency graph before writing task records. Keep a draft separate from executable tasks. Repeating the same save with the same plan ID and content returns the same revision. A different proposal against an older revision is refused with the current revision to review.

Resolve obligations from the trusted project profile and board findings. Present the plan, per-task obligations and remaining blockers together. A terminal approval binds the revision, resolved scopes and policy. A shared decision can satisfy only those obligations it explicitly covers. A required role signature or unresolved blocker still applies to the relevant task.

When two people approve different revisions concurrently, each approval references one exact revision. Only the current approved revision may be published, and publication must never combine task records or approvals across revisions.

For amendments, show changed scope, criteria, dependencies and applicable controls. Preserve previous approvals and evidence with their original revision. Require approval of the amended scope before it can run. Keep existing single-task records and approvals readable through their current paths.

### Publish and hand off work (A3, proposed)

A host without delegation can take ready tasks in sequence. Publish approved task contracts with the existing dependency semantics. Validate all records before making them visible to the host. A retry of an interrupted publication must reuse the same IDs and expose ready work only after the approved revision is fully recorded. The host rereads readiness before dispatch and passes the task scope, controls and approved revision to each assignee. Report proposed assignments separately from confirmed handoffs.

### Verify the grouped result (A3, proposed)

CLI and Quêtes should read the same progress projection. Report the plan revision, task readiness, assignees, blockers and links to current evidence. Completion requires both the outcomes of the relevant tasks and the end-to-end checks for the original request.

Use the CSV export example from #788. First approve the column and access contract. The export and button tasks can become ready after that contract is complete, and the download test waits for both. Run the same fixture with several available agents and with a single agent. Also cover an invalid dependency, an interrupted retry and a scope amendment after approval.

## One audit per feature

[Issue #624](https://github.com/Sandbox-podcast/OpenGuildKit/issues/624) uses review angles within a single audit. The policy supplies required angles and human approvals. The agent can add relevant skills in the same session and must record what it used. An audit records each finding, its angle, evidence IDs and unresolved objections. One evidence ID can support findings from multiple angles. An absent required angle remains visible and blocks completion under an enforcing policy.

Project setup should preview the mapping from historical boards to angles and report every role-based approval that must still be obtained. Existing review records remain readable in their original form. The CLI and web read the same audit projection. Verify it on an agent host without delegation using an authentication change with security and QA angles, and a simple change with one angle.

Run `task template ID --audit` after consultation. Fill the shared evidence list and the findings for each angle. The evidence positions count from one across the audit. Record the skills used per angle and submit with `task review ID --audit FILE`. The review uses the same required boards, blockers and role approvals that the profile already defines. Read the audit with `task obligations ID --json` or from the task contract in the web interface.

## Approved scope for sensitive work

[Issue #625](https://github.com/Sandbox-podcast/OpenGuildKit/issues/625) extends the short-lane scope check to sensitive tasks with an opt-in policy. Resolve component names to project-relative paths and list explicitly approved generated outputs before approval. Canonicalize the scope and bind it and the policy fingerprint to a new version of [the decision payload](../src/openguildkit/decisions.py). Display the resolved scope at the person's approval entry point. An old payload remains verifiable under its own version. If the current policy requires explicit scope, ask for a new scoped approval before applying that policy to the task.

Use one path classifier for [the local guard](../src/openguildkit/guard.py) and [CI](../src/openguildkit/guard_ci.py). CI evaluates against trusted policy and the scope sealed at approval. Treat a rename as a removal and an addition, and evaluate both paths. Additions and generated files follow the same resolution rules. A host without a local edit hook relies on CI for enforcement. Test a monorepo component, an approved generated file, a rename out of scope, and an older signed approval.

## Verification and resumption

[Issue #626](https://github.com/Sandbox-podcast/OpenGuildKit/issues/626) links criteria to `task verify` and `task result`. A proof entry identifies the criterion, check, delivered revision, relevant profile and check fingerprints, and the result. For a required human check, identify the proof and decision needed. Keep failed, inaccessible and waiting-for-human states distinct. An excerpt from a failure should identify the relevant criterion and control. Keep raw logs separate from the shared record.

Reuse a proof only while its required inputs match. A new revision or a changed check invalidates the dependent proof. A bounded retry budget for automatic checks comes from policy. Human approvals remain explicit. Use the customer export at `examples/request-status` to verify allowed and denied access with synthetic data, and verify that completion refuses a missing or stale required proof. Use the evaluation protocol from issue #630 for the controlled replay. When the task filter for `scripts/agent_cost.py` from issue #599 is available, use it to report cost per completed task, repeated passes, insufficient-evidence verdicts and interventions outside required human decisions.

In `task result`, link an intent criterion to a configured command through `"verified_by": "command:1"`. Commit the delivered files before `task verify`. The proof records the revision and the fingerprints of the command, profile and log. When the check still has current proof, a new verify run reuses it and runs the other checks. Commit any correction and verify again before closing. `task obligations` reports which criterion is waiting on a check and shows an excerpt for failures. A declaration of success linked to a command stays in `remaining` while the proof is missing, inaccessible, unavailable or stale. A failed proof marks the criterion failed. The task sheet reads the same verdict, command, revision and failure excerpt under « Consulter le contrat de la tâche ».

### Scripted check of criterion status (#637)

On 12 December 2026, `python examples/host-validation/evaluate.py replay --repeat 3` used the same fixture, profile and CLI settings on Windows with Python 3.12.7. Each cell gives the median and range in seconds. All three runs of each scenario verified on each revision.

| Scenario | Baseline `c4850871` | `88ad701e` during tests | `88ad701e` after tests | Completion |
|---|---|---|---|---|
| request-export | 5.965 (5.228–7.365) | 7.427 (7.415–8.267) | 5.244 (4.826–5.939) | Unknown without an interactive terminal |
| short-status | 0.368 (0.345–0.427) | 0.515 (0.498–0.545) | 0.359 (0.340–0.398) | All completed |

The timings vary with concurrent work. The replay used prepared answers. A live comparison under the [host protocol](../examples/host-validation/protocol.md) remains open. The regression in [the task journeys](../tests/test_task_journeys.py) checks the contract itself before verification, after a failed command, after a new revision and after verification succeeds.

Set `profile set verification-retries N --by INITIALS --reason WHY` to allow N additional attempts after a command fails. The count survives a change of Git revision and clears when the command passes or a new approval starts. An exhausted check keeps its failure and log while other checks run. A person reviews the failure and can renew the approval. Unset the cap with `profile set verification-retries none`.

## Budget visibility

[Issue #627](https://github.com/Sandbox-podcast/OpenGuildKit/issues/627) extends `task progress` with elapsed time and optional host observations. Keep the start time with the task and attach a source to each observation. Expose a deadline only when supplied by the host or pilot, and calculate remaining time from it. Expose token usage and the limit only when supported by the host. An unavailable value is distinct from zero or unlimited.

Keep budget exhaustion distinct from human wait, early stop and tool failure. Save the verified result and what remains at a configured stop. Use the same observation contract on resume. Test a short task, a long task with a supplied deadline and an approval wait, plus a host that reports neither deadline nor tokens.

## Delivery order

1. Agree the onboarding projection and the boundary between task intent and trust policy.
2. Add backward-compatible contract and migration fixtures, then the routine and sensitive CLI journeys.
3. Integrate the audit and signed scope into those journeys, and feed the same projections to the web and skill.
4. Bind final proof to the delivered revision and replay the reference task. Add budget reporting when host observations are available.
