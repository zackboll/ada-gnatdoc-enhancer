# Consumer migration and toolkit upgrades

1. Qualify the installed release against **real** GNATdoc 26.0.0 output, not only the four
   synthetic fixtures. Save pristine API pages and compare all original native
   source signatures and anchors to independent snapshots.
2. Adopt Imgproc and Geometry first: convert their operation category manifests
   to the shared TOML, preserving their 0-warning/0-gap ratchets, native Core
   dependency pins and compiled guide examples. Verify external links, overloads
   and cross-package geometry references against true native declaration anchors.
3. Adopt Core, preserving 25 generic Vector/Matrix instance summaries, real
   template/member targets and the existing large package browser.
4. Adopt MEL only after the approved source-integrity policy authorizes new
   tooling. Retain 29 packages, trailing comments, the exact unrendered Health
   metadata renaming and all 1,238 source/1,237 native section identities.
5. Verify browser navigation, keyboard focus, 390px/desktop, light/dark,
   JavaScript disabled, Back/Forward and direct bookmarks in a real browser.

No consumer migrations, source-policy changes, deployment or publication are
performed by release preparation. Shared-package release is not consumer approval.
See [release compatibility](release-compatibility.md).

## Upgrade from official 0.1.11 to 0.1.12

No configuration migration is required. v0.1.11 configurations, schema-1
generic qualification records, native pins and supplemental pins remain valid.
Regenerate from pristine GNATdoc 26.0.0 output: `verify` rejects a carried-over
0.1.11 presentation manifest. Verify that the distribution, module, CLI and
manifest all report `0.1.12`.

For every input v0.1.11 published, only the version field changes. No
destination is lost, moved or reassigned.

**Fixed matrices are opt-in.** To qualify Float32 or Float64 matrices, set the
generic qualification record's `schema_version` to 2 and give every matrix entry
a `mat_conversion`: the separate copy package, or `null` if there is none. Update
the record's pinned SHA-256. See
[fixed-matrix qualification](fixed-matrix-qualification.md). Schema 2 also
links types imported by consecutive `with` clauses; schema 1 does not.
Formal-package generics remain unsupported.

## Upgrade from official 0.1.10 to 0.1.11

No configuration migration is required. v0.1.10 configurations, schema-1 and
schema-2 native pins, and optional supplemental pins remain valid; source
browsing stays off without `[source_view]`. Regenerate from pristine GNATdoc
26.0.0 output: `verify` rejects a carried-over 0.1.10 presentation manifest.
Verify that the distribution, module, CLI and manifest all report `0.1.11`.

For every input v0.1.10 published correctly, in every browsing mode, only the
version field changes. No destination is lost, moved or reassigned, and
package-body links are unchanged. Two kinds of input change:

* **Qualified character literals.** A specification such as
  `procedure Put (Value : Character := Character'('A'));` made v0.1.10 publish
  its package without the following declarations. v0.1.11 publishes them with
  source links, search records and, under schema 2, implementation links or
  explicit omissions. A package whose declarations cannot be inventoried, or
  whose GNATdoc entity list documents a declaration the source lacks, is now
  **rejected** instead of published incompletely. Fix the source or report the
  construct; do not suppress the error.
* **Public nested generic packages.** v0.1.10 rejected a site with GNATdoc
  pages for public generic packages nested in a library package
  (`unrecognized or duplicated native package`). v0.1.11 publishes supported
  forms. If `sources.expected_packages` is set, add the qualified nested names.
  For operation navigation, categorize each nested package separately. Nested
  packages share their library specification's single source page and pin
  entry; review a regenerated schema-1 or schema-2 pin before publication.
  Nested generic callables get no implementation link.

Requalify source-enabled consumers. See the
[v0.1.11 record](release-0.1.11-qualification.md).

## Historical upgrade from official 0.1.9 to 0.1.10

No configuration migration is required: v0.1.9 configurations, schema-1 and
schema-2 native pins and optional supplemental pins remain valid, and source
browsing stays off without `[source_view]`. Regenerate from pristine GNATdoc
26.0.0 output; `verify` rejects a carried-over 0.1.9 presentation manifest.
Verify distribution, module, CLI and manifest identity `0.1.10`.

