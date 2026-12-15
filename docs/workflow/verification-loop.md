# Close the loop after a change

For: the person who reviews a delivery and the agent that prepares it.
A part of the [task workflow](../workflow.md).

Start with one task the team already knows how to check. Use a disposable project or test environment and example data. Keep the person's existing decision, release and access boundaries.

| When | Make this visible |
|---|---|
| Before editing | For each acceptance criterion, say what would convince a reviewer. Pick the narrowest existing check, the artifact you need to inspect, or the question a person must answer. For behaviour or performance changes, capture the same scenario on the original revision first. |
| After editing | Run the chosen project checks through the normal entry point. Record what you actually observed in the task result. A test log, trace, screenshot or bounded model can help a reviewer see the difference; say which observable behaviour the artifact covers and which it does not. |
| Before closing | Inspect the delivery revision and its [evidence state](evidence-changed.md). Keep missing, inconclusive or stale evidence visible. Do not turn a passing general check into a passed product criterion. Decisions on release, access and unresolved trade-offs stay with the person. |
| When a failure repeats | Use [the retrospective](retrospective.md) to find repeated failures. Look for the misleading example or API first. Prefer fixing the example, making the bad path hard to express, or adding a failing test or lint rule. Use instructions for guidance that really needs judgment. |

For a complex state machine, start by writing one invariant the team can review. Try to find counterexamples with generated cases or a small model. Say whether you checked finite bounds, sampled cases, or proved a stated model; none of those alone proves that production behaves the same way.

When a skill or instruction may no longer pay for its context, [compare recorded evaluations](../testing/skill-evaluations.md) on the same tasks, using the same model, host, checks and repeat count. Change only that instruction. Keep protections in place during the experiment. Report the observations and their limits before proposing a permanent change.

For a first pilot, a useful result is a normal project check and a piece of evidence the reviewer can reproduce. Measure elapsed time and rework against the baseline. Don't infer productivity from how many agents ran or how many files they changed. If production behaviour matters, record how a person will follow it after release; the local loop neither deploys nor watches production on its own.
