# Operating notes for agents

For: a coding agent that changes this repository, or takes over a branch or a review left by another session. [AGENTS.md](../../AGENTS.md) is the short version; [conventions.md](conventions.md) finds a cause from a symptom; this page says how a change gets to `main` here, what failed CI before, and what is still open.

## Before you push

Run these from a clean checkout of your branch. Each one has failed a pull request that skipped it.

| Command | What it protects |
|---|---|
| `python scripts/check_checkout.py` | The catalog, reference library, pattern library and brain catalog, via the same entry point as the CI test jobs. |
| `python scripts/check_fast.py` | The tests that `docs/agents/map.json` attaches to the files you changed. |
| `python scripts/run_tests.py --jobs 4` | The whole suite, as CI runs it: one process per test file, about 150 s. |
| `python scripts/lint_ratchet.py` | Ruff and mypy never get worse: a count may go down, never up. It refuses other tool versions than `pyproject.toml` names. |
| `python scripts/build_map.py --check` | The module map. Regenerate it with `python scripts/build_map.py` after you add a file **or edit a module above a command's function**: the map keeps each command's line number, and a shifted line fails CI. |
| `python scripts/build_errors.py --check` | The error codes. Every error a person reads starts with `OpenGuildKit [OGK-AREA-NNN]`, raised from one place and cited by a test. |
| `python scripts/cli_reference.py --check`, `python scripts/build_compliance.py` (it rewrites both files; `tests/test_controls.py` is the check) | The CLI reference in `docs/cli.md` and `docs/cli/` (under 40 KB per page) and `docs/compliance.md` follow the parser and `registry/controls.json`. |
| `cd web && npm run typecheck && npm test && npm run check:exports && npm run check:ratchet && npm run lint && npm run format:check && npm run build` | The web interface, as the `web` job runs it: types, tests, unused exports, the style ratchet, lint, format and build. Delete `web/dist` and `src/openguildkit/web_dist` afterwards. |
| `cd integrations/ci && npm test && npm pack --dry-run` | The CI coordinator; CI also counts the errors of `tsc --checkJs` against a ceiling of 59 that only goes down. |
| `python examples/request-status/replay.py` | The request status example, which the test job replays from `init`. |
| `PR_TITLE="..." PR_BODY="$(cat body.md)" python scripts/check_pr_text.py --base origin/main`, then `check_oracle.py` and `check_fix_trace.py` with the same `PR_BODY` | The `conventions` job: the text of the pull request and its commits, the assertions a change removes, and the test and ledger line of a bug it closes. |

Limits that fail a test rather than a review: 40,000 bytes per code file (`tests/byte_budget.json` lists the ceilings of larger ones), the CLI's command modules (`cli.py`, `init_cli.py`, `catalog_cli.py`, `check_cli.py`, `docs_cli.py`) under 400 lines, a `tasks*.py` module at 500 at most, functions under the thresholds of `tests/test_architecture.py`, a `CHANGELOG.md` line of 400 characters that ends with `(#N)`, a line of 400 characters or one sentence in `docs/workflow/`, and a docstring that opens each new module of `src/`.

For the source CLI, set `PYTHONPATH=src` and run `python -m openguildkit --help`. Set `OPENGUILDKIT_DEBUG=1` for a traceback. For one test module, use `PYTHONPATH=src python -m unittest tests.test_guard`. The web checks use the Node version from `.nvmrc` and dependencies installed with `npm ci --ignore-scripts`.

## Claude Code sessions

The shared settings deny common destructive commands in Bash and PowerShell and keep Claude's file tools off local dotenv files. Use `/permissions` to review accumulated personal allows, especially broad Git commands. Keep Auto mode at the host default where available. Command rules match tool calls and command text. For unattended local Bash sessions, enable the [Claude Code sandbox](https://code.claude.com/docs/en/sandboxing) with `allowUnsandboxedCommands` set to `false` on a supported host. On Windows, use WSL with sandbox prerequisites or a disposable environment. Keep real credentials outside that workspace.

The Stop hook runs the shared checkout checks in standalone Claude Code cloud sessions that load repository hooks. Set `OGK_CLAUDE_STOP_CHECK=1` in the environment that launches Claude to try it locally, with Python 3.11 or later available as `python`. It allows one continuation per stop sequence on a check failure. CI remains the merge gate and runs the full matrix. Use `/verify` to replay the affected journey before opening a PR and `/code-review` for a fresh read of the diff. The repository's [review instructions](../../REVIEW.md) identify findings worth investigating.

For a long session, give it one task with observable acceptance criteria and an isolated checkout. Start from the setup used by CI. Use test data and grant only the hosts, connectors and credentials the task needs. Claude Projects cloud threads do not load these project hooks or permission rules, so apply access limits in the environment and make the verification commands explicit in the task. When splitting work, give each session its own branch and give the integrating session the acceptance checks for the combined diff.

Hosted Code Review can use `REVIEW.md` after the maintainer enables the Claude GitHub App and sets a budget. Keep human approval and required `contribution-checks` on `main`. The ruleset currently requires an approval and leaves code-owner approval optional. A second eligible maintainer would let code-owner approval apply to the sole code owner's own PRs.

