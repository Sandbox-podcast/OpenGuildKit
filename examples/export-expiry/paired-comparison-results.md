# #260 paired observation results

The [GitHub Actions evidence](https://github.com/Sandbox-podcast/OpenGuildKit/actions/runs/46537445885) was produced by commit `6aa61b4e812f7baecb9cdd0cb53ac10eec107d4a` on 1 December 2026.

- Documentalist #28: target `4f3460eb63939d72e25c059dd378be3fb075296e`, profile `cf02c6e80753e12766341526192fbe320a546c9d`.
- Rbitnet #213: target `92e5739dabbd8c265ee2380476ee671aaa1449f1`, profile `527954b0a7d1e118e823cd2986a1331ded8f7742`.
- Central policies: `47d07968628bf9004ed2d8c2cd6e656bbfb4c1bd` (60 min) and `d7dcb47194caecd4b993a183ba2ecc75ae0156b4` (30 min).

Each repository ran three paired repetitions of both thresholds on one Ubuntu runner, with alternating order between repetitions. Both approaches read the same Git objects and emitted guidance in AGENTS.md and a JSON verdict. The shared script's policy path was made configurable so it could read the unchanged policy SHAs. At 60 minutes the OpenGuildKit total includes downloading, verifying and extracting the v0.18.0 archive. At 30 minutes it reuses that verified archive. Both timings exclude common provisioning, Git fetch, queue and artifact upload.

| Repository | Limit (min) | Approach | Verdict | Total ms, median (range) | Evaluation ms, median (range) |
| --- | ---: | --- | --- | ---: | ---: |
| documentalist | 60 | openguildkit | success | 179.36 (172.55–435.14) | 66.26 (65.77–68.85) |
| documentalist | 60 | shared | success | 55.89 (55.25–56.14) | 55.89 (55.25–56.14) |
| documentalist | 30 | openguildkit | failure | 66.75 (65.36–68.96) | 66.75 (65.36–68.96) |
| documentalist | 30 | shared | failure | 55.6 (54.88–58.33) | 55.6 (54.88–58.33) |
| rbitnet | 60 | openguildkit | success | 367.93 (280.36–482.82) | 54.06 (52.73–55.88) |
| rbitnet | 60 | shared | success | 45.07 (45.01–45.69) | 45.07 (45.01–45.69) |
| rbitnet | 30 | openguildkit | success | 55.05 (52.68–55.14) | 55.05 (52.68–55.14) |
| rbitnet | 30 | shared | success | 45.34 (45.22–45.65) | 45.34 (45.22–45.65) |

All 12 pairs agreed. The three conforming synthetic cases produced zero false positives in nine repeated observations per approach. Documentalist at 30 minutes was the only deviating case. OpenGuildKit also reported the selected profile commit and its fingerprint in the evidence. The timing advantage of the shared workflow on this fixture does not establish a team-level advantage. Operator interventions, reviewer time, execution cost and decisions influenced by committees remain unmeasured.
