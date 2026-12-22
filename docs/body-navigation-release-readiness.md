# GNATDOC-BODY-006 — implementation navigation release readiness

This is the closing audit of the schema-2 implementation navigation campaign
(BODY-001 through BODY-005). It is a qualification and test-infrastructure
task. **No production module, browser asset, schema, configuration contract or
package version changed.** The measured results for this exact head are
recorded in the pull request and the external evidence store. This document
defines the capabilities, boundaries and procedures they qualify. The release
that shipped this campaign is official v0.1.10 (published 2026-12-19); see the
[v0.1.10 release record](release-0.1.10-qualification.md). Its v0.1.11 successor
is recorded in the [v0.1.11 release record](release-0.1.11-qualification.md).

## Supported capabilities

With the existing explicit schema-2 opt-in, each native public function or
procedure heading links to its single verified implementation in the same
package's authorized body. Both source pages list the corresponding operations
in both directions. A destination needs one direct, complete same-package
implementation with matching callable kind, defining name, formal names,
order, modes, explicit aliasing, defaults and resolved subtype and result
identities. It is either an ordinary body or a bounded expression function.

| Stage | Capability | Rules |
| --- | --- | --- |
| v0.1.8 | Ordinary bodies with directly owned and Standard type marks | — |
| v0.1.9 (BODY-002) | Bounded expression-function completions | — |
| BODY-004A | String/decimal and name defaults, class-wide marks, anonymous access-to-subprogram | E3, E4, E5, E6 |
| BODY-004B | Enclosing library names, direct package renamings, specification-owned instance members | E1, E2, E8 |
| BODY-004C | Explicitly aliased formals; resolving body-only helper blockers | E7 |
| BODY-005 | Bare subtype marks made visible by enumerable `use` package clauses | E9 |

`docs/evidence/body006/campaign-ledger.json` is the machine-readable form of
this inventory. It covers each rule's preconditions, evidence dependencies,
conservative rejection conditions and every remaining omission.

## Rule boundaries

E10 (conformance-based candidate exclusion) is **not supported**. Formal names,
modes and aliasing take part in full conformance but never independently prove
that two overloads are disjoint. Unsupported constructs fail conservatively:

* An unparsed or unresolved candidate profile remains a possible overload.
  A partial E9 profile cannot rule one out.
* A later rule never displaces an earlier destination or a reserved
  ordinary-body line, including reverse collisions. A raw result that only
  changes a reason leaves the published omission reason unchanged.
* Not followed: renaming chains, private, nested and instance aliases;
  `use all type`; renamed or generic USE targets; derivation chains; real
  exponent defaults.
* Any directly visible `Standard` homonym hides a use-visible type (RM 8.4).
  E9 never supplies a `Standard` identity.
* Stale or mismatched native or supplemental pins fail `enhance` and `verify`.

BODY-006 did not broaden the resolver. The audit found no construct where a
speculative destination was published (see *Findings*).

## Compiler-confirmed coverage (immutable MEL)

`scripts/audit_implementation_correspondence.py` independently reconciles all
1,108 native-backed callables of MEL `e108396b` against a fresh GNAT 16.1
compile. Its per-callable result is tracked in
`docs/evidence/body006/callables.json`. Each row records the qualified name,
native anchor, specification and implementation defining tokens, classification,
introducing stage, research rule set and per-component identity evidence.

| Classification | Count |
| --- | ---: |
| Callable declarations | 1,108 |
| Ordinary implementation bodies | 470 |
| Expression-function implementations | 637 |
| Renaming-as-declaration (no body) | 1 |
| Verified direct destinations (authorized supplemental evidence) | 1,107 |
| Verified direct destinations (no supplemental evidence) | 1,105 |
| Incorrect destinations in any of the six audited publications | 0 |

All 994 official v0.1.9 destinations are unchanged in every later stage. The
113 additions are 46 BODY-004A, 51 BODY-004B, 2 BODY-004C and 14 BODY-005.
Each matches the GNAT completion and a minimal BODY-003 research rule set
admitted by exactly the stage that introduced it.

Type identity is reported in two separate classes:

* **Compiler-verified type identity**: GNAT records the same type definition
  at both profile sites.
* **Standard descriptor and spelling equivalence**: GNAT emits no occurrence
  for many `Standard` types. Identity rests on the specification's typed
  descriptor, identical spelling at both sites and GNAT's full-conformance
  completion. This is compiler-corroborated spelling equivalence, not an
  occurrence-level identity proof.

Anonymous access-to-subprogram profiles are compared structurally, and their
nested marks are classified the same way.
On the immutable MEL the audited type components are 1,990 compiler-verified,
627 Standard descriptor-and-spelling and 9 anonymous access-to-subprogram.

**99.91% is a measurement on one pinned corpus, not general Ada coverage.**
MEL uses a particular, regular subset of Ada. Other projects can use package
renaming chains, `use all type`, derived-type primitives, generic formal
packages, separate subunits or other constructs this lexical resolver
deliberately rejects. Their coverage can be much lower. Omissions are always
conservative.

## Remaining omissions

| Callable | Reason | Disposition |
| --- | --- | --- |
| `AMS.MEL.RF.C2.Add_Job_Intervals` | `specification-renaming` | Intentional: renaming-as-declaration has no implementation body |
| `AMS.MEL.IR.Image.Close` ×2 (unpinned only) | `ambiguous-body-candidates` | Requires E7 plus the reviewed supplemental pin |
| `OpenCV.Core.Solve_Linear_Program` (retained Core) | `unsupported-or-unresolved-profile` | Unsupported: real exponent default `1.0E-12` |

Retained checkpoints are MEL 1,027, Scheduling overlay 1,044 and Core 272.

