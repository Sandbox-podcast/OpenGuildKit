# Working on OpenGuildKit

For agents changing this repository. Python 3.11+, standard library at runtime. Check the interpreter on macOS; `python scripts/doctor.py` reports missing tools.

## Before editing

- Locate tests: `python scripts/check_fast.py --plan "task new"` (or pass a path). Reads `docs/agents/map.json`; runs no tests.
- For each criterion, choose a check or an observation a reviewer can repeat. Capture the failure or baseline first; replay the same case after the change. See `docs/workflow/verification-loop.md`.
- For a repeated bug, search `docs/agents/fixes.jsonl` by symptom or file. Fix the misleading example or API and add a regression check rather than copying a suppression.
- Examples: `tests/test_task_journeys.py` exercises task approval and evidence through the CLI; `tests/test_historical_properties.py` checks generated cases against independent expectations.

## Run

- CLI: `PYTHONPATH=src python -m openguildkit --help`. Set `OPENGUILDKIT_DEBUG=1` for a traceback on stderr.
- One module: `PYTHONPATH=src python -m unittest tests.test_guard`. Changed files since `origin/main`: `python scripts/check_fast.py`. Use `--all` to lift its time limit.
- Full CI suite: `python scripts/run_tests.py --jobs 4`; single process: `PYTHONPATH=src python -m unittest discover -s tests`. If a background shell ignores SIGINT, prefix with `perl -e '$SIG{INT}="DEFAULT"; exec @ARGV'` to avoid timeouts in `tests/test_webui.py`.
- Web (Node 22.12 or 24): `cd web && npm ci --ignore-scripts && npm run typecheck && npm test`. Remove generated `web/dist` and `src/openguildkit/web_dist` after a web build, before Python tests.
- Demo: `python scripts/demo.py`, then `docs/try-the-demo.md`. CI coordinator: `cd integrations/ci && npm test`.

## Change

- Code, CLI and docs in English; `web/` and `README.md` in French, `README.en.md` in English.
- `tests/test_architecture.py` enforces sizes and complexity. Keep `cli.py` under 400 lines and `tasks*.py` modules within 500. Never raise ceilings in `tests/byte_budget.json`.
- After changing entry points, module headers, command locations or test files, regenerate with `python scripts/build_map.py`. Add test files to the relevant four-column row in `docs/testing.md`.
- Exercise new commands via `tests/support.py` (`tests/test_cli_coverage.py`). For bug fixes, start the test docstring with `Issue #N: symptom` and update the fix ledger (`scripts/check_fix_trace.py`).
- In `CHANGELOG.md` add one line under `## Unreleased`, ending with `(#N)`.
- To assess a rule, vary only that rule in matched runs (`docs/testing/skill-evaluations.md`). Keep human approvals in place.

## Deliver

- See `docs/agents/operating.md` for pre-push checks and `docs/agents/conventions.md` for CI rules. Report what you observed and, under `## Not verified`, what you could not check.
- PR against `main`: include `Closes #N` and `#N symptom (file:function)` for each issue. Squash after one approval, resolved threads and green `contribution-checks`.
- Report vulnerabilities covered by `SECURITY.md` in a private advisory, never a public issue.
