# Time and budget

`openguildkit task progress ID` starts with the time and budget of the task; `--budget --json` gives them as JSON.

- `Elapsed`: the time since `task new`, from the task record.
- `Deadline`: when the work must end and the time left, only when the host, the pilot that runs you or the person reported one.
- `Tokens`: the tokens used, the limit and the budget status, only when they were reported.

Each value names its source and when it was reported. A value nobody reported is `unknown`: neither zero nor unlimited. OpenGuildKit sets no limit of its own, so without a reported deadline or limit nothing in it cuts the work short.

## Record what you are told

When your host shows you a deadline or your token use, or the person gives you a deadline, record it with its source, as it was given:

```bash
openguildkit task observe ID --source host --tokens-used 120000 --token-limit 200000
openguildkit task observe ID --source person --deadline 2026-12-10T18:00:00Z
```

Write a time with its zone. Leave out a value you were not given rather than estimate it. A later report of a value replaces it.

## Stop before the end

When `task progress` says a limit is reached, or the work stops before the task's end for another reason, record the stop:

```bash
openguildkit task stop ID --cause CAUSE --verified "What is done and how it was checked" --remaining "What is left"
```

- `budget-exhausted`: a reported deadline, token limit or budget status is reached. The command refuses it when none is.
- `human-wait`: the task waits for the person: a decision, a clearance, an answer. The stop decides nothing in their place.
- `tool-failure`: a tool or a check the work needs fails. Name it with `openguildkit task report-environment` too.
- `early-stop`: any other stop before the end.

`--verified` names the test, the command or the commit that shows what is done; the stop also keeps the commit and whether files differ from it. The task keeps its status.

## Resume

Run `openguildkit task progress ID` first. It shows the last stop with its cause, what was verified and what remained, and the deadline and budget reported. When it says the limit was reached before the last stop, record the budget you have now with `task observe`, or stop again.
