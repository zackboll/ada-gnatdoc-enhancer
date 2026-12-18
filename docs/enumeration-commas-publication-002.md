# GNATDOC-PUBLICATION-002 — lone commas in abbreviated enumerations

## Result

GNATdoc 26.0.0 abbreviates an enumeration of more than ten literals. If the
literals have comments, its output also contains lines with nothing but a
comma, and the enhancer rejected the declaration. This was blocker P1 of
[GNATDOC-PUBLICATION-001](declaration-markers-publication-001.md#remaining-blockers).
It stopped the Ada Market Framework backtest, optimization and validation
closures.

One additional projection, `enumeration-first-eight-last-lone-commas`, accepts
such a declaration only if the native text is, line for line, what GNATdoc
derives from the source declaration. All nine framework closures now enhance
and verify. Previously supported publications are byte-for-byte unchanged.

**One independent blocker remains** for an optional feature: schema-2 source
browsing rejects `Market.Optimization`'s body because the package declares a
function named `Parallel` (S1, below). Optimization and validation publish
without source browsing, or with schema-1 specification browsing.

**READY_FOR_INDEPENDENT_REVIEW.** Nothing is released, and no downstream
repository is changed.

## Renderer behavior

Source: AdaCore/gnatdoc `04606c2152636ca2125047e3db701b50ed356cd4`,
`source/gnatdoc-comments-extractor-code_snippets.adb:103–273` and `386–392`.
For an enumeration of n > 10 literals GNATdoc works on the lines of the
declaration:

1. It blanks every comment and the white space before it. A line that held
   only a comment is now empty, but is still there.
2. It replaces literal n − 1 by `…`.
3. It deletes literals n − 2 down to 9. A literal with code before it on its
   line is deleted together with the preceding comma. A literal that starts
   its line gives up that line: the rest of it, normally its comma, replaces
   the *last character of the line above*.
4. It removes empty lines.

Step 3 assumes that the line above ends with the previous literal's comma. If
that line is an emptied comment, there is nothing to replace, and the comma
stays alone on it:

```text
   Golf,
   Hotel,
,
,
,
   …,
   Mike);
```

**How many.** There is one lone comma for each deleted literal (9 to n − 2)
that starts its line directly below a line without code. The earlier
description, "n − 10 commas", is the special case in which every deleted
literal is placed like that. The three framework enumerations are such cases.
Other layouts differ:

| Layout of the deleted literals | Lone commas |
| --- | --- |
| a comment or a blank line above each | n − 10 |
| a comment above some | one for each of those |
| several literals on a line | at most one per line |
| trailing comments, or none | 0 (the valid abbreviation) |
| comments above visible literals only | 0 |

The length matters only through the limit: ten literals are never abbreviated,
and eleven is the smallest enumeration with a lone comma.

The same step produces other excess commas, which remain unsupported:

| Source layout | Rendering |
| --- | --- |
| trailing spaces above a deleted literal | `Hotel,,` (one space), `Hotel, ,` (two) |
| literal n − 1 on the line of a deleted literal | `, …,` |

## Projection

Implementation: `abbreviated_lines` and `lone_commas` in
`src/ada_gnatdoc_enhancer/profiles.py`. Exact identity and the existing
`enumeration-first-eight-last` rule are tried first and are unchanged. The new
rule requires all of the following:

* the source is a complete `type Identifier is (Literal {, Literal});` with
  more than ten distinct identifier or character literals, and no aspect or
  other suffix;
* the native tokens are exactly the source's through the comma after literal
  8, then one or more commas, one `…`, and the source's `, Ln);`;
* every excess comma is a whole line, all of them are directly above the line
  of the ellipsis, and no other line is a lone comma;
* the native lines, without indentation and blank lines, equal those obtained
  by replaying the four steps above on the source declaration. This fixes the
  number of commas and where each visible token stands.

No comma is removed or ignored, and token comparison is not relaxed. Every
declaration still needs exactly one matching native section and a unique
anchor. GNATdoc's HTML and visible text are kept as they are, lone commas
included.

The report entry (`declaration_profiles`) has the rule, `hidden_literals`
(n − 9), the omitted literals in `omitted_source_tokens`, and
`renderer_lone_comma_lines`. Entries of other rules are unchanged. Search
records and source pages are built from the source declaration, so they contain
the omitted literals.

### Boundaries

* Aspects, derived types, duplicate literals and all other malformed native
  text are rejected, as is any excess comma in another place.
* A change of an omitted literal does not change GNATdoc's output, so the
  projection cannot see it. It changes the recorded omission, and after
  enhancement `verify` rejects it through the source fingerprints.
* As before, a rendering without excess commas is accepted by the older rule,
  which does not look at the source layout.
* The replay describes GNATdoc 26.0.0 (20260415) only.

## Controls

**Compiler-backed fixture** (`tests/enumeration-fixtures`, synthetic). It has
14 enumerations: 10, 11, 13, 17 and 20 literals, comments above all, some,
alternating, visible-only or no literals, trailing comments, blank lines,
several literals on a line, and character literals. `python
scripts/qualify_declaration_markers.py --fixture enumerations` has GNAT check
every source, regenerates GNATdoc's output (it must equal the committed
bytes), and checks each outcome:

