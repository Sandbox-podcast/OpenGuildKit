# What the historical regression tests cover

Snapshot for #754: `02a9a2353c861ba1054a1428efb16b3c97fcc72b` (14 December 2026).
The [fix ledger](../agents/fixes.jsonl) at this revision names **73 issues and 73 distinct primary tests in 51 files**.
The [earlier pass](measured-improvements.md#historical-properties) counted 72 before #689 joined the ledger.

| Review of the cited evidence | Issues |
| --- | ---: |
| E: example or fixed input/output table | 37 |
| P: same contract checked across a parameterized or generated family | 34 |
| I: indirect check of the named behavior | 2 |
| U: not reviewed | 0 |
| Total | 73 |

One row per ledger issue, in ledger order. Read the primary test and its helpers; where a companion test changes the assessment, its location follows the primary one. All paths and lines refer to the snapshot. A loop over assertions on a single fixture stays E. P includes deterministic matrices and comparisons against independent oracles, not just random inputs. I means a proxy, such as a source check instead of the installed behavior. The classification describes the cited contract, not every symptom of a compound issue or every other test in the tree. It is not a test run or a correctness proof.

## Evidence by issue

| Issue | Kind | Test locations | What the check protects |
| --- | --- | --- | --- |
| #377 | E | `tests/test_results.py:634` | Verifying the mixed-stack task again preserves its pack answers and score. |
| #378 | P | `tests/test_sensitive.py:291` | Twelve long input shapes stay under the redaction time budget; one size is not a complexity proof. |
| #379 | E | `tests/test_results.py:643` | A React pack answer marks its rule as covered in text and JSON. |
| #380 | P | `tests/test_task_list.py:51` + `tests/test_task_list.py:63` | Both date filters agree with real calendar dates, including leap years. |
| #381 | P | `tests/test_record_integrity.py:116` | Invalid decision field types produce a diagnostic rather than a traceback. |
| #382 | E | `tests/test_profile_commands.py:240` | Switching approval modes reminds the operator to apply and check host settings. |
| #383 | E | `tests/test_instruction_files.py:46` | A fenced example does not count as an active instruction import. |
| #384 | E | `tests/test_guard.py:359` | Running the CI guard outside Git gives one diagnostic line. |
| #385 | P | `tests/test_routing.py:94` | Every regulation title assigned to the legal board routes to that board. |
| #386 | P | `tests/test_routing.py:146` | Ordinary phrases and explicit framework names select different boards. |
| #387 | E | `tests/test_rule_checks.py:91` | Checking two workflows catches a missing or overly broad declaration. |
| #388 | E | `tests/test_project_mcp.py:259` | Omitted checks retain their counts, including failed checks. |
| #389 | P | `tests/test_rule_checks.py:134` | Checks reject excluded directories and accept similarly named public files. |
| #390 | E | `tests/test_results.py:92` | One recorded result stays redacted in warnings, exports and published pages. |
| #391 | E | `tests/test_alert_resolution.py:59` | Skipped dependencies do not count as checked or resolve open alerts. |
| #392 | E | `tests/test_alerts.py:231` | A reopened critical alert loses its earlier acceptance. |
| #393 | E | `tests/test_alerts.py:264` | Importing another scope does not resolve the first scope's alerts. |
| #394 | E | `tests/test_sensitive.py:370` | A mixed brief is sanitized in both the record and warning. |
| #395 | P | `tests/test_market.py:167` | Market commands reject credential-bearing source links without persisting them. |
| #396 | E | `tests/test_portal_verification.py:353` | An invalid HTTP reply leaves a readable local verification record. |
| #397 | P | `tests/test_alerts.py:76` | Equivalent supported encodings preserve the scanner and package. |
| #398 | E | `tests/test_publishing.py:667` | Absolute and relative deliverable paths identify the same share. |
| #399 | E | `tests/test_alerts.py:322` | Two advisories sharing a long package name get distinct bounded task IDs. |
| #400 | P | `tests/test_webui.py:1100` | The page applies the same file refusal to reads and task creation. |
| #401 | P | `tests/test_webui.py:348` | Generated market and task records remain readable despite their names. |
| #402 | P | `tests/test_webui.py:1166` | Invalid filenames do not produce server errors; a valid batch neighbour survives. |
| #403 | E | `web/tests/project/project.test.ts:193` | A table gives literal expected shell spellings for each input. |
| #404 | P | `web/tests/scripts/bundle.test.mjs:83` + `web/tests/scripts/bundle.test.mjs:27,42` | Flat and nested bundles obey per-file block accounting; the guides match. |
| #405 | P | `tests/test_webui.py:921` | Both alert commands require the terminal for a critical dismissal. |
| #406 | P | `tests/test_agent_native.py:206` | The fast planner assigns tests or commands across the tracked input families. |
| #407 | E | `integrations/ci/test/watch.test.mjs:426` | Only one of two interleaved watchers acquires a stale lock. |
| #468 | E | `tests/test_webui.py:1266` | A fixed MIME table wins over one conflicting host registry. |
| #485 | P | `tests/test_agent_cost.py:71` + `tests/test_agent_cost.py:91` | Splitting contiguous messages preserves turns, token totals and cost. |
| #494 | I | `tests/test_doc_links.py:78` | An AST scan detects bare documentation names, not an installed wheel opening links. |
| #495 | P | `tests/test_exit_codes.py:38` | Each documented exception has a replay with the stated exit code. |
| #496 | P | `tests/test_cli_surface.py:127` | Option position and spelling preserve CLI results for three commands. |
| #497 | P | `tests/test_entry_pages.py:101` | Both READMEs distinguish project CI from checking a central rule. |
| #516 | E | `tests/test_webui.py:1226` | Closing one pending local connection leaves no traceback. |
| #524 | E | `tests/test_workflows.py:296` | The copied command keeps its exact spelling while the label suppresses mentions. |
| #526 | E | `tests/test_profile_commands.py:537` | A tool enabled as Jira can be removed by its lowercase ID. |
| #457 | E | `tests/test_org_catalog.py:260` | The CI guard resolves a relative catalog pin against the project. |
| #520 | P | `tests/test_python_floor.py:121` | Four scripts reject a simulated older interpreter with the same concise guidance. |
| #518 | I | `tests/test_ci_jobs.py:75` + `tests/test_ci_jobs.py:59` | Port selection is checked in source, not by launching two checkouts; signal cleanup is exercised separately. |
| #458 | P | `tests/test_trace.py:145` + `tests/test_historical_properties.py:25` | Escaped and NUL-separated Git path lists preserve original filenames. |
| #525 | E | `tests/test_trace.py:235` | A later decision wins even when task ID or export ordering disagrees. |
| #510 | E | `tests/test_results.py:853` | A timed-out process preserves accented output as text. |
| #536 | E | `tests/test_project_walk.py:171` | A named file remains searchable beyond the walk limit. |
| #463 | E | `tests/test_webui.py:121` | UI preferences survive reopening a project at another origin. |
| #460 | P | `tests/test_clean_errors.py:67` | Multiple commands report unreadable structured inputs instead of silently ignoring them. |
| #502 | E | `tests/test_repo_map.py:19` | The module header supplies the generated map and architecture table. |
| #557 | P | `tests/test_storage.py:113` | File signatures agree with and without a digest despite timestamp differences. |
| #585 | P | `tests/test_approval_lifecycle.py:115` | Both standard-output aliases emit a single parseable record. |
| #586 | E | `tests/test_profile_commands.py:320` | A neutral profile edit does not reannounce an already void approval. |
| #582 | P | `tests/test_catalog_bundle.py:146` | Help and an unknown option both leave the catalog bundle untouched. |
| #583 | P | `tests/test_demo_script.py:45` + `tests/test_historical_properties.py:53` | The demo separates and aligns command notes across host and setup variants. |
| #584 | E | `tests/test_first_run.py:103` | Setup does not recommend deleting a file required by the project check. |
| #574 | E | `tests/test_task_list.py:117` | A linked worktree points to the repository holding its task. |
| #612 | E | `web/tests/project/views/new-quest.test.tsx:33` | A project separating requesters passes the named requester on creation. |
| #613 | P | `web/tests/project/views/routing.test.tsx:86` | Draft and consulting tasks can submit a revised brief file. |
| #614 | E | `web/tests/project/views/profile-save.test.tsx:122` | A saved profile records the stated author and reason. |
| #615 | E | `web/tests/project/views/action-form.test.tsx:56` | Successful submission clears stale validation until the next attempt. |
| #616 | E | `web/tests/project/labels.test.ts:93` | A missing portal space gets a useful French correction. |
| #617 | E | `web/tests/project/views/action-form.test.tsx:77` | A by-field explains which identifier gets recorded in Git. |
| #689 | P | `web/tests/e2e/project.spec.ts:1089` + `web/tests/project/views/profile-save.test.tsx:58,160` | Form and JSON drafts survive conflicting refreshes until resolved. |
| #691 | E | `tests/test_team_inventory.py:168` | The inventory shows reported tokens and compares a stop with three fixed observation times. |
| #692 | P | `web/tests/e2e/project.spec.ts:466` | Forge task IDs matching tab names still open the right task after reload. |
| #688 | E | `web/tests/project/query.test.ts:47` | One lost write and one truncated reply are not retried; a read can recover. |
| #696 | P | `tests/test_error_codes.py:182` + `tests/test_historical_properties.py:40` | The diagnostic template preserves source spelling across encodings and format options. |
| #687 | P | `tests/test_test_suite.py:161` | A missing interpreter fails both runners at one and two workers. |
| #690 | P | `tests/test_tasks_budget.py:128` | Reading a completed task at different times preserves its budget snapshot. |
| #697 | P | `tests/test_completion_cli.py:94` | Launcher order and probe outcomes do not hide an available Bash. |
| #698 | P | `tests/test_python_floor.py:172` + `tests/test_python_floor.py:151` | The resolved npm launcher is used; Node compatibility follows the supported version range. |
| #700 | P | `web/tests/scripts/tooling.test.mjs:35` | LF and CRLF both accept correct formatting and reject an unformatted edit. |

## Search beyond the ledger

Screened all **216 reachable commits** from `bd2c1c2d` (20 November 2026) through the snapshot, inclusive. The screen selects English fix words in the subject, then looks for explicit issue markers in added lines of tests and the ledger. It does not infer a fix from a PR number. Run the following Python from a full clone at the repository root; the checkout can be on another branch.

```python
import json
import re
import subprocess

rev = "02a9a2353c861ba1054a1428efb16b3c97fcc72b"
path = "docs/agents/fixes.jsonl"

def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8", errors="replace")

rows = [json.loads(line) for line in git("show", rev + ":" + path).splitlines()]
known = {row["issue"] for row in rows}
assert len(rows) == len(known) == len({row["test"] for row in rows}) == 73
history = git("log", "--format=%H %s", rev).splitlines()
fix = re.compile(r"\b(?:fix(?:es|ed|ing)?|bugs?|regressions?|correct(?:s|ed|ing)?)\b", re.I)
marker = re.compile(r"\bIssue[ _]#?(\d+)\b", re.I)
hits, candidates = 0, set()
for entry in history:
    sha, _, subject = entry.partition(" ")
    if not fix.search(subject):
        continue
    hits += 1
    patch = git("show", "--pretty=format:", "--unified=0", sha,
                "--", "tests", "web/tests", "integrations/ci/test", path)
    ids = {int(n) for line in patch.splitlines() if line.startswith("+")
           for n in marker.findall(line)}
    candidates.update(ids - known)
    print(sha[:8], sorted(ids - known))
print(len(history), hits, len(candidates))
```

Of 13 matching commits, three had no matching markers and two only referenced known issues. The other eight yielded **33 distinct candidate IDs outside the ledger**, not 33 confirmed missing fixes or untested bugs.

| Commit | Candidate IDs |
| --- | --- |
| `ca62abef` | 140, 487 |
| `9b530512` | 665 |
| `4e4246d7` | 618 |
| `32db88e2` | 591 |
| `17623318` | 567 |
| `8d642917` | 341 |
| `21b50e06` | 275, 277, 279, 280, 284, 285, 287, 288, 289, 291 |
| `6ec06a59` | 9, 10, 11, 40, 41, 42, 155, 157, 158, 159, 166, 170, 204, 205, 206, 207 |

Check the diff before adding a row. For instance, #665 has settings navigation evidence in `web/tests/e2e/project.spec.ts`, and #618 checks a translated refusal in `web/tests/project/labels.test.ts`. Both have tests even though they are absent from this ledger. Conversely, #591 checks a reference page size in `tests/test_completion_cli.py`, not the stdout defect fixed in the same commit. The subject of `a0df0a5d` mentions regression properties for existing issues rather than a new defect. Subjects such as "Keep Council links on target" and tests without issue markers escape this screen. Do not add these candidates to the denominator.

## Next conversion batches

Keep existing examples as regression anchors. Track these contracts separately from the human validation in #753:

1. Profile changes (#526, #586): vary supported aliases and edit order. Removing a tool should be independent of casing, and a neutral edit must not repeat an invalidation notice.
2. Form submission (#615, #688): vary validation, acknowledgement and read recovery. A single submit must not duplicate a write, and a lost acknowledgement must not silently discard the draft.
3. Task verification (#377, #379): vary pack combinations and the number of repeated checks. Retained answers and rule coverage must agree in the record and both reports.
