# Measured improvement pass, 13 December 2026

This pass compares the public tree at `3db34a291d03c74907d8b5fca411758daaa48fcd` with the changes in this branch. It measures a specific import, removes repeated rendering, extends historical regression coverage, and records one proof. None of those claims applies to the whole product.

## Local Storybook import

A fresh scan now resolves each distinct source path once instead of resolving it again for every variant. Between imports no state is reused: a later change to a source still produces a freshness warning. The regression test also verifies that the warning clears when source and index timestamps match again.

Run `python scripts/bench_storybook_import.py` from the candidate checkout with `PYTHONPATH` set to the absolute `src` path of the baseline checkout, then to the corresponding candidate path, without changing the script. It builds local synthetic indexes, warms once, runs seven samples and reports the median and a digest of the import report. Keep the platform and interpreter the same for each pair.

Integrated rerun on Windows with Python 3.14.0:

| Synthetic index | Full import, before to after | Freshness scan, before to after | Component path resolutions |
| --- | ---: | ---: | ---: |
| 1,000 entries | 101.24 to 28.48 ms | 95.32 to 20.93 ms | 1,125 to 250 |
| 4,800 entries | 463.25 to 97.29 ms | 449.43 to 64.51 ms | 5,200 to 800 |

Both report digests matched across revisions. An earlier paired run on the same platform measured 636.89 to 197.64 ms for the 4,800-entry import. The two observed import speedups were 3.22x and 4.76x for that fixture, not a general application speedup. Path-resolution counts are steadier than wall time.

## Maintained runtime lines

The scope is tracked Python in `src/openguildkit/`, TypeScript and TSX in `web/src/` (excluding declarations), and MJS in `integrations/ci/bin/` and `integrations/ci/lib/`. Count physical lines, including comments and blanks, irrespective of Windows line endings. Tests, build scripts, docs, registry data and assets are outside this count.

| Scope | Baseline | This pass |
| --- | ---: | ---: |
| Python | 42,483 | 42,483 |
| Web | 46,789 | 46,766 |
| CI package | 2,171 | 2,171 |
| Total | 91,443 | 91,420 |

The web delta is 101 deletions and 78 additions. The changes share diagnostic cards, the applied-rule list, and onboarding draft errors without dropping routes, actions or text. The 23-line net decrease is about 0.025% of this baseline. It is not a reduction by half.

## Historical properties

The ledger `docs/agents/fixes.jsonl` contains 72 rows, with 72 distinct issue references and 72 distinct primary test references at the baseline. This is a lower bound on historical fixes, not a census of all fixes. The type or completeness of a regression cannot be inferred merely from a test name or a loop.

Three entries now have additional, explicit deterministic input families in `tests/test_historical_properties.py`: Git path encoding (#458, 108 combinations), diagnostic source spelling (#696, 144), and alignment of displayed demo instructions (#583, 64). The tests exercise 316 generated combinations plus one combined listing. Keep the original examples; new inputs refine what the contract promises rather than changing the expected outputs.

For future conversion, label each ledger reference as example, generated, indirect or unreviewed after reading the test and its helpers. The remaining 69 rows were not converted in this pass; this does not establish that they lack a property test.

## Proven arithmetic and its limits

[Bundle accounting](size-budgets.md#packaged-web-bundle-exact-block-accounting) proves that rounding a single byte total cannot exceed the sum of separately rounded file sizes, and undercounts by at most `n - 1` four-KiB blocks for `n` stable regular files. The test checks all 16,777,216 residue pairs in the finite model. It also reproduces two real file trees with identical raw byte totals for which only one meets the packaging budget.

The proof is for the arithmetic model, not disk allocation, JavaScript at unbounded sizes, filesystem changes or all invariants in the codebase.

## Follow-up: design token proposals

At the first PR head (`e2c661e`), proposal naming scanned the complete list of short names once per token. This follow-up counts all names in one pass and then looks each up. Names that collide still use the same fallback names, unique short names stay short, and the original token order is kept. The property is tested with the colliding names in both input orders.

Run `scripts/bench_storybook_import.py --proposals` with the original PR head and the candidate on the Python path in turn. The fixture writes a fresh proposal file on every iteration; half its names use the color prefix and shorten to an existing short name. The median of seven warm samples on Windows and Python 3.14.0 was:

| Synthetic tokens | Original PR head | Follow-up |
| ---: | ---: | ---: |
| 1,000 | 11.47 ms | 5.68 ms |
| 4,800 | 154.03 ms | 21.78 ms |
| 12,000 | 877.53 ms | 53.37 ms |

All three output digests matched. The largest fixture ran 16.44x faster for this operation. It is not the import benchmark above or a measure of the whole application.

The follow-up also registers the benchmark in the repository's test map and shortens the testing index to 39,798 bytes, below its unchanged 40,000-byte limit. The benchmark details remain linked from that index.
