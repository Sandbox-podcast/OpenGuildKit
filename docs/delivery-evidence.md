# Proposed evidence for verification and delivery

For: maintainers designing the test lab, benchmark comparisons and delivery workflows.

Use the first evidence slice of [issue #793](https://github.com/Sandbox-podcast/OpenGuildKit/issues/793) as the common record for a criterion, revision, artifact digest, environment and verdict. The five workflows below define additional checks and acceptance rules. A check records what ran, against which revision or artifact, under which conditions and with what result. Each workflow decides which evidence satisfies its own criteria. Missing, stale, interrupted and failed checks remain distinct. The CLI, web and CI should project from the same records.

## Test lab

[Issue #807](https://github.com/Sandbox-podcast/OpenGuildKit/issues/807) requires reservations across machines and their peripherals. Grant a requested set atomically or report the unavailable part. Bind measurements to the active reservation and its generation. On disconnect, mark the run interrupted and require cleanup and requalification before another use. Match requirements to reported hardware and software capabilities. A simulator can satisfy only a criterion that allows simulation.

A campaign counts distinct authorized participants for each platform and configuration. Three Windows reports from one participant occupy one of three required places. Preserve each attempt and its evidence without counting retries as additional participants. Store the environment fingerprints it depends on so a driver change can invalidate the relevant cases without hiding earlier results. Test concurrent reservations and disconnect with simulated resources. Record one real campaign separately, including configurations that could not be exercised.

## Benchmarks

[Issue #808](https://github.com/Sandbox-podcast/OpenGuildKit/issues/808) needs a versioned protocol and an immutable baseline reference. Record required repetitions, metric units and aggregation, environment constraints, seeds where relevant, and thresholds. Reject incompatible observations before combining them. An interrupted or undersampled series reports insufficient evidence. Match repeat imports by series and observation IDs.

Evaluate thresholds independently. A throughput increase cannot compensate for a violated memory ceiling or minimum accuracy. Keep older verdicts with the baseline and thresholds that produced them. Use a synthetic model comparison and an audio example that measures latency and dropout count.

## Specification traceability

[Issue #809](https://github.com/Sandbox-podcast/OpenGuildKit/issues/809) links scenarios to requirements, existing tasks, verification evidence and actual release artifacts. Reuse source identities across repeated imports. Match moved sections by stable identity when possible and ask for confirmation of ambiguous matches. Preview changed criteria and keep human corrections. Invalidate evidence only when the changed criterion or its inputs make the evidence stale.

In the CSV fixture, the generator passes and the missing button links to its existing task. Mark the feature partial. Evidence from a branch can verify that revision. Delivery requires a trace from the published artifact back to the scenario and its applicable evidence.

## Media review and publication

[Issue #810](https://github.com/Sandbox-podcast/OpenGuildKit/issues/810) records source and derivative artifacts by digest. Preserve lineage for masters, excerpts, thumbnails, textures and review views. A replacement at the same path changes the reviewed identity and flags dependent artifacts. Link comments to a time range or an image region on a specific version. Keep technical checks separate from artistic approval.

Compare web captures using a stable element and viewport. Record a missing element explicitly. Bind publication approval to the reviewed artifacts and destination. Simulations show intended effects without sending anything. A repeated event returns the existing publication receipt. An offline review and a restricted export can retain hashes and verdicts while keeping private media local.

## Release and deployment

The [criterion proof](workflow/report-the-results.md) shipped in PR #819 hashes the check journal. Delivery also requires a measured digest of the bytes served to the recipient. In the release fixture, a valid journal without that measured digest leaves the channel unverified.

[Issue #811](https://github.com/Sandbox-podcast/OpenGuildKit/issues/811) tracks announcement, build, deployment and production verification independently. Bind verification to the actual artifact at each distribution channel. Check fresh installation and upgrade as separate scenarios. In the acceptance fixture, two mirrors advertise the same version but one serves a different digest. Only the channel serving the verified artifact may be marked delivered. For waves that span repositories, enforce the approved dependency order, stop dependent waves on failure and show which targets were untouched.

Use a test environment to exercise rollback. Recheck restored version and data before marking recovery complete. Deduplicate CI events before starting work. A dry run lists intended state changes without creating tags or changing environments. The same record can verify an offline release against the digest and tests of the file actually delivered.
