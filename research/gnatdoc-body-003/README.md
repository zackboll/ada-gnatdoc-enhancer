# GNATDOC-BODY-003 research

Research artifacts for [the BODY-003 report](../../docs/body-profile-resolution-research.md).
Nothing in this directory is packaged, imported by `ada_gnatdoc_enhancer`, or
used at runtime. `research/` is outside `MANIFEST.in`.

| Path | Purpose |
| --- | --- |
| `omissions.json` | All 114 omitted MEL callables: profile, location, released and exact internal reasons, GNAT destination and form, prototype result, root cause, minimal rule sets and disposition. Consumer files are identified only by path and SHA-256. |
| `matrix.json` | Root-cause classes, proposed rules (construct, restriction, complexity, risk, MEL and fixture evidence) and cumulative tiers. |
| `results.json` | Identities, reproduced baseline, per-rule/leave-one-out/tier counts, GNAT type-identity cross-check, simulated publication deltas (tree, manifest and per-file hashes) and retained-fixture results. |
| `prototype.py` | Opt-in extensions E1–E10 over the released resolver, and the additive merge. With no flags it must equal `body_destinations.reconcile`. |
| `fixtures/src`, `fixtures/expected.json`, `fixtures.py` | Generic, valid Ada positive and negative controls with pinned GNAT 16.1.0 body references. |
| `tests/test_prototype.py` | Fixture oracle and rule counterexamples. Runs without GNAT; recompiles when `gnatmake` is available. |
| `harness/` | The disposable-workspace scripts that produced the JSON evidence. |

## Run the controls

```sh
PYTHONPATH=src python -m unittest discover -s research/gnatdoc-body-003/tests -v
PYTHONPATH=src python -O -m unittest discover -s research/gnatdoc-body-003/tests -v
# With GNAT 16.1.0 on PATH, also recompile and compare all pinned references:
(cd research/gnatdoc-body-003 && PYTHONPATH=../../src python fixtures.py --compiler)
```

## Reproduce the MEL evidence (disposable workspace)

All consumer inputs stay in `$BODY003_WORKSPACE`. Each step reads the previous
step's JSON. The tracked files are regenerated in the last steps and must be
byte-identical.

1. Download the four v0.1.9 release assets into `$BODY003_WORKSPACE/release`.
   Check them against the GitHub digests and `SHA256SUMS`. Install the wheel
   non-editably, by hash, together with the pinned `guides` extras
   (`markdown-it-py==3.0.0`, `mdurl==0.1.2`), into
   `$BODY003_WORKSPACE/official-env`, outside the checkout.
2. Copy MEL `docs/tools` and `scripts/*.py` from `e108396` into
   `$BODY003_WORKSPACE/auditors` and apply the retained BODY-002 expression
   overlay. The result's `body_profiles.py` SHA-256 is recorded in
   `results.json`.
3. Generate the MEL export: `harness/generate.sh` (GNATdoc 26.0.0, GNAT 16.1.0
   and GPRbuild 26.0.0 must be installed).
4. With `PYTHONPATH=$BODY003_WORKSPACE/auditors`, run the following through the
   official interpreter, in this order:
   1. `baseline.py` — official schema-2 publication and independent reconstruction;
   2. `diagnose.py` — exact causes and GNAT destinations;
   3. `research.py` — parity, single rules, tiers, leave-one-out;
   4. `classify.py` — minimal rule sets;
   5. `typecheck.py` — GNAT type references;
   6. `simulate.py` — official-wheel rendering per tier;
   7. `project.py` — byte projection;
   8. `reveal.py`, `rawdelta.py`, `exposure.py`.
5. Retained fixtures: run `retained.py`. Then compile the recorded upstream
   revisions into `$BODY003_WORKSPACE/retained-<commit>/obj` (MEL) and
   `$BODY003_WORKSPACE/core/obj` (Core) with
   `gnatmake -gnat2022 -gnatc -c`, and run `retainedcheck.py`.
6. Regenerate the tracked files: `inventory.py`, `results.py`, `matrix.py`.

GNAT is used only to qualify this research. The proposed rules are lexical, and
the enhancer stays compiler-free at runtime.
