# GNATDOC-BODY-004B — package-prefix identity

This extension applies to implementation navigation in schema 2. The
enhancer still runs without GNAT, Libadalang, or a compiler database. Native
declaration admission, publication modes, and the release version are unchanged.

## Lexical subset

* **E1 — enclosing library names.** The binder considers the leading name
  at the root, the current library package, and each enclosing library
  package. Explicit WITH clauses and their implicit parent paths establish
  possible competitors. A nonlimited, visible path and exactly one eligible
  root are required. A direct declaration, competing child or unrelated
  library, or unavailable parent/type owner can block the result. A private
  WITH of the current specification is usable in its body, not in its public
  specification. Limited views and private WITHs of other units do not prove
  visibility. The member must be a uniquely owned public type or subtype in
  the parsed inventory. An outside-inventory suffix cannot prove an E1 match.
* **E2 — direct renamings.** A unique earlier public-specification or direct
  body `package R renames P;` can qualify `R.T`. `P` must be a directly
  established library package, with complete or E1 spelling. The binder
  resolves it at the renaming declaration using that site's context and prior
  declarations. Body context cannot retroactively qualify a spec alias. A
  later declaration cannot change an already resolved target, but a conflict
  at the callable site can prevent using the alias. Private or nested aliases,
  renaming chains, instance renamings, and nested package targets are excluded.
* **E8 — instance types.** A unique public instance directly declared in the
  callable's specification can qualify `I.T`. The canonical record includes
  the specification, instance name and token position, generic owner, and
  member. Identical actuals do not identify two declarations. For a parsed
  template, only its own direct public type declarations are evidence. Without
  an inventoried template, only the RM-defined `Vector` type of
  `Ada.Containers.Vectors` or `Ada.Containers.Indefinite_Vectors` is admitted
  (RM A.18.2 and A.18.11), and the full generic path must independently bind.
  Private, ancestor-owned and body-only instances, unknown members, and
  arbitrary generic expansion are excluded.

Context and binding facts keep multiplicity and token positions. The binder
uses the existing structured class-wide and anonymous access profiles. `use`
visibility, explicit aliasing, E10 conformance-based candidate exclusion,
additional default-expression forms, and general Ada name resolution remain
unsupported. A profile the grammar cannot parse remains a possible candidate.

## Reconciliation and publication

The official v0.1.9 result and ordinary reservations take precedence, followed
by the frozen BODY-004A result and reservations. The raw BODY-004B result is
recorded separately. It may replace only an unresolved specification-profile
or unsupported ordinary-body-profile omission, and only with a unique free
destination supported by one of the three new rules. Published omissions do
not change merely because the raw reason does. On pinned MEL, disabling E2
exposes eight ordinary-body profile omissions and one expression omission after
E1 resolves their specifications. The combined pass establishes all nine links.

The release authority is v0.1.9 commit `39198ef71aa15b1b237c26742cd2bcf98d1ba008`,
tree `706f983f337fbb53949f264e2bad897f836d0610`, wheel SHA-256
`62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811`.
The frozen BODY-004A authority is PR #43 merge
`662a5787944408d2f447213f1128cb26ee38c448`, tree
`6161a0794e05f7b4d48cc7b4a3ecda61447774d3`. Both say 0.1.9; import locations
and all installed package bytes are independently checked against the two
distinct Git trees. The BODY-004A historical checks continue to run at that
revision, not against the active matcher.

The comparator projects complete publications from a baseline and a separate
compiler-authorized destination map. It permits only exact native links,
reciprocal rows, specific omission-to-destination transitions, their counts,
and affected hashes. Disabled and schema-1 projections allow no byte changes.

## Independent replay

`scripts/qualify_body_package_fixture.py` runs mandatory GNAT fixtures,
including reordered overloads of distinct instances with identical actuals,
a valid but unsupported renaming chain, nested/class-wide profiles, and five
separate compiler conformance failures. Each of twelve coordinated publication
mutations must fail against both authorities, even after resealing output
hashes. The fixture gate runs in normal and optimized Python.

For MEL, use `scripts/prepare_body_profile_mel.py` to reconstruct the exact
BODY-002 auditor overlay. Create a fresh native-only export of MEL commit
`e108396b95d3d8515618fd34087cb31632f47a70`, tree
`6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027`, as described in the
[BODY-003 replay](../research/gnatdoc-body-003/README.md). Pass the export,
pristine native output, overlay, official interpreter, and isolated frozen
interpreter to `scripts/qualify_body_package_mel.py --help`. Use separate
workspaces for normal and optimized runs. The frozen research inventory
selects the T2 candidates; the production matcher does not supply expected
identities. The independent compiler reader checks the exact defining tokens,
all formal and result type occurrences and package selectors at both profile
sites, alias target references, generic member definitions, and instance
brackets. The ledger records source fingerprints and exact coordinates. For
Standard types GNAT does not always emit occurrences: the verifier requires
the compiler's subtype descriptor, matching Standard type spelling, and a
full-conformance completion. Body formal definitions may also be elided;
the verifier reads the type token occurrence at the body site instead.

| Pinned MEL metric | Official v0.1.9 | Frozen BODY-004A | BODY-004B |
| --- | ---: | ---: | ---: |
| Ordinary implementations | 403 | 449 | 464 |
| Expression functions | 591 | 591 | 627 |
| Direct destinations | 994 | 1,040 | 1,091 |
| Overloaded callable destinations | 246 | 250 | 259 |
| Intentional omissions | 114 | 68 | 17 |

The compiler ledger covers 51 new destinations and 168 formal/result
components at both sites. Coverage is 98.47% of 1,108 callables. The 17
omissions comprise ten expression profiles, four ordinary-body profiles, two
ambiguous body candidates, and one specification renaming. These numbers
describe these pinned inputs, not a general Ada coverage guarantee.

`scripts/qualify_body_package_retained.py` compiles clean Git exports at the
retained MEL, Scheduling Commands, and OpenCV.Core fixture revisions and
checks every published prior destination against GNAT. The Core exponent
default remains intentionally unsupported. The Core fixture combines the
GNATDOC-019 specification revision (`c5545eee`) and the BODY-002 body revision
(`cbdea359`); the replay verifies both trees and the actual compiled bytes.
`scripts/check_body_package_browser.py`
uses the complete MEL byte comparison and independent destination ledger to
exercise the candidate without trusting candidate navigation to select lines.