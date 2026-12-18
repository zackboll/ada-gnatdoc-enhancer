# Renamings of other packages' subprograms (GNATDOC-PUBLICATION-004)

Finding P2 of [PUBLICATION-003](language-modes-publication-003.md#p2-renaming-of-another-packages-subprogram)
is resolved. With `sources.language_mode = "gnat2022"`, all nine Ada Market
Framework closures publish with schema-2 source browsing at the retained input
`e73e82c` and at framework `main` `7f9a030`, Validation included. No target link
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
schema. Framework `main` at `7f9a030` (32 commits later) has the same
declaration and no other blocker: with the engine of `main`, eight of nine
closures publish, as at `d841ae7`. Own is the only subprogram renaming in the
framework's specifications.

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

## Reproduction

```sh
PYTHONPATH=src python -B scripts/qualify_renamings.py \
  --gnatdoc /absolute/gnatdoc-26.0.0-20260415 --gcc gcc --also-gcc /absolute/other/gcc \
  --browser --workspace /absolute/new-dir     # --browser needs Playwright
```

`scripts/probe_publication.py`, `scripts/check_body_links_with_gnat.py` and
`scripts/check_source_navigation_browser.py` are used as in
[PUBLICATION-003](language-modes-publication-003.md#reproduction). Results are recorded separately from the implementation.
