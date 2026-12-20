# PUBLICATION-006 evidence

- `opencl.json`: independent native inventory, source/search coverage, omission
  ledger and publication hashes. The normal and optimized runs matched.
- `browser/browser.json`: Chromium route and line checks for desktop/mobile,
  light/dark, native navigation with JavaScript disabled, and offline source.
  The same directory contains the 16 screenshots from the successful run.

Inputs: OpenCL Ada `610728ca84865e96f92fa5420e7414cd34aecffd`, tree
`b8807d02127f6c72e5adf111c29d42036ee45ef4`; GNATdoc 26.0.0; enhancer
release baseline `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, tree
`75b4918e6a66670fd7ce1181ed208ca6f93043b9`. The official wheel and release
archive matched their published SHA-256 checksums.

The released wheel rejected both the minimal fixture and the complete OpenCL
site during inventory, dry-run and enhancement (exit 2). The official pin
script rejected the same input at reconciliation (exit 1), without writing an
output pin. Verification rejected the absent publication manifest (exit 2).
The native trees were unchanged. The flat control passed all five commands.

See [the qualification procedure and coverage summary](../../nested-generic-packages.md).

## R1

`r1-qualification.json` records the qualification of the integrated merge
`f1c7be6` (tree `a1d91be`, parents `71c5958` and main `b510c98`, which contains
PUBLICATION-005). Every campaign was regenerated on that exact commit:

* Source suites on Python 3.11, 3.12 and 3.13, normal and optimized, plus the
  installed wheel and the wheel rebuilt from the sdist. Each of the 18 cells
  ran 1,159 tests, including the 16 combined PUBLICATION-005/006 controls.
  The source suite on 3.13 ran live Chromium and skipped one test, which
  needs the isolated official v0.1.10 wheel. Every other cell skipped 14:
  12 opt-in Chromium tests, the optional Pillow diagnostic and the same wheel
  test. Strict twine and the archive audits passed.
* The OpenCL qualification and Chromium report are identical to the committed
  `opencl.json` and `browser/browser.json`.
* The fixture qualifiers, enumeration survey, BODY-005 retained and pinned MEL
  reports, all 45 Ada Market Framework outputs, and the GNAT 16.1 BODY-006
  correspondence ledger are byte-identical to those of PUBLICATION-005 R2 and
  to each other across modes. The compact ledger rows equal
  `docs/evidence/body006/callables.json`. MEL keeps the 994 official
  destinations and has 1,105 unpinned and 1,107 of 1,108 authorized verified.
* PUBLICATION-001 retained publications equal R2 in every corpus and in all
  14 language-mode trees. Only the candidate engine digest differs; it is
  recomputed from the `f1c7be6` runtime.
* The historical v0.1.10 replay and the successor replay are version-only
  against three authorities for all 17 disabled profiles. The two produce
  identical bytes, and the retained profiles keep exact v0.1.10 bytes.
* Source-view, search and examples browser workflows and the 134-case
  screenshot plan passed.
* All 27 inherited publication mutations, 19 release mutations and the eight
  dedicated P2/P3 mutations were detected. Injected runner faults were
  classified as infrastructure, not detections.

The record also lists excluded attempts. None of them counts as evidence:

* a working-tree pre-check run without the declared `markdown-it-py`
  dependency;
* a driver interpreter without PyYAML;
* a wrapper comparison that read the wrong summary path. All of its substeps
  passed.

It also records `47e8e8b`, a never-pushed local commit with the same tree but
only one parent, which `f1c7be6` replaced.