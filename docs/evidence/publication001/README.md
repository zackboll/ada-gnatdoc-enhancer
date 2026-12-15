# GNATDOC-PUBLICATION-001 evidence

Produced on 2026-12-14 from `git archive` of implementation commit
`8fffc758334c751cc7a15639cbed3ff5bb095750` (tree
`8dd6236d6272806ba0f78f7a1d4a93a030a9ef38`), not from a working tree. The
commit that adds this directory changes only documentation and evidence.
Hosts and tools: Debian Linux, GNAT 14.2.0, GNATdoc 26.0.0 (20260415, SHA-256
in `identity.json`), CPython 3.11/3.12/3.13, Playwright 1.64.0 Chromium.

| File | Content |
| --- | --- |
| `identity.json` | Candidate, base `main`, framework and tool identities |
| `provenance.json` | GNATdoc renderer source excerpts and hashes behind U1 and P1 |
| `probes-released.json` | Nine framework closures with released 0.1.9: full declaration audit, `enhance` result, GNATdoc output hashes |
| `probes-candidate.json` | The same closures with the candidate and pinned schema-2 source browsing, including body-link omission counts |
| `blockers.json` | P1 native snippets, the U3 reproduction, generic/instantiation and Tagged-types index inventory |
| `controls.json` | Compiler-backed fixture qualification (normal run, plus the hash and result of the identical `-O` run) |
| `comparison.json` | `main` against the candidate on the previously supported corpora: identical audits and output bytes |
| `unit.json` | Complete unit suite in normal and `-O` modes, live Chromium tests enabled |
| `packaging.json` | Wheel/sdist builds, content audits, installed and sdist-rebuilt tests per Python version |
| `browser.json` | Chromium projection navigation, real-site and metadata checks, with every failed check |

Scratch inputs (framework export, GNATdoc output of the probes and corpora,
logs) are not committed. Downloaded market data, credentials and private
material were neither used nor produced.

Known non-passing results, reported as found:

* `probes-*`: backtest, optimization and validation fail at P1 (GNATdoc
  enumeration abbreviation) with the candidate; with 0.1.9 their audits
  also contain the U1 failures.
* `browser.json`: `check_metadata_browser.py` fails its deep-link check on
  the two probe sites it ran on (4 of 104 and 4 of 368 checks) because it deep-links into the alphabetically
  first package, and the framework root package `Market` has no declaration.
  This is a pre-existing checker assumption, left unchanged. That script also
  exits 0 when it reports `fail`, so its recorded `status` is authoritative.
* `controls.json`: the `wrong-indicator` variant is accepted. GNAT rejects it,
  but GNATdoc renders it identically; legality is the compiler's job, and the
  boundary is documented.
