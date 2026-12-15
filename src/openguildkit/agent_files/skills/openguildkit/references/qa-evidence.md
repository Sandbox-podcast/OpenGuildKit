# QA evidence

Use this reference when the person asks for a QA plan or wants to know whether a criterion is verified. Start with one criterion, the usual entry point, a disposable fixture and the result a reviewer should observe.

- Before the change, give the steps, the expected result and the artifact to keep. Label this a plan.
- After the change, link the observed result to the tested revision and fixture. A log, screenshot or trace should support that specific criterion, not merely show that a command ran.
- State one of: observed and met, observed and not met, or not verified. If a revision or fixture changed or a required observation is missing, say what needs to be checked again.

For a known task, `openguildkit guide TASK --json` shows the recorded state and `openguildkit task checks TASK` lists relevant checks. These are suggested readings. They do not execute the plan or prove the criterion. For reporting and closing an approved task, see [closing a task](closing-a-task.md).

Example: The portal should show the current ticket status. Use a disposable account and a ticket in a known state, then compare the status on the page with the fixture. A passed lint run is not that observation. If nobody opened the page on the delivered revision, write "not verified" and propose the check.
