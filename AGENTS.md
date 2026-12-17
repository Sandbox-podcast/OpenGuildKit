# Working on OpenGuildKit

## Before editing

- Use Python 3.11 or newer. Run `python scripts/doctor.py` to check the local tools.
- Locate tests with `python scripts/check_fast.py --plan`. Pass a path or a command such as `task new` to inspect its coverage without running it.
- Reproduce the symptom or record a baseline, then replay the same case after the change. See `docs/workflow/verification-loop.md`. For a repeated bug, search `docs/agents/fixes.jsonl` by symptom or file before changing the implementation.

## Verify

- Run `python scripts/check_checkout.py` for the shared catalog checks and `python scripts/check_fast.py` for the changed files. Use `--all` to run the entire selected plan. CI runs `python scripts/run_tests.py --jobs 4` and the platform and packaging checks.
- Use Node 22.12 or 24 for web checks. For web, coordinator, generated-file and pre-push checks, see `docs/agents/operating.md`. When the change affects a user journey, exercise it through the CLI, browser or host and record what happened.

## Repository conventions

- Use English for code, CLI text and docs. Use French in `web/` and `README.md`. `README.en.md` is the English README.
- After changing entry points, module headers, command locations or test files, run `python scripts/build_map.py`. List new test files in the relevant four-column row in `docs/testing.md`.
- Exercise new commands via `tests/support.py`. For bug fixes, open the test docstring with `Issue #N: symptom` and update the fix ledger. Keep the existing size and complexity thresholds.
- In `CHANGELOG.md` add one line under `## Unreleased`, ending with `(#N)`.
- To assess a rule, vary only that rule in matched runs. See `docs/testing/skill-evaluations.md`. Keep human approvals in place.

## Deliver

- Target `main`. For each issue the PR resolves, include `Closes #N` and `#N symptom (file:function)`. Report observed results and list omissions under `## Not verified`. See `docs/agents/conventions.md`.
- Squash after one approval, resolved threads and green `contribution-checks`. Report vulnerabilities covered by `SECURITY.md` through a private advisory.
