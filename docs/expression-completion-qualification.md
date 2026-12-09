# GNATDOC-BODY-002 qualification

The authority is the official v0.1.8 release, main `1245720eb962f8a68a74dae13ab15ce370ef74f5`,
tree `c86e6c015251ce01ab51180b157f81ac98a59df6`. The released wheel SHA-256 is
`baa45c742383d4057444ba7562bce2a8af1c6ab36ac4523d13305daa8ea1393b`.
The feature task did not change the schema or version. The results and commands
below describe BODY-002/R1 at its reviewed tree, not the release candidate. For
the versioned replay, see [GNATDOC-REL-021](release-0.1.9-qualification.md).

## Retained evidence

The original acquisitions and their provenance were not modified. The
`expression-destinations.json` oracle pins both source hashes and line pairs.
GNAT 16.1.0 compiled the exact MEL/Commands and Core source pairs at their
recorded upstream revisions. The ALI dependency table and public callable
records independently identify the completion's defining token (not a call
site or a line within the expression). The expected expression opener was
checked at each token's line. The fixture mapper is separate from the enhancer.

| Retained publication | Ordinary links preserved | New expression links | Total links | Still omitted |
| --- | ---: | ---: | ---: | ---: |
| MEL | 350 | 578 | 928 | 100 |
| MEL with Scheduling Commands overlay | 359 | 580 | 939 | 130 |
| Core | 200 | 40 | 240 | 807 |

In the overlay, Stare `Wait` now goes from specification line 83 to body line
76. `Exec_Stare` (74 → 46), Abort `Wait` (123 → 162), and the original MEL
`Submit_Navigation_Report` (775 → 509) retain their destinations. Core's
`Create (Dimensions : Size; Element_Type : Mat_Type)` goes from 1134 to 501,
separate from its ordinary overloads.

The compile-only synthetic fixture separates valid Ada (reordered overloads,
an ordinary body, aggregate and conditional expressions, and a trailing
`Refined_Post`) from valid but unsupported forms (`declare` expression and
an `Inline` specification aspect). Intentionally compiler-invalid boundary,
profile and publication mutations are separate Python controls. GNAT is used
only for qualification; the enhancer implements restricted lexical evidence,
not a proof of Ada legality or semantic equivalence.

## Disposable consumer qualification

MEL Bridge source `e108396b95d3d8515618fd34087cb31632f47a70`, tree
`6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027`. GNATdoc 26.0.0 (20260415) and GNAT
16.1.0 generated and compiled this immutable input in a disposable export.
The MEL auditor's lexical matching and exact GNAT defining-token checks were
retained. Only its expression boundary and accepted form were extended in the
research checkout. No consumer code, dependency pin or site was published.

| Measure | Official v0.1.8 | BODY-002 |
| --- | ---: | ---: |
| Native-backed public callables | 1,108 | 1,108 |
| Verified direct destinations | 403 (36.4%) | 994 (89.7%) |
| Verified overload destinations | 83 | 246 |
| Intentional omissions | 705 | 114 |
| Bounded expression omissions | 601 | 10 |

All 403 ordinary destinations were preserved. The 591 additions (163
overloads) agree with both the independent lexical auditor and the compiler's
exact destinations. The remaining reasons are 93 unsupported or unresolved
specification profiles, 10 bounded expressions with unresolved body result
spellings, 8 unsupported or nonconformant ordinary-body profiles, 2 ambiguous
body candidates, and 1 specification renaming. No broader type resolution was
introduced. Current Scheduling Commands `Wait` journeys use specification/body
lines 134/90 (Track), 181/136 (Scan), 228/186 (Stare), 268/272 (Abort), and
376/458 (Track List); the last two are ordinary bodies.

## Exact comparison and replay

On current MEL the disabled and schema-1 publications match all 64 and 111
files, respectively, byte-for-byte with the release. In schema 2 the exact
projection classifies 124 of 154 files (123 native/source pages and one
manifest); every other file is byte-identical. The comparison builds the
expected native insertions and reciprocal navigation rows from the independent
line map and released bytes. It compares every byte, including source text,
highlighting, and the serialized manifest (only the corresponding entry,
hash and body-operation count changes are allowed).

Run the retained replay with separate official-wheel and candidate interpreters:

```sh
python scripts/qualify_body_navigation.py --starting-main /path/to/frozen-502bcae \
  --official-python /path/to/verified-v018-env/bin/python \
  --workspace /fresh/output --browser
```

The script keeps the historical frozen-main comparison by comparing it with
the official release, then applies the stricter BODY-002 delta from that
release to the candidate. It verifies exact schema-2 idempotence and independent
rebuilds, and retains complete publication hashes, browser journeys and
offline runtime evidence in JSON. The existing specification-only campaign
continues to use the official v0.1.7 authority.

## R1 compatibility correction

The [independent review](https://github.com/zackboll/ada-gnatdoc-enhancer/pull/40#issuecomment-7534945831)
identified two non-additive changes at `de8444f3ce607272f1759af36857420f8c832be0`:
an expression on the same line as an ordinary completion could remove its
ordinary destination, and internal parser forms could change serialized
omissions without adding destinations. The replay and coordinates are recorded
in [the synthetic fixture](../tests/fixtures/expression-completions/README.md).

Ordinary reconciliation now retains the released ambiguity outcomes, and its
reverse mapping reserves all ordinary candidate lines that passed correspondence,
including lines omitted for reverse ambiguity. Only unique expression additions
on other lines can replace an omission. The parser still distinguishes bounded
but unsupported expressions and aspect lists internally. It records their
released form separately: a deterministic omission remains
`implementation-expression` or `specification-expression` where v0.1.8 used
those values. Other omission reasons and unknown-boundary failures are unchanged.

Run the compiler-backed full-publication controls in both modes:

```sh
python scripts/qualify_expression_compatibility.py --official-python /path/to/v018/bin/python --workspace /fresh/r1-normal
python -O scripts/qualify_expression_compatibility.py --official-python /path/to/v018/bin/python --workspace /fresh/r1-optimized
```

In the omission-only variant all 10 disabled, 12 schema-1, and 13 schema-2
files compare byte-for-byte with the release. The mixed variant preserves the
two ordinary links and adds only the two `Read` overload destinations; its
schema-2 projection changes exactly four files (native package page, both
source pages' navigation rows, and presentation manifest). Both variants test
exact idempotence and independent rebuilds. The unchanged oracle rejects nine
resealed mutations, including removed ordinary links, altered omissions,
invented destinations, existing-but-wrong lines, swapped overloads, changed
source text, added/removed source pages, and manifest-only churn. Hosted
source-view qualification runs both controls and retains their complete JSON
reports. The measurements above for the authentic publications describe the
original qualification; corrected exact-head gate status is tracked on PR #40.