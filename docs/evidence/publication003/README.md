# GNATDOC-PUBLICATION-003 evidence

> **Superseded by [`../publication003-r1`](../publication003-r1/README.md).** This is the
> evidence of the revision that independent review found incomplete (`689311e`).
> Its results were measured as stated, but its fixtures had no qualified
> character literal, so they did not show the defect. In `comparison.json`,
> `candidate_engine_sha256` also covers bytecode files and is not reproducible.
> The correct value is
> `b4a7001200a9f8582fff8b41c228f52e0a6d66d54f1d08fdd7a1f37ae3f528bf`. The data files
> are unchanged.

Produced on 2026-12-16 from `git archive` of the implementation commit
`7ad0fffdc5148c36c20d2452093807512d8ae9fc` (tree
`52aabff491bd745ab451cf32311a3f897a03182a`), not from a working tree. The
commit that adds this directory changes only documentation and evidence.
Evidence of earlier tasks is unchanged.

| File | Content |
| --- | --- |
| `identity.json` | Tested, base, framework and tool identities; how the inputs were verified |
| `compiler.json` | GNAT 13.2 to 16.1: accepted words for ten switches, version pragmas, and the two Ada 2022 parallel constructs |
| `language-modes.json` | The qualifier's report: words, 525 position checks, both sites, rejections, 19 cases, fixture hashes |
| `original.txt` | The defect-specific tests on the original and the corrected engine |
| `probes.json` | Nine framework closures with `main` and the tested commit, without and with the setting, and on the newer framework revision; per closure the counts, output digest, GNAT cross-reference and Chromium result |
| `comparison.json` | `main` against the tested commit on the seven retained configurations, and the effect of the setting on them |
| `mel.json` | MEL Bridge `e108396`: 1,107 of 1,108 callables with a body link |
| `controls.json` | The marker and enumeration fixtures and the layout survey of the earlier tasks; the source-view browser qualification; the framework with an ordinary name instead of `Parallel` |
| `unit.json` | Complete suite on Python 3.11, 3.12 and 3.13, normal and `-O`, with live Chromium tests on 3.13 |
| `mutation.json` | 74 mutations with an unmutated control and runner checks |
| `packaging.json` | Wheel and sdist builds, content audits and installed tests per Python version |

How to read the results:

* **Compiler evidence and synthetic controls.** GNAT decides legality and body
  lines in `compiler.json`, `language-modes.json` and the cross-references in
  `probes.json`. That an Ada 2022 compiler would reject `Parallel` as a name is
  not compiler evidence: no tested GNAT does. It rests on RM 2.9. Edited words,
  swapped links in the browser tests and mutations are synthetic.
* **`original.txt`.** The original engine rejects the new configuration key, so
  it cannot load these tests unchanged. A copy of it was given the new
  configuration reader and the module `language.py`; no original file that reads
  Ada, matches bodies or writes pages was changed. Many recorded cases fail there
  for the general reason that the fixture site is rejected. The reported defect
  itself is the reason `unsupported package body boundary`, which
  `test_s1_a_body_that_declares_a_function_named_parallel` requires of the
  default mode.
* **`probes.json`.** With `main` and without the setting, pinning fails for
  Optimization and Validation; those sites are then enhanced without source
  browsing and do not count as schema 2. In the newer framework revision
  Validation fails for a separate reason (P2 in the document).
* **Search.** Constants are not indexed, so `searches` counts types, subtypes and
  subprograms.

Not run: `check_metadata_browser.py`, whose known failures on framework sites are
outside this task, and the BODY-004 to BODY-006 reconstruction campaign.

Corrections during this work:

* The first implementation commit, `a60a11f`, passed the local stages that were
  run, but hosted CI failed: the browser stage of `qualify_source_view.py`
  passes its own configuration object, which had no `language_mode`. That stage
  had not been run locally. The tested commit fixes the script and the stage is
  part of this evidence. `src` is the same in both commits.
* On that commit one of the 74 mutants survived: the words of a private child
  were only computed for files that contain `private`. The engine did not have
  this error, but the test could not see it. The tested commit's test does.
