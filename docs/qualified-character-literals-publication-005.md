# Qualified character literals in specifications (GNATDOC-PUBLICATION-005)

Finding [P3 of PUBLICATION-003](language-modes-publication-003.md#p3-qualified-character-literals-in-a-specification)
is resolved. A public declaration such as

```ada
procedure Put (Value : Character := Character'('A'));
```

no longer takes the other declarations of its package out of the source view and
the search index. Publication also no longer succeeds when GNATdoc documents a
declaration that the source inventory lacks.

## Reproduction on `main`

`tests/character-literal-fixtures/site/source/src/character_defaults.ads` is the
reported package, with a legal body:

```ada
package Character_Defaults is

   procedure Put
     (Value : Character := Character'('A'));

   function Get return Character;

end Character_Defaults;
```

GNAT 14.2 accepts both units. GNATdoc 26.0.0 documents `Put` and `Get`, each
under its own heading and in its entity list. With the engine of `main` at
`ece4ffc4b4739a7dd8d4d484b56878c8c06690c6`, schema-2 source browsing and
`language_mode = "gnat2022"`, `pin`, `enhance` and `verify` all succeed, and the
results below follow. `main` at `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`
(PR #52) changes only the engine's version line and gives the same results.

| What | Result on `main` |
| --- | --- |
| Package inventory | `Character_Defaults`, with no declarations |
| Declaration discovery and boundaries | none: the boundary walk fails and the failure is discarded |
| Native/source reconciliation | not attempted: there is no declaration to reconcile |
| Specification links | the package heading only; none for `Put` and `Get` |
| Body links | none |
| Search | the package only |
| Syntax highlighting | `Character'('A')` highlighted as `Character` `'('` `A'` |
| Reported result | success, no message |

The three inventories disagree:

| Source of evidence | Public callables of `Character_Defaults` |
| --- | --- |
| GNAT (cross-reference of `gcc -c -gnatc -gnat2022`) | `Put` (line 3), `Get` (line 6) |
| GNATdoc 26.0.0 (entity list and sections) | `Put`, `Get` |
| Enhancer inventory on `main` | none |

The declarations disappear in `inventory.mask_ada`. It blanked any apostrophe
whose next-but-one character is also an apostrophe, so in `Character'('A')` it
blanked the tick, the parenthesis and the apostrophe of the literal:

```text
(Value : Character := Character'('A'));   source
(Value : Character := Character   A'));   masked on main: two ")" and one "("
```

The boundary walker then met an unbalanced parenthesis, raised
`unsupported or unbalanced Ada declaration scope`, and `public_declarations`
returned an empty list ("no recovery guesses"). An empty list is also what a
package without declarations has, so nothing downstream could tell them apart.
`Get` is lost although it contains no literal. Replacing the default by `'A'`
gives `Put` and `Get`.

The whole fixture site shows the scale. With the engine of `main`, its seven
packages are published, in both modes, without any error. Of the 66 declarations
that GNAT reports and the enhancer should publish, 18 are published: those of
`Identifier_Controls`, which has no literal, and `Some_Literals`, whose
`Some'('(')` happens to stay balanced under the old masking. The other five
packages lose every declaration. Of 17 recorded cases, 16 fail: 13 that must be
rejected are published, and the 3 that must be published lose declarations.
See [the evidence](evidence/publication005/README.md).

## Root cause

RM 2.2(7) needs no separator in `Character'('A')`. The text after an apostrophe
cannot tell a tick from a character literal, but the token before it can. GNAT's
scanner decides by the previous token. After an identifier, an attribute, a
literal, a closing bracket or one of the reserved words `all`, `delta` and
`digits` (as in `A.all'Access`), the apostrophe is a tick. Anywhere else it
starts a character literal.

Only `source_lexer.tokenize`, which reads bodies and source pages, applied that
rule. That is why P3 never appeared in bodies. Four other readers of Ada text
had their own literal rule:

| Reader | Used for | Fault on `main` |
| --- | --- | --- |
| `inventory.mask_ada` | declaration boundaries, headers, context clauses, type links | `'('` after a tick was blanked with its parenthesis |
| `inventory.normalized` | the identity of a declaration (source against rendering) | `Character'('A')` became `character '(' a ' )`, and `'A'` was lowercased, so `Character'('A')` and `Character'('a')` had one identity |
| `profiles.tokens` | profile projections | `'('` taken as a literal: "unbalanced declaration-profile parentheses" |
| `syntax.highlighted` | highlighting of native snippets | `'('` highlighted as a character literal |

## Lexical rule

All of them now share the source lexer's decision: `source_lexer.tick_after` for
its tokens, and `tick_after_lexeme`, the same rule, for readers with their own:

* `mask_ada` blanks exactly the string, character-literal and comment tokens of
  `tokenize`. Offsets, newlines and every other character are kept. In
  `Character'('A')` only `'A'` is blanked.
* `normalized` reads comments from `tokenize`. A three-character `'x'` where a
  tick can be is a tick followed by `x`. Character literals keep their case.
* `profiles.tokens` and `syntax.highlighted` apply the same look-behind. In the
  highlighter it also holds across a type link: `Character` in
  `Character'('A')` may be a link, and the tick after it is still a tick.

| Text | Tokens |
| --- | --- |
| `Character'('A')` | name, tick, `(`, literal `'A'`, `)` |
| `Character'(''')` | name, tick, `(`, literal `'''`, `)` |
| `Character'Pos (')')` | name, attribute `'Pos`, `(`, literal `')'`, `)` |
| `F ('(', ')')` | name, `(`, literal `'('`, `,`, literal `')'`, `)` |
| `Character -- c` + newline + `'(';')` | name, comment, tick, `(`, literal `';'`, `)` |
| `Item.all'Size` | name, `.`, reserved word `all`, attribute `'Size` |

Whether a word is a name depends on the language version, so every reader is
given the reserved words of the file. That is the configured
`sources.language_mode`, or the file's leading version pragma, as in
[PUBLICATION-003](language-modes-publication-003.md). `Parallel'(')')` is a
qualified expression in every GNAT mode. `Some'('(')` is one with `gnat2005`, or
under `pragma Ada_2005;`. In the default mode `parallel` is reserved, as before,
so `Parallel'(')')` cannot be read, and the file is rejected (see below).

A specification is now also checked for lexical elements that no rule explains
(`source_lexer.malformed`): an unterminated string, an apostrophe that is
neither a literal nor a tick, and a tick followed by neither a parenthesis nor an
attribute designator. Such a file is rejected with its line,
`malformed Ada lexical element: qualified_literals.ads:5: …`. If a literal
directly follows `parallel` or `some`, the message says so:
`… the character literal at offset 190 follows 'Parallel', a reserved word in this language mode`.
This is not a legality check; the compiler remains the authority.

No identifier, type name or package is special-cased. The parser is not
redesigned: the boundary walker is unchanged and reads the corrected masking.

## Silent omissions

The empty inventory was accepted because nothing compared it with evidence that
does not come from the inventory. GNATdoc 26.0.0 writes an entity list on every
package page: one heading per category, one link per entity to its section.
`native_html.native_declarations` reads it strictly. The list must lie between
`Entities` and `Description` and consist only of known categories. Each link
must name a section of the page with the same name, exactly once. Every section
must be listed. Task and protected types, which GNATdoc documents on pages of
their own, are the only links to other pages.

`snapshot` then requires, per package:

* every callable, type and subtype that GNATdoc lists is reconciled with a
  public source declaration. Otherwise:
  `public declarations documented by GNATdoc are missing from the source inventory: Character_Defaults: Put, Get`,
  with the reason if the declaration boundaries could not be established;
* a package whose declaration boundaries could not be established is not
  published as a package without declarations, whatever its page lists:
  `declaration boundaries not established: …`.

The search index requires each indexed declaration to be a proven public
declaration. Before, such an entry was skipped. In schema 2, each callable needs
a body link or an omission reason. Neither check changes any output that was
accepted before.

| Declaration | Treatment |
| --- | --- |
| Callable, type or subtype in GNATdoc's list | must be published: own anchor, specification link, search entry |
| Callable with a body found | body link |
| Abstract, null, expression function, renaming | specification link; `specification-abstract`, `-null`, `-expression`, `-renaming` |
| Callable whose body is not resolved | specification link and search entry stay; `unsupported-or-unresolved-profile` |
| Constant | published in a flat package, as before; never indexed |
| Generic subprogram, instance, operator, exception, variable, generic formal | not inventoried; listed by GNATdoc, not required |
| Documented callable, type or subtype not in the inventory | rejected |
| Package whose boundaries are unknown | rejected |

An unsupported body destination therefore never takes away the specification
link or the search entry. For example, `Put`'s character-literal default is not
resolved by the body profile resolver, an older limit. `Put` has
`unsupported-or-unresolved-profile`, its own specification link and its own
search entry.

Pages without an entity list are not GNATdoc 26 output; only synthetic test
pages lack one. For them only the second check applies.

## Results on the fixtures

`scripts/qualify_character_literals.py` compiles every unit with each GNAT, as
Ada 2022 and Ada 2012 (and the Ada 2005 subset as Ada 2005). It reads GNAT's
public declarations from the cross-reference and renders the pages with
GNATdoc. It publishes the site in every applicable mode, and compares each
declaration with the published source view, pages and search index. It also
checks body links with GNAT, and decides 17 cases. In Chromium it follows every
specification and body link and search of the site (608 checks), with and
without JavaScript. It also walks the SOURCE-RETURN-001 journeys: Back to API,
browser Back, and bookmarked source URLs at the site root and under a Pages
prefix. All 14 source pages have their verified return link.

| Package | GNAT public | Expected | Published before | Published after | Body links | Explicit omissions |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Character_Defaults | 2 | 2 | 0 | 2 | 1 | 1 unresolved profile |
| Entity_Kinds | 18 | 13 | 0 | 12 | 1 | 1 constant outside a flat package; abstract, null, expression, unresolved profile 1 each |
| Identifier_Controls | 15 | 15 | 15 | 15 | 1 | 7 unresolved profile, 2 expression |
| Literal_Users | 3 | 3 | 0 | 3 | 1 | 1 unresolved profile, 1 expression |
| Parallel_Literals | 6 | 3 | 0 | 3 | 1 | 1 unresolved profile |
| Qualified_Literals | 35 | 27 | 0 | 27 | 2 | 14 unresolved profile, 5 expression, 1 renaming |
| Some_Literals | 6 | 3 | 3 | 3 | 1 | 1 unresolved profile |

"GNAT public" counts enumeration literals, exceptions, variables, the operator,
the generic and the instance, which are not inventoried. After the change, 65 of
66 expected declarations are published. The one that is not is the constant of
`Entity_Kinds`, a package that is not flat, where constants are not published
(an existing limit). Every published declaration has its own anchor, its
specification link to GNAT's line, and a search entry unless it is a constant.
Every callable has a body link that GNAT confirms or an omission reason. GNAT
and GNATdoc list the same names in every package. Declarations after a qualified
literal keep their lines; the case `comment-between-tick-and-parenthesis` moves
them down one line and they follow.

`gnat2022` and `gnat2012` give the same destinations. The Ada 2005 subset gives
the same destinations in `gnat2005`, `gnat2012` and `gnat2022`. In the default
mode, `Parallel'(')')` is rejected with the hint above. On `main` it is rejected
only later, in the body.

Cases, all with the recorded outcome:

| Case | GNAT | Enhancer |
| --- | --- | --- |
| `tick-separated-by-spaces`: `Character' ( ',' )` | accepts | publishes, all declarations |
| `comment-between-tick-and-parenthesis` | accepts | publishes, following lines moved |
| `tick-after-reserved-word`: `(Item.all'Size)` | accepts | publishes, all declarations |
| `incomplete-qualified-expression`: profile without `)` | rejects | rejects: boundaries not established |
| `malformed-character-literal`: `'AB'` | rejects | rejects: malformed lexical element |
| `unbalanced-delimiter` | rejects | rejects: boundaries not established |
| `unterminated-string` | rejects | rejects: unterminated string literal |
| `some-reserved-without-pragma` | rejects | rejects: reserved word used as a name |
| `swapped-entity-list`, `duplicate-entity` | (pages) | rejects: entity list differs |
| `unknown-entity-category` | (pages) | rejects |
| `declaration-missing-from-entity-list` | (pages) | rejects |
| `documented-declaration-not-in-source` | (pages) | rejects: missing from the source inventory |
| `source-declaration-not-documented` | (pages) | rejects: profile unmatched |
| `incorrect-signature`, `swapped-sections`, `ambiguous-identity` | (pages) | rejects: profile unmatched |

Page edits are synthetic, not GNATdoc output. Changing published output
afterwards fails verification: a removed search entry, a removed or moved
specification link, a moved body link, or a declaration removed from the source
view.

## Framework closures

The nine closures of `ada-market-framework` were published with schema-2 source
browsing and `language_mode = "gnat2022"` at four revisions. They were published
both by the engine of `main` and by this change:

* `e73e82c`, retained from PUBLICATION-001 to -004;
* `e904cde`, qualified by PUBLICATION-004;
* `f7c5b6a`, framework `main` when this work was pinned;
* `373891a`, framework `main` after PRs #73 and #74, when the final run started.
  It adds three public specifications: two in `backtest` and the generic package
  `Market.Optimization.Intraday_Sweeps`. The earlier runs used `ed03dc9`, after
  PR #73 only, with the same results: 178 packages, 2,724 of 2,724 published, no
  unexpected omission, no unresolved.

| Revision | Schema 2 | Packages | Documented by GNATdoc | Published (and constants) | Unexpected omissions | Unresolved | Search | Body links, GNAT-confirmed | Equal to `main` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e73e82c` | 9/9 | 126 | 1,808 | 1,808 (+75) | 0 | 0 | 1,808/1,808 | 801/801 | 9/9 |
| `e904cde` | 9/9 | 166 | 2,457 | 2,457 (+90) | 0 | 0 | 2,457/2,457 | 1,103/1,103 | 9/9 |
| `f7c5b6a` | 9/9 | 172 | 2,634 | 2,634 (+150) | 0 | 0 | 2,634/2,634 | 1,187/1,187 | 9/9 |
| `373891a` | 9/9 | 180 | 2,792 | 2,792 (+150) | 0 | 0 | 2,792/2,792 | 1,223/1,223 | 9/9 |

"Documented by GNATdoc" counts the callables, types and subtypes in the entity
lists of the original pages, read without the engine. Every one is published with
its own anchor, specification link and search entry. Every callable has a body
link or an omission reason (`specification-abstract`,
`unsupported-or-unresolved-profile`, `no-qualified-package-body`,
`specification-renaming`, all as on `main`). GNAT's cross-reference confirms
every body link. The callables of `Intraday_Sweeps` have no body link, with
`no-qualified-package-body`: it is a generic package, and the engine does not
take a generic package's body for an ordinary body. That is the existing generic
limit, as on `main`.

No framework specification contains a qualified character literal or another
form whose reading changed, so every site is byte-identical to the one `main`
publishes. On all 36 sites, Chromium followed every specification and body link,
the operation lists between them, and search, with and without JavaScript, with
no failure. Back to API and bookmarked source URLs were exercised in Chromium on
the fixture site and by the SOURCE-RETURN-001 qualifier, not on these sites.
Without `language_mode`, Optimization and Validation are published
without source browsing at `e73e82c`, as on `main`. That is finding S1, whose
remedy is the setting.

## Regression and mutation

* The complete suite, 1,118 tests, passes on Python 3.11, 3.12 and 3.13, each
  normally and with `-O`; on 3.13 with the live Chromium tests. The wheel and the
  wheel rebuilt from the sdist pass the installed tests on each version.
* The seven retained configurations of PUBLICATION-001 (the framework at
  `e73e82c`, OpenCV Core in four configurations, and MEL Bridge in two) are
  byte-identical to `main`.
* MEL Bridge `e108396`: 1,107 of 1,108 callables have a body link, with output
  byte-identical to `main`'s.
* The fixtures and qualifiers of PUBLICATION-001 to -004 pass with unchanged
  results. Each was also run with the engine of `main`. The language-mode,
  marker and enumeration reports are byte-identical to `main`'s. The renaming
  report is too, apart from its Chromium section, which only this change runs.
  The marker and enumeration reports differ from PUBLICATION-002's in one digest:
  that of a site that records the enhancer version, which is 0.1.10 since PR #52.
  The source-view browser qualification and the SOURCE-RETURN-001 qualifier
  (every source page has its verified return link) also pass. Both now compare
  against frozen `main` `ece4ffc`, as `main` requires from 0.1.10 on.
* 27 mutations, one at a time, each fail at least one test by assertion, with the
  same test count as an unmutated control that passes. They include the nine
  that the task requires: restoring the defect, literals as delimiters, lost
  boundaries, silently omitted declarations, search entries and specification
  links, an ignored native discrepancy, wrong source lines, and an ignored
  language mode. Three deliberate runner faults are classified as
  infrastructure, not detections.
* With the engine of `main`, the new tests fail: 84 assertion failures. 25 errors
  come from interfaces that `main` lacks.

## Release qualification after v0.1.10 (R1)

PR #52 merged the v0.1.10 candidate into `main` as `9dbc8bc` while this change
was under review. Its `examples-browser` job ran the v0.1.10 release qualifier
on the checked-out workspace. That qualifier requires the runtime tree to equal
frozen `main` `ece4ffc` apart from the two version lines. On this branch, the
first runtime file that PUBLICATION-005 changes, `authored.py`, was reported:
`unclassified runtime package delta`. The check was right. Its subject was not:
after the merge, the workspace is a later revision, not the release candidate.

The release qualification is now bound to its subject, as v0.1.9's was after
its release (`examples-release-019`). While R1 was in progress, the owner
published v0.1.10 from that same commit; the pinned candidate is the release.

* **Historical.** The CI step checks out the pinned candidate `9dbc8bc` in its
  own worktree and imports its engine. The qualifier refuses another commit or
  tree, a dirty checkout, or an engine imported from elsewhere. `check_runtime`
  and every comparison are unchanged, so the candidate is still version-only
  against official v0.1.9, frozen `main` and the R1 authority.
* **Successor.** A second step qualifies the workspace with
  `--release-candidate`. The pinned candidate is checked first, as above. The
  workspace's runtime tree must then equal the candidate's with exactly the
  reviewed changes in `release_0110_authorities.SUCCESSORS` applied. For
  PUBLICATION-005 these are the 17 files it changes, each with its sha256
  before and after. Any other file or content, and any added or removed file,
  is an unclassified delta. The workspace's retained disabled profiles must
  then be version-only against the same three authorities. PUBLICATION-005
  changes none of them.

`tests/test_release_019_0110.py` holds the controls. A later revision, a byte
change, another version line, or an added or removed runtime file still fails
the historical check; so does a non-pinned or dirty subject. A successor fails
with an unclassified file, other content, a missing change, a reordered
classification, or a classification outside the runtime tree.

Results, recorded in `evidence/publication005/release-0110.json`:

* The hosted error was reproduced locally with the hosted command.
* The unchanged checker, run from the pinned candidate's own scripts, passes on
  it: 17 profiles, version-only against three authorities.
* With R1, every step of `examples-browser` passes when run locally from the
  workflow text, including the five that the failure had skipped.
* The successor's 17 profiles differ from each authority only in the version
  line of `api/presentation.json`, and they are byte-identical to the pinned
  candidate's.
* Each of the 19 mutants of these checks fails an assertion: three in the
  unchanged `check_runtime`, which no test covered before, and sixteen in the
  new bindings. The unmutated control passes.

## Review corrections (R2)

* **P2 — failed inventories:** A page with no declaration sections is not
  evidence of an empty Ada package. The publisher rejects a failed source
  inventory whether or not GNATdoc emitted an Entities list. The existing
  native-list reconciliation and its diagnostic are preserved. GNAT-backed
  empty-package fixtures publish successfully with or without an Entities list
  when the inventory succeeds.
* **P3 — unclassified runtime inputs:** Both release subjects are checked
  against committed bytes on disk, including ignored files under `src`. An
  unclassified module, asset, editable-install metadata, or an unexpected
  packaging configuration fails qualification. Interpreter-applicable bytecode
  must match its committed source when compiled at the cache's optimization
  level. Both CI replays import from their own isolated worktrees in a
  guide-dependencies-only environment, not the editable installation used by
  other steps in the job.

R2 does not change the published v0.1.10 or the allowed publication deltas. The
historical and successor comparisons each passed for all 17 retained profiles
against all three authorities. All candidate output files matched the R1
replay exactly. Both findings reproduced on the reviewed revision on Python
3.11–3.13, normally and with `-O`. The dedicated R2 controls detected all four
mutations in both modes. The [R2 evidence](evidence/publication005/r2-qualification.json)
records the tested tree, 18 full-suite cells, compiler and browser results,
retained publication fingerprints, and the archive checks.

## Limits

* The entity-list check needs GNATdoc 26's page layout. A page without the list
  gets only the inventory-failure check. A page with the list removed looks like
  one without; a pinned native manifest (schema 2) binds the pages' bytes.
* Generic subprograms, instances, operators, exceptions, variables and generic
  formals are not inventoried, as before. Constants are published only in flat
  packages and are not indexed, as before.
* The body profile resolver does not resolve character-literal defaults,
  qualified or not. Such callables keep `unsupported-or-unresolved-profile`.
* With the default mode, `parallel` is reserved, as before: a file that uses
  `Parallel` as a name needs `language_mode`.
* Character literals outside Latin-1, brackets notation, and qualified
  expressions in generic formal parts and aspects are not qualified.
* Only GNAT and GNATdoc 26.0.0 were tested.

## Reproduction

```sh
PYTHONPATH=src python -B scripts/qualify_character_literals.py \
  --gnatdoc /absolute/gnatdoc-26.0.0-20260415 --gcc gcc --also-gcc /absolute/other/gcc \
  --browser --workspace /absolute/new-dir     # --browser needs Playwright
```

Results are recorded separately from the implementation, in
[`evidence/publication005`](evidence/publication005/README.md).
