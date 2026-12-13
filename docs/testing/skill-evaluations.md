# Compare recorded skill evaluations

Write a scenario file that maps stable names to explicit checks, such as
`{"calculate":"total equals 12","format":"header is present"}`.
Each run records a distinct `variant`, the same non-empty `context` object (fixtures, host and setup held fixed)
and `trials` with `scenario`, `check`, `verdict` (`pass`, `fail` or `null`),
`interventions` and `seconds`. Leave unavailable measurements null.

```sh
python scripts/compare_skill_evaluations.py scenarios.json baseline.json candidate.json
```

The report exposes missing scenarios and changed checks alongside the verified rate and denominators
for each variant. Keep one variable under test. The comparator does not run agents or send traces.
`tests/test_skill_evaluations.py` covers the two synthetic scenarios.

See [Kinds of tests](../testing.md#kinds-of-tests) for the other checks.
