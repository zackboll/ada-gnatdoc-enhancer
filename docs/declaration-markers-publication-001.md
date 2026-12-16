# GNATDOC-PUBLICATION-001 — abstract, null and overriding declarations

## Result

Released 0.1.9 rejects every public subprogram declaration that carries an
overriding indicator or an `is abstract`/`is null` completion: GNATdoc 26.0.0
does not render those tokens, and no projection accepted their absence. In
[ada-market-framework](https://github.com/zackboll/ada-market-framework)
(downstream finding U1) this blocks `Market.Storage`, `Market.Storage.SQLite`,
`Market.Strategies` and every project that imports them, so only 10 of its
measured packages are published.

Three narrow projections now accept exactly those omissions. Every
declaration of the storage, collection, replay, strategies and reference
strategy closures reconciles, and those six probes enhance and verify with
schema-2 source browsing. Backtest, optimization and validation reach a
different, GNATdoc-side blocker (P1, below). Previously supported
publications are byte-for-byte unchanged.

**READY_FOR_INDEPENDENT_REVIEW.** Nothing is released, and no downstream
repository is changed: the framework adopts only an official release.

## Renderer behavior

GNATdoc 26.0.0 (AdaCore/gnatdoc `04606c2152636ca2125047e3db701b50ed356cd4`,
binary `GNATdoc 26.0.0 (20260415)`) documents an ordinary, abstract or null
subprogram declaration and an expression function through the same call with
`F_Subp_Spec` (`source/gnatdoc-comments-extractor.adb:445–487`). In the
leading and trailing styles the snippet is that specification's first to last
token (`:2873–2895`), so neither the indicator, which belongs to the enclosing
declaration, nor the completion is part of it. When the indicator shares the
specification's line, the snippet is only shifted left
(`gnatdoc-comments-extractor-code_snippets.adb:393–452`). Hashes and exact
excerpts are in [`evidence/publication001/provenance.json`](evidence/publication001/provenance.json).

A compiled fixture shows the same thing directly: replacing `is null` by
`is abstract`, removing an optional `overriding`, or adding `with Inline`
leaves GNATdoc's output byte-identical. `overriding` on an expression
function is also dropped, so the existing expression-function rule, which
expected the indicator in the native text, could never match real output.

## Projections

Implementation: `src/ada_gnatdoc_enhancer/profiles.py` (`marker_profile`).
Exact identity remains the default and is tried first.

```text
[overriding | not overriding]
(procedure | function) Identifier [Formal_Part] [return Qualified_Type]
[is abstract | is null] ;
```

| Rule | Omitted source tokens |
| --- | --- |
| `abstract-subprogram-profile` | `is abstract`, plus the indicator if present |
| `null-procedure-profile` | `is null`, plus the indicator if present |
| `overriding-indicator-profile` | `overriding` or `not overriding` |
| `expression-function-profile` (extended) | the indicator only, for an indicator-bearing expression function |

* The whole declaration is tokenized (comments, strings, character literals
  and attributes handled lexically; parentheses balanced). The native text
  must equal the source tokens with exactly the leading indicator and/or the
  single top-level suffix removed: names, modes, subtype marks, access
  definitions, defaults and result subtypes compare token for token.
* The specification must be complete: an identifier designator, an optional
  balanced formal part whose top-level groups are `Name {, Name} : ...`, and
  for a function `return` and a (dotted) subtype mark. The formal part is not
  otherwise restricted, so anonymous access-to-subprogram formals such as
  `Visit : not null access procedure (Item : Series)` are covered by exact
  token identity.
* `is null` must complete a procedure. A declaration with neither indicator
  nor completion is left to exact identity.
* Not projected (fail closed): aspects with a marker, renamings, `is
  separate`, instantiations, operator designators, access or constrained
  results, repeated or misplaced indicators, and any trailing text.
* Each accepted declaration still needs its own unique same-named native
  section and anchor; overloads therefore keep their own anchors. Omitted
  tokens are recorded in `declaration_profiles` as source-owned, never
  rendered. Body links are unchanged: abstract and null declarations keep
  the `specification-abstract` and `specification-null` omissions.

Like the earlier projections this is presentation equivalence, not semantic
analysis. The enhancer does not decide whether an indicator is legal; GNAT
does (the `wrong-indicator` control below), and GNATdoc renders such a
declaration identically. Hidden completions are protected by the existing
source pins and fingerprints, not by the projection.

**Renamings (corrected in R1).** The existing `subprogram-renaming-profile`
needs exactly one direct callable declaration with the target's name. Marked
declarations now count towards that check, whatever their indicator or
position, so a renaming of an overloaded name is still rejected even if the
overloads are distinguishable. A marked declaration is never itself a target:
the check sees its indicator and completion. A renaming with its own marker
is not projected either. As before, subprogram instantiations are not part of
the declaration inventory and so are not counted as overloads.

## Controls

**Compiler-backed fixture** (`tests/marker-fixtures`, synthetic). The positive
package contains every supported form. `scripts/qualify_declaration_markers.py`
compiles it and each variant with GNAT, regenerates the GNATdoc output (it
must equal the committed bytes), evaluates each variant against the original
output and each legal variant against its own fresh output, and publishes the
positive package twice (verify, idempotence, determinism). For the renaming
variants it also compares the fresh page with the committed one and requires
the rejected declaration to be the renaming.

| Variant | GNAT | Against original | Against its own output |
| --- | --- | --- | --- |
| `mode`, `parameter-name`, `default`, `return-type`, `access-formal` | legal | reject | accept |
| `swapped-names`, `swapped-overload-formals` | legal | reject | accept |
| `hidden-null-to-abstract`, `hidden-indicator-removed` | legal | accept (different omitted tokens / exact) | accept; output identical to original |
| `aspect` (`with Inline`) | legal | reject | reject; output identical to original |
| `renaming-overriding-overload`, `renaming-not-overriding-overload`, `renaming-marked-target` | legal | reject | reject (the renaming only) |
| `renaming-unique-target` | legal | reject | accept |
| `homograph` | rejected | reject (two declarations, one anchor) | — |
| `function-null` | rejected | reject | — |
| `misplaced-indicator` | rejected | reject | — |
| `wrong-indicator` | rejected | accept (boundary: not a compiler) | — |

GNATdoc 26.0.0 puts nested package and protected type members on their own
pages, so legal Ada cannot produce two same-named sections with the same
rendering on one page; the ambiguity controls are therefore the illegal
homograph and a duplicated native section.

**Authentic inputs.** `tests/real-fixtures/market-storage` pins the five
specifications of the `Market.Storage.SQLite` closure at framework
`e73e82ca548cf6b2e2ffc56ad778f72ed68d1cfd` and the complete GNATdoc output.
`gnatdoc-enhancer qualify` passes (hosted CI runs it): 13 abstract and 13
overriding projections, dry run, enhancement, publication, native integrity,
idempotence, anchor/link/asset/source tamper rejection and determinism.
`market-strategies-excerpts.json` covers the three abstract
`Market.Strategies` procedures.

**Tests.** `tests/test_declaration_markers.py` (29 offline tests) covers the
grammar boundaries, every variant outcome, native tampering (duplicated,
swapped, removed, rewritten and marker-bearing sections), overload anchors,
renaming targets, source integrity of hidden markers, the full publication,
and the authentic inputs. `tests/test_declaration_comparison.py` (9 tests)
covers the audits of the comparison script. All 34 deliberate mutations of
this code (16 original, 18 for R1) are detected by an assertion failure in
the profile test modules; the same modules pass on unmutated code. This
supersedes the original mutation claim, which was invalid (see R1 below).

**Browser.** `scripts/check_declaration_markers_browser.py` rebuilds every
projection of an enhanced site from its pinned native originals and, in
Chromium with JavaScript enabled and disabled, clicks each declaration's
summary link: the fragment target must be the projected heading, in view,
and the rendered declaration must equal GNATdoc's native text, with no page
error or off-origin request. Two opt-in tests (`LiveBrowser`, run by the
capture CI job) check the 16 fixture projections and require a rendered
marker, swapped overload anchors, a duplicated summary link and an
off-origin request each to fail in both modes. The check passes on the
fixture, the authentic storage site and the six passing probe sites; the
existing real-site and metadata browser checks are also recorded in the
evidence.

## Downstream probes

`scripts/probe_publication.py` builds one GNATdoc site per closure from an
export of framework `e73e82c` and runs the full audit, `enhance` and `verify`
(the candidate also with pinned schema-2 source browsing). Sparrow project
files come from the framework's Alire release; `market_filesystem.gpr` and the
Sparrow projects are excluded from documentation in the SQLite probe.

| Closure | Packages | Declarations | 0.1.9 failures | Candidate failures | Candidate enhance + verify |
| --- | ---: | ---: | ---: | ---: | --- |
| storage interface | 4 | 59 | 13 (U1) | 0 | pass |
| storage + SQLite | 5 | 74 | 26 (U1) | 0 | pass |
| collection | 5 | 80 | 13 (U1) | 0 | pass |
| replay | 6 | 108 | 13 (U1) | 0 | pass |
| strategies | 8 | 127 | 16 (U1) | 0 | pass |
| reference strategies | 20 | 192 | 28 (U1) | 0 | pass |
| backtest | 18 | 268 | 19 (18 U1, 1 P1) | 1 (P1) | stops at P1 |
| optimization | 22 | 365 | 20 (18 U1, 2 P1) | 2 (P1) | stops at P1 |
| validation | 38 | 535 | 21 (18 U1, 3 P1) | 3 (P1) | stops at P1 |

Probe sites are evidence of what one engine does with one rendering; they are
not downstream publications, which also need guides, the downstream
documentation build and an official release.

## Remaining blockers

* **P1 (GNATdoc renderer, new).** *Since resolved by
  [GNATDOC-PUBLICATION-002](enumeration-commas-publication-002.md), which also
  corrects the comma count given here.* For an enumeration with more than ten
  literals and a comment line before each literal, GNATdoc's abbreviation
  (`code_snippets.adb:153–273`) deletes literals 9 to n − 2 by appending each
  literal line's remainder to the preceding line, which is an emptied comment
  line here, so n − 10 lone `,` lines remain: `L8,` `,` `,` `,` `…,` `Ln`. The enhancer correctly fails closed.
  Affected: `Market.Backtest.Allocation.Reason` (13 literals),
  `Market.Optimization.Analysis.Metric_Name` (17) and
  `Market.Validation.Statistics.Bootstrap.Statistic` (20). A scratch-only
  experiment that tolerated exactly these commas let all three closures enhance
  and verify (without source browsing), so P1 is the only blocker found for
  them; that experiment is not a qualification. Proposal: a source-verified
  projection of this exact shape (n − 10 lone commas, literals 1–8, ellipsis
  and last literal unchanged), or an upstream GNATdoc fix.
* **U3 (GNATdoc renderer, characterized).** In "Tagged types" the index links
  a root tagged record type to `<anchor>.html`, a page GNATdoc does not
  generate; interfaces and derived types link to `<page>.html#<anchor>`. The
  enhancer fails closed (`missing local target`). No probed closure is
  affected: all Tagged-types index entries of the nine probe sites (2 to 7
  each) use the `<page>.html#<anchor>` form.
* **Generic declarations.** All ten generic library packages rendered in
  these closures (for example `Market.Optimization.Sweeps`,
  `Market.Validation.Walk_Forward`) have no declaration failure. Generic
  formal parts are not inventoried, so they gain no links. No blocker found.
* **Package instantiations.** The six public package instantiations — four
  `Ada.Containers.Vectors` lists in `Market.Collection`,
  `Market.Fixtures.Bar_Vectors`, and `Baseline is new Walk_Forward` in the
  generic `Market.Validation.Sensitivity.Runs` — have no declaration failure;
  the first five publish in every passing probe that contains their package
  (`Market.Fixtures` in all six, `Market.Collection` in four). Instance
  members are not summarized unless `[generic_instances]` is configured. No
  blocker found.
* **Nested packages and protected types** get their own GNATdoc pages, which
  the package inventory rejects. None occurs in the public parts probed.
* **Body links (enhancement, not a blocker).** Schema 2 conservatively omits
  some body links with `unsupported-or-unresolved-profile`, for example
  `Market.Storage.SQLite.Import_Dataset` and both `List_Series` overrides,
  whose profiles contain an instance type and anonymous access parameters.
  The cause was not isolated in this task. Abstract declarations are
  omitted as `specification-abstract`.
* Unchanged: U2 (search record text), U11, U12, and the downstream need for
  Sparrow in projects that import it.

## Previously supported publications

`scripts/compare_declaration_markers.py` enhances fresh copies of the same
pinned GNATdoc output with merged `main` (`74d9b8624f0c3da839714e3f4d1351a7cd9b4c09`)
and the candidate under one interpreter. Both declaration audits must succeed
and agree. Every corpus enhances and verifies with both, with identical
declaration audits and byte-identical output:

| Corpus | Configurations | Declarations | Output files |
| --- | --- | ---: | ---: |
| Ada Market Framework `e73e82c` publication (guides, schema-2 source view) | 1 | 74 | 81 |
| OpenCV Core retained authority | qualification, default, disabled, schema 2 | 1,262 | 207 / 404 |
| MEL retained authority | packages, schema 2 | 1,449 | 49 / 131 |

The Geometry, generic Core, external-type and other committed real fixtures
run in the unit suite. The original GNATDOC-002 four-site acquisition is not
on the qualification host and was not rerun.

## Reproduction

```sh
PYTHONPATH=src python -B scripts/qualify_declaration_markers.py \
  --gnatdoc /absolute/gnatdoc-26.0.0-20260415 --workspace /absolute/new-dir
python -I -B scripts/compare_declaration_markers.py --python /absolute/python \
  --baseline /absolute/main/src --candidate /absolute/candidate/src \
  --corpora /absolute/corpora.json --workspace /absolute/new-dir
python -I -B scripts/probe_publication.py --source-root /absolute/framework-export \
  --name storage-sqlite --with gpr/market_storage.gpr --exclude ... \
  --gpr-path ... --gnatdoc /absolute/gnatdoc --python /absolute/python \
  --engine-src /absolute/candidate/src --source-view --output /absolute/new-dir
```

Evidence for the original revision, produced from an exact archive of its
implementation commit, is in [`evidence/publication001`](evidence/publication001/README.md).
It is historical and unchanged. Evidence for the corrections below is in
[`evidence/publication001-r1`](evidence/publication001-r1/README.md).

## Corrections after independent review (R1)

Independent review of `5eaf316fac5739c8460e58d2bae8da17bcbb0e9a` found two P2
defects. Both were reproduced on that revision before the correction.

* **Overloaded renaming targets.** `renaming_profile` read the defining name
  at a fixed token position, so an overload with a leading `overriding` or
  `not overriding` escaped the unique-target check. On `main` the same
  assumption was unreachable in a publication, because the marked overload
  itself was rejected (U1); accepting marked declarations exposed it.
* **Failed audits compared as equal.** `compare_declaration_markers.py`
  accepted two failed audits with the same diagnostics as the same audit. It
  now records `audit_rc` and the diagnostics per engine, and requires two
  successful, structured results with equal rule counts and row digests. The
  published comparison was not affected: all 14 of its audits are structured
  results with equal rule counts and digests, and the corrected script
  reproduces them.

**Superseded mutation claim.** The original revision stated that sixteen
deliberate mutations were each detected. That claim is invalid and withdrawn.
Its runner counted any nonzero exit as a detection, and it failed on unmutated
code too: one test module could not be imported and the evidence directory was
missing. The corrected runner first requires an unmutated control to pass,
counts a mutation as detected only if the same number of tests ran and an
assertion failed, and reports infrastructure failures separately; three
deliberate infrastructure faults confirm that. With it, the original tests
detect 13 of the 16 mutations. They missed an indicator that starts with
`not` but not `overriding`, an incomplete `renames` clause, and an incomplete
result subtype. The implementation already rejected all three forms, so these
were test gaps, not defects; tests for them are now included and all 34
mutations are detected. The original evidence files never recorded the
mutation run and are unchanged.
