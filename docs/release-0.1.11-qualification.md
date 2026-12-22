# GNATDOC-REL-024 — v0.1.11 release qualification record

**Status: release candidate.** This record defines the authorities, the change
inventory, the permitted publication differences and the gates for v0.1.11.
Measured results, artifact hashes and hosted-run identities belong to the pull
request and the external evidence store (`~/gnatdoc-rel-024/`), not to this
file. Candidate provenance keeps `publication_authorized: false`. Official
assets are rebuilt and requalified from the approved merged commit after
independent review and the maintainer's merge.

## Authorities

| Authority | Identity |
| --- | --- |
| Official v0.1.10 release (latest published, 2026-12-19) | annotated tag `e4f686ba80b6514e62de655d40756258643b2dcd`, commit `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, tree `75b4918e6a66670fd7ce1181ed208ca6f93043b9` |
| Official v0.1.10 wheel | `a330ad5f13ebef89032af80ea6ce170caf4ce78ea0e845e32d4659807ec1c553` (173,474 bytes) |
| Official v0.1.10 sdist | `136addc931f5124abe8d1ff1bb3fa8647f745bb31b3130c01cbad8e215e0dc42` (6,813,576 bytes) |
| Official v0.1.10 `release-provenance.json` | `85b317c2d7f08b2a1d5c0b51154550684bf60e43b6a1d714426696ad0d59d28d` |
| Official v0.1.10 `SHA256SUMS` | `ae1f0ae7a5b0de8c55e09686190102717542e5ab92101e50cb46d956e2c5ee66` |
| Frozen feature-complete main (PR #55 merged as `b510c98`, then PR #57) | commit `f203d5d62efe9a7e1b52b68b605676a3bd9f4953`, tree `441f02e0c688b5d18aa682dccdec21d909342914` (the same tree as #57's reviewed head `9e013a8`) |
| Pinned OpenCL Ada | commit `610728ca84865e96f92fa5420e7414cd34aecffd`, tree `b8807d02127f6c72e5adf111c29d42036ee45ef4` |

Both v0.1.10 authorities are pinned in `scripts/release_0111_authorities.py`,
never read from the candidate. The official engine runs from an isolated
installation of the verified wheel (`direct_url.json` must carry its digest).
The official schema pins are made with the `pin_source_view.py` of the
verified official sdist. Frozen main runs from a clean checkout whose on-disk
runtime inputs are exactly its committed ones (`check_inputs`, unchanged from
PUBLICATION-005-R2).

The candidate's runtime tree (`src/ada_gnatdoc_enhancer`, `pyproject.toml`)
must equal frozen main except the two exact version lines
(`check_runtime`). The engine in the qualifying process must be imported from
the candidate checkout (`check_engine`). That checkout must be clean, with no
untracked, ignored or uncommitted runtime input (`check_candidate`).

The v0.1.10 release qualification (`release_0110_authorities`,
`qualify_release_019_0110.py`) is historical and unchanged. It still binds the
pinned v0.1.10 candidate and its PUBLICATION-005 and PUBLICATION-006
successors and runs in CI. It requires a v0.1.10 engine, so it cannot take
the v0.1.11 candidate as its subject.

### Historical CI gates on a v0.1.11 commit

* **Successor qualification.** `qualify_historical_0110.py` runs the two
  unchanged v0.1.10 gates on a clean checkout of frozen main, the last
  v0.1.10-versioned successor, verified by exact commit and tree. The gates
  and their engine are that checkout's own. The v0.1.11 candidate is
  qualified separately by `qualify_release_0110_0111.py`.
* **Retained nested publication comparison.** `qualify_nested_legacy.py`
  keeps byte equality for a v0.1.10 engine. For a v0.1.11 engine the only
  permitted difference is the serialized `enhancer_version` line of
  `api/presentation.json`, with both version identities checked. Changed,
  added and removed files are rejected. No other engine version has a
  contract.

## Change inventory since v0.1.10

### Production functionality

| Change | Stage | What newly works |
| --- | --- | --- |
| Qualified character literals | PUBLICATION-005 (PR #55) | An apostrophe after a name, a literal, a closing bracket, or `all`, `delta` or `digits` is a tick, as in GNAT's scanner. `Character'('A')` no longer ends a declaration. Inventories use the file's language-mode reserved words |
| No silent declaration omissions | PUBLICATION-005 (PR #55) | A failed declaration inventory is rejected before publication whatever its native page lists. So is an entity-list declaration missing from the source inventory, or an unexplained quotation mark or apostrophe. A successfully inventoried empty package is accepted. Every runtime input on disk is verified in release qualification |
| Public nested generic packages | PUBLICATION-006 (PR #57, issue #56) | Supported public generic packages nested in a library specification publish with verified package and declaration ownership, distinct sibling destinations, one shared specification source page, exact C-import profile reconciliation, qualified and unqualified search, and JavaScript-disabled navigation |

Details: [qualified character literals](qualified-character-literals-publication-005.md)
and [nested generic packages](nested-generic-packages.md).

Constants are published only in flat packages and are never indexed, as in
v0.1.10. "No silent declaration omissions" covers callables, types and
subtypes, not constants: in the character-literal fixtures, `Entity_Kinds`
declares a generic subprogram, so its constant `Limit` stays in GNATdoc's native
page without a specification link. The PUBLICATION-005 qualifier counts it as
an explicit omission.

### Qualification tooling (no runtime effect)

* `release_0111_authorities.py`, `compare_release_0110_0111.py`,
  `qualify_release_0110_0111.py` and `tests/test_release_0110_0111.py`.
* Active candidate gates advance to the v0.1.11 engine. These are
  `qualify_source_view.py`, `qualify_expression_compatibility.py`,
  `qualify_source_return.py --retained`, the BODY projections' release
  transition (`release_transition`), the installed-package and archive version
  checks, and the version assertions of the unit tests. Every historical
  comparator, fixture, ledger and evidence file is unchanged.

Browser assets (CSS, JavaScript) are byte-identical to v0.1.10. The core still
has no runtime dependencies; the `guides` extra still pins
`markdown-it-py==3.0.0` and `mdurl==0.1.2`.

## Permitted publication differences

| Input | Against frozen main | Against official v0.1.10 |
| --- | --- | --- |
| Retained inputs (17 disabled profiles, MEL and Core source views in schema 1, expression controls in schemas 0–2, source-return fixtures) | Version line only | Version line only |
| Qualified character literals (`tests/character-literal-fixtures` `site` and `empty`), schemas 0, 1, 2 | Version line only; pins byte-identical | Same file inventory, native text and anchors, source text and assets; every v0.1.10 destination, type link and search record kept. Only the verified additions below |
| Public nested generic packages (`tests/nested-package-fixtures/combined`, pinned OpenCL Ada), schemas 0, 1, 2 | Version line only; pins byte-identical | v0.1.10 rejects with `unrecognized or duplicated native package: …`; native bytes unchanged and no pin written |

### Character-literal additions

The candidate's own inventory admits nothing. `compare_new_inputs` proves each
addition from GNAT's committed inventory (pinned by SHA-256 and read from
frozen main), the specification source and v0.1.10's native page:

* **Declaration:** GNAT lists its package, name, line and kind; its anchor is
  that package's v0.1.10 native section, whose snippet is the source at that
  line. A body destination equals GNAT's; an omission reason follows from
  GNAT's record and the declaration.
* **Search record:** the same destination proof, with kind, overload label and
  indexed text rebuilt from the source.
* **Type link:** its target is a type or subtype that GNAT lists.
* **Everything else** that changes must be exactly what those additions
  determine: source links, correspondence navigation, the index page's search
  authority and the manifest counts. Highlighting may change only where
  v0.1.10 read a tick as the start of a character literal.

The version line is the exact serialized
`  "enhancer_version": "0.1.11",` in a canonical manifest. A resealed manifest
cannot authorize any other byte. Candidate output is never its own authority.

## Measured on pinned inputs (not a general coverage guarantee)

OpenCL Ada `610728c`, rebuilt with `alr -n build` and documented with GNATdoc
26.0.0 through its `tools/tests/qualify_gnatdoc.sh`. Required in normal and
optimized Python:

| Gate | Required |
| --- | ---: |
| Native package pages | 19 |
| Native declaration sections | 501 |
| Published specifications | 17 |
| Verified package destinations | 19 |
| Verified declaration destinations | 451 |
| Preserved unsupported declaration sections | 50 |
| Published implementations (schema 2) | 11 |
| Verified callable implementation links | 38 |
| Callable implementation omissions | 139 |
| Documentation search records | 323 |
| `OpenCL.Results.Scalars` / `.Sequences` package lines in `opencl-results.ads` | 48 / 90 |
| Incorrect destinations, sibling ownership errors, standalone nested source files | 0 |

The committed `docs/evidence/publication006/opencl.json` was produced by the
frozen-main engine. The candidate's report must equal it except
`api/presentation.json` hashes. Each of those must be exactly the hash of
frozen main's manifest advanced by the version transition.

MEL Bridge `e108396b95d3d8515618fd34087cb31632f47a70`, reconciled against GNAT
16.1.0 (BODY-005/006 replay on the candidate):

| Gate | Required |
| --- | ---: |
| Native-backed MEL callables | 1,108 |
| Preserved official callable destinations | 994 |
| Unpinned verified destinations | 1,105 |
| Authorized verified destinations (supplemental evidence) | 1,107 |
| Incorrect destinations | 0 |
| Unchanged package-body links, counted separately | 43 |
| Retained MEL / Scheduling overlay / OpenCV.Core destinations | 1,027 / 1,044 / 272 |

Compiler ledgers must be byte-identical between normal and optimized Python.
Any ledger or publication hash that differs from historical evidence must be
explained by the recorded enhancer version alone. No callable ownership or
destination may change.

## Qualification gates

1. **Baseline:** merged-main CI, frozen identity, freeze request, official
   v0.1.10 assets and tag, and no v0.1.11 tag or release.
2. **Release compatibility:** `qualify_release_0110_0111.py`, normal and `-O`,
   including OpenCL. It covers retained version parity, new-input differences,
   reproduced official rejections, and resealed and structural rejection
   controls (missing and added files, unrelated output, manipulated and stale
   manifests, wrong nested ownership, stale pins, unclassified runtime changes,
   uncommitted runtime inputs). Mutation controls for the release tooling must
   each be detected by assertion; infrastructure faults are never detections.
3. **Historical contracts:** the v0.1.10 release replay and successor
   qualification, retained-legacy byte equality, PUBLICATION-001 to -006 and
   SOURCE-RETURN-001 qualifiers, BODY-004A/B/C/005 and BODY-006 replays,
   character-literal and combined nested fixtures, language modes, renamings,
   markers and enumerations, MEL, Scheduling and Core publications, and the
   nine Ada Market Framework closures.
4. **Chromium:** OpenCL navigation, history, search, direct links, source
   navigation and JavaScript-disabled journeys; source-view, search, examples,
   BROWSER-001 screenshot gates and expected-negative controls.
5. **Distribution:** 18 cells (Python 3.11/3.12/3.13 × source, canonical wheel,
   sdist-rebuilt wheel × normal/`-O`). Discovered, passed, failed, errored and
   skipped counts are reported separately, with every skip accounted for. Also
   required: strict Twine, archive inventory and RECORD audit, canonical versus
   rebuilt payload equality, installed execution outside the checkout with
   `PYTHONPATH` unset, zero mandatory dependencies and unchanged optional pins.
6. **Upgrade** from the installed official v0.1.10 wheel (see
   [migration](migration.md)), normal and `-O`. It covers browsing disabled,
   schema 1, schema 2, schema 2 with supplemental evidence, nested generic and
   flat packages, repeated enhancement and reconstruction, stale manifests and
   pins, and unsupported declaration forms. Callable links are counted
   separately from package-body links.
7. **Artifacts:** wheel, sdist, `release-provenance.json` and `SHA256SUMS` from
   a clean `git archive` of the exact candidate, independently rebuilt.
   Byte-identical archives are distinguished from reproducible contents.
8. **Hosted:** both exact-head workflows, a synthetic merge tree equal to the
   candidate tree, and downloaded artifacts audited.

## Upgrading from v0.1.10

No configuration change is required. Regenerate from pristine GNATdoc 26.0.0
output; `verify` rejects a carried-over 0.1.10 manifest. Packages that v0.1.10
published without some declarations now publish completely or, if their
declarations cannot be inventoried, are rejected. Sites with supported nested
generic packages now publish. Consumers with `sources.expected_packages` must
add the qualified nested names. Requalify source-enabled consumers.

## Known limitations

* No general Ada semantic resolver: lexical, conservative matching, qualified
  against GNATdoc 26.0.0 only.
* Unsupported nested package forms (private, ordinary, local, body-scope,
  unsupported formal types) remain rejected.
* Nested generic callables have no implementation links.
* Warnings for a shared nested specification are not attributed to the nested
  package.
* S1 (schema-2 body parsing of an identifier spelled `Parallel` without a
  language mode) and U3 (characterized GNATdoc renderer limitation) are
  unchanged.
* Chromium/Linux evidence is not cross-browser or cross-platform
  certification. Coverage figures describe pinned inputs only.