| Variant | GNAT | Against original | Against its own output |
| --- | --- | --- | --- |
| `first-literal`, `eighth-literal`, `last-literal` | legal | reject | accept |
| `reordered-visible`, `reordered-last`, `swapped-names` | legal | reject | accept |
| `literal-added`, `literal-removed` | legal | reject | accept (one comma more, one fewer) |
| `comment-added`, `comment-removed` | legal | reject | accept (one comma more, one fewer) |
| `hidden-renamed`, `hidden-reordered` | legal | accept (other omitted literals) | accept; same rendering |
| `hidden-comma-below` | legal | accept | accept; same rendering |
| `aspect` | legal | reject | reject |
| `shared-ellipsis-line` (`, …,`) | legal | reject | reject |
| `comma-below` (a visible literal's comma on its own line) | legal | reject | reject |
| `trailing-space` (`Hotel,,`) | legal | accept (older rule) | reject |
| `duplicate-literal`, `homograph` | rejected | reject | — |

**Survey.** `scripts/survey_enumeration_layouts.py` renders generated layouts
with GNATdoc: every placement of comments for 9 to 15 literals and 1,000
seeded random layouts. For each one it predicts the outcome from the rendered
text alone and compares the enhancer's. It also checks the source of each
layout against the renderings of the others. Of 1,254 layouts, 112 are exact,
117 are valid abbreviations, 678 have lone commas and 347 are rejected. All
agree with the prediction, and every accepted pair of different layouts has
the same rendering.

**Authentic input.** `tests/real-fixtures/market-validation` pins the 38
specifications of the validation closure and its complete GNATdoc output. It
contains all three affected declarations. `gnatdoc-enhancer qualify` passes on
it, in hosted CI too.

**Tests.** `tests/test_declaration_enumerations.py` has 31 tests, two of them
opt-in Chromium tests. They cover the number, place and form of the commas,
the ellipsis, names, literals, order, suffixes, anchors, unrelated
declarations, the fixture, the authentic closure, and changes after
enhancement. Of 32 deliberate mutations of the new code, 30 are detected by an
assertion failure. An unmutated control passes, and every run has the same
number of tests. The other two, removing the `excess < 1` shortcut and
keeping an emptied line until step 4, do not change any result: neither
differed from the original in 194,492 comparisons over 17,209 random layouts,
in which a third, non-equivalent mutant differed 3,004 times.

**Browser.** For a declaration with lone commas,
`scripts/check_declaration_markers_browser.py` now also follows "View
specification", which must reach the line that declares the type on a page
showing every omitted literal. It searches for each omitted identifier, and
the result must open the declaration. Sites without source browsing or search
skip the corresponding part.

## Downstream probes

`scripts/probe_publication.py`, framework
`e73e82ca548cf6b2e2ffc56ad778f72ed68d1cfd`, the same inputs as
PUBLICATION-001. "Before" is `main` at
`ff8b728c575dbae5df9a481a31b200ac782292fc`.

| Closure | Packages | Declarations | Projections | Unresolved before → after | Enhance + verify | Source browsing |
| --- | ---: | ---: | ---: | --- | --- | --- |
| storage interface | 4 | 59 | 13 | 0 → 0 | pass | schema 2 |
| storage + SQLite | 5 | 74 | 26 | 0 → 0 | pass | schema 2 |
| collection | 5 | 80 | 13 | 0 → 0 | pass | schema 2 |
| replay | 6 | 108 | 13 | 0 → 0 | pass | schema 2 |
| strategies | 8 | 127 | 16 | 0 → 0 | pass | schema 2 |
| reference strategies | 20 | 192 | 28 | 0 → 0 | pass | schema 2 |
| backtest | 18 | 268 | 19 | 1 → 0 | pass | schema 2 |
| optimization | 22 | 365 | 20 | 2 → 0 | pass | schema 1 (S1) |
| validation | 38 | 535 | 21 | 3 → 0 | pass | schema 1 (S1) |

The output of the first six closures is byte-identical to that of `main`.

The affected declarations:

| Declaration | Literals | Omitted | Lone commas |
| --- | ---: | ---: | ---: |
| `Market.Backtest.Allocation.Reason` | 13 | 4 | 3 |
| `Market.Optimization.Analysis.Metric_Name` | 17 | 8 | 7 |
| `Market.Validation.Statistics.Bootstrap.Statistic` | 20 | 11 | 10 |

## Remaining blocker

**S1 (schema-2 source ownership, new).** `Market.Optimization` declares
`function Parallel`. The enhancer's reserved-word list
(`profiles.py`, `RESERVED`) contains `parallel`, which Ada 2022 reserves. GNAT
14.2 accepts it as an identifier, also with `-gnat2022`, which the framework
uses. The package-body parser needs an identifier there, so
`pin_source_view.py --schema-version 2` stops with `unsupported package body
boundary: optimization/src/market-optimization.adb`. It is the only one of the
framework's 112 package bodies that fails. P1 hid this: PUBLICATION-001 could
not get far enough to see it.

**Update (PUBLICATION-003).** S1 is resolved by an explicit
[language mode](language-modes-publication-003.md). The text here is kept as it
was written. Two points are incomplete: the word list existed in three equal
copies, not only in `profiles.py`, and it also affected documentation without
source browsing (renamings, overriding or null procedures and abbreviated
enumerations that contain the word).

S1 concerns the body inventory, not enumerations, and is not changed here. In
a scratch-only experiment without that word in the list, optimization and
validation pinned, enhanced and verified with schema 2. That is a diagnosis,
not a qualification. The options are to accept the word where GNAT does, or to
rename the function downstream.

Unchanged: U2, U3, U11 and U12, and the known failures of
`check_metadata_browser.py` on framework sites.

## Previously supported publications

`scripts/compare_declaration_markers.py` compares `main` with the candidate on
the seven retained configurations of PUBLICATION-001 (Ada Market Framework,
four OpenCV Core and two MEL configurations). Declaration audits
are equal and all output files are byte-identical.

## Reproduction

```sh
PYTHONPATH=src python -B scripts/qualify_declaration_markers.py --fixture enumerations \
  --gnatdoc /absolute/gnatdoc-26.0.0-20260415 --workspace /absolute/new-dir
PYTHONPATH=src python -B scripts/survey_enumeration_layouts.py \
  --gnatdoc /absolute/gnatdoc-26.0.0-20260415 --workspace /absolute/new-dir
```

The comparison and probe commands are those of
[PUBLICATION-001](declaration-markers-publication-001.md#reproduction); the
probe's `--source-view` takes an optional schema (1 or 2, default 2). Results
are in [`evidence/publication002`](evidence/publication002/README.md).
