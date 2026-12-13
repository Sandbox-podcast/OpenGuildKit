# Several projects at once

For: a person who follows several projects at once.
A part of the [task workflow](../workflow.md).

```bash
openguildkit projects ~/code                      # each project among the subfolders of ~/code
openguildkit projects ~/code/*                    # the folders the shell names, one by one
openguildkit projects ~/code --search "refund"    # briefs, decision reasons and rule IDs that hold the text
openguildkit projects ~/code --json               # every project and every match, for a program
openguildkit projects ~/code --surfaces           # also the agent tools and MCP servers of each folder, a project or not
openguildkit projects ~/code --policy policy.json --strict --format csv > fleet.csv   # gaps to a minimum, one line per folder
```

A tech lead or a security officer who looks after several repositories sees where to act without opening each one.
`projects` takes folders: a project itself, or a folder whose subfolders are projects (one level down; hidden folders are skipped).
Without a folder it reads the current one.
It prints one line per project: the guard mode, whether approvals are signed, the tasks by status, the approvals that no longer hold, the open points (the blockers a reviewed task still waits on and the points a task closed with reservations left open), the critical alerts confirmed in the alert register, and whether `openguildkit check` passes, with its last line when it fails.
The last line gives the `check` command of the first project that fails it.

A folder that is not an OpenGuildKit project is named on one line (`Not OpenGuildKit projects (N): ...`), a path that does not exist on its own line, and a project whose profile, catalog lock or alert register cannot be read on its own line with the reason (`cannot be read: ...`): the other projects are still listed, and the command ends with exit code 0.

`--search TEXT` finds the text, case aside, in the first line of each task's brief, its decision reason and the rule IDs of its result (`rule:python/follow-python-style (failed)`), in the tasks of each copy and then in the exported records of the tasks it does not hold.
Each match names its project.
The first 50 are printed; `--json` gives them all.

`projects` writes nothing and registers no project anywhere: it reads each project as its own commands do, runs `check` in the same process, and takes the folders again at each run.
The web interface runs it on its own project only, since a path outside the project is refused there.

## Inventory of a fleet (options, off by default)

`--surfaces` adds to each project what `host scan` finds in its folder: the host and the state of its hooks, the agent tools, the MCP servers (how many, how many without a fixed version, how many the registry does not know), the permissive settings, the version that wrote the catalog lock, the commit of the organization catalog it follows and the day of its last decision.
A folder without a profile is read the same way: where agents already work, it is printed on its own line (`not an OpenGuildKit project; agents at work: cursor`) instead of among the folders that hold nothing.
That is the list to read before a deployment.

`--policy FILE` compares each project with the minimum a JSON file describes, and reads the surfaces too.
The file is read and never written, and holds any of three fields:

```json
{"guard": "enforce", "approvals": "signed", "separate_requester": true}
```

`guard` is the lowest mode accepted (`off`, `observe` or `enforce`), `approvals` asks for signed approvals, `separate_requester` asks for the [requester kept from approving](requester-and-approver.md).
Each gap is named, with the value found, on the line of the project (`policy gap: guard observe, the policy asks for enforce`) and under `drift` in `--json`.
A folder where agents work without a profile, and a project that cannot be read, are a gap of the field `project`.
Any other field, or a value the policy does not allow, stops the command, so that a typo is not a rule that never fires.
`--strict` ends in 1 when a folder falls short; it needs `--policy`.

`--format csv` prints one line per folder under a header that does not change: `path,state,name,guard,approvals,tasks,attention,open_points,critical_alerts,check,host,hooks,lock,catalog_commit,last_decision,tools,mcp_servers,mcp_unpinned,mcp_unlisted,permissive,drift`.
A cell is empty when its option was not given (`--surfaces` fills `host` to `permissive`, `--policy` fills `drift`, where `none` says that no gap was found), `tools` and `tasks` hold `;`-separated values, and a text that starts with `=`, `+`, `-` or `@` gets a quote before it, so that a spreadsheet shows a project name instead of running it.
It does not go with `--json` or `--search`.
None of this writes in a project: the folders are read as before, and a policy file may sit anywhere.

## Preview a policy rollout

Use two local policy snapshots and their revision identifiers to preview findings on local project copies.
The simulation evaluates the settings and packs already in effect against both snapshots, including
a freeze. Projects that cannot be read appear as indeterminate.

```sh
python scripts/preview_fleet_policy.py --current old.json --current-revision OLD_COMMIT --candidate new.json --candidate-revision NEW_COMMIT ./portal ./api
```

The report classifies each policy finding as new, resolved or persistent. It does not apply the candidate
policy. The project copies and their pinned catalogs must already be available locally.

## A fleet without clones

Copy [`integrations/github/openguildkit-status.yml`](../../integrations/github/openguildkit-status.yml) to each repository's `.github/workflows/`.
The template listens for pushes to **`main`**. If the default branch is `trunk`, change `branches: [main]` to `branches: [trunk]` in that copy.
The job runs `openguildkit projects . --surfaces --json` with a read-only token and keeps the repository name, revision and results in the `openguildkit-status` artifact for 90 days. A folder without a profile can report its agent tools too.

### Collect artifacts with GitHub CLI (online, optional)

Use an empty `fleet/` directory for each snapshot. This loop takes the latest **successful run on each default branch**, which can be older than the branch tip. A missing run or expired download leaves a gap.

```bash
gh repo list ORGANIZATION --limit 500 --json nameWithOwner,defaultBranchRef \
  --jq '.[] | select(.defaultBranchRef != null) | [.nameWithOwner, .defaultBranchRef.name] | @tsv' |
while IFS=$'\t' read -r repo branch; do
  run=$(gh run list -R "$repo" --workflow openguildkit-status.yml --branch "$branch" \
    --status success --limit 1 --json databaseId --jq '.[0].databaseId // empty') || continue
  if [ -n "$run" ]; then
    gh run download "$run" -R "$repo" -n openguildkit-status -D "fleet/$repo" || continue
  fi
done
```

### Count coverage from local files (offline)

Keep a separate `fleet-inventory.json` with **every expected repository**, including those without a download.
Record the default branch's full commit SHA at the time of the snapshot, not the last successful run's SHA.
Use `null` if you do not know the target. For example:

```json
{"team/portal": "0123456789abcdef0123456789abcdef01234567", "team/api": null}
```

From an OpenGuildKit checkout, pass the downloaded files to the script. It reads only those files and the inventory.

```bash
shopt -s nullglob  # no reports: pass just the inventory
python scripts/reconcile_fleet.py fleet-inventory.json fleet/*/*/openguildkit-status.json
```

`current` counts exact matches over all `expected` repositories. It measures **freshness**, not whether `check` passed.
A different SHA is `stale`, an unknown target is `unknown`, and no report is `missing`.
Identical observations count once. Invalid or conflicting reports earn no credit. Unreadable files and repositories outside the inventory appear separately.
For the guard and agent tools in the reports, read the artifacts directly:

```bash
jq -r '.repository as $r | .projects[] | [$r, .state, .guard // "", (.tools // [] | join(";"))] | @csv' fleet/*/*/openguildkit-status.json
```
