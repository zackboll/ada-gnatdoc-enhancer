# Language-version-dependent names (GNATDOC-PUBLICATION-003)

Blocker S1 of [PUBLICATION-002](enumeration-commas-publication-002.md) is
resolved. With `sources.language_mode = "gnat2022"`, all nine Ada Market
Framework closures at `e73e82c` publish with schema-2 source browsing. Without
the new setting nothing changes.

## Root cause

`Market.Optimization` declares `function Parallel`. Ada 2022 reserves that word
(RM 2.9), and the enhancer applied the Ada 2022 list to every source. The list
existed three times, in `profiles.py`, `source_lexer.py` and `syntax.py`; the
copies were equal. The package-body parser needs a name after `function`, so it
stopped with `unsupported package body boundary`.

The list affected more than S1. The unchanged engine also rejects, even without
source browsing, a declaration named `Parallel` whose native text needs a
source-verified projection: a renaming, an overriding or null procedure, or a
literal of an abbreviated enumeration. Where the word is only the name of a type,
literal or instance, it omitted body links and highlighted the name as a keyword.
In the framework only S1 stopped a publication. Its own documentation
configuration also shows the name `Parallel` as a keyword in five example pages.

### What the compiler does

Measured with GNAT 13.2, 14.2, 15.3 and 16.1, which agree on every word
(`tests/language-fixtures/words.json`):

| GNAT mode | Words of the Ada 2022 list that are ordinary names |
| --- | --- |
| `-gnat83` | `abstract`, `aliased`, `interface`, `overriding`, `parallel`, `protected`, `requeue`, `some`, `synchronized`, `tagged`, `until` |
| `-gnat95` | `interface`, `overriding`, `parallel`, `some`, `synchronized` |
| `-gnat2005` | `parallel`, `some` |
| `-gnat2012`, also without a switch | `parallel` |
| `-gnat2022`, also `-gnatX` and `-gnatX0` | `parallel` |

The qualifier repeats the measurement for the five numbered modes. The results
for `-gnatX`, `-gnatX0` and no switch are in
[`compiler.json`](evidence/publication003-r1/compiler.json).

* **No tested GNAT reserves `parallel`, in any mode.** It also does not
  implement `parallel for` and `parallel do`; both are syntax errors. The
  framework is compiled with `-gnat2022`, so `Parallel` is a legal name there
  for GNAT and not for the standard. Rejecting it is therefore right for strict
  Ada 2022 and wrong for what GNAT accepts. There is no compiler that could
  confirm the strict rule; it rests on RM 2.9.
* A leading `pragma Ada_2005`, `Ada_2012` and so on overrides the switch for its
  own file. The last one wins. A pragma in a specification does not apply to
  the body.
* GNATdoc 26.0.0 renders all these words as names in every mode, even where GNAT
  rejects the source. Its pages are no evidence of the mode.

The text of a project therefore does not say which words are names. That is the
reason for an explicit setting.

## Recognition policy

```toml
[sources]
language_mode = "gnat2022"   # or "gnat2012", "gnat2005"
```

* **Absent** (default): the complete Ada 2022 list for every file, and version
  pragmas are ignored, as before. Output is byte-identical.
* **Set**: the words that GNAT reserves in that mode. Each file's own leading
  version pragma takes precedence, as in GNAT. Name the mode that the project is
  compiled with.
* Modes are named after GNAT's switches, because `gnat2022` is not the Ada 2022
  word list.
* `gnat83`, `gnat95` and every other value are configuration errors. A file with
  `pragma Ada_83` or `pragma Ada_95` is rejected if a mode is set. Those versions
  also free words whose syntax this engine reads, such as `overriding`.
* A reserved word used as a name is rejected if a mode is set: in any name list
  before a colon, as the name of a subprogram, type, subtype or package, and as
  an enumeration literal. GNATdoc would render it without complaint, so a wrong
  mode would otherwise be published. The default does not add this check, since
  it would change which sites it accepts.
* The mode is recorded as `language_mode` in `presentation.json`, only if set, and
  `verify` requires the same value.

The lexer decides once for each word in its file. The decision travels with the
token through declaration matching, body ownership, conformance, highlighting
and guide listings. If a token loses its mark, the word counts as reserved, so
the result is a rejection or an omitted link and never an invented one.
Comments, strings and character literals are separate tokens, as before. There
is one word list now.

There is no rule for a package or for a particular name.

## Limits

* This is not a legality check. A reserved word as a loop parameter is not
  rejected, for example; the survey below shows that this is the only such
  position among 25. A reserved word that a body only uses is rejected if the
  text cannot be read without it as a name, such as `Some'('A')`, and not
  otherwise. Compile the project with the stated mode.
* `-gnatX` and `-gnatX0` reserve the same words as `-gnat2022`. Other compilers
  were not tested.
* `parallel for` and `parallel do` stay unsupported in every mode: the body is
  rejected.
* `Market.Optimization.Parallel` itself has no body link. Its formal has the
  default `Max_Concurrent_Workload`, an untyped named number, which the
  conformance rules do not resolve for any name. Publishing a copy of the
  framework with `Parallel` renamed to `Parallax` with the unchanged engine
  gives the same links and the same omission.

## Compiler qualification

`tests/language-fixtures` has two compiled sites with authentic GNATdoc pages.
One uses `parallel` as a name (Ada 2012 and 2022), the other is the same code
with `some` (Ada 2005). They cover functions, procedures and overloads whose
bodies are in another order, a child package, types, components, literals,
formals, defaults, renamings in both directions, a generic formal and its
instance, expression functions, primitive operations, loop and block names,
qualified expressions and attributes, mixed case, and the words in comments,
strings and character literals.

`scripts/qualify_language_modes.py` checks, with GNAT and the pinned GNATdoc:

* **Words:** each of the 74 reserved words as a function name in five modes,
  against `words.json` and the engine's lists.
* **Positions:** seven words in 25 naming positions and three modes (525
  compilations). The engine refuses no name that GNAT accepts. It accepts nothing
  that GNAT rejects, except a loop parameter. A task entry is unsupported for
  every name.
* **Uses:** the same words in 21 places after their declaration (441
  compilations), mainly qualified expressions with a character literal. GNAT and
  the engine agree on all of them. This part was added in R1.
* **Sites:** GNATdoc reproduces the committed pages; two builds are equal;
  repeating `enhance` changes nothing; GNAT's cross-reference confirms every
  body link; and a copy with an ordinary name in the same places, published
  without the setting, has the same links and omissions.
* **Rejections:** both sites without the setting, and `some` in Ada 2012 and
  2022, where GNAT rejects it as well.
* **Cases:** 23 changes in `cases.json` with GNAT's decision and the engine's,
  such as version pragmas in both directions, a pragma missing in the body, the
  two Ada 2022 parallel constructs, a wrong closing name, and reserved words as
  names. They differ by design in three of them: `pragma Ada_95` is legal but not
  supported; a body that does not conform gets no link instead of a rejection;
  and an untyped named number as a default is legal but gives no link.

`scripts/check_body_links_with_gnat.py` compares the body links of any schema-2
site with GNAT's cross-reference. `scripts/check_source_navigation_browser.py`
follows every specification link, body link and return link in Chromium, with and
without JavaScript, and finds each type and subprogram through search.

## Framework results

Framework input `e73e82ca548cf6b2e2ffc56ad778f72ed68d1cfd`, `--language-mode
gnat2022`, schema 2. "Before" is `main` at
`7a4765c7b1e7ce72c07d7055c7d24bc0ff2aa3a7`. All public declarations are
reconciled in every closure. GNAT's cross-reference confirms every body link.

| Closure | Packages | Declarations | Before | After | Body links | Abstract | Generic package | Unresolved profile |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: |
| Storage interface | 4 | 59 | schema 2 | schema 2 | 26 | 13 | 0 | 0 |
| Storage SQLite | 5 | 74 | schema 2 | schema 2 | 37 | 13 | 0 | 3 |
| Collection | 5 | 80 | schema 2 | schema 2 | 36 | 13 | 0 | 2 |
| Replay | 6 | 108 | schema 2 | schema 2 | 53 | 13 | 0 | 4 |
| Strategies | 8 | 127 | schema 2 | schema 2 | 62 | 16 | 0 | 4 |
| Reference strategies | 20 | 192 | schema 2 | schema 2 | 108 | 16 | 0 | 4 |
| Backtest | 18 | 268 | schema 2 | schema 2 | 125 | 17 | 0 | 10 |
| Optimization | 22 | 365 | no schema 2 (S1) | schema 2 | 159 | 17 | 23 | 11 |
| Validation | 38 | 535 | no schema 2 (S1) | schema 2 | 195 | 17 | 74 | 14 |

The last three columns are the callables without a body link. An abstract
operation has no body. The bodies of generic packages are not linked. An
unresolved profile is a conservative omission. The setting does not change these
rules: for the seven closures that worked before, the links and omissions are
the same as with `main`.

On the seven retained configurations of PUBLICATION-001 (framework, four OpenCV
Core, two MEL Bridge), which do not set a mode, all output is byte-identical to
`main`. So is the MEL Bridge publication at `e108396` with its private-child
evidence: 1,107 of 1,108 callables have a body link, as in BODY-005.

If `gnat2022` is set for these configurations, no link changes. Only
`presentation.json` differs, and in the framework's configuration the five
example pages that no longer show `Parallel` as a keyword.

