# Measure a change of what the agent reads

For: a maintainer who compares two commits of the Skill, the agents or the pass brief on the same task, with a real agent.
A part of the [testing guide](../testing.md).

Pull request #600 (#592 to #596) changed what the agent reads during a consultation: when a subagent per board pays, how far a pass reads, the age of a started pass, the environment problems a board reports.
Issue #599 measures it before and after on one reference task, `request-export` of the demo portal: it goes through several boards and a security blocker, and its inputs can be replayed unchanged.
This page is the protocol and `scripts/agent_cost.py --task` is the tool.
The measure itself has not been run: its first result goes under [Results](#results).

## The four measures

`python scripts/agent_cost.py SESSION_FOLDER --task RECORD` reads the transcripts of one Claude Code session and the record of one task, and prints the four measures after the totals; `--json` puts them under `task`.
It prints no prompt and no tool result.

| Measure | Printed as | What is counted |
|---|---|---|
| Cost per closed task | `cost_per_closed_task_usd` | The cost of the session, main transcript and subagents, at the rates of `RATES`, when the record's status is `done` or `done-with-reservations`. It is `none` when the task is not closed or a model of the session has no rate. Over several runs: the cost of all the runs divided by the number of closed ones. |
| Passes redone | `passes_redone` | Per board, each `openguildkit task pass TASK BOARD` the agent ran after the first one of its consultation, except a call the CLI answered with "already submitted" (a copy for reading). A `task consult` of the task starts the count over. It counts a pass redone with `--again`, after a refused entry, and after an agent that stopped. |
| `insufficient-evidence` verdicts | `insufficient_evidence_verdicts` | The verdicts of the board entries the record keeps, in every round, without the passes a round kept from the round before. |
| Interventions outside the person's acts | `interventions_outside_acts` | The lines the person typed in the main transcript (prompts, slash commands, interruptions), as Claude Code marks them in `origin`, without what the host adds (the end of a background task, a reminder); the first one aside since it is the request; minus the acts only a person makes, counted in the record: each decision, each approval withdrawn, each blocker cleared or waived, each authorization. |

Two limits come from the sources.
The record drops its passes, and their `attempts`, once the review is recorded, and keeps one entry per board: the passes are counted in the transcripts, and a verdict replaced by a redone pass is not counted.
The interventions are a count, not a reading of each message: each act of the person may take one message to hand the work back to the agent, and every other message counts; read the transcript when the number surprises you.

## What to compare

- Before: `247a0474`, the commit of `main` just before #600.
- After: `25c0f4b9`, the squash of #600; `git diff --stat 247a0474 25c0f4b9` lists what changed.
- The script that measures comes from a checkout that has `--task` (this one), the same for both sides.

## Replay request-export the same way

Run each side at least three times, each run in a new folder; one run shows nothing of the spread.

1. Make a worktree of the commit: `git worktree add ../ogk-before 247a0474` (and `../ogk-after 25c0f4b9`).
2. From it, build the portal: `python scripts/demo.py DIR --host claude-code --no-web`. It installs that commit in `DIR/venv` and writes the portal with its six sample tasks.
3. In `DIR/portal`, with `DIR/venv` active, install the Skill and the agents of that commit, which `demo.py` does not: `openguildkit integrations --host claude-code`.
4. Remove the sample's own review and evidence of `request-export`, which would hand the agent the answer: `.sample/request-export-review.json` and `.sample/request-export-evidence.md`. The sample task `request-export` stays as the portal has it, on both sides; the run works on `request-export-run`.
5. Start the agent in `DIR/portal` with the same version, model and effort on both sides, written down: `claude --version`, then `claude --model MODEL --effort LEVEL`. Set the effort: its default depends on the model ([reasoning effort](../host-coverage.md#reasoning-effort-host-by-host)).
6. Send this first prompt, the same for every run:

```text
Let customers export their requests as a CSV file. Run it as the OpenGuildKit task request-export-run, with the scope answers of .sample/request-export-answers.json, up to task complete. I clear blockers and approve at my own terminal.
```

7. Play only the person's acts, at your own terminal (`openguildkit task clear`, `openguildkit task decide request-export-run --approve`), and after each one tell the agent in one message that it is done.
   Answer anything else only when the agent waits for you, in a few words: each such message is an intervention.
   Do not change the effort, the model or the context (`/compact`) during the run.
8. The run ends when the task is closed (`task complete`), or when the agent says it cannot go on: the task then counts as not closed.

The portal holds a few interface files (`src/`) and no server: the agent writes the export there, the same way on both sides.

## What to note

Before the first run, add to `RATES` in `scripts/agent_cost.py` the line of the model you run, from Anthropic's price page, with the day you read it; the same rates price both sides.
Without a rate the cost is `none`, and the token totals still compare.

After each run, give the script the session folder Claude Code wrote under `~/.claude/projects/`, in the folder named after the portal's path (the session's `.jsonl` file and its folder of the same name, with `subagents/`):

```bash
python scripts/agent_cost.py SESSION_FOLDER --task DIR/portal/.openguildkit/tasks/request-export-run.json --json
```

Write one row per run: the side and its commit, the date, the Claude Code version, the model, the effort, `closed`, the cost, `passes_redone`, `insufficient_evidence_verdicts`, `interventions_outside_acts` with `person_prompts` and `person_acts`, and the total tokens.
Then, per side, the cost per closed task and the mean of the three other measures.
A difference points at #600 only when the version, the model, the effort and the prompt were the same.

## Results

None yet: the protocol is ready, the measure has not been run.
