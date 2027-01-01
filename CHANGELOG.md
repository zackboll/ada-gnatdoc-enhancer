# Changelog

## Unreleased

* **Formal package parameters** (GNATDOC-GENERIC-FORMAL-001): generic units with
  `with package P is new T (...)` are published. Associations are checked
  against the template, members link to the template's declarations, and a
  formal package is never treated as an instance. One accepted v0.1.12 input
  changes: with a `[generic_instances]` record, a library generic whose formal
  package has another template gains member links and is no longer listed in
  `unsupported_instances`. See [formal packages](docs/formal-packages.md).
* **Qualification of source-linked nested packages**: the native preservation
  check no longer fails with `KeyError` when a site with a source view documents
  a nested generic package. Published output is unaffected.

## 0.1.12 — release candidate (GNATDOC-REL-026)

Candidate built from merged main `4877922c7844c0b5d39b313f58838bc0aa1b4bbd`
(PRs #58, #60, #62, #63, #65 and #66). The only runtime change from that tree is
the version literal. See the [release record](docs/release-0.1.12-qualification.md).

### Production functionality

Two fixed-matrix implementation steps since 0.1.11:

* **Qualified fixed matrices** (GNATDOC-GENERIC-MATRIX-001, PR #58): schema-2
  generic qualification records describe Float32 and Float64 fixed matrices with
  an explicit, verified Mat-copy relationship. Instances get summaries and
  incoming type links.
* **Consecutive `with` clauses** (GNATDOC-GENERIC-MATRIX-001-R2, PR #66): in
  schema-2 publications with a matrix entry, types imported by every second
  consecutive context clause are now linked. These commits were omitted from
  PR #58. Other records, including all schema-1 records, keep the released
  reading and the omission.

### Delivery and qualification tooling (no runtime effect)

* Parallel source-view and examples qualification (PRs #60 and #62), no
  redundant feature-push workflows (PR #63) and a hardened hosted release
  auditor (PR #65).
* REL-026 release authorities, comparator and qualification driver against the
  official v0.1.11 wheel and frozen merged main.

### Publication differences from official v0.1.11

For every input v0.1.11 publishes, only the presentation manifest's
`enhancer_version` changes. Schema-2 matrix records, which v0.1.11 rejects, now
publish. Moving a schema-1 record to schema 2 adds only compiler-resolved type
links. No configuration change is required. Formal-package generics remain
unsupported. See [migration](docs/migration.md).

## 0.1.11 — release candidate (GNATDOC-REL-024)

Candidate built from merged main `f203d5d62efe9a7e1b52b68b605676a3bd9f4953`
(PRs #55 and #57). The only runtime change from that tree is the version
literal. See the [release record](docs/release-0.1.11-qualification.md).

### Production functionality

* **Qualified character literals** (PUBLICATION-005, PR #55): every reader of
  Ada text takes an apostrophe after a name, a literal, a closing bracket, or
  `all`, `delta` or `digits` for a tick, as GNAT does, so `Character'('A')` no
  longer ends a declaration early. Declaration inventories use the reserved
  words of the file's language mode.
* **No silent declaration omissions** (PUBLICATION-005): a package whose
  declaration boundaries cannot be established is rejected before publication,
  whatever its native page lists. So is a GNATdoc entity list that documents a
  callable, type or subtype the source inventory lacks, and a quotation mark or
  apostrophe no lexical rule explains. A successfully inventoried empty package
  is still published. Releases up to 0.1.10 published such packages without
  their declarations and without a message.
* **Public nested generic packages** (PUBLICATION-006, PR #57, issue #56):
  GNATdoc pages of supported public generic packages nested in a library
  package specification are published. Package and declaration ownership is
  verified against the source and GNATdoc 26's destination identities, so
  same-named sibling declarations keep distinct destinations. All nested
  packages share their library specification's one source page and pin entry;
  no standalone nested source file is created. An exact projection reconciles
  `with Import, Convention => C, External_Name => "…"` profiles. Qualified
  and unqualified search and JavaScript-disabled navigation work.

### Qualification tooling (no runtime effect)

* REL-024 release authorities (`release_0111_authorities.py`), comparator
  (`compare_release_0110_0111.py`) and qualification driver
  (`qualify_release_0110_0111.py`) against the official v0.1.10 wheel and
  frozen merged main, with fail-closed contract tests
  (`tests/test_release_0110_0111.py`). Active source-view, expression,
  source-return and BODY projections advance to the v0.1.11 engine; their
  historical contracts are unchanged.

### Publication differences from official v0.1.10

The presentation manifest's `enhancer_version` is `0.1.11`. For every retained
input, in every browsing mode, nothing else changes. Inputs with qualified
character literals, which v0.1.10 published without some declarations, gain
those declarations' source links, search records and implementation links;
every v0.1.10 destination is kept. Sites with supported public nested generic
packages, which v0.1.10 rejected, now publish. No configuration change is
required. See [migration](docs/migration.md).

### Known limitations

* No general Ada semantic resolver; matching remains lexical and conservative.
* Unsupported nested package forms (private, ordinary, local, body-scope,
  unsupported formals) are still rejected.
* Nested generic callables have no implementation links.
* Warnings for a shared nested specification are not attributed to the nested
  package.

## 0.1.10 — published 2026-12-19 (GNATDOC-REL-022 preparation history)

Published from merged main `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, the
candidate built from `ece4ffc4b4739a7dd8d4d484b56878c8c06690c6` (PRs #51, #53
and #54) with only its version literal changed. See the
[release record](docs/release-0.1.10-qualification.md).

### Production functionality

* **Implementation navigation** (explicit schema-2 opt-in only; conservative,
  lexical, never guessed): string, decimal and name defaults, class-wide marks
  and anonymous access-to-subprogram formals (BODY-004A); abbreviated library,
  direct package-renaming and instance-member type marks (BODY-004B);
  explicitly aliased formals and resolved body-only helper blockers (BODY-004C);
  bare subtype marks made visible by enumerable `use` package clauses
  (BODY-005).
* **Optional supplemental evidence** (`[source_view.supplemental_evidence]`,
  BODY-004C): a separately reviewed pin that supplies private-child type
  facts to the aliased-formal rule only. Nothing private is published.
* **Declaration markers** (PUBLICATION-001): overriding indicators and
  `is abstract` / `is null` completions, which GNATdoc 26.0.0 never renders,
  are accepted as source-owned omissions of an otherwise exact declaration.
* **Commented enumerations** (PUBLICATION-002): the lone comma lines GNATdoc
  26.0.0 leaves in an abbreviated enumeration with commented literals are
  accepted when they equal GNATdoc's own abbreviation replayed on the source.
* **Language modes** (PUBLICATION-003): set `sources.language_mode` to the
  project's GNAT mode to parse identifiers such as `Parallel` in supported
  configurations. Leading Ada version pragmas override the setting. This is
  not an Ada legality checker; parallel loops and blocks remain unsupported.
* **Source returns** (SOURCE-RETURN-001): standalone published specifications
  and bodies link back to their verified package API pages without JavaScript.
* **Cross-package subprogram renamings** (PUBLICATION-004): a renaming whose
  renamed name is an expanded name of another package's subprogram (for example
  `renames Ada.Strings.Unbounded.To_Unbounded_String;`) is accepted when
  GNATdoc's rendering is exactly its source specification. The renaming keeps
  its own anchor, specification link and search entry. No target is claimed
  (`source_target` is null), no target or body link is added, and overloads are
  not resolved. Same-package renamings keep their existing evidence rules.

### Qualification tooling (no runtime effect)

* BODY-006 per-callable GNAT correspondence audit and campaign ledger,
  Chromium history-restoration correlation from raw CDP evidence, and
  deterministic reconstruction of historical qualification inputs.
* REL-022 dual-authority comparator (`compare_release_019_0110.py`) and
  profile replay (`qualify_release_019_0110.py`) against the official v0.1.9
  wheel and frozen merged main, with fail-closed contract tests.

### Publication differences from official v0.1.9

The presentation manifest's `enhancer_version` is `0.1.10`. Previously
accepted inputs in the retained disabled profiles keep every other byte.
Schema 1 and 2 gain exact verified package backlinks and their output hashes.
Schema 2 may also gain verified destinations, their reciprocal rows and
the corresponding counts and hashes. Inputs that v0.1.9 rejected (declaration
markers, commented enumerations, cross-package subprogram renamings) now publish. No configuration change is
required. See [migration](docs/migration.md).

## Merged development notes since v0.1.9 (now part of 0.1.10)

### Implementation navigation campaign audit (GNATDOC-BODY-006)

* Qualification and test infrastructure only. No runtime module, asset, schema
  or version change. Adds an independent per-callable GNAT correspondence audit
  and campaign ledger, maintained Chromium history-restoration correlation with
  rejection controls, deterministic reconstruction of historical qualification
  inputs, and a consolidated runbook. See
  [release readiness](docs/body-navigation-release-readiness.md) and the
  [v0.1.10 release record](docs/release-0.1.10-qualification.md).
* BODY-006-R1 qualification-tool corrections (no runtime change). The hosted
  BODY-006 unittest invocations now use valid `discover` argument order. The
  Chromium restoration classifier requires exactly one valid Back-action window
  for each completed searched journey. The correspondence auditor and campaign
  ledger tests reject duplicate or missing callable identities. The
  reconstruction comparator rejects absent, empty or malformed evidence. Each
  correction adds negative controls.

## 0.1.9 — published 2026-12-11 (GNATDOC-REL-021 preparation history)

* Link native-backed public declarations to verified, directly owned expression
  function completions in the corresponding package body. This includes supported
  multiline and overloaded functions when the full callable profile and ownership
  can be matched. Matching is conservative and lexical, not Ada name resolution.
* Ordinary-body destinations take priority. A line reserved by an ordinary
  match stays reserved even when ordinary matches on it are ambiguous. Multiple
  expression candidates on an unreserved line are all omitted. Neither source
  order nor unsupported syntax selects a winner.
* Keep released omission metadata stable, including `implementation-expression`
  and `specification-expression` for unpromoted bounded expressions. Reject
  uncertain source boundaries rather than guessing a destination.
* The existing explicit schema-2 opt-in is required. Source visibility,
  configuration, and source-view schema are unchanged; browsing remains disabled
  by default. GNAT supplies independent qualification evidence, not an installed
  runtime dependency.

Measured on disposable MEL Bridge revision
`e108396b95d3d8515618fd34087cb31632f47a70`; these results are specific to that
input, not a coverage guarantee for other Ada projects:

| Metric | v0.1.8 | v0.1.9 feature candidate |
| --- | ---: | ---: |
| Public callables | 1,108 | 1,108 |
| Verified direct destinations | 403 | 994 |
| Verified overload destinations | 83 | 246 |
| Intentional omissions | 705 | 114 |

See [release qualification](docs/release-0.1.9-qualification.md).

## 0.1.8 — published 2026-11-22 (GNATDOC-REL-018 preparation history)

* Highlight Ada keywords, comments, strings, character literals, numbers,
  attributes, and operators in static source pages using the existing light and
  dark GNATdoc palette. Preserve exact decoded text and line anchors without JavaScript.
* Browse complete selected `.ads` specifications and explicitly authorized
  complete `.adb` bodies. Follow package links and verified, bidirectional
  operation links to distinct overloads. Unsupported or ambiguous destinations
  are omitted; matching is conservative lexical reconciliation, not compiler semantics.
* Source browsing stays off by default. Schema 1 can expose private sections in
  `.ads` files. Schema 2 also exposes private helpers and implementation details
  in authorized `.adb` files. Review the complete files before opting in.
* Preserve the released source-disabled publication and frozen merged feature
  behavior; see [release qualification](docs/release-0.1.8-qualification.md).

## 0.1.7 — published 2026-11-18 (GNATDOC-REL-017 preparation history)

* Include GNATDOC-SOURCE-001 optional Ada source browsing, disabled by default.
  Public package/type/subtype/function/procedure “View source” links target exact
  original declaration lines; overloads have distinct verified destinations.
* Generate complete offline static `.ads` pages with line anchors and copyable
  original text. Verify exact source/native identities, ownership and hashes.
  Enabling this option deliberately publishes complete selected specifications,
  **including private sections**. `.adb` implementation-body browsing is deferred.
* Preserve v0.1.6 search (including all 348 recovered declarations), navigation,
  resize, guides, source blocks, highlighting, type/external links and security.
  Source-view-disabled compatibility permits only release-version metadata.
* Preserve Python 3.11/3.12/3.13, GNATdoc 26.0.0, optional dependency pins,
  dependency-free core, `py3-none-any` portability and Apache-2.0.
* MEL Bridge adoption requires a subsequent separately qualified consumer change.
  Candidate artifacts are evidence, not permission to publish. Provenance retains
  `publication_authorized: false`; after merge, final official assets must be
  freshly built and qualified against approved merged-main source. Publication
  requires separate explicit maintainer authorization.

## 0.1.6 — published 2026-11-15 (GNATDOC-037 preparation history)

### GNATDOC-036 — source-backed authored HTML

* Add opt-in schema-3 `executable-ada-catalog-v1` authored-HTML source blocks:
  complete owned Ada listings, declarative case observations, public symbol
  catalog and conservative example-use associations. Only three exact token
  forms are supported; no template engine or consumer code execution is added.
* Validate generated details/source/catalog annotations by exact source/native
  reconstruction, without widening schema-2 HTML permissions. Record opt-in input
  identity and portal output hashes in presentation metadata.
* Qualify the exact MEL-GNATDOC-015-002 seven-guide source/native epoch against
  independent production reconstruction; retain older consumer fixtures unchanged.
  See `docs/source-backed-blocks.md`. This is not a release or consumer adoption.

### GNATDOC-SEARCH-002 — scope-safe complete search

* Classify direct public Ada declarations by source scope instead of rejecting
  whole packages containing package instances, nested packages, generics,
  protected objects or tasks. Preserve private boundaries and source/native
  destination verification; unsupported/ambiguous scopes still fail closed.
* Add complete pinned MEL inventory/reproducibility qualification and Chromium
  navigation for all 348 recovered declarations, with adversarial private,
  nested, generic-formal and forged-output negative controls.
* No release artifacts or consumer installations are changed. A separate
  immutable release follows independent review and merge.

### Release integrity

* Compare against the independently verified official v0.1.5 wheel. Unaffected
  profiles permit only release-version metadata; search-enabled profiles permit
  only newly eligible source/native declarations and necessary index, shell and
  manifest updates. Retain the independent nine-output schema-3 portal oracle.
* Preserve Python 3.11+, Apache-2.0, zero mandatory runtime dependencies and exact
  optional guide pins. Candidate provenance keeps `publication_authorized: false`.
* No tag, publication, deployment or consumer adoption is authorized. Final public
  assets must be rebuilt and requalified from approved merged-main source.

## 0.1.5 — published 2026-11-01 (GNATDOC-035 preparation history)

- Include merged GNATDOC-031/032 research controls and GNATDOC-033 compiler-backed
  static overload mappings. Authenticate selected declarations against GNAT ALI,
  Libadalang, public source profiles and native GNATdoc anchors; fail closed on
  stale, mutated or unsupported evidence. No new mandatory runtime dependencies.

- Support compiler-verified complete units in mixed `source-text` guides, with
  authoritative build-project coverage and unchanged lexical fragment handling.
- Pass the existing authoritative landing source through the same verified
  resolver, preserving the exact final-LF-only display rule and call offsets.
- Qualify the pinned Core homepage's four static API calls without rewriting
  its five guides/38 Ada fences; retain lexical type links, strict browser
  comparisons, compiler-free installed execution and dependency-free core.
- Preserve official v0.1.4 publication bytes when verified mappings are disabled,
  except the version-bound presentation metadata, including existing highlighting,
  search, navigation, guides and themes. Keep earlier release comparators intact.
- Mapping generation remains a source-checkout operation requiring the documented
  private GNAT 16.1.0 / GPRbuild 26 / Libadalang 26 build environment and GNATdoc 26
  native evidence. It is not a standalone wheel entry point. Installed publishing
  consumes authenticated mappings without GNAT or Libadalang.
- Incomplete fragments retain conservative lexical behavior. Generic, renaming,
  dispatching, implicit/inherited/local declarations, operators, unsupported ALI
  forms, non-ASCII/tab/CRLF columns and automatic fragment compilation remain
  unsupported. No consumer migration or publication is included.
- Candidate provenance retains `publication_authorized = false`; final public
  assets must be rebuilt and qualified from the approved exact merged-main source.

## 0.1.4 — published 2026-10-31 (GNATDOC-028 preparation history)

- Add opt-in static authored Ada fence and exact-source landing-example lexical
  highlighting, reusing the existing lexer and leaving native declaration behavior
  and all feature-off output unchanged.
- Add conservative public source/native-profile verified type and unique-callable
  example links, with shadowing/visibility guards and no arbitrary overload choice.
- Add strict Boolean guide options, scoped bundled CSS, exact landing-pre identity
  checks, mutation tests, official-wheel byte comparison and Chromium qualification.
- Include merged GNATDOC-027 without widening its lexical/overload scope.
- Advance CLI, module, distribution, archive audits and presentation metadata to
  0.1.4. Feature-off official v0.1.3 comparisons permit only the manifest version;
  preserve the historical v0.1.2-to-v0.1.3 comparator and acceptance tests.
- Distinguish the 1,462-record historical Core fixture from the 1,487-record
  current qualified Core consumer. No historical inventory is inflated.
- Candidate provenance uses `publication_authorized = false`. Final public assets
  require regeneration and qualification against the approved merged-main source.

## 0.1.3 — published baseline (GNATDOC-024 preparation history below)

- Add version-one opt-in offline documentation search over public, reconciled
  package/type/subtype/operation identities, source signatures/descriptions,
  distinct overloads, and approved published developer guide text.
- Share one search implementation across all three unchanged legacy routers;
  preserve canonical native declaration and authorized symbol routing.
- Validate the cache digest and separate destination allowlist at runtime;
  reconstruct all search output from approved inputs during verification.
- Add keyboard-accessible, bounded results and search-only mobile sizing with
  existing Core custom-theme compatibility. Label legacy filtering accurately.
- Retain the released-wheel failing reproduction, full actual Core fixture,
  Python mutation tests, Chromium qualification and hosted browser evidence.
- No published v0.1.2 asset, consumer configuration, tag or deployment changes.
- Without `[search]`, preserve the legacy navigation-link filter and all three
  native routers byte-for-byte. The intentional label change from "Search
  documentation" to "Filter navigation links" changes the API index HTML and
  its presentation-manifest hash; the manifest version also becomes `0.1.3`.
- Full search requires explicit `[search]` schema version 1, documentation mode,
  enabled navigation, static HTTP(S), JavaScript and SHA-256 Web Crypto (HTTPS
  or localhost). No remote search service, CDN or runtime dependency is needed.
  Native navigation remains usable without JavaScript or if index checks fail.
- Exclude private/internal and unsupported nested declarations, constants,
  quoted operators, unanchored instantiated members, arbitrary repository files
  and external dependency APIs. Source/native reconstruction and a separate
  browser destination allowlist authorize results, not a rehashed cache.
- Consumers must regenerate from pristine GNATdoc HTML 26.0.0 and independently
  qualify adoption; v0.1.2 manifests are not accepted as v0.1.3 manifests. Preserve
  Python 3.11–3.13, Apache-2.0, dependency-free core and exact optional guide pins.
- Preparation builds are not public release assets. Regenerate and audit final
  assets from the eventual approved merged-main commit; no publication authorized.

## 0.1.2 — release candidate (GNATDOC-020; not published)

- Include the reviewed GNATDOC-017 custom-theme, GNATDOC-018 stable external
  bookmark and GNATDOC-019 default-router restoration features described below.
  Themes and external stable bookmarks remain explicit hash-bound opt-ins;
  direct-fragment external links remain available, including without JavaScript.
- Default-router JavaScript intentionally changes relative to official v0.1.1,
  together with its presentation-manifest asset hash. Other profiles retain
  their output bytes except for `enhancer_version`. Against merged GNATDOC-019,
  only that version field may change in any profile.
- Synchronize active metadata, CLI, archive audits and manifest expectations to
  0.1.2. Retain the complete 653-test predecessor suite and add release controls,
  including previous-version rejection and wheel RECORD hash/size verification.
- Regenerate enhanced sites from pristine GNATdoc 26.0.0 native input; do not
  silently reuse v0.1.1 manifests. Stable links without publisher JavaScript
  provide native navigation, not guaranteed automatic declaration selection.
- Preserve Python 3.11–3.13, Apache-2.0, dependency-free core, optional renderer
  pins and all reviewed runtime bytes. No consumer migration or Pages approval,
  tag, GitHub release, PyPI upload or Alire submission is authorized.

## Historical merged development notes

## Unreleased — GNATDOC-019 (version remains 0.1.1)

- Restore default-router approved declaration visibility after matching iframe
  load/hash completion, already-loaded URL navigation, Back/Forward and `pageshow`.
  Use bounded animation-frame callbacks, rechecking current selection generation,
  pending navigation, exact document URL and complete document readiness.
- Preserve default URL/query/outer-fragment and History API semantics. Package-only
  selections do not scroll; unrelated user scroll does not trigger restoration.
  Stable-symbol and incoming-instance runtime assets remain byte-identical.
- Add negative-first authentic Chromium evidence and deterministic event-double
  regressions, including superseded callbacks and same-URL persisted scroll.
  Default publication JavaScript and its manifest hash change; consumers need
  independent requalification. Official v0.1.1 release assets remain unchanged.

## Unreleased — GNATDOC-018R1 (version remains 0.1.1)

- Add explicit hash-bound per-type external stable bookmarks for the independently
  qualified Core-v1 router. Emit canonical source-spelled package-plus-symbol
  URLs directly; retain ordinary external URL/query restrictions and default bytes.
- Reconstruct public source/native identities, the complete publisher symbol
  index, router identity and deployment/artifact evidence offline. Require `_top`;
  reject changed evidence, wrong-valid destinations and rehashed output mutations.
- Preserve direct-fragment JavaScript-disabled selection and document stable
  routing's native-navigation-only fallback without JavaScript. No publisher or
  consumer migration, release, tag, or runtime dependency change is authorized.

## Unreleased — GNATDOC-017 (version remains 0.1.1)

- Add paired opt-in `presentation.theme_css_source` / `theme_css_sha256` for
  exact, independently approved consumer CSS bytes at the existing theme path.
  Keep default assets, HTML, navigation and presentation manifest bytes unchanged.
- Verify source/hash/configuration identity during enhancement and independent
  reconstruction; reject symlinks, traversal, unsafe CSS resources/execution,
  unsupported encoding and changed output. Strengthen the shared CSS rejection
  policy for string-form resource functions without rewriting approved bytes.
- Add focused mutation/compatibility regressions and a pinned Core presentation
  pilot. Existing authored/summary functionality is reused, not reimplemented.
  This development work does not publish a release or approve consumer deployment.

## 0.1.1 — planned maintenance release (GNATDOC-015; not yet published)

- Add opt-in `[presentation].external_type_target = "_top"` for already
  source-verified external type links. Omitted configuration preserves v0.1.0
  navigation and output exactly except for version-bound presentation metadata;
  local, generic-instance, guide and native navigation is unchanged.
- Extend strict canonical snippet reconstruction and adversarial publication
  tests; qualify exact top-level browser navigation against Imgproc PR #81's
  independent 586-occurrence / 14-type evidence without changing that consumer.
- Keep strict source/config-derived link reconstruction, external-host authorization
  and source/native declaration identity restrictions. No default script or asset
  changes, new dependency or Python-version requirement.
- Include the independently reviewed GNATDOC-014 browser/security qualification.
  Imgproc's migration motivates top-level navigation; its Core policy approval,
  authored-site parity, full production browser/security checks and Pages deployment
  remain separate consumer requirements. PR #81 is not modified or approved here.
- Synchronize active version authorities to 0.1.1 and prepare independent archive,
  installed-package, compatibility and browser requalification. Publication requires
  a later independently authorized task; the published v0.1.0 tag/assets stay intact.

## 0.1.0 — release candidate (GNATDOC-012R2; not yet published)

- Consolidate merged GNATDOC-001–011: fail-closed source/native qualification,
  navigation, highlighting, conservative local/external type links, 25 optional
  generic summaries, authored guides/portals, subtype/current-package links,
  page metadata and native-symbol bookmarks.
- Include R1's separately authorized 242 incoming instance references and R2's
  incoming-router canonical query reconstruction.
- Incorporate independently reviewed GNATDOC-011R3: clear inherited query keys
  and unsupported outer fragments before reconstructing canonical symbol-only
  navigation. Preserve default and incoming-instance router bytes and all 18 R3
  regressions. R2 intentionally did not fix the symbol-only defect.
- Supersede the original 543-test release qualification with a distinct corrective
  campaign retaining all 561 tests plus three independently justified malformed
  wheel controls (564 total). Reject Unix symlink/device/FIFO/socket members in
  wheel archives; preserve all historical evidence and identities.
- Synchronize module, distribution and CLI versions; adopt SPDX Apache-2.0
  metadata with LICENSE; preserve Python >=3.11, optional guide pins and the
  dependency-free core.
- Independently qualify wheel and extracted-sdist rebuilt wheel; keep complete
  test inputs without bundling large historical evidence.
- Document consumer boundaries, upgrades, release stop conditions and the later
  GNATDOC-013 procedure. No tagging, publication or consumer adoption.

## Historical pre-release entries

## Unreleased — GNATDOC-009B

- Link exact two-identifier current-package public type/subtype marks with
  source-owned native destinations and conservative actual-short-prefix
  shadowing checks. No external fallback or arbitrary short-owner inference.
  Add authentic nine-occurrence MEL regressions and independent qualification.

## Unreleased — GNATDOC-010

- Source-verified document metadata: every generated API page gets `lang="en"`,
  an explicit head, a UTF-8 charset and a title from its verified package (or
  `API Reference`) and the project name; Markdown guides get their site-map
  label as title, which must equal the H1. Author pages must carry their own
  metadata. See `docs/html-page-metadata.md`.
- Reconciled with GNATDOC-009A ordinary subtype-base links (merged `main`
  `426f388`); the combined behavior is requalified on every real consumer,
  including the current Geometry `Contour` → Core `OpenCV.Point_Array` link.

## 0.1.0.dev0 — bootstrap

- Packaging, CLI, offline enhancement and verification, source inventories, presentation assets.
- Four sample project profiles and offline regression fixtures.
- No compatibility or distribution release claimed.
