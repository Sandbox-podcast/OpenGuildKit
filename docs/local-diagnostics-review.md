# OpenGuildKit | Local verification, December 2026

For: contributors checking Windows setup and diagnostic generation.

**Scope.** Windows, Python 3.14.0, Node 24.12.0, npm 11.19.0. Baseline: `c4850871` on `main`. Work on a separate checkout. No changes to the approval model, host tools, deployed harnesses or the user's configuration. This is a targeted audit, not a proof of the whole system.

## What failed at the point of use

- In a checkout with web dependencies installed from the lock file, `python scripts/doctor.py` reported missing npm even though the resolved launcher printed 11.19.0. The probe now runs the path it resolved. Supported Node versions come from the web manifest; `.nvmrc` remains the CI reference. Only stable, positive-major caret branches used by this manifest are interpreted.
- With a CRLF checkout, `npm run format:check` failed on otherwise formatted code. The formatter and checker now use the same end-of-line setting. The existing baseline stays at 20 deviations in 20 files. The added test still rejects a missing space in both LF and CRLF files.
- The system Bash launcher pointed to a WSL installation without a usable Bash. Two tests failed before evaluating completion. Tests now probe interpreters, exercise Git Bash if present and use UTF-8 bytes with LF on stdin for both syntax and suggestions. A malformed script must still fail. Git Bash ran; WSL Bash and Zsh were not available.
- The CLI reported 133 packs, 124 patterns, 538 references, 27 brains and 11 sectors. `brains --check` reported zero gaps. The demo has its own fixture, not a source of truth for the installed catalogue. Checks and briefs now select their method, pack and reference records in one helper. Validation still examines full source records.

## Integration recheck

The original 4.40× result below included the single AST walk, which now belongs to #714 alongside source-based
expression rendering. To keep the two changes independently mergeable, #711 retains the single source snapshot,
citation index and validation lookup. Compared with `bcdd3bbb` against the same 1,078-code checkout on Windows
(Python 3.14.0, five alternating warm rounds), its median register check took 620.36 ms instead of 2,125.38 ms
(3.43×). Both generators produced identical entries. The web run at that revision passed all 214 tests across
35 files, including the four Windows cases reported in the earlier run.

## Original measurements and bounded invariants

Baseline and working-tree functions ran alternately against the same files in a warm Python process. Median elapsed wall clock times below are in milliseconds. Use `time.perf_counter` around the named function, not an instrumented profiler. First compare the return values. Input: 202 test files, 1,077 diagnostic codes, 1,109 file citations, 27 brains. Timings are local observations, not CI targets.

| Operation | Baseline | Updated | Factor | Paired rounds × calls per round |
|---|---:|---:|---:|---:|
| Diagnostic register, `build_errors.main(["--check"])` | 2441.06 | 554.40 | 4.40× | 5 × 1 |
| Only the citation index, `citing_tests` | 1008.84 | 21.94 | 45.97× | 5 × 1 |
| Only duplicate/missing-code validation, `problems` | 43.07 | 0.96 | 44.79× | 9 × 3 |
| Only `knowledge_gaps`, catalogue already loaded | 13.00 | 10.77 | 1.21× | 7 × 8 |

Do not add the row times or call the whole product 46× faster. The register now parses the source tree once, not twice, and indexes codes per test instead of searching each file once per code. The brain check no longer constructs a display model before selecting the same records again. No measured path reached 100×. No file or feature was deleted to hit a reduction quota.

- Comparing the two implementations returned equal diagnostic sites and register entries, and equal brief data for all 27 built-in brains. The checked-in register and module map needed no regeneration.
- With two membership flags and four placeholder flags, all 64 configurations matched the expected brief and gap diagnostics. Duplicate pack IDs kept first-seen order and activation. This does not cover every user-supplied catalogue.
- Literal inclusion was the oracle for 16 combinations of test text with repeated, adjacent and malformed citations. A code is listed once per file and file order is stable. A mock checks that validation and output consume one scan.
- 63 stable Node samples span majors 18–26 and seven minor values including 22.11 and 22.12; extra cases reject a release candidate and a patch below the manifest floor. No extra Node installations were needed for this property.

## Original check results

- `python scripts/doctor.py`, `python scripts/build_errors.py --check`, `python scripts/build_map.py --check`, `python -m openguildkit brains --check`, web TypeScript, web formatting and `git diff --check` passed. Six dedicated web tooling tests passed.
- With `PYTHONPATH=src` and noninteractive stdin, 102 passed and two skipped across `tests.test_onboarding`, `tests.test_brain_knowledge`, `tests.test_new_brains`, `tests.test_python_floor`, `tests.test_completion_cli`, `tests.test_error_codes.RegisterTests` and `tests.test_architecture`. With a terminal attached, three onboarding tests initially received EOF at the confirmation request instead of the expected noninteractive refusal. No approval was supplied. Run these tests with redirected stdin to reproduce their intended mode.
- Additional release, workflow, catalogue-format, result-error and pack-rule modules: 79 passed, 37 skipped. The full `tests.test_error_codes` module passed 18 tests; the remaining existing profile test could not create its symbolic link (Windows error 1314). No privileges or test exclusions were changed.
- Full web unit run: 201 passed, four failed. Three path-separator differences in `tests/scripts/ratchet.test.mjs`, one import-resolution failure in `tests/project/boundary.test.ts`. Both files and related scripts are in #686. A green formatting check is not a green web suite.

## Original integration boundaries

At the last check, the ten open pull requests (#686, #699, #702–704, #706–710) also edited `CHANGELOG.md` but no other file in this change. Preserve both sets of changelog entries when integrating. The Express wizard and first-task changes in #686 were kept separate, as were profile drafts, task budgets, CI runner fixes and the other performance work already under review.

The separate Python 3.11/3.12 expression-rendering discrepancy (#696) was not reproduced or fixed on Python 3.14. This pass did not exercise a live account, every browser journey or the complete cross-platform Python suite. No release, merge, or public PR was performed.
