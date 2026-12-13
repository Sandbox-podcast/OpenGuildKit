# Size budgets

For: a developer who makes an agent read more, or changes one of these budgets.
A part of the [testing guide](../testing.md).

What an agent loads is read again at every turn, so its size is tested like a time budget (#363).
A test fails above the budget and names the file or output and its size in bytes.

| What | Budget | Test |
| --- | --- | --- |
| A consultation, a board pass, a handoff | 30 000, 10 000 and 16 000 bytes | `tests/test_output_size.py` |
| The managed block of `AGENTS.md`, for the request-status example | 8 000 bytes | `tests/test_output_size.py` |
| The same block, for a monorepo with every role (49 packs) | 17 600 bytes | `tests/test_output_size.py` |
| `SKILL.md`, in the package and in `integrations/` | 15 000 bytes | `tests/test_agent_instructions.py` |
| A file of a project, for a team that wants the same rule | `max_bytes` of a [`size` check](../catalog-format.md#machine-checks-and-named-evidence) | `tests/test_rule_checks.py` |

The block names each pack with the IDs of its rules.
The text of the rules, their `Verify:` lines and the sources of the packs are printed by `openguildkit task brief ID --pack PACK` (#363), and the same file checks that every rule of every pack in force is named, for the example and for the monorepo.
On 25 November 2026 the request-status example went from 15 878 to 5 983 bytes, under the 8 000 that #363 asks for.
The monorepo went from 90 541 to 16 759 bytes and does not fit: its 49 packs bring 190 rule IDs, and before its first pack the block is already 8 158 bytes (the workflow 3 340, the 45 selected patterns 3 481, the sector and stack 1 071).
Naming the packs with no rule ID would still leave about 11 500 bytes.

What is left to do to hold 8 000 bytes on a project this size, each a decision for #363 because it drops something the agent reads today: name the packs without their rule IDs (the consultation already gives their count), print the selected patterns behind `openguildkit preview`, or shorten the sector's context and the workflow.
Until one is taken, the monorepo budget is the measured size plus 5 %, rounded up to the next 100, so the block cannot grow unnoticed; the comment in the test says the same.
`SKILL.md` was 28 933 bytes and is 14 998: the procedures only some sessions need are in `references/`, copied in `integrations/` and installed with the skill.


## Packaged web bundle: exact block accounting

The wheel check in [web/scripts/bundle.mjs](../../web/scripts/bundle.mjs) measures an accounting size, not actual filesystem allocation or the compressed wheel size. For an ordinary directory tree of stable regular files, each file of size `s` bytes contributes `4 * ceil(s / 4096)` KB; empty files and directories contribute no blocks. Nesting does not change the sum. This model excludes links, special files, allocation metadata and files changing mid-scan.

Let `B = 4096`, and write any two nonnegative file sizes as `x = Bq + r` and `y = Bp + s`, with residues in `[0, B - 1]`. In the difference between rounding separately and rounding once, the integer terms `q + p` cancel. Only the residues remain:

| Residues | Separate minus joined, in blocks |
| --- | ---: |
| Either is zero | 0 |
| Both are positive and their sum is at most `B` | 1 |
| Their sum is greater than `B` | 0 |

For `n >= 1` files, joining one pair at a time proves by induction that rounding the total can only undercount, by at most `n - 1` blocks. The two-file bound is sharp: two one-byte files account for 8 KB, while their combined byte count rounds to 4 KB. Even two trees with the same exact byte total can land on opposite sides of the bundle limit; the test uses two files whose total is exactly the configured limit in bytes.

[The bundle tests](../../web/tests/scripts/bundle.test.mjs) exhaust all 16,777,216 residue pairs in the arithmetic model, check real files around block boundaries and verify the equal-byte counterexample against the packaging decision. The residue check is exhaustive for the reduced arithmetic model; it does not formally verify JavaScript floating-point behavior for arbitrarily large files, the filesystem or the whole packaging pipeline.
