# GNATDOC-PUBLICATION-005 evidence

Produced on 2026-12-18 from `git archive` of the tested commit
`1fe7f1200cc24923c1a8c4ada45b27321a44036f` (tree
`9a30147a3255f62e40875dc97c7f85e9c253643a`), not from a working tree. The base,
`main` at `ece4ffc4b4739a7dd8d4d484b56878c8c06690c6` (PR #54), did not move
during the work. The commit that adds this directory changes only documentation
and evidence.

| File | Content |
| --- | --- |
| `identity.json` | Tested and base commits, framework revisions and their roles, tools, verified inputs |
| `history.json` | The two earlier commits of this change, what their runs found, and what was reused (nothing) |
| `reproduction.json` | The new tests and the qualifier with the engine of `main`, per package before and after |
| `character-literals.json` | The qualifier's report: five GNAT builds, two fixture sites, GNAT's inventory against every published declaration, GNAT body links, Chromium, tampering, 17 cases |
| `probes.json` | Nine framework closures at four framework revisions, with `main` and the tested commit; documented, published, unexpected omissions, search, omission reasons, output digests, GNAT body-link checks, Chromium |
| `comparison.json` | `main` against the tested commit on the seven retained configurations; the effect of the setting on them |
| `mel.json` | MEL Bridge `e108396`: callables with a body link |
| `renamings.json`, `language-modes.json` | The PUBLICATION-004 and -003 qualifiers, unchanged results |
| `controls.json` | Marker and enumeration fixtures, layout survey, source-view browser qualification, SOURCE-RETURN-001 qualification |
| `unit.json` | Complete suite on Python 3.11, 3.12 and 3.13, normal and `-O`, with live Chromium tests on 3.13 |
| `mutation.json` | 27 mutations with an unmutated control and runner checks: all detected by failed assertions |
| `packaging.json` | Wheel and sdist builds, content audits and installed tests per Python version |

How to read the results:

* **Framework revisions.** `retained` (`e73e82c`) is the input of PUBLICATION-001
  to -004. `current` (`e904cde`) is what PUBLICATION-004 qualified. `refreshed`
  (`f7c5b6a`) was framework `main` when this work was pinned. `latest`
  (`ed03dc9`) is framework `main` after PR #73, which was merged during the final
  run and adds two public specifications to `backtest`. All four were exported
  with `git archive`, and each export was checked against the git objects.
* **`probes.json`.** `main-*` runs use the engine of the base commit, the others
  the tested commit. All use `language_mode = "gnat2022"` except `*-default`.
  `native_documented` counts the callables, types and subtypes in GNATdoc's
  entity lists. They are read from the original pages by the evidence tooling,
  not by the engine. `unexpected_omissions` lists those that the source view
  does not publish; it is empty at every revision. Without the setting
  (`retained-default`), pinning is refused for Optimization and Validation, as
  on `main` (S1). Those two sites have no source view (`source_view_schema`
  null), so their omission counts do not apply; they do not count as schema 2.
  `base` compares each site with the same revision published by `main`. All are
  byte-identical.
* **`reproduction.json`.** With the engine of `main`, the new tests give 84
  assertion failures. All 25 errors come from interfaces that `main` lacks:
  `native_declarations`, `malformed`, `declaration_inventory` and the
  language-mode parameter of `public_declarations`. The qualifier with the engine
  of `main` publishes 18 of the 66 expected fixture declarations, without an
  error, and fails 16 of 17 cases.
* **`history.json`.** Review of the first commit (`9a52ae6`) found a false
  rejection: GNAT's scanner reads a tick after `all`, `delta` and `digits`
  (`A.all'Access`), and the new lexical check did not. Its run was stopped. The
  second commit (`ce681c4`) fixed it and was qualified completely. Three of its
  mutants were not detected by assertion; the third commit adds tests only. No
  stage of an earlier run was reused.
* **`language-modes.json`.** The report is byte-identical to the one that the
  PUBLICATION-004 final run produced for `37312ed`, whose tree is the tree of
  `main`. It differs from PUBLICATION-003-R1, because PR #53 changed the source
  pages.
* **`character-literals.json`.** Page edits of nine cases are synthetic, not
  GNATdoc output. Every other page is GNATdoc's, reproduced by the qualifier.

Not run: `check_metadata_browser.py`, whose known failures on framework sites are
outside this task. Also not run: six integration tests in `research/gnatdoc031`
and `research/gnatdoc032` that need a private environment. Back to API and
bookmarked source URLs were exercised in Chromium on the fixture site and in the
SOURCE-RETURN-001 qualification, not on the framework closures.