## Evidence authorization

The historical five-field schema-2 native manifest (`schema_version`, `mode`,
`files`, `sources`, `bodies`) authorizes source publication and binds every
project declaration used by E1–E9. The supplemental evidence manifest
(`schema_version`, `native_manifest_sha256`, `private_children`) is a separate
contract. It can supply private-child type facts **to E7 only**.

The audit checks that the authorized and unpinned MEL publications have the
same file inventory, native evidence, native HTML admission, source-page
eligibility and byte-identical search index (identical to official v0.1.9).
They differ in exactly four files: the Image native page, its two source pages
and the presentation manifest. No private unit is published, indexed or
admitted. E9 cannot use supplemental declarations as positive evidence or to
exclude a competitor.

### Consumer procedure for supplemental evidence

Never copy the historical MEL pin. Every consumer generates and reviews its
own pin against its **current** source tree:

1. Generate and independently review the schema-2 native pin for the
   current pristine GNATdoc output ([source view](source-view.md)).
2. Identify the private library child whose visible type a body-only helper
   uses. Confirm with GNAT that the helper and the public overloads have
   distinct subtype identities (cf. `scripts/qualify_body_private_evidence.py`).
3. Draft the pin with `scripts/pin_source_view.py --schema-version 2
   --source-root <root> --config <config> --native-manifest <path>
   --native-manifest-sha256 <reviewed digest> --private-spec <relative .ads>
   --output <manifest>`. Review the complete private sources, unit names and
   manifest. Then place its SHA-256 under `[source_view.supplemental_evidence]`.
4. Build with and without the supplemental section. Confirm that only the
   expected omission transitions occur, that no private file appears in the
   publication or search index, and that `verify` passes.
5. Regenerate and re-review the pin whenever the native pin or any private
   byte changes. Keep both evidence files outside the published site.

## Chromium history restoration

During a searched Back action, Chromium session-history restoration and the
router can both request the native page in the `document-content` iframe. One
request is then cancelled (`net::ERR_ABORTED`) and replaced. The maintained
exact-token driver now records raw CDP observations for every page.
`scripts/restoration_ledger.py` classifies a cancellation only when all of the
following hold for the same Back action:

* It targets the expected native document in the intended iframe.
* A distinct replacement request with a distinct loader returns HTTP 2xx,
  completes and commits that loader to the iframe under the restored top-level
  page.
* The exact declaration anchor is restored before Forward.
* Playwright observed the same single cancellation.

Every completed searched journey must have exactly one recorded Back action,
with a valid, nonempty, in-range observation window. Back-action keys must be
unique across all recorded pages and must equal the completed searched journey
keys exactly. Every observed request failure must be accounted for. A failure
outside a recorded Back action is unmatched. The cancellation count is timing
dependent and zero is acceptable. `restoration-events.json` and `restoration-ledger.json`
are retained with `body-browser.json`. `tests/test_restoration_ledger.py`
covers positive controls (one replaced restoration; no cancellation) and these
mandatory rejections:

* Incorrect cancelled-request frame.
* Missing replacement completion.
* Multiple unmatched aborts.
* Incorrect replacement frame.
* Incorrect committed loader.
* Incorrect restored anchor.
* Replacement outside the Back action.

It also covers non-2xx replacement, shared loader, wrong document, non-cancel
failure, unaccounted failure, Playwright/CDP disagreement, journey membership
and overlapping actions. Back-action correspondence controls reject two windows
for one journey, on the same page or on different pages, including disjoint,
cancellation-free windows that would hide another journey's missing window.
They also reject a missing journey window, a page with no window, duplicate
completed journeys, and empty, reversed, negative, out-of-range, missing or
non-integer window boundaries. BROWSER-001 capture tooling and the shipping browser
assets are unchanged.

## Compatibility guarantees

With source browsing disabled, and with schema 1, the BODY-006 audited
publications (produced by engines that identify as 0.1.9) are byte-identical
to official v0.1.9 and the frozen predecessors. A v0.1.10 release build
additionally changes only the serialized `enhancer_version`, and a v0.1.11
build changes it once more and nothing else (`release_transition`). Schema 2 may
differ only by independently authorized destinations, their native links,
reciprocal rows, omission transitions, counts and affected hashes. Source-page
inventories, published source text and line anchors, native anchors and every
previously qualified destination are preserved. Enhancement is idempotent,
`verify` passes, and independent reconstruction is byte-identical in normal and
optimized Python.

## Downstream adoption

* Opt in to schema 2 only after reviewing every complete authorized `.adb`.
  Private helpers and comments become public.
* Regenerate the native pin for the consumer's current tree. Optionally add a
  separately reviewed supplemental pin (above).
* Compile the same sources with GNAT and spot-check destinations. The enhancer
  is lexical and is not an Ada legality checker.
* Requalify consumer-owned gates: coverage, warnings, source integrity and
  browser journeys. No downstream repository was changed by this campaign.

## Known limitations

* Lexical, conservative subset of Ada 2022 RM 6.3 and 6.3.1. It is not name
  resolution and not a compiler. It is qualified against GNATdoc 26.0.0
  output only.
* Chromium/Linux evidence is not cross-browser or cross-platform certification.
  Finite screenshot qualification does not guarantee future Chromium builds.
* Coverage figures describe pinned inputs only.

## Findings

No production defect was found. Each correspondence, compatibility and
isolation check agreed with fresh compiler evidence. Defects found in this
task's own new tooling during development were fixed before qualification and
are not production findings. Any future finding is handled by preserving a
failing case, establishing compiler evidence, recording scope and severity and
reporting it for a separately reviewed corrective task.