## What failed after a merge, and why

- **Windows.** A folder opened as a file raises `PermissionError`, not `IsADirectoryError`. `os.fstat` and `Path.stat` disagree on the change time, so take both signatures from one call (`storage.file_signature`). Read files as bytes or with `encoding="utf-8"` and strip `\r`. `/etc/hosts` is not an absolute path to `pathlib` there. A name with a double quote is not a file name.
- **Python 3.11 and 3.15.** 3.11 is the floor (`requires-python`) and 3.15 the version the maintainers work with. 3.11 refuses the f-string syntax that 3.12 allows; `tests/test_python_floor.py` reads the sources for it. `/usr/bin/python3` of macOS is 3.9 and fails.
- **The matrix.** A pull request runs four of the six cells of the test job (3.15 on Windows and 3.11 on macOS wait for `main`): a failure there shows only after the merge. Run the suite on Windows when a change touches paths, encodings, terminals or processes.
- **A background shell.** A shell that ignores `SIGINT` makes three server tests of `tests/test_webui.py` time out: prefix the suite with `perl -e '$SIG{INT}="DEFAULT"; exec @ARGV'`.
- **Two suites at once.** They share ports. Run one.

## Review and merge

[GOVERNANCE.md](../../GOVERNANCE.md#merging) is the rule: squash only, one approval, resolved threads and a green `contribution-checks`. What it does not say:

- **A push after an approval dismisses it** (the ruleset has `dismiss_stale_reviews_on_push`). Do not push to a branch the maintainer approved or is reading without a reason, and say in a comment what you changed and that the content is the same.
- **Stacked pull requests.** One series of issues is one pull request; stack a second one on the first only when the first is still in review. GitHub retargets a stacked pull request to `main` when its parent is squashed. The maintainer then merges `main` into it, keeps the branch's own tree and reviews it again. If you must do it, check that the tree of `main` equals the tree of the parent before `git merge -s ours origin/main`, and push without `--force`.
- **Published history is not rewritten.** A subject that names a list (`#1, #2`) is fixed in the next commit and in the way `check_pr_text.py` reads the base, not by a rebase.
- **A red `contribution-checks`** is the sum of the other jobs: open the failed job, not the check. A matrix job that shows 0 s belongs to a cancelled run: re-run it.
- **Say what you did not run** under `## Not verified`, and comment on each issue in the language of the issue: what is done, what is left, and the commit.
- **A vulnerability** within `SECURITY.md` goes to a private advisory, and its fix to the pull request of the advisory's temporary private repository. No public issue, commit message or pull request names it before the advisory is published.

## Real sessions of a host agent

`examples/host-validation/reports/` holds what was seen in real Claude Code and Codex sessions, with versions and limits; [try the demo](../try-the-demo.md#5-watch-the-hooks-answer-your-agent) gives the setup. What was learned:

- Codex reads project settings only once the project is trusted, and its hooks run only after the person reviews them in its own screens; setting `projects` with `-c` did not give that trust. Do not edit the user's `~/.codex/config.toml`: put it back as it was.
- With the prompt hook on, a model may refuse an edit by itself after the reminder. To see the pre-edit hook, turn the prompt hook off for the run and say so in the report.
- The agent can write files with `cat >` and `sed -i`; the edit hook does not see them. `guard --ci` is the barrier.
- Write which acts of the person you played yourself (a decision, a clearance, a commit) in the report, at each step.

## Release and publication

`.github/workflows/release.yml` builds the wheel twice and stops unless both give the same SHA-256, then writes the SBOM and the attestations; `release-check.yml` verifies each published file on three systems. The accounts (PyPI, GHCR, Homebrew), the signing key and the tag belong to the maintainer: no agent creates them. The choices made without a release behind them are in [GOVERNANCE.md](../../GOVERNANCE.md#recorded-decisions): PyPI by trusted publishing, ready and off; `observe` as the default guard during the pilot.

## Open work

Read the issues, not this table, before you act; it says why each one waits.

| Issue | What is missing | Who |
|---|---|---|
| #503 | The attestations, the SBOM and the reproducible build proved on a published release; the PyPI, GHCR and Homebrew accounts. | The next release; the maintainer. |
| #255 | The fix for standard input from `NUL` on Windows, checked on the files of the next release. | The next release. |
| #259, #260, #268 | A pilot of two teams in observation mode, its comparison with a shared workflow, and the ranking of the next packs. The protocol is `examples/export-expiry/pilot.md`. | The maintainer, with two teams. |
| #353 | The key that signed `v0.17.0` declared as a signing key on the signer's account: GitHub still reads the tag as `unknown_key`. | The signer. |

Each open pull request names its own state in its description and its last comment.

## Try it yourself

`python scripts/demo.py` installs a fictional portal with a task in every state on this machine, and [try the demo](../try-the-demo.md) walks through it; `tests/e2e/test_try_the_demo.py` replays that page, so a change that alters an answer the page quotes fails there.
