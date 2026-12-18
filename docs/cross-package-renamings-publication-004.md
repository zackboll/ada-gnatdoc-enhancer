# Renamings of other packages' subprograms (GNATDOC-PUBLICATION-004)

Finding P2 of [PUBLICATION-003](language-modes-publication-003.md#p2-renaming-of-another-packages-subprogram)
is resolved. With `sources.language_mode = "gnat2022"`, all nine Ada Market
Framework closures publish with schema-2 source browsing at the retained input
`e73e82c`, at framework `main` `7f9a030` and at the later `main` `e904cde`,
Validation included. No target link
is introduced: a renaming keeps its own anchor, its own specification link and
its own search entry, and gets no body link.

## Root cause

`Market.Validation.Statistics.Trials` (framework `d841ae7` and later) declares

```ada
subtype Text is Ada.Strings.Unbounded.Unbounded_String;
function Own (Value : String) return Text renames Ada.Strings.Unbounded.To_Unbounded_String;
```

GNATdoc 26.0.0 renders a subprogram renaming as its specification only
(`gnatdoc-comments-extractor.adb:540–551` passes `F_Subp_Spec` and no aspects).
The page shows `function Own (Value : String) return Text` under Own's own
heading and anchor. The renamed name is not in the page.

The enhancer compares every public declaration with its rendering. The renaming
rule of GNATDOC-004 (`subprogram-renaming-profile`, see
[MEL profiles](mel-profile-compatibility.md#subprogram-renaming-profile)) accepts
only `renames Identifier;` where the identifier names exactly one callable of
the same, flat package with the same profile up to the defining name. Own fails
on three counts: the renamed name is an expanded name, its target is in the GNAT
runtime, and Trials is not flat (it instantiates `Indefinite_Holders` twice). The
declaration has no reconciliation, so `enhance` stops with

```text
native declaration profile unmatched or swapped: Market.Validation.Statistics.Trials.Own at 17
```

and Validation is not published, in any mode and with either source-view
schema. Framework `main` at `7f9a030` (32 commits later) and at `e904cde`
(PR #69, nine commits after that) has the same declaration and no other blocker:
with the engine of `main`, eight of nine closures publish, as at `d841ae7`. Own
is the only subprogram renaming in the framework's specifications.

## What GNATdoc shows and what the compiler knows

| | Rendered by GNATdoc 26.0.0 | GNAT |
| --- | --- | --- |
| Defining name, formals, modes, defaults, result | yes, as written | the renaming's own profile |
| `renames` and the renamed name | no | the renamed entity, by overload resolution |
| Aspects after the name | no (GNAT rejects `with Inline` there anyway) | |
| Heading and anchor | the renaming's own | |
| Package renaming (`package Targets renames P;`) | not rendered | |
| Renaming-as-body in a package body | not rendered | the completion of the specification |

`To_Unbounded_String` has two overloads, `(Source : String)` and
`(Length : Natural)`. The name and the number of parameters do not decide which
one is renamed; overload resolution with the renaming's profile does. A package
renaming (`Renaming_Alias.Make`), a `use` clause, an inherited or an
instantiated subprogram can also stand between the written name and the
declaration it denotes. The source text alone is no evidence of the target.

## Rule

The renamed name must be a direct name or an expanded name: identifiers
separated by dots, nothing else. The rendering must be exactly the source
specification before `renames`, token for token, as for every declaration; only
`renames`, the renamed name and `;` are omitted, and they are reported as
source-owned text. What happens next depends on whether the name can denote the
declaring package by the package's own name:

| Renamed name | Example in package `A.B.C` | Rule | Target claimed |
| --- | --- | --- | --- |
| Direct name | `renames Touch;` | `subprogram-renaming-profile` (unchanged) | the unique local callable, same profile up to the name |
| Expanded name whose prefix is a trailing part of the package's full name, or `Standard` and the full name | `renames C.Touch;`, `renames B.C.Touch;`, `renames A.B.C.Touch;`, `renames Standard.A.B.C.Touch;` | `subprogram-renaming-profile` | as above |
| Any other expanded name | `renames Ada.Strings.Unbounded.To_Unbounded_String;`, `renames B.Touch;`, `renames Standard.B.C.Touch;` | `cross-package-subprogram-renaming-profile` (new) | none |
| Operator, attribute, character literal, indexed or other name; any aspect | `renames "+";`, `renames T'Succ;` | rejected | |

* **Same package.** The local evidence must be complete and unique: a flat
  package, exactly one direct callable with that name, not itself a renaming,
  and the same profile up to the defining name. Otherwise the declaration is
  rejected. A name that could denote the declaring package by its own name is
  never taken for another package's subprogram when the local evidence is
  missing, ambiguous or different. The existing rule and its output are
  unchanged.
* **Another package**, including a package or instance declared inside the
  declaring package (`renames Names.To_Holder;`). The enhancer has no evidence
  of which declaration the name denotes, and it does not look for one: it
  claims no target
  (`source_target` is null in the verification record) and links nothing to
  it. Overloads are therefore not resolved; nothing depends on them. The
  package need not be flat, because only the renaming's own identity is
  verified, as for any declaration.
* There is no rule for a package or for a name. `Ada.Strings.Unbounded` and
  `Market.Validation` are not mentioned in the engine.

The enhancer does not check legality. A renaming of another package's
subprogram whose profile does not conform, whose target does not exist or is
private is published like a legal one, because nothing in the publication
depends on the target. Compile the project.

## Anchors, ownership and navigation

* The declaration keeps its own heading, anchor and search entry, and one
  "View specification" link to its own line.
* A renaming in a specification gets no body link (`specification-renaming`),
  whatever its target. The target's body is not the renaming's implementation.
* A renaming-as-body in a package body completes its specification, but it is
  not an implementation either: `implementation-renaming`, no link. A renaming-as-body
  in the private part leaves two specification headers with the name,
  `ambiguous-specification-candidates`, no link.
* A package without a body: `no-qualified-package-body`, as before.
* No link to the target is added anywhere: not to another package's page, not
  to the runtime, not to a local subprogram. The snippet of the renaming links
  only its types, as before.

These omission reasons existed before; this change adds no new one.

## Limits

* Verification of the target is left to the compiler. The qualifier compares
  every renaming of its fixtures with GNAT's cross-reference
  (`scripts/qualify_renamings.py`), but the engine does not read ALI files, and
  publishing does not need GNAT.
* The prefix of an expanded name is read as the declaring package if it is a
  trailing part of the package's full name, or `Standard` followed by the full
  name. A declaration of the package with
  the same name as the prefix's first identifier would hide the package (an
  object with a prefixed view, for example); the same-package rule would then
  compare the wrong declaration. Flat packages have no nested packages or
  package renamings, but such an object is not detected. The claim is only part
  of the verification record; no link depends on it.
* Package renamings are not resolved. A child package can name its own
  subprogram through a library-level renaming of its parent
  (`renames Renaming_Alias.Child.Advance;` in `Renaming_Targets.Child`, where
  `Renaming_Alias` renames `Renaming_Targets`). GNAT accepts it and names the
  child's `Advance`; the enhancer reads it as another package's name and claims
  no target, so the same-package rule's checks (here: no chains) do not apply.
  The case `cross-own-package-through-renaming` records it, and the qualifier
  accepts GNAT's same-package target there only because the case marks it as
  this limit.
* Chains within the package, operators, attributes, generic formal
  subprograms, direct names in a package that is not flat, and renamings with
  aspects are rejected, as before. A renaming of another package's subprogram
  is accepted whatever that subprogram is (a renaming, an instance's
  subprogram, a runtime subprogram), since nothing is claimed about it.
* Package renamings are still not rendered by GNATdoc, and not published.
* Only GNAT was tested, with GNATdoc 26.0.0.

## Framework results

Framework `main` at `e904cdedf6a646710958104e0b12f26aa0e31c5d`, `--language-mode
gnat2022`, schema 2, tested commit `2e736d3552160218bf2382df5b9fb3e9314aad08`.
"Before" is enhancer `main` at `36528746b2d27d9e1b901522dbfd0863b5212f27`. All
public declarations are reconciled in every closure. GNAT's cross-reference
confirms every body link, and Chromium follows every link and search.

| Closure | Packages | Declarations | Before | After | Body links | Abstract | Generic package | Unresolved profile | Renaming |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Storage interface | 4 | 61 | schema 2 | schema 2 | 26 | 14 | 0 | 0 | 0 |
| Storage SQLite | 5 | 77 | schema 2 | schema 2 | 38 | 14 | 0 | 3 | 0 |
| Collection | 6 | 100 | schema 2 | schema 2 | 46 | 14 | 0 | 4 | 0 |
| Replay | 8 | 151 | schema 2 | schema 2 | 77 | 14 | 0 | 8 | 0 |
| Strategies | 12 | 183 | schema 2 | schema 2 | 92 | 20 | 0 | 8 | 0 |
| Reference strategies | 24 | 248 | schema 2 | schema 2 | 138 | 20 | 0 | 8 | 0 |
| Backtest | 24 | 374 | schema 2 | schema 2 | 184 | 21 | 0 | 16 | 0 |
| Optimization | 28 | 481 | schema 2 | schema 2 | 221 | 21 | 28 | 17 | 0 |
| Validation | 55 | 782 | failed (P2) | schema 2 | 281 | 21 | 104 | 23 | 1 |

The last four columns are the callables without a body link; the renaming is
`Own` (`specification-renaming`). The eight closures that worked before are
byte-identical to `main`. The same holds at framework `7f9a030`. At the retained
input `e73e82c`, which has no `Own`, all nine are byte-identical to `main`, with
and without the setting. Without the setting, Optimization and Validation are
still published without source browsing (S1), by both engines.

On the seven retained configurations of PUBLICATION-001 all output is
byte-identical to `main`. So is the MEL Bridge publication at `e108396`: 1,107
of 1,108 callables have a body link.

## Regression and mutation results

On commit `2e736d3552160218bf2382df5b9fb3e9314aad08`:

* **Suite:** 1,071 tests on Python 3.11, 3.12 and 3.13, normal and `-O`. On 3.13
  none is skipped. On 3.11 and 3.12 the twelve opt-in Chromium tests are skipped.
* **Packages:** the wheel and the wheel rebuilt from the sdist pass 169 installed
  tests and the 23 renaming tests per Python version, normal and `-O`; six and
  two Chromium tests are skipped.
* **Compiler:** GNAT 13.2, two 14.2 builds, 15.3 and 16.1 accept the fixture
  site and name the same target for each of its 15 renamings; every claim of the
  engine is GNAT's target. GNATdoc reproduces every committed page. All 23 cases
  have the recorded outcome.
* **Earlier qualifications:** markers, enumerations, the layout survey, language
  modes and the source-view browser qualification give the same results as
  before. Since #53 (merged into `main` during this work) the source pages and
  `presentation.json` of every schema-2 site differ from earlier evidence, with
  `main` as with this change; no other published file does.
* **Engine of `main`:** the new tests fail on it with 27 failed assertions. Of 58
  errors, 56 come from the parameter `owner`, which `main` lacks, and two from
  tests that read the site after `main` rejected it.
* **Mutations:** the unmutated control passes, and all 33 mutations are detected
  by failed assertions: the target and profile checks of the same-package rule,
  the reading of the prefix (`Standard` included), the absence of a claim for
  another package, the callers' declaring package, the omitted tokens, body
  destinations, and the qualifier's judgement of claims and limits. Three
  deliberate runner errors are classified as infrastructure errors and not as
  detections.

## Reproduction

```sh
PYTHONPATH=src python -B scripts/qualify_renamings.py \
  --gnatdoc /absolute/gnatdoc-26.0.0-20260415 --gcc gcc --also-gcc /absolute/other/gcc \
  --browser --workspace /absolute/new-dir     # --browser needs Playwright
```

`scripts/probe_publication.py`, `scripts/check_body_links_with_gnat.py` and
`scripts/check_source_navigation_browser.py` are used as in
[PUBLICATION-003](language-modes-publication-003.md#reproduction). Results are recorded separately from the implementation,
in [`evidence/publication004`](evidence/publication004/README.md).
