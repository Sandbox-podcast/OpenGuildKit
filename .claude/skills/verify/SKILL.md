---
name: verify
description: Reproduce an OpenGuildKit change from the CLI, browser, or host that a user would use and record the result before opening a pull request.
---

# Verify an OpenGuildKit change

Pick the affected entry point and the observable result from the task. Reproduce the original symptom or record a baseline, then replay the same steps on this branch. Use synthetic data and a disposable project or worktree so checks cannot write to contributor projects.

- Run `python scripts/check_checkout.py` and use `python scripts/check_fast.py --plan` to see which tests cover the diff. Run the tests relevant to the acceptance criteria. Use `--all` when reporting that the entire selected plan passed.
- For CLI or task workflow changes, exercise the actual command in a disposable project. `python examples/request-status/replay.py` replays setup, consultation and the decision brief, then hands approval to a person. Use the affected journey when it differs from that example.
- For interface changes, build or start the interface using the web instructions in [operating.md](../../../docs/agents/operating.md). Use a browser to complete the affected journey and check that the resulting state survives a reload when persistence is part of the task.
- For a host integration change, follow [the demo](../../../docs/try-the-demo.md#5-watch-the-hooks-answer-your-agent) in the affected host. Record the host version and each action performed by a person, such as an approval. A direct hook invocation only verifies the hook itself.

Record the command or interaction and what you observed. List missing checks under `## Not verified`. See [the verification loop](../../../docs/workflow/verification-loop.md) for recording criteria and evidence.
