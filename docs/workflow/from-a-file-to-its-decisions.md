# From a file to its decisions

For: a reviewer who asks which decisions cover a file.
A part of the [task workflow](../workflow.md).

```bash
openguildkit trace src/api/auth.py          # the decisions that cover the file, most recent first
openguildkit trace src/api/auth.py --json   # each decision with its checks, evidence and standing
```

A pull request reviewer, a security officer or an auditor asks which decision covers a file and whether the file changed since.
`trace` reads the records of `.openguildkit/decisions/`, teammates' included, and prints one line for each record whose `files` list the path: the task, its status, the day of the approval, the approver's initials, the delivered revision (or the pull request), and how many checks passed and failed.
The line under it names the record and whether it still holds, in the words of `task list --decisions`: a withdrawn approval (`task revoke`, then `task export`) says who withdrew it and that the record covers nothing; a record that no longer matches its digests or its rules says why.
A check log whose sha256 no longer matches the record is named as evidence changed since the export.

A file of the folder that is not a record, or a record without its list of files, is printed as `[unreadable]`: it may cover the path, so fix or remove it and trace again.
A record exported outside Git lists no files and covers no path.

Then Git says whether the file changed after the most recent decision: after its delivered revision when this history holds it, otherwise after the commit that last wrote its record.
A commit on the file after that point prints `Changed since the last decision (commit abc1234): no decision covers this change.` Outside a Git repository, or when the record is neither committed nor names a revision of this history, the check is skipped and the command says so.
The last line gives `openguildkit task show ID` for the most recent decision; a file that no record lists gets one line and `openguildkit task new`.

The path is read from the current folder inside the project, from the project root otherwise; a path outside the project is refused.
`trace` writes nothing: no task, no record, and Git runs without its optional locks, so the index is not refreshed either.
Whatever it finds, it ends with exit code 0 (a refused path gives 1): what it finds is for a person to read, and `guard --ci` is the check that fails a pull request.

For an auditor, `openguildkit evidence export --output DOSSIER` gathers the exported decisions of a period with the state of their seals and signatures, and `evidence verify DOSSIER` checks that no file changed ([compliance](../compliance.md#the-evidence-dossier)).

### Compare downloaded packages

Record the SHA-256 of the package used for the installation test separately from the commit and the test log.
Keep this reference in a trusted record outside the mirrors being checked.
Run `openguildkit evidence compare --sha256 DIGEST --channel primary downloads/a.bin --channel mirror downloads/b.bin --json` with that digest.
Each local file receives a result of `match`, `mismatch` or `unavailable`. A missing, unreadable or symbolic link file cannot pass.
Exit status 1 blocks a batch with any unsuccessful channel while retaining results for all channels.
The comparison establishes byte identity only. It cannot authenticate the reference, prove deployment or transfer an installation result to a rebuilt package.

## Find affected scenarios and media

Use the [sample manifest](../../tests/fixtures/impact-manifest.json) as a template. Keep each item's ID stable across edits.
Record one criterion or the SHA-256 of one file per item. Refresh hashes from the actual bytes whenever a file is replaced.
List direct inputs under `depends`. Optional `ticket` and `location` strings describe the source.
Run `openguildkit evidence impact --previous before.json --current after.json` with paths relative to the project root.
The report shows field changes, moved sections and immediate causes for each affected derivative. A retained ID without a new ticket displays the previous reference for this comparison.
Exit 1 indicates changes requiring review, removals or invalid input. A location change alone leaves the content unchanged.
The command reads only the two manifests. It does not inspect the files they describe, contact a tracker, certify approvals or publish anything.

## Compare offline benchmark samples

From the checkout, run the following simulation. It exits 1 because both accuracy and memory violate blocking limits despite a 20% throughput gain.

```sh
openguildkit evidence benchmark --policy tests/fixtures/bench-policy.json --baseline tests/fixtures/bench-base.json --candidate tests/fixtures/bench-candidate.json
```

Choose the policy before collecting samples. Each report supplies a revision, a completion flag, a protocol of fixed nonempty strings and metric series with units and samples.
Include the required bench version (`bench`) and `mode` (`simulation` or `measurement`), plus hardware, driver, dataset, seed and workload when relevant.
Use one entry per independent repetition. The command compares complete files without appending to a database or launching the bench.
Keep the original reports, policy and JSON verdict together. The input hashes identify the normalized data and cannot establish provenance.

The arithmetic mean of each series is compared in the declared unit. For a lower-is-better metric the limit is a ceiling. For higher-is-better it is a floor.
Relative change is 100 times the difference divided by the absolute baseline mean. A zero baseline cannot satisfy a relative tolerance.
The tolerance allows a deterioration up to the stated percentage. Absolute and relative rules both apply when present.
The output lists all affected metrics. Missing or insufficient samples and incompatible units follow each rule's severity.
Use `block` for required checks, `warn` for warnings and `info` to report only. Only measures named in the policy are assessed.
An interrupted run, unequal protocols, no evaluable metric or a blocking finding returns exit 1. Warnings alone return 0 when a metric can be evaluated.