For retained profiles with browsing disabled, previously accepted inputs change
only in the version field. Schema 1 and 2 add static, verified **Back to API
documentation** links to standalone source pages. Schema 2 may also gain compiler-verifiable implementation
destinations (BODY-004A to BODY-005) with their reciprocal rows, counts and
hashes; every previously qualified link is preserved. Schema 1 and schema 2
keep their authorization boundaries: schema 2 still publishes only explicitly
pinned complete bodies, and supplemental evidence still feeds only the
aliased-formal rule and never publishes or indexes a private unit. Sources
with overriding indicators, `is abstract`/`is null` completions, commented
abbreviated enumerations or renamings of another package's subprogram, which
v0.1.9 rejected, now publish. Such a renaming gets no target or body link. To use identifiers
such as `Parallel` in a supported configuration, set the actual
[GNAT language mode](language-modes-publication-003.md). Requalify source-enabled
consumers; see the [v0.1.10 record](release-0.1.10-qualification.md).

## Historical upgrade from official 0.1.8 to 0.1.9

Regenerate from pristine GNATdoc 26.0.0 output; never carry over the old
version-bound presentation manifest. Verify distribution, module, CLI, and
manifest identity `0.1.9`. With browsing disabled or schema 1, only the version
field may change. Existing schema-2 sites may gain independently verified
expression-function destinations and reciprocal links, without changing source
visibility or the schema-2 pin format. Do not enable browsing during an upgrade
unless publication of the complete selected files was explicitly reviewed.

## Historical upgrade from 0.1.7 to 0.1.8

Regenerate from pristine GNATdoc 26.0.0 output and verify that the distribution,
module, CLI, and regenerated presentation manifest identities all equal `0.1.8`.
With browsing off, compare to official v0.1.7 and permit only the version field.
Schema 1 adds static highlighting but must preserve source text and destinations.
Do not enable schema 2 by default or reuse schema-1 evidence to authorize bodies:
publish complete `.adb` files only after an explicit consumer review and a new
source-owned pin. See [source visibility and migration](source-view.md).

## Historical upgrade from 0.1.6 to 0.1.7

Require package, module, CLI, installed distribution and regenerated presentation
manifest versions to agree on `0.1.7`. Regenerate from pristine GNATdoc 26.0.0
inputs; source-view-disabled output must match official v0.1.6 except the exact
release field. Retain every search, resize, guide, source-block and link contract.

Source browsing is default-off. Before enabling it, explicitly authorize publication
of complete selected `.ads` specifications, including private sections. Pin exact
source/native ownership and hashes and qualify source lines, overloads and browser
behavior. Official v0.1.7 does not support `.adb` body browsing. MEL Bridge adoption
requires a subsequent separately qualified consumer change; this preparation
does not authorize adoption or publication. See [source view](source-view.md).

## Historical upgrade from 0.1.5 to the 0.1.6 candidate

Use a fresh isolated environment and the audited non-editable candidate wheel or
independently rebuilt-sdist wheel. Require project, module, installed distribution,
CLI and regenerated presentation manifest versions to agree on `0.1.6`. Candidate
qualification is not publication authority; after maintainer merge, final public
assets must be generated and qualified from exact approved merged main.

Regenerate from pristine GNATdoc 26.0.0 native output, retaining the old environment
and publication for rollback. Compare every publication file to official
v0.1.5. Unaffected profiles permit only the exact version field. Affected search
profiles additionally permit source/native-supported new declarations and the
necessary index, shell and manifest updates; preserve every existing record.
Schema-3 source blocks remain opt-in with an independent nine-output portal oracle.
Existing lexical examples, guides, custom themes and navigation must not drift. Keep optional `markdown-it-py==3.0.0` and `mdurl==0.1.2` pins unchanged.

Compiler-backed mappings are opt-in and source/native/hash bound. Generate them
from the documented source checkout/private GNAT 16.1.0, GPRbuild 26, Libadalang 26
and GNATdoc 26 environment; the installed enhancer consumes mappings without that
toolchain. The generator is not a standalone wheel entry point. Incomplete
fragments and existing unsupported forms remain conservative. The separate next
Core adoption may enable mapping support without rewriting its original five
guides. This preparation modifies no consumer configuration or repository.

## Historical upgrade from 0.1.1 to the 0.1.2 candidate

