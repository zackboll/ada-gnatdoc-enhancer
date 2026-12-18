# GNATDOC-PUBLICATION-003-R1 evidence

Produced on 2026-12-16 from `git archive` of the corrected implementation commit
`42281fc0f53d35fe7c8514550232dd91d9d90109` (tree
`0d039791da7bfcab8671abdad1cf39e190108d6c`), not from a working tree. The commit
that adds this directory changes only documentation and evidence.
[`../publication003`](../publication003/README.md) is the evidence of the reviewed
revision. Its files are unchanged, except for a note at the top of its index.

| File | Content |
| --- | --- |
| `identity.json` | Tested, reviewed, base, framework and tool identities; how the inputs were verified |
| `reproduction.json` | The review finding: GNAT's decision, the reviewed and the corrected engine, the new tests and the qualifier on both |
| `language-modes.json` | The qualifier's report: words, 525 position and 441 use checks, both sites, rejections, 23 cases, fixture hashes |
| `compiler.json` | GNAT 13.2 to 16.1: accepted words for ten switches, version pragmas, and the two Ada 2022 parallel constructs |
| `original.txt` | Four defect-specific tests on the engine of `main` and on the corrected one |
| `probes.json` | Nine framework closures with `main` and the tested commit, without and with the setting, and on the newer framework revision; counts, output digests, GNAT cross-reference, Chromium results, and equality with the reviewed revision |
| `comparison.json` | `main` against the tested commit on the seven retained configurations, the effect of the setting on them, and the corrected engine digests |
| `mel.json` | MEL Bridge `e108396`: callables with a body link |
| `controls.json` | The marker and enumeration fixtures and the layout survey of the earlier tasks; the source-view browser qualification; the framework with an ordinary name instead of `Parallel` |
| `unit.json` | Complete suite on Python 3.11, 3.12 and 3.13, normal and `-O`, with live Chromium tests on 3.13 |
| `mutation.json` | 80 mutations with an unmutated control and runner checks |
| `packaging.json` | Wheel and sdist builds, content audits and installed tests per Python version |

How to read the results:

* **Engine digest.** `candidate_engine_sha256` in `../publication003/comparison.json`
  is not reproducible, because it covers bytecode files. `engine_digests` in
  `comparison.json` gives the correct value and the method. The digests here were
  also recomputed from the git objects.
* **`walker-tokenizer-default`** in `mutation.json` removes the argument whose
  absence was the defect. Ten tests of behavior detect it.
  `detected_only_by_the_call_check` lists one mutation, `reference-span-default`.
  It changes no behavior: the text it affects holds only names, dots and
  comments. It is detected only because a test reads the engine's source and
  requires every call to state the reserved words.
* **`reproduction.json`.** `FAIL` counts include subtests. One test alone runs
  each use with three spellings of each word in each mode.
* **Compiler evidence and synthetic controls.** GNAT decides legality and body
  lines. That an Ada 2022 compiler would reject `Parallel` as a name is not
  compiler evidence: no tested GNAT does. It rests on RM 2.9. Edited words,
  swapped links in the browser tests and mutations are synthetic.
* **`original.txt`.** The engine of `main` was given the new configuration reader
  and the module `language.py`, so that it can load the tests. No file that reads
  Ada, matches bodies or writes pages was changed.
* **`probes.json`.** With `main` and without the setting, pinning fails for
  Optimization and Validation; those sites are then enhanced without source
  browsing and do not count as schema 2. In the newer framework revision
  Validation fails for a separate reason (P2 in the document).

Not run: `check_metadata_browser.py`, whose known failures on framework sites are
outside this task, six integration tests in `research/gnatdoc031` and
`research/gnatdoc032` that need a private environment, and the BODY-004 to
BODY-006 reconstruction campaign.
