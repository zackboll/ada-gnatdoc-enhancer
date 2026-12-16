# GNATDOC-PUBLICATION-002 evidence

Produced on 2026-12-15 from `git archive` of the implementation commit
`6d145a5ccf66ac2985bd008b6491c13a1e19a6f4` (tree
`caea50fb29592c8edc49d73b8db6c76ec408b004`), not from a working tree. The
commit that adds this directory changes only evidence.
[`../publication001`](../publication001/README.md) and
[`../publication001-r1`](../publication001-r1/README.md) are unchanged.

| File | Content |
| --- | --- |
| `identity.json` | Tested, base, framework and tool identities; how retained inputs were verified |
| `unit.json` | Complete suite and declaration suites, normal and `-O`, with live Chromium tests; test counts of the source-view and implementation-navigation modules |
| `controls.json` | Both compiler-backed fixtures: GNAT legality, GNATdoc reproduction and outcome of every variant |
| `survey.json` | 1,254 enumeration layouts rendered by GNATdoc and compared with the enhancer |
| `mutation.json` | 32 mutations with an unmutated control, runner checks, and the comparison for the two equivalent ones |
| `comparison.json` | `main` against the candidate on the seven retained configurations |
| `probes.json` | Nine framework closures with 0.1.9, `main`, and the candidate with schema-1 and schema-2 source browsing |
| `browser.json` | Projection, source-link and search navigation; real-site checks; `qualify` results |
| `blockers.json` | P1 (resolved) and S1 (open) |
| `packaging.json` | Wheel and sdist builds, content audits and installed tests per Python version |

Non-passing results and boundaries:

* `probes.json`: schema-2 pinning fails for optimization and validation (S1).
  Those two sites are then enhanced and verified without source browsing.
  Specification browsing (schema 1) passes for all nine closures. With `main`,
  backtest, optimization and validation fail on P1, and all nine fail with
  0.1.9, as expected.
* `mutation.json`: two mutants survive and are considered equivalent.
* `controls.json`: `trailing-space` is accepted against the original output by
  the older, unchanged abbreviation rule (documented boundary).
* `browser.json`: `market-storage-real` and `market-validation-real` first
  failed without a report, because the harness started that checker outside a
  Git repository. They were rerun on the same archive and workspaces.

Not run: `check_metadata_browser.py` (its known failures on framework sites
are outside this task) and the original GNATDOC-002 four-site acquisition,
which is not on this host. The GNATdoc renderer source is the one recorded in
`../publication001/provenance.json`.
