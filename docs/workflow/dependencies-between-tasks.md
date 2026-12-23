# Dependencies between tasks

For: the agent that opens a task that depends on another.
A part of the [task workflow](../workflow.md).

When a decision is split into several tasks, a task can wait for others:

```bash
openguildkit task new "Show the status page" --id portal --after api-schema --after auth-flow
```

`task new` prints the ID, then says on standard error what the task waits for and the status of each: `Waits for api-schema (approved) and auth-flow (draft).` It refuses an unknown ID (with the closest one), the task itself and a cycle, which only a task deleted and opened again under the same ID can close.
The record keeps the IDs under `after`; a task without `--after` is written as before, and `--follows`, the link to an earlier decision, is unchanged.

`task list` adds a line `waits for: auth-flow (draft)` under each task held back, and `--json` gives each such row `after` and `waiting_for`, the tasks not done yet with their status.
A task is done when its status is `done` or `done-with-reservations`; one whose record is gone still holds the task back, as `unknown`.
`task list --ready` lists only the open tasks nothing holds back.
A task that waits for an abandoned task ([abandoning a task](decide.md#abandoning-a-task)) is blocked: nothing will complete that task, and no command removes an `--after` link.
`task list` adds a `blocked:` line (`blocked` in `--json`), `task list --ready` says it on standard error, and `task show` adds it to the summary, each with the way out: the person abandons the waiting task at their terminal and opens it again without that link.
The handoff of an approved task that still waits for another starts with `Waits for auth-flow (draft): deliver it first; the order stays the person's decision.`: it blocks nothing.
In the web interface, the card of a task held back says how many tasks it waits for, and its sheet lists them with their status.

## Preview a feature plan before opening tasks

In an initialized project, save the [CSV proposal](../../tests/fixtures/feature-plan.json) as `orders.json`.
Run `openguildkit task preview-plan --file orders.json`.
Add `--compare previous.json` to validate both proposals under the current profile and see added, removed and changed tasks.
The SHA-256 revision covers the normalized plan including its ID and request, independent of task order and repeated dependency edges.
Keep the original proposal for comparison. A matching digest grants no approval or permission to start.

An optional positive integer `days` estimates a task. An optional `agent` uses the same ID rules as a task.
Both affect the revision. The comparison includes the previous minimum duration.
The schedule lists direct dependents even when estimates are missing. In that case the duration, intervals, critical path and overlaps stay unknown.
With complete estimates, intervals start at day zero and exclude their end. Each task follows its latest prerequisite, regardless of unrelated work in the same stage.
The minimum assumes parallel capacity and no days off. One longest path is shown. Overlaps flag competing assignments with a witness pair for each conflicting start, without moving tasks or authorizing work.
The command validates the entire proposal and prints JSON.
It creates no tasks, grants no approval and runs no checks.

The dependency stages are `[["a"], ["b", "c"], ["d"]]`.
They assume the previous stage finishes.
The button need not wait for the generator, but the download test needs both.
The `after` lists explain why.
Stages describe dependencies only.
They are not work assignments, authorization or a check against existing task records.

Use distinct task IDs within the proposal.
Each goal needs a scope, criteria and one proof per criterion, numbered from `c1`.
A proof can name a manual observation or a configured project check such as `c1=command:1`.
A missing task or a cycle invalidates the plan.
Edit the file and preview it again.

## Track feature progress

Copy [the CSV roadmap](../../tests/fixtures/roadmap.json) and replace the example IDs with your own.
Run `openguildkit task roadmap --file roadmap.json` in the project. Omit a feature's version to keep it in the unplanned list.
Each group counts distinct task IDs. A task in two versions counts once overall.
Only local closures count, including those with reservations, listed separately. Missing and unreadable tasks stay in the denominator.
Use `task show ID` to investigate a remaining task. A completed version makes no claim of publication.

Save the JSON output as UTF-8 outside the project. Compare later with `openguildkit task roadmap --file roadmap.json --compare week-one.json`.
Use an earlier plain report from the same project. Its revision hashes the date, links and task statuses. This detects accidental edits and cannot authenticate the author or project.
The comparison recomputes the original totals and shows added IDs, removed IDs, status changes and the difference in percentage points.
An empty group has no percentage. Editing a link never grants approval or changes task records.