Use a fresh isolated environment and the non-editable candidate wheel or a wheel
rebuilt from its independently audited sdist. Require project, module, installed
distribution, CLI and generated manifest versions to agree on `0.1.2`.

Regenerate from **pristine native GNATdoc 26.0.0 input**. Previously enhanced
v0.1.1 sites and their version-bound presentation manifests cannot be silently
reused. Keep the old environment and publication for rollback. Relative to
official v0.1.1, default navigation intentionally changes its JavaScript and
manifest runtime hash as well as `enhancer_version`; symbol, incoming-instance
and navigation-disabled profiles change only the version field. Relative to
merged GNATDOC-019 development source, only that field may differ in any profile.

Custom themes require paired source-root-relative `theme_css_source` and exact
`theme_css_sha256`, with the existing CSS/resource restrictions. Omission keeps
the bundled theme. Stable external bookmarks require explicit hash-bound
`[external_symbol_bookmarks]`, source/native/publisher approval and `_top`.
Direct-fragment mappings remain authority and remain available. Stable URLs use
canonical package-plus-symbol queries; without publisher JavaScript, automatic
declaration selection is not guaranteed. No network is used by ordinary enhancement
or verification. Do not relax the Core-v1 router fingerprint to accept HTTP success.

Requalify native declarations, guides, compiled examples, source integrity,
warning/coverage ratchets, custom styles and real browser/history behavior in a
separately reviewed consumer change. Toolkit installation is not production or
Pages approval. Synthetic `pageshow` checks are not BFCache certification.

## Historical upgrade from 0.1.0 to 0.1.1

Install the independently reviewed non-editable 0.1.1 wheel or rebuilt sdist wheel
in a new environment. Require module, distribution, CLI and regenerated manifest
versions to equal `0.1.1`. Regenerate from equivalent pristine native input; old
version-bound presentation manifests are intentionally rejected. With the new
option omitted, only the manifest version may differ from the official v0.1.0
output. Keep the old installation/site for rollback.

To opt in, add `external_type_target = "_top"` under `[presentation]`. Only
already source-verified, host-authorized external type links receive the target;
local and generic-instance links do not. No script or asset migration is needed.
Imgproc must separately approve Core policy, authored-site parity, its full
production browser/security campaign and Pages deployment in its own PR #81.
Toolkit preparation neither modifies that PR nor authorizes publication.

## Historical upgrade from 0.1.0.dev0 to 0.1.0

Install the reviewed non-editable wheel in a fresh environment; verify module,
distribution and CLI versions all read `0.1.0`. Keep the old environment and
published site for rollback. Regenerate pristine native output using the same
consumer-owned compiler/GNATdoc pipeline, then enhance a disposable copy. Do not
reuse the old presentation manifest: `enhancer_version` is version-bound and
release verification rejects development manifests.

Compare every native signature/destination, guide, warning, coverage,
source-integrity and deployment baseline independently. From corrected R3
development source, presentation bytes change only in the manifest version field.
From pre-R3 source, symbol-only output also changes its router and dependent
manifest: R3 clears inherited query parameters and unsupported outer fragments
before reconstructing canonical state. R2 intentionally left that defect unfixed.
Default and incoming-instance router bytes remain unchanged. Review optional symbol/instance
configuration separately with pinned source/native evidence. Adopt only through
the consumer's own reviewed PR and rollback policy.

GNATDOC-006 demonstrates the 25 Core summaries using an explicit trusted
qualification record, separate from native declarations and dependency anchors.
Existing configurations remain unchanged; adopting consumers must independently
review and opt in to that source/native record rather than copying output metadata.
See `/home/zboll/git/ada-gnatdoc-enhancer/docs/generic-instance-summaries.md`.

GNATDOC-007 adds opt-in source-backed authored compatibility without replacing
consumer workflows. Adoption must approve the authoritative input contract,
preserve original compiled-example and source-integrity gates, and separately
qualify deployment. See
`/home/zboll/git/ada-gnatdoc-enhancer/docs/authored-guides-portal-compatibility.md`.

GNATDOC-010 adds document titles, language and charset to generated pages and
requires them on author pages. Every API page and Markdown guide hash changes;
the presentation manifest schema does not. Adopting consumers must update their
pinned revision and recorded evidence in their own reviewed change. See
`/home/zboll/git/ada-gnatdoc-enhancer/docs/html-page-metadata.md`.
