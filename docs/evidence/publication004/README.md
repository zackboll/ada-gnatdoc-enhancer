# GNATDOC-PUBLICATION-004 evidence

Produced on 2026-12-18 from `git archive` of the tested commit
`2e736d3552160218bf2382df5b9fb3e9314aad08` (tree
`7860b8bb595ea67c492abf5d18876f9c47e473e8`), not from a working tree. It
merges `main` at `36528746b2d27d9e1b901522dbfd0863b5212f27` (PR #53) into this
change, and every comparison with `main` uses that commit. The commit that adds
this directory changes only documentation and evidence.

| File | Content |
| --- | --- |
| `identity.json` | Tested and base commits, framework revisions and their roles, tools, verified inputs |
| `recovery.json` | The interrupted first qualification, two superseded ones, the advance of `main`, and what was reused (nothing) |
| `reproduction.json` | The new tests on the engine of `main`, and GNAT's target of `Own` at three framework revisions |
| `renamings.json` | The qualifier's report: five GNAT versions, the fixture site, GNAT's target of every renaming, navigation, Chromium, 23 cases |
| `probes.json` | Nine framework closures at three framework revisions, with `main` and the tested commit, with and without the setting; counts, output digests, GNAT body-link checks, Chromium |
| `comparison.json` | `main` against the tested commit on the seven retained configurations; the effect of the setting on them |
| `mel.json` | MEL Bridge `e108396`: callables with a body link |
| `language-modes.json` | The PUBLICATION-003 qualifier, unchanged results |
| `controls.json` | Marker and enumeration fixtures, layout survey, source-view browser qualification |
| `unit.json` | Complete suite on Python 3.11, 3.12 and 3.13, normal and `-O`, with live Chromium tests on 3.13 |
| `mutation.json` | 33 mutations with an unmutated control and runner checks: all detected by failed assertions |
| `packaging.json` | Wheel and sdist builds, content audits and installed tests per Python version |

How to read the results:

* **Framework revisions.** `retained` (`e73e82c`) is the input of PUBLICATION-001
  to -003. `pinned` (`7f9a030`) was framework `main` when this work started.
  `current` (`e904cde`) is framework `main` after PR #69, merged while the
  workstation was down; it adds one public specification and does not change
  `Own`. `d841` (`d841ae7`, where P2 was found) is used only for GNAT's target
  of `Own`.
* **`probes.json`.** `main-*` runs use the engine of the base commit, the others
  the tested commit. All use `language_mode = "gnat2022"` except `*-default`.
  With `main`, Validation fails at `pinned` and `current` (P2). Without the
  setting, both engines publish Optimization and Validation without source
  browsing (S1, unchanged); those rows do not count as schema 2. `base` compares
  each site with the same revision published by `main`.
* **`recovery.json`.** The workstation restarted during the final qualification
  of `e6c48f1`. Its completed stages are listed with their exit status but were
  not reused: review then changed the engine (`8598666`), and that revision's
  complete run found a test that failed with an error instead of an assertion
  (`bb2f106`, tests only). During the run of `bb2f106`, PR #53 was merged into
  `main`; it changes `source_view.py`. The merge `2e736d3` is the exact union of
  both sides. Every stage here was run on `2e736d3`.
* **PR #53.** It changes the source pages of every schema-2 site. Compared with
  the run before the merge, only source pages and `presentation.json` differ
  (`difference_from_the_run_before_the_merge_of_main`), so the outputs no longer
  equal the PUBLICATION-003-R1 evidence. Every comparison with `main` uses
  `main` with #53.
* **`renamings.json`.** GNAT decides legality and targets. The page edits of five
  cases are synthetic, not GNATdoc output. Case
  `cross-own-package-through-renaming` records a limit: GNAT names a subprogram
  of the declaring package, reached through a package renaming, which the
  enhancer reads as another package's name and claims nothing for.
* **`reproduction.json`.** On the engine of `main`, 27 `FAIL` entries are failed
  assertions. Of 58 `ERROR` entries, 56 come from the parameter `owner`, which
  `main` lacks, and two from tests that read the site after `main` rejected it.

Not run: `check_metadata_browser.py`, whose known failures on framework sites are
outside this task; six integration tests in `research/gnatdoc031` and
`research/gnatdoc032` that need a private environment; probes of framework
`d841ae7` (GNAT's target of `Own` there is recorded).
