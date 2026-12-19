# GNATDOC-PUBLICATION-005 evidence

Produced on 2026-12-18 from `git archive` of the tested commit
`ae1511d0ee676d36f84a57728ab13474f92ecc54` (tree
`c22ed8b7c2f53ce8479df1fdae2ad00fc716ccdd`), not from a working tree. It merges
the base, `main` at `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, into the change.
`main` moved there from `ece4ffc4b4739a7dd8d4d484b56878c8c06690c6` (PR #54) when
PR #52, the v0.1.10 candidate, was merged after this change was first delivered.
The engine of `9dbc8bc` differs from `ece4ffc` only in its version line. The
commit that updates this directory changes only documentation and evidence.

| File | Content |
| --- | --- |
| `identity.json` | Tested and base commits, framework revisions and their roles, tools, verified inputs |
| `history.json` | The earlier commits of this change and the advance of `main`: what each run found, and what was reused (nothing) |
| `reproduction.json` | The new tests and the qualifier with the engine of `main`, per package before and after |
| `character-literals.json` | The qualifier's report: five GNAT builds, two fixture sites, GNAT's inventory against every published declaration, GNAT body links, Chromium, tampering, 17 cases |
| `probes.json` | Nine framework closures at four framework revisions, with `main` and the tested commit; documented, published, unexpected omissions, search, omission reasons, output digests, GNAT body-link checks, Chromium |
| `comparison.json` | `main` against the tested commit on the seven retained configurations; the effect of the setting on them |
| `mel.json` | MEL Bridge `e108396`: callables with a body link |
| `renamings.json`, `language-modes.json` | The PUBLICATION-004 and -003 qualifiers, each also with the engine of `main`: unchanged results |
| `controls.json` | Marker and enumeration fixtures (also with the engine of `main`), layout survey, source-view browser qualification, SOURCE-RETURN-001 qualification |
| `unit.json` | Complete suite on Python 3.11, 3.12 and 3.13, normal and `-O`, with live Chromium tests on 3.13 |
| `mutation.json` | 27 mutations with an unmutated control and runner checks: all detected by failed assertions |
| `packaging.json` | Wheel and sdist builds, content audits and installed tests per Python version |

How to read the results:

* **Framework revisions.** `retained` (`e73e82c`) is the input of PUBLICATION-001
  to -004. `current` (`e904cde`) is what PUBLICATION-004 qualified. `refreshed`
  (`f7c5b6a`) was framework `main` when this work was pinned. `latest`
  (`373891a`) is framework `main` when the final run started, after PRs #73 and
  #74. They add two public specifications to `backtest` and the generic package
  `Market.Optimization.Intraday_Sweeps`. The earlier runs used `ed03dc9`, after
  PR #73 only (`history.json`). All four were exported with `git archive`, and
  each export was checked against the git objects.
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
  byte-identical. The callables of `Intraday_Sweeps` carry
  `no-qualified-package-body`: the engine does not take a generic package's body
  for an ordinary body, as on `main`.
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
  mutants were not detected by assertion; the third commit (`1fe7f12`) adds
  tests only and was qualified completely. Its documentation commit (`61a109c`)
  was delivered, qualified again with the same results, and passed hosted CI.
  `main` then advanced, and the merge (`ae1511d`) was qualified from the
  beginning. In that run, the first source-view attempt failed at argument
  validation: the harness still passed the arguments that the script took
  before the merge. It was rerun with the official 0.1.9 wheel and frozen
  `main`, as the merged script requires (`controls.json`). No stage of an
  earlier run was reused.
* **`language-modes.json`, `renamings.json`.** The language-mode report is
  byte-identical to the one that the engine of `main` produces in the same run.
  It differs from PUBLICATION-003-R1, because PR #53 changed the source pages.
  The renaming report is identical to `main`'s apart from its Chromium section,
  which runs only with this change.
* **`controls.json`.** The marker and enumeration reports are byte-identical to
  those of the engine and scripts of `main`. They differ from PUBLICATION-002's
  in the digest of one site, whose presentation manifest records the enhancer
  version (0.1.9 then, 0.1.10 now).
* **`character-literals.json`.** Page edits of nine cases are synthetic, not
  GNATdoc output. Every other page is GNATdoc's, reproduced by the qualifier.

Not run: `check_metadata_browser.py`, whose known failures on framework sites are
outside this task. Also not run: six integration tests in `research/gnatdoc031`
and `research/gnatdoc032` that need a private environment. Back to API and
bookmarked source URLs were exercised in Chromium on the fixture site and in the
SOURCE-RETURN-001 qualification, not on the framework closures.
