# Consumer compatibility and adoption boundary

## Official v0.1.11 → v0.1.12

Two authorities: the official v0.1.11 wheel (`ebe60b3e…1f1b`) and frozen merged
main `4877922c7844c0b5d39b313f58838bc0aa1b4bbd` (PR #66). The candidate's
runtime tree differs from frozen main only in its two version lines
(`release_0112_authorities.check_runtime`).

* **Frozen main:** every input is version-only.
* **Official v0.1.11, every input it publishes:** version-only, including
  schema-1 generic instances.
* **Official v0.1.11, schema-2 fixed matrices:** v0.1.11 rejects the record.
  Against its publication without the record, `compare_matrices` permits only
  the instance summaries, the type links GNAT resolves, the instance metadata
  and router, and the counts and hashes these determine.

See the [v0.1.12 record](release-0.1.12-qualification.md).

## Historical official v0.1.10 → v0.1.11

Two authorities: the independently downloaded official v0.1.10 wheel
(`a330ad5f…c553`) and frozen feature-complete main
`f203d5d62efe9a7e1b52b68b605676a3bd9f4953` (PRs #55 and #57). The candidate's
runtime tree differs from frozen main only in its two version lines
(`release_0111_authorities.check_runtime`).

* **Frozen main:** every input, in every browsing mode, is version-only
  (`compare_release_0110_0111.compare`). This includes the newly supported
  character-literal and nested-package inputs and pinned OpenCL Ada.
* **Official v0.1.10, retained inputs:** version-only in every mode. Official
  v0.1.10 already publishes the source returns, so nothing is projected.
* **Official v0.1.10, qualified character literals:** v0.1.10 accepted these
  inputs but published them incompletely. `compare_new_inputs` requires the
  same file inventory, native page text and anchors, source text, assets and
  manifest fields. Every v0.1.10 destination, source link and search record
  must be kept. Each added destination and search record must be in GNAT's
  committed inventory (`tests/character-literal-fixtures/gnat-inventory.json`),
  point to v0.1.10's own native section of that declaration and match its
  source. Every other changed byte must follow from those additions.
* **Official v0.1.10, nested generic packages:** v0.1.10 rejects them. The
  qualification reproduces that rejection with the official wheel and its own
  pin script; the native bytes stay unchanged and no pin is written.

See the [v0.1.11 record](release-0.1.11-qualification.md).

## Historical official v0.1.9 → v0.1.10

Two authorities: the independently downloaded official v0.1.9 wheel and frozen
feature-complete main `ece4ffc4b4739a7dd8d4d484b56878c8c06690c6` (including
PUBLICATION-004, #54). The R1 frozen main
`36528746b2d27d9e1b901522dbfd0863b5212f27` is replayed as an independent
historical authority for the retained disabled profiles. With browsing
disabled, every retained profile must match both except the exact serialized
`enhancer_version` (`compare_release_019_0110.py`). With browsing enabled,
the official comparison also projects exactly one verified return link per
source page and recomputes only the hashes it changes.
Schema-2 differences from official v0.1.9 are limited to independently
compiler-verified BODY-004A–BODY-005 destinations, their native and
reciprocal links, omission transitions, counts and hashes, and the optional
supplemental-evidence identity. Against frozen main every mode is
version-only. Inputs containing declaration markers, commented abbreviated
enumerations or renamings of another package's subprogram were rejected by
v0.1.9 and now publish; such a renaming gets no target or body link. The separately qualified
language-mode setting also enables supported GNAT identifiers such as `Parallel`;
it does not enable Ada parallel loops or blocks. See the
[v0.1.10 record](release-0.1.10-qualification.md).

## Historical official v0.1.8 → v0.1.9

With browsing disabled or schema 1, only the exact serialized `enhancer_version`
may change. With schema 2, the only additional differences are independently
qualified expression links, reciprocal operation rows, the corresponding
omission-to-destination transitions, and affected output hashes and counts.
No ordinary link, unrelated omission reason, source page or other output may
be lost or altered. Against frozen feature-complete main, **all three modes**
are version-only. See [the two authorities and replay](release-0.1.9-qualification.md).

## Historical v0.1.7 → v0.1.8 (GNATDOC-REL-018)

The independently downloaded official v0.1.7 wheel is the authority for
released behavior. With browsing off, every publication file must match except
the exact serialized `enhancer_version`. With schema 1, only static token spans,
the pinned source stylesheet and their corresponding hashes may additionally
differ. Exact decoded text, line anchors, native declarations and inventory
ordering are unchanged. Official v0.1.7 is **not** a schema-2 baseline.

The separate frozen feature-complete merged-main baseline is
`502bcae9c0194642394347ba7347c28c0af4b90a` (tree
`d950ad3b8413ad3a99975a308eaec06368303d0d`). When comparing against it, require
version-only differences with browsing off, schema 1 or schema 2. A rehashed
output manifest cannot authorize modified content or a new body. Reconstruct and
verify each engine's results from the same retained source/native inputs before
comparison. See the [qualification record](release-0.1.8-qualification.md).

No consumer adoption is implied. Source browsing stays off unless the consumer
explicitly enables it and reviews complete selected files, including private
sections and authorized implementation details. Matching remains conservative
and lexical, not compiler-semantic resolution.

## Historical v0.1.6 → v0.1.7 (GNATDOC-REL-017; subsequently published)

Acquire the official v0.1.6 wheel independently; SHA-256 is
`adfec71188a868e3fb70a6da71a124c937f9e63e26a2f2e31af45364f49ffb27`.
`scripts/qualify_release_016_017.py` reconstructs identical retained inputs.
`scripts/compare_release_016_017.py` permits only the exact serialized
`enhancer_version` change. No file, search record, asset, router, source block,
guide, formatting or resealed-output exception is allowed with source view off.
The independent MEL regression retains 1,143 old records and all 348 recovered
declarations. Source browsing is tested only in v0.1.7 against independent
source/native reconstruction, never enabled in the unsupported predecessor.
Full selected `.ads` files, including private sections, become public when enabled;
`.adb` bodies are excluded. See [qualification](release-0.1.7-qualification.md).
MEL Bridge adoption is a separate, subsequently qualified consumer change.

## Historical v0.1.5 → v0.1.6 (GNATDOC-037; subsequently published)

Use the actual official v0.1.5 wheel, independently checked against SHA-256
`d712d330f213fc1909a66c47bc2c7e5e15d5ec687222bea3c4922f5243db4247`.
`scripts/qualify_release_015_016.py` reconstructs both releases on identical
inputs. `scripts/compare_release_015_016.py` rejects every unexplained file,
byte, ordering or manifest-format change, including resealed output mutations.

Unaffected profiles require complete byte parity except the exact serialized
`enhancer_version`. Search-enabled affected profiles additionally allow only
new source/native-supported symbol/operation records, necessary search-shell
allowlist/count/hash changes, and the two dependent output-manifest hashes.
Candidate verification reconstructs outputs; output-side hashes do not grant
source authority. Existing records must remain unchanged and in the same order.
The pinned MEL reproduction retains all 1,143 old records and exactly the 348
independently recovered destinations. Counts describe those pinned inputs, not
a new production declaration-count gate. Current Core's independently qualified
1,487 records remain separate from the historical Core fixture.

Schema-3 is new and opt-in. v0.1.5 need not understand it: retain the independent
nine-output MEL portal byte oracle and all source-block/security regressions.
See [qualification and pending gates](release-0.1.6-qualification.md).
No consumer adoption, tag or publication is authorized.

## Historical v0.1.4 → v0.1.5 (GNATDOC-035; subsequently published)

Use independently retrieved official v0.1.4 assets, not a predecessor PR build.
With verified examples disabled, complete file inventories and bytes must match,
except the exact `enhancer_version` field in `api/presentation.json`. This includes
existing opt-in highlighting/API links, search, every supported navigation profile,
guides, native destinations, custom themes and search-index bytes. The new
`scripts/compare_release_014_015.py` rejects every other difference, including
rehashes and manifest formatting. Older comparators and tests remain unchanged.

With authenticated mappings enabled, only compiler-backed call-token hyperlinks
and necessary presentation metadata may change. Core selects Mat Create at 1130,
Mat Clone at 1242 (not UMat), Rows at 3661 and Columns at 3669, preserving both
lexical Mat links. All five original guides / 38 Ada fences stay unchanged.
Complete units in mixed guides can gain authenticated links; incomplete fragments
keep conservative lexical behavior. See [compiler requirements and exclusions](
compiler-verified-examples.md) and [mixed-guide controls](mixed-verified-examples.md).

The generator requires a documented source checkout/private build toolchain;
the installed enhancer consumes mappings without importing GNAT/Libadalang.
Python 3.11–3.13, zero mandatory dependencies, Apache-2.0 and optional
`markdown-it-py==3.0.0` / `mdurl==0.1.2` pins remain unchanged. Regenerate from
pristine native input: v0.1.4 manifests are not valid v0.1.5 manifests. Consumer
adoption is separate; no guide rewrite, consumer edit or deployment is authorized.
See [release evidence](evidence/gnatdoc035/README.md).

## Historical v0.1.3 → v0.1.4 (GNATDOC-028; subsequently published)

The three opt-in Ada example options default to false. Without them, complete
publication inventories and bytes must match official v0.1.3, except the exact
`enhancer_version` value in `api/presentation.json`. This includes search-enabled
Core, routers, native pages/destinations, themes, guides and search-index bytes.
Use `scripts/compare_release_013_014.py`; the older comparator below and its
historical tests remain unchanged. Reject even rehashed unclassified changes.

Opt-in adds scoped example CSS and source-preserving spans/verified links only
to authored Ada fences and the exact source-verified landing example. Native
pages, existing CSS and search records remain unchanged. Overloaded Create/Clone,
local names, unsupported object-prefix/nested-scope inference remain deliberately
unlinked; this is not full Ada semantic analysis. See [Ada examples](ada-examples.md).

Historical Core retains 195 packages / 215 types-subtypes / 1,047 operations /
five guides = 1,462 records. Current qualified Core independently requires
195 / 216 / 1,071 / five = 1,487 records. Regenerate from pristine native input;
v0.1.3 manifests are not accepted as v0.1.4. No consumer adoption is authorized.
See [executed gates and limitations](evidence/gnatdoc028/README.md).

## v0.1.2 → v0.1.3 (GNATDOC-024)

v0.1.3 preparation includes merged GNATDOC-023 offline documentation search.
Existing consumers without `[search]` keep native API routing and exactly the
same three legacy JavaScript variants. No search index or search stylesheet is
published. The API index label intentionally changes from **Search documentation**
to **Filter navigation links**, so `api/index.html`, its `output_sha256` manifest
entry, and `enhancer_version` change. Navigation-disabled output changes only
the version. Reject any other unexplained bytes; this is not version-only parity.

Opt-in `[search]` schema version 1 / `mode = "documentation"` adds a deterministic
index and scoped CSS, composes search into the selected router, and updates the
shell and dependent manifest fields/hashes. Reconstruct all output from source,
native destinations and approved rendered guides; custom themes remain intact.
The complete authentic Core fixture contains 195 packages, 215 types/subtypes,
1,047 operations and five guides (1,462 searchable records).

See [search scope/security/browser requirements](documentation-search.md) and
[executed release qualification](evidence/gnatdoc024/README.md). Regenerate from
pristine GNATdoc HTML 26.0.0; old v0.1.2 manifests are rejected. Python 3.11–3.13,
Apache-2.0, dependency-free core and optional renderer pins are unchanged.
Consumer upgrade, warning/coverage/compiler/browser/deployment checks remain
separate consumer-owned work. No migration or deployment is authorized here.

## Historical v0.1.2 preparation assessment

GNATDOC-020 prepares, but does not publish, v0.1.2. The release retains the exact
merged GNATDOC-017/018/019 implementation. Against merged main `8527052b43af06a5fefd74428a07342022469ff3`,
only `api/presentation.json`'s `enhancer_version` may differ. Against the actual
official v0.1.1 distribution, default-router profiles additionally change
`api/gnatdoc-navigation.js` and its `output_sha256` entry. Symbol, incoming-instance
and navigation-disabled profiles permit only the version field. There is no
universal v0.1.1 byte-parity claim. New custom themes and stable external bookmarks
are compared with merged development source, not invented v0.1.1 capabilities.

Custom themes and stable external bookmarks remain opt-in, hash-bound and
source-verified. Direct fragments remain available. Without publisher JavaScript,
stable bookmarks do not promise automatic declaration selection. All upgrades
must start with pristine native GNATdoc 26.0.0 input; old v0.1.1 manifests are
version-bound and cannot be silently reused. Python 3.11–3.13, non-editable
wheel/sdist installs, Node as a test prerequisite and optional guide pins remain
unchanged. An installed toolkit does not authorize any consumer production or
Pages deployment. See [current executed gates](evidence/gnatdoc020/README.md).

## Historical v0.1.1 preparation assessment

The planned patch retains the v0.1.0 boundaries below and adds only opt-in
top-level external type navigation. Omission preserves output except for
version-bound manifest metadata. GNATDOC-014's Imgproc PR #81 evidence covers
329 declarations, 586 external occurrences / 14 Core types, 350 local links and
329 source-owned operation destinations; GNATDOC-015 must requalify the actual
installed candidate and rebuilt wheel. Historical coverage is 1,596/1,596;
retained evidence is not a fresh native generation or deployment.
See [fresh release-preparation results](evidence/gnatdoc015/README.md).
Core policy approval, authored-site parity, full consumer production browser and
security qualification, and Pages deployment remain separate. PR #81 is untouched.

Package release is not production-migration certification. Historical campaigns
remain immutable in `docs/evidence/gnatdoc002` through `gnatdoc011r3` and
`docs/evidence/gnatdoc012`; their
results apply to their exact pins, not arbitrary current consumer heads.
GNATDOC-012 changes no consumer repository or consumer-owned generator.

| Consumer | Previously completed qualification | Release assessment / first-adoption prerequisites |
| --- | --- | --- |
| OpenCV Core Ada | Native structural profiles, authored guides, 25 Vector/Matrix summaries; GNATDOC-011R1/R2 qualify current `26bf5e2e8151cb0545b928b72d3d87677543c1ae` and 0.5.0 `f8aef00c5366b4275ccd3d934f9c73ea5b83cd4f`: 195 packages, 215 native symbols, 242 incoming references, 102 internal summary links; 1,282/1,268 native sections and 2,745/2,701 candidate type links respectively | Recheck retained acquisition identities and both complete publications, independent source/native audits, incoming occurrence oracle and browser routing. Preserve native symbols separately from explanatory anchors. Consumer must separately approve generator replacement, three legitimate shared `OpenCV.Size` links, guide/compiler/warning/coverage/deployment gates and rollback. |
| OpenCV Imgproc Ada | Pinned API structural qualification, source-order overload navigation/history, local and pinned external Core links, authored guides and metadata campaigns | Preserve overload ordering, exact native anchors, dependency pins, zero-warning/coverage ratchets and compiled examples. Default publication parity does not certify a new consumer head or deployment. |
| OpenCV Geometry Ada | Pinned multi-package structural and browser qualification, native declaration/type links, external Core dependencies, authored guides, subtype-base/metadata reconciliation | Keep multi-package/history behavior, external native declaration ownership and current `Contour` base link; independently qualify dependency and deployment URLs. |
| OpenCV Features Ada | Historical metadata/default-output and browser evidence only; not an established shared-package production migration | Independently pin/build source and GNATdoc 26.0.0 native output, inventory packages/declarations/overloads, review config/dependency maps and guides, establish warning/coverage/source-integrity gates, run full browser and deployment qualification before first adoption. |
| AMS GRA MEL Bridge | 29 packages, 1,238 source / 1,237 native sections; narrowly qualified Health metadata renaming exception, direct renamings/Convention omissions, 1,418 local links at the original profile pin, six HTML guides/portal; later metadata/current-package link campaigns | Preserve exact source-integrity policy and known renderer exceptions; no broad omission waiver. Revalidate guides, titles, native destinations, warning/member-coverage gates and publication policy in a separate consumer PR. |

The release campaign report distinguishes newly executed tests from historical
evidence reuse, with identity verification before reuse. Retained native output
is not a fresh Ada build or GNATdoc acquisition. Full consumer/compiler/deployment
campaigns are not replaced by reduced fixtures or the four synthetic profiles.

GNATDOC-011R3 fixes the symbol-only unknown-query/reload defect by clearing
inherited query parameters and unsupported outer fragments before reconstructing
canonical navigation state. GNATDOC-011R2 intentionally fixed only the separately
opted-in incoming-instance router. Default and incoming-instance assets retain
their approved bytes; symbol-only assets use the independently reviewed R3 bytes.
The old symbol publication is not byte-identical: its router and dependent
presentation manifest change. R3 development to corrected release changes only
the manifest version field. No consumer warning, coverage, source-integrity or
publication baseline may be silently changed for adoption.