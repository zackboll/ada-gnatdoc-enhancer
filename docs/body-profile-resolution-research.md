# GNATDOC-BODY-003 — remaining implementation-navigation omissions

**Research only.** This record changes no enhancer runtime module, package
asset, version authority, publication behavior or schema. The prototype in
[`research/gnatdoc-body-003`](../research/gnatdoc-body-003/README.md) imports
the released modules read-only. The released package never imports it.
Disposition: `RESEARCH_COMPLETE`.

## Starting authority and reproduced baseline

| Identity | Value |
| --- | --- |
| Release | [v0.1.9](https://github.com/zackboll/ada-gnatdoc-enhancer/releases/tag/v0.1.9), commit `39198ef71aa15b1b237c26742cd2bcf98d1ba008`, tree `706f983f337fbb53949f264e2bad897f836d0610` |
| Official wheel | SHA-256 `62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811` (GitHub asset digest, `SHA256SUMS` and the download agree; the wheel's package files equal the release tree's `src/`) |
| MEL Bridge input | `e108396b95d3d8515618fd34087cb31632f47a70`, tree `6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027` |
| Tools | GNATdoc 26.0.0 (20260415), GNAT/GNATMAKE 16.1.0, GPRbuild 26.0.0, Python 3.13.16 |

The official wheel was installed non-editably outside the checkout. A fresh
export of the immutable MEL revision was generated with the consumer's own
pinned pipeline. Its schema-2 publication was rendered and verified by the
official wheel. Independently, the MEL auditor reconstructed all 1,108
callables from source, pristine native HTML and freshly compiled GNAT ALI
files. That auditor is the consumer's `docs/tools` at the same revision plus
the retained BODY-002 expression overlay, byte-identical to the REL-022 copy.
It agreed with the official publication for every callable (0 disagreements).

| Metric | Expected | Reproduced |
| --- | ---: | ---: |
| Public native-backed callables | 1,108 | 1,108 |
| Direct implementation destinations | 994 | 994 |
| Ordinary-body destinations | 403 | 403 |
| Expression-function destinations | 591 | 591 |
| Verified overload destinations | 246 | 246 |
| Intentional omissions | 114 | 114 |

The released `body_omission` values are exactly:
`unsupported-or-unresolved-profile` 93, `implementation-expression` 10,
`unsupported-or-nonconformant-body-profile` 8, `ambiguous-body-candidates` 2 and
`specification-renaming` 1. Official `api/presentation.json` SHA-256:
`a24e56d8c317354b09959df87116a09a9d8d016e7c96a622b9a5c9845ab58820`.

## Method

1. **Exact internal cause.** Each omitted callable was replayed through the
   released `body_destinations.profile`/`resolver` on the released `parse_unit`
   output. A branch-for-branch mirror of the resolver names the failing formal,
   result or default and the rejecting branch. No cause is inferred from the
   serialized reason.
2. **Compiler correspondence.** Every MEL unit was compiled with
   `gnatmake -gnat2022 -gnatc`. The ALI dependency table and the specification's
   `X` section give each callable's `b` (body) reference at the exact defining
   line and column. The header at that token is classified as an ordinary body
   or an expression function by both the released walker and the independent
   scanner.
3. **Prototype extensions.** `prototype.py` re-implements `reconcile` with ten
   opt-in rules (E1–E10). With no rule enabled, it equals `released.reconcile`
   and the official publication for all 1,108 callables; every run checks this.
   A rule is consulted only where the released resolver returned `None`.
4. **Additive merge.** Results merge under the BODY-002 R1 contract. A released
   link or omission changes only when a unique new destination falls on a line
   that the released reconciliation neither linked nor reserved.
5. **Verification.** Every prototype destination must equal the compiler's exact
   `b` line. Each recovered profile is also checked against GNAT's own type
   references (`{…}`/`<…>`) for every formal and result. Each cumulative tier
   was rendered by the official wheel with only its additions injected. The
   output was compared byte-for-byte with a projection built from the official
   publication.

## Omission inventory

[`omissions.json`](../research/gnatdoc-body-003/omissions.json) records all 114
callables. For each one it gives:

* owning package, kind, name and anchor
* complete profile text
* specification path, line and defining column
* released and exact internal reasons
* compiler destination (body path, line, column, form)
* Ada validity
* whether the prototype establishes the same unique destination
* root cause, minimal sufficient extension sets and disposition

Consumer files are identified by path and SHA-256. They are not copied.

All 114 declarations are valid Ada, since the complete MEL source compiles.
GNAT establishes exactly one implementation for 113 of them: 67 ordinary
bodies and 46 expression functions. The remaining callable is
`AMS.MEL.RF.C2.Add_Job_Intervals` (`ams-mel-rf-c2.ads:1517`), a
renaming-as-declaration of `Add_RX_Job_Intervals`. It has no body reference,
and its target already links (spec 1512 → body 828).

### What the omissions actually are

The task's hypotheses were tested, not assumed. Several of them cause **no**
MEL omission: constrained subtype indications, non-literal default
expressions, genuine body ambiguity, and lexical shadowing by a real homograph.

| Released reason | Count | Actual internal cause |
| --- | ---: | --- |
| `unsupported-or-unresolved-profile` | 93 | The specification profile could not be bound. Counts overlap where one profile has several causes:<br>• a selected mark whose prefix abbreviates an enclosing library unit, e.g. `IR.UCI_ID` inside `AMS.MEL.Status` (38 profiles)<br>• `T'Class` (26)<br>• a string, real, `False`, constant or enumeration-literal default (11)<br>• `not null access procedure (…)` (9)<br>• a member of a spec-owned generic instance, e.g. `Fault_Code_Vectors.Vector` (6)<br>• a spec-owned package renaming as prefix, e.g. `Status.MFA_Status` (5) |
| `implementation-expression` | 10 | The specification resolves. The unique conforming Scheduling.Commands expression function writes its result as bare `Outcome`, `Command_Return` or `Error_Code`, which `use AMS.MEL.IR.Channel` makes visible. |
| `unsupported-or-nonconformant-body-profile` | 8 | The specification resolves and nothing is actually nonconformant:<br>• four bodies use `V.View`/`V.Channel_Capability`, where `package V renames IR.Channel` is rejected as a shadowing root<br>• four Scheduling.Commands bodies use the use-visible bare result above |
| `ambiguous-body-candidates` | 2 | Both `Image.Close` overloads have a unique conforming body. A body-only helper, `procedure Close (Handle : aliased in out C.Frame_Snapshot_Handle)`, fails to parse because of the explicit `aliased`, and an unparsed candidate overlaps every profile. |
| `specification-renaming` | 1 | Renaming-as-declaration. Direct body navigation is inappropriate. |

### Root-cause classes (mutually exclusive)

Each callable is assigned the minimal rule set that recovers it. `omissions.json`
lists every minimal alternative.

| Class | Callables | Ada construct (RM) | Released restriction | Ordinary / expression |
| --- | ---: | --- | --- | --- |
| C1 | 27 | Selected mark abbreviating an enclosing library unit, `IR.UCI_ID` (8.3, 10.1.6) | Owner must be named in full by a spec WITH | 0 / 27 |
| C1+C2 | 13 | Same in the spec; the body prefix is a package renaming whose target is itself abbreviated (`V` renames `IR.Channel`) (8.5.3) | Renaming root treated as a shadow | 12 / 1 |
| C2 | 5 | Spec-owned package renaming as prefix | Same | 0 / 5 |
| C3 | 25 | `T'Class` (3.9) | Not a `type_mark` | 25 / 0 |
| C3+C7 | 1 | `T'Class` and a `False` default | Both | 1 / 0 |
| C4 | 14 | Bare result use-visible through a USE package clause (8.4) | USE visibility never inferred | 4 / 10 |
| C5 | 9 | `not null access procedure (…)` formal (3.10) | Grammar rejects | 9 / 0 |
| C6 | 6 | `""`, `"default"`, `1.0`, `0.0` defaults | Integer literals only | 6 / 0 |
| C6+C7 | 1 | Real literals plus a constant and `False` | Both | 1 / 0 |
| C7 | 4 | `False`, own constant or own enumeration-literal default | Names never admitted | 4 / 0 |
| C8 | 4 | Member of a spec-owned generic instance (12.3) | Instance treated as a non-type binding | 2 / 2 |
| C1+C8 | 2 | C1 and C8 in one profile | Both | 1 / 1 |
| C9 | 2 | Unparsed body-only overload with an explicitly aliased formal (6.1) | Unparsed candidates overlap all profiles | 2 / 0 |
| C10 | 1 | Renaming-as-declaration (8.5.4) | Intentional | — |
| **Total** | **114** | | | **67 / 46** (+1 with no body) |

By released reason: C1, C2, C3, C5–C8, the C3/C6/C8 combinations and 9 of
the 13 C1+C2 callables are released as unresolved specification profiles. The
other 4 C1+C2 callables and 4 C4 callables are released as nonconformant body
profiles. The 10 remaining C4 callables are released as
`implementation-expression`. C9 is the two ambiguous candidates.

All ten bounded expression-profile omissions share one cause, the
use-visible result subtype in `AMS.MEL.IR.Scheduling.Commands` (C4). That same
cause also explains four of the eight ordinary-body omissions.

**One fix revealing another.** Enabling E1 alone resolves nine specifications,
which exposes the body-side `package V renames IR.Channel` blocker. In the
unmerged result, eight callables would move from
`unsupported-or-unresolved-profile` to
`unsupported-or-nonconformant-body-profile` and one to
`implementation-expression`. The additive merge discards those reason changes,
but **E1 must still ship with E2**, otherwise it changes released reasons
without adding destinations. With all rules enabled, no released result changes
except by becoming a verified destination.

## Proposed narrow lexical rules

Each rule is a fallback, used only after the released resolver returns `None`.
Every rule rejects when a participating unit is unparsed or missing from the
parsed **public-specification** inventory, which is the inventory `reconcile`
already receives. Private units such as `AMS.MEL_C_API` are therefore never
resolved. Suffix matching is never used.

| Rule | Accepts | Must reject | Complexity |
| --- | --- | --- | --- |
| **E1** enclosing abbreviation | Leading name `N` of a selected mark that denotes exactly one library unit `P.N` over all enclosing prefixes `P` (including the root). That unit must be definitely visible through self/ancestor, own public WITH, own private WITH in a body, ancestor public WITH, or body WITH. | `N` in Standard; any package-level declaration of `N` in spec, ancestors or body; more than one candidate (counting private, limited and body WITHs and implicit parents); owner member not a public type or subtype. | Medium |
| **E2** package renaming | `R.T` where exactly one `package R renames L;` is declared directly in the spec (public, earlier) or body (earlier), and `L` is, or E1-abbreviates, a definitely visible library unit. | Another declaration of `R` in view; a renaming of a renaming or instance; a non-library target; a later or private declaration. | Medium |
| **E3** literal defaults | String and decimal real literals with **identical spelling**. | Same value, different spelling (RM 6.3.1(22) would allow it; not proven here); operators, concatenation, based or exponent variants. | Low |
| **E4** name defaults | A single identifier denoting Standard `True`/`False` for a `Standard.Boolean` formal, one public spec-owned constant, or one literal of the formal's own spec-owned enumeration type. | Any other declaration of the name in view; a library unit of that name; selected names; a different formal type. RM 8.4(10) keeps USE clauses from introducing a homograph there. | Low |
| **E5** class-wide | `T'Class` where `T` resolves through released rules or E1/E2/E8. | Other attributes; differing `'Class` presence. | Low |
| **E6** access-to-subprogram | `[not null] access [protected] procedure/function [(…)] [return T]`, with every nested mark resolved. Comparison covers null exclusion, `protected`, kind, nested names, modes, subtypes and result (RM 6.3.1(18.2, 18.4)). | Access-to-object (`access T`), nested defaults, unresolved nested marks. | Low |
| **E7** explicit aliasing | `aliased [mode]` as part of the mode identity (RM 6.3.1(16.2)). | Mismatched aliasing. | Low |
| **E8** spec-owned instance | `I.T` where exactly one `package I is new …;` is in the spec's visible part; identity `Spec.I.T`. | Instances in bodies, ancestors or private parts; any other declaration of `I`. | Low |
| **E9** USE visibility | A bare mark supplied by exactly one package named in an applicable, enumerable USE package clause (spec, ancestors or body), declared there as a public type. | `USE ALL TYPE` in view; any USE naming a package outside the parsed inventory; zero or several suppliers, including child units of that name; any declaration of the name in view; a library unit of that name; Standard names; a USE after the header. | High |
| **E10** conformance exclusion | Drop a **parsed** candidate whose formal names or modes differ while the count matches (RM 6.3.1(16.2, 18.1)). | Never drops unparsed candidates; never relies on unresolved subtypes. | Low |

## Measured recovery on MEL (additive, compiler-checked)

| Rule | Alone | Unique (leave-one-out) | Headers whose binding it changes (spec / body, all 43 packages) |
| --- | ---: | ---: | --- |
| E1 enclosing abbreviation | 27 | 42 | 38 / 30 |
| E2 package renaming | 5 | 18 | 5 / 76 |
| E3 literal defaults | 6 | 7 | 7 / 7 |
| E4 name defaults | 4 | 6 | 5 / 5 |
| E5 class-wide | 25 | 26 | 26 / 26 |
| E6 access-to-subprogram | 9 | 9 | 9 / 10 |
| E7 explicit aliasing | 0 | 2 | 0 / 4 |
| E8 spec-owned instance | 4 | 6 | 6 / 6 |
| E9 USE visibility | 14 | 14 | 0 / 14 |
| E10 conformance exclusion | 0 | 0 (E2 is an alternative) | — |

| Cumulative tier | Adds | New | Direct | Coverage | Omitted | New ordinary / expression |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| v0.1.9 | — | — | 994 | 89.71% | 114 | — |
| T1 | E3 E4 E5 E6 | 46 | 1,040 | 93.86% | 68 | 46 / 0 |
| T2 | + E1 E2 E8 | 97 | 1,091 | 98.47% | 17 | 61 / 36 |
| T3 | + E7 E10 | 99 | 1,093 | 98.65% | 15 | 63 / 36 |
| T4 | + E9 | 113 | 1,107 | **99.91%** | 1 | 67 / 46 |

In every single-rule run and every tier:

* every added destination equals the GNAT defining-token destination;
* there are zero incorrect lines;
* the unmerged extended result changes zero released links.

GNAT's type references independently confirm the canonical identities
assigned to the 113 recovered profiles. This covers 310 formal and result
identities in project units, plus 47 identities in external units and 11
members of generic instances, matched by owning unit or instance line. There
are no mismatches.

More than 99% coverage depends on E9. Without it the ceiling is 1,093 (98.65%).

### Retained authentic fixtures

The prototype was run unchanged on the tracked `tests/real-fixtures` inputs
and reproduced every released result there. Its additive candidates were then
compiled at the exact upstream revisions in `provenance.json`, whose source
bytes are identical to the retained files.

| Retained publication | Released links | Candidates | GNAT-confirmed | Released results changed |
| --- | ---: | ---: | ---: | ---: |
| MEL (`1d7cf8a`) | 928 | 99 | 99 | 0 |
| MEL + Commands overlay (`72492c5`) | 939 | 105 | 105 | 0 |
| OpenCV.Core (`cbdea35`) | 240 | 33 | 33 | 0 |

On a different code base, Core independently supports E3 (17 alone), E4 (15)
and E6 (1). The retained fixtures and their pinned destination maps are
unchanged.

## Compatibility (simulated against official v0.1.9)

For each tier, the official wheel rendered the MEL publication with only that
tier's compiler-checked destinations injected. Each result was verified,
re-rendered for idempotence and rebuilt from pristine. Every byte of every file
equals a projection built only from the official publication and the line map:

| Tier | Files | Changed: total (native / spec page / body page / manifest) | Omission → destination transitions |
| --- | ---: | --- | --- |
| T1 | 154 | 34 (11 / 11 / 11 / 1) | 46 unresolved-profile |
| T2 | 154 | 67 (22 / 22 / 22 / 1) | 93 unresolved-profile, 4 nonconformant-body |
| T3 | 154 | 67 (22 / 22 / 22 / 1) | the above + 2 ambiguous-body |
| T4 | 154 | 70 (23 / 23 / 23 / 1) | 93 unresolved, 8 nonconformant, 2 ambiguous, 10 implementation-expression |

Only these elements differ:

* native **View body** insertions;
* reciprocal **Corresponding operations** rows;
* the affected manifest entries (`body_omission` → `body_source`/`body_line`);
* `body_operation_links`/`body_operation_omissions`;
* the changed files' `output_sha256`.

No source page is added or removed, and no source text, schema field, disabled
or schema-1 output changes. Every existing link and released reason of an
unaffected declaration is preserved. [`results.json`](../research/gnatdoc-body-003/results.json)
records per-tier tree and manifest hashes and the per-file hashes for T4.

**Contract risks**

* **E1 without E2** would change nine released omission reasons without adding
  destinations. They must ship together.
* **E9** is the only rule that reasons about USE visibility. Its accepted subset
  requires every used package to be in the parsed inventory: one USE of
  `Interfaces` or `System.Storage_Elements` disables it for that body. It
  satisfies the additive contract on all inputs measured, but it needs separate
  review and must not be included automatically.
* **E2** rebinds 76 MEL body headers. This is safe only because identities are
  canonicalized to library units under the same ownership rules and the merge
  is additive. Production tests must keep the swapped-renaming adversary.

## Research fixtures

[`research/gnatdoc-body-003/fixtures/src`](../research/gnatdoc-body-003/fixtures/src)
holds small, generic `Lib.*` units compiled by GNAT 16.1.0.
`fixtures/expected.json` pins each callable's compiler `b` reference and its
released and per-rule prototype results. `tests/test_prototype.py` re-derives
those results in normal and `-O` modes and recompiles when `gnatmake` is
available.

* **Positive controls** (`Lib.Pos`), one per rule:
  * `Status` (E1), `Last_Report` (E2), `Open` (E3), `Configure` (E4)
  * `Describe` (E5), `Visit` (E6), `Count` (E8), `Check` (E9)
  * two `Close` overloads unblocked from a body-only aliased helper (E7/E10)
* **Negative and overload controls:**
  * `Lib.Neg.Pick`: overloads whose results share the simple name `Outcome`.
    E9 links each to its own compiler destination, which suffix matching cannot.
  * `Lib.Neg.Probe`: a body WITH makes `Shared` denote a child unit; rejected.
  * `Lib.Neg`: a selected-name default, `1.0` versus `1.00`, and an
    access-to-object formal; all rejected.
  * `Lib.Opaque`: a USE of a package outside the inventory; rejected.
  * `Lib.Hide`: a body subtype hides the use-visible name; rejected.
  * `Lib.Swap`: body renamings swap two sibling packages, so identical
    spellings denote different types. Each overload links to its own
    destination, whereas suffix matching would cross them.
* **Permissive-rule counterexamples** (`test_prototype.py`):
  * literal variants: string case changes, real-literal respellings,
    `Standard.False`;
  * hiding: a body constant hiding an enumeration literal;
  * access forms: `protected` and access-to-object variants;
  * renamings of renamings;
  * USE variants: two USE suppliers, `USE ALL TYPE`, a USE after the header;
  * an aliased versus non-aliased mismatch.

## Achievable coverage

| Category | Callables |
| --- | ---: |
| Linked by v0.1.9 | 994 |
| Compiler-confirmed recoverable | 113 |
| — justified narrow lexical strategy (E1–E8, E10) | 99 |
| — requires the separately reviewed USE subset (E9) | 14 |
| Requires broader semantic resolution | 0 |
| Intentionally unsupported / no appropriate direct destination | 1 (renaming-as-declaration) |

These counts are measurements on one immutable input, not product guarantees.
On this input, more than 99% coverage (1,107/1,108) is achievable without a
general name resolver, but only with E9.

## Recommended scope for GNATDOC-BODY-004

Implement in this order. Each step goes behind the additive merge and carries
its own fixtures. Steps 1–3 can be delivered separately.

1. **E5, E6, E3, E4** (T1: +46 MEL; +33 Core). Profile grammar and default
   identity only, with no new visibility reasoning. Lowest risk.
2. **E1 + E2 + E8, together** (T2: +51 more). The walker must retain facts it
   already parses: package renamings, instances, and private/limited WITHs.
   Never ship E1 without E2.
3. **E7** (+2), optionally with **E10**. A small grammar change that removes an
   artificial ambiguity; E2 already resolves the same two callables.
4. **E9 — separate review.** It is the only route above 99% and the only rule
   reasoning about USE clauses. Do not include it automatically in BODY-004.

All of these must preserve the released resolver as the first authority, no
suffix matching, no runtime compiler, reserved ordinary lines, released reasons
for unaffected declarations, the schema-2 contract, disabled/schema-1 bytes,
source eligibility and visibility.

## Remaining intentionally unsupported cases

* The renaming-as-declaration `Add_Job_Intervals`. Navigating to the renamed
  entity would be a different feature and must not be presented as an
  implementation.
* Cases absent from MEL that the proposed rules still reject:
  * access-to-object parameters;
  * selected-name or expression defaults, and equal literals spelled
    differently;
  * renamings of renamings or instances, and body or private-part instances;
  * `USE ALL TYPE`, and USE of packages outside the parsed inventory;
  * everything the released rules already reject.

## Production behavior unchanged

This change adds only documentation, research code, generic fixtures and
evidence under `docs/` and `research/gnatdoc-body-003/`, plus three CI lines
that run the research controls. Those lines are the compiler-free tests in
normal and `-O` modes, and the GNAT fixture oracle in the existing compiler
step. Nothing changes under `src/`, and no asset, `pyproject.toml`,
`MANIFEST.in`, version authority, existing test or retained fixture is
modified. The `research/` tree is outside the sdist manifest. This document is
included in a future sdist by the existing `docs/*.md` rule, which is not a
release change, but its links to `research/` resolve only in the repository.
Reproduction steps are in the research [README](../research/gnatdoc-body-003/README.md).