## Regression and mutation results

On commit `42281fc0f53d35fe7c8514550232dd91d9d90109`:

* **Suite:** 1,044 tests on Python 3.11, 3.12 and 3.13, normal and `-O`. On 3.13
  none is skipped. On 3.11 and 3.12 the ten opt-in Chromium tests are skipped.
* **Packages:** the wheel and the wheel rebuilt from the sdist pass 169 installed
  tests per Python version, normal and `-O`; six Chromium tests are skipped.
* **Earlier fixtures:** the marker and enumeration qualifications and the layout
  survey give the same results as in PUBLICATION-002.
* **Reviewed revision:** 12 of the 38 language-mode tests fail on it by assertion.
  It refuses 64 of the 147 uses that GNAT accepts, the corrected engine none. All
  nine closures have the same output with both.
* **Engine of `main`:** four defect-specific tests fail on it and pass on the
  corrected one. The index of the evidence says what was added to load them.
* **Mutations:** the unmutated control passes, and all 80 mutations are detected
  by failed assertions. One of them changes no behavior and is detected only by
  the check of the engine's calls. Three deliberate runner errors are classified
  as infrastructure errors and not as detections.

## Correction after independent review (R1)

The reviewed revision `689311e` passed the mode to the parser of package bodies
but not to the lexer inside it (`Walker` in `body_inventory.py`). The lexer needs
it too. A tick after a name belongs to a qualified expression or an attribute; a
tick after a reserved word may start a character literal. So with `gnat2022` the
text `Parallel'('A')` was read as the literal `'('`, the name `A`, a tick and a
parenthesis too many, and the body was rejected:

```ada
function Get return Parallel is (Parallel'('A'));
```

GNAT accepts this with `-gnat2012` and `-gnat2022`. The same code with `Parallax`
was published. `Some'('A')` had the same fault with `gnat2005`. The statement
above that the lexer's decision reaches body ownership was wrong for that
revision. The framework and the retained configurations do not contain such an
expression, so their results were not affected.

All places that read Ada text were compared with an ordinary name of the same
length. Two depended on the mode without receiving it:

* the lexer of `Walker`, as reported;
* `direct_lines` in `source_references.py`, which decides what a guide listing may
  link to. It could overlook the header of a nested package behind the literal
  `'"'`.

Both now use the words of their file, and so does a third call in
`source_references.py` whose result cannot depend on them. A test requires
every call in the engine to state the words, since the omitted argument silently
meant the default list.

The position survey had never tested a word before a tick. While the feature was
written, a mutation had shown that no test noticed the missing argument. It was
then taken for redundant, which was the wrong conclusion.

The recorded digest of the tested engine was also not reproducible. It covered
bytecode files that a test run had left in the export. The comparison script now
hashes source files only.

## Independent findings

### P2: renaming of another package's subprogram

Framework `main` at `d841ae7` is newer than the retained input `e73e82c`. With
the setting, eight of its nine closures publish with schema 2, Optimization
included. Validation does not, with or without this change, and not with schema 1
either:
`Market.Validation.Statistics.Trials.Own` renames
`Ada.Strings.Unbounded.To_Unbounded_String`. The enhancer accepts renamings only
of a subprogram of the same package. P2 is a separate matter and is not changed
here.

### P3: qualified character literals in a specification

A public declaration such as `procedure Show (Item : Character := Character'('A'))`
makes the declaration inventory lose a parenthesis. The inventory then returns no
declarations for that package. The package is still published, but without source
links and search entries for its declarations, and without a message. This
happens with `main`, with every mode and with every type name, and not in bodies.
No link is invented. The specifications of the framework do not contain such an
expression. P3 is not changed here either.

## Reproduction

```sh
PYTHONPATH=src python -B scripts/qualify_language_modes.py \
  --gnatdoc /absolute/gnatdoc-26.0.0-20260415 --gcc gcc --workspace /absolute/new-dir
python -B scripts/check_body_links_with_gnat.py --site /absolute/site --source-root /absolute/root \
  --include /absolute/root/src --mode gnat2022 --workspace /absolute/new-dir
python -B scripts/check_source_navigation_browser.py --source-root /absolute/root \
  --site /absolute/site --output /absolute/result.json   # needs Playwright
```

`scripts/probe_publication.py` takes `--language-mode`. The other commands are
those of [PUBLICATION-001](declaration-markers-publication-001.md#reproduction)
and [PUBLICATION-002](enumeration-commas-publication-002.md#reproduction). Results
are in [`evidence/publication003-r1`](evidence/publication003-r1/README.md). Those of the
reviewed revision stay in [`evidence/publication003`](evidence/publication003/README.md).
