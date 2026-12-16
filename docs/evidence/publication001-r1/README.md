# GNATDOC-PUBLICATION-001-R1 evidence

Produced on 2026-12-15 from `git archive` of the corrected implementation
commit `ab7e16a1a07b460d5348a40cbaf60991b6050544` (tree
`498025e7bab8476db91be6c40bea411d6fefda81`), not from a working tree. The commit
that adds this directory changes only documentation and evidence.
[`../publication001`](../publication001/README.md) is the historical evidence of the
original revision. It is unchanged, and nothing in it was relabeled as a
result of this run.

| File | Content |
| --- | --- |
| `identity.json` | Reviewed, tested, base, framework and tool identities; how retained inputs were verified |
| `reproduction.json` | Both review findings on the reviewed and the corrected code, and the new tests run against the reviewed code |
| `mutation.json` | Mutation runs with an unmutated control and runner checks: original tests on the reviewed commit, and the tested commit. Supersedes the original claim |
| `unit.json` | Complete suite and declaration suites, normal and `-O`, live Chromium tests enabled |
| `controls.json` | Compiler-backed fixture: GNAT legality, GNATdoc reproduction and outcome of all 18 variants |
| `comparison.json` | `main` against the candidate on the seven retained configurations, with `audit_rc` per engine and equality with the historical result |
| `probes.json` | Nine framework closures with 0.1.9 and the candidate, each compared with the historical evidence |
| `browser.json` | Projection navigation, real-site and metadata checks, with every failed check |
| `packaging.json` | Wheel and sdist builds, content audits and installed tests per Python version |

Known non-passing results, unchanged from the original revision:

* `probes.json`: backtest, optimization and validation stop at P1 (1, 2 and 3
  enumerations). All nine closures fail with 0.1.9, as expected (U1).
* `browser.json`: `check_metadata_browser.py` fails its deep-link check on
  the two framework probe sites (4 of 104 and 4 of 368 checks). It exits 0
  even so; the recorded `status` is authoritative.
* `controls.json`: `wrong-indicator` is accepted although GNAT rejects it
  (documented boundary).
* `reproduction.json`: `FAIL` entries demonstrate the defects. `ERROR` entries
  only show that the reviewed script lacks the new fields and functions.

Not available on this host, and not rerun: the original GNATDOC-002 four-site
acquisition.
