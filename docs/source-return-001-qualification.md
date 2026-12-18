# GNATDOC-SOURCE-RETURN-001 — static return to the API

## Baselines and cause

The official v0.1.9 release (GitHub release `477662975`) and the refreshed
starting `main` both omitted the link promised by `docs/source-view.md`. On
the exact CORE-DOC-SOURCE-001 snapshot, both publications have 195
specifications and 167 bodies, and neither has any API backlink. The consumer
Chromium reproduction under `/opencv_core_ada/` found no backlinks on 18
specification and 14 body visits with JavaScript disabled. Browser Back
helped only after entry from the API, not from a direct bookmark.
An independent Chromium replay also opened the `OpenCV.Core` specification
and body directly at `#L1` from each baseline with scripts disabled and
confirmed that none of the four visits offered a return link.

| Authority | Commit | Tree |
| --- | --- | --- |
| Official v0.1.9 | `39198ef71aa15b1b237c26742cd2bcf98d1ba008` | `706f983f337fbb53949f264e2bad897f836d0610` |
| Refreshed starting `main` | `7a4765c7b1e7ce72c07d7055c7d24bc0ff2aa3a7` | `511345ba616a4a814b52d32969b025787ee0c288` |
| Exact Core consumer | `b4253d4af31f0bacd6c6e2828d4657a9842cb71e` | `0b8eaacc41535a6b914c36c6d293839850d7dc29` |
| Authentic MEL consumer | `e108396b95d3d8515618fd34087cb31632f47a70` | `6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027` |

The annotated v0.1.9 tag object is
`e48e4b8f02c42ed3467663ec6c54c20ae9a56373`. All four downloaded assets matched
the GitHub release API. `sha256sum -c SHA256SUMS` verified the wheel, sdist
and provenance record; provenance contains the same source commit and tree.
The official wheel was installed separately from the working checkout. Its
Core publication matches the original consumer probe byte-for-byte.

| Official asset | SHA-256 |
| --- | --- |
| Wheel | `62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811` |
| Sdist | `d1bb5ff9772a7d8493babe14d3b9c828d951ef4c1842c5e2e5651457391535c2` |
| Release provenance | `7cce77b011ff627946106a216ad7e96a4274b5ab0c8f828958ca2ca756dfa02f` |
| `SHA256SUMS` | `4c61110d1348ef06041cdcde407bd5a1fc1d86d6ceff01536af1d1f3b2a5139c` |

The renderer previously received only the reciprocal specification/body
navigation block. The native package identity was already checked, but it
was never passed to the standalone page renderer. Neither the concurrent
language-mode campaign (#51) nor release preparation (#52) addressed the
missing return link. Neither worktree nor consumer repository was changed.

## Implementation and integrity

The source-view builder takes the native filename from the exact pinned
snapshot, after the same package identity has been reconciled across Ada
source, the native H1 and the native compilation-unit list. For a body, the
already authorized spec/body pair shares that native destination. The
renderer inserts one ordinary **Back to API documentation** anchor before
the existing correspondence controls and `<code>`. No filename-to-package
guess, new URL grammar, manifest field, source permission or script is
needed. The native H1 has no ID. Returning directly to its page is required
for arbitrary package selection without JavaScript; the existing shell's
`?package=` selection is script-driven and the shell is unchanged.

Verification reconstructs the entire HTML from independently pinned input.
Replacing, omitting, duplicating, hiding, adding a fragment to, or redirecting
the link to another valid package is rejected even when the publication hash
is resealed. Existing source and native authorization are unchanged. Old
output produced without the backlink must be regenerated from pristine input;
it is not silently rewritten or accepted as the new format.

## Qualification procedure

`scripts/qualify_source_return.py` uses an independent oracle: it checks
pristine file hashes, reads package headings and the native index, reads Ada
unit headers from pinned source bytes, and computes expected upward steps
without importing the renderer. It parses each published source page, tests
the literal static href and destination, independently reconstructs source
bytes and line anchors, and classifies complete-tree changes. Its retained
profiles cover Core, MEL and MEL Scheduling Commands with source disabled,
schema 1 (plain and highlighted), and schema 2. Existing historical exact
projection gates run unchanged on their corresponding pre-return authorities;
the new projection compares the candidate against starting `main` to isolate
the backlink delta. No historical expected value is changed.

The browser gate mounts the unmodified publication at `/` and
`/pages/repository/`, serves only packaged static bytes by interception, and
sets Chromium offline with service workers blocked. It tests direct file and
physical line bookmarks, API-to-source round trips, bodyless specs, reciprocal
spec-to-body navigation, Back/Forward, keyboard Tab/Enter, and the exact native
destination URL and H1. Desktop/light with scripts and narrow/dark without
scripts are exercised at both mount points. Requests outside the publication,
missing files, failed HTTP requests and console errors fail the gate.

## Exact Core result

Native evidence: `886c361d0ada962fee1cafa0f88d5e41ec7e54782b2ebe121c7f6135273e2f30`.
The 197 pristine native files and the reviewed staged inputs were reused from
CORE-DOC-SOURCE-001. The 362 staged sources were compared with their blobs
at the exact consumer Git revision. All 362 candidate code elements
reconstruct the original bytes and ordered line anchors. No missing or
invalid return links remain.

| Enabled Core publication | Files | Specifications | Bodies | Verified backlinks | Spec destinations | Callable body destinations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Official v0.1.9 | 573 | 195 | 167 | 0 / 362 | 1,287 | 426 |
| Starting `main` | 573 | 195 | 167 | 0 / 362 | 1,287 | 724 |
| Candidate | 573 | 195 | 167 | 362 / 362 | 1,287 | 724 |

All 426 released body URLs still denote the same file and physical line; the
additional 298 were already produced by starting `main`. All 724 candidate
destinations (680 ordinary bodies, 44 expression functions) were checked
against GNAT ALI defining-token references. This task does not change
callable matching or any omission classification relative to `main`.
The complete comparison with `main` permits exactly 362 one-anchor insertions
and the resulting 362 output hashes in `api/presentation.json`. Every other
file is byte-identical. The complete release inventory is recorded separately;
it is not mistaken for starting `main`. The three manifest SHA-256 values are
`a7a7797a6c8402ad413a8c0d0a2b42e3246e1a6a8277077b807ead525b1bccfb`,
`8db84e25793a091ec251d71782a73479d9facf6434ccba608f1699bb23207d93`, and
`dfab1ce7fb12ae767ef867daf12fce611f2c71b3fbcd082d17c7954b637fd7ef`, respectively.

Chromium 156.0.8078.4 completed all eight Core scenario groups, including
the `OpenCV.Core.Float16_Access` body and the bodyless `OpenCV.Core.Fixed_Matrices`
specification, with no failed requests or console errors. Reports and
screenshots are under `/tmp/gnatdoc-source-return-001` (the original negative
browser evidence remains under `/tmp/core-doc-source-001`).

## Authentic MEL and three-way comparison

The independent MEL case used the retained complete GNATdoc 26 input for
`e108396b`, with reviewed native pin
`5b09b96793c91165fac51e158bb9bd4e5239c208771e1164b34549f6913676dc`.
All 89 published source files were additionally compared against that Git
revision. All 46 specifications and 43 bodies preserve exact source bytes
and line anchors and have one correct backlink. Both baselines have zero
backlinks. Callable body destinations are 994 (official) and 1,105 (starting
main and candidate). Eight offline Chromium scenario groups passed, with
zero broken links or unexpected console errors.

| Enabled input | Inventory size | Files changed, official → main | Main → candidate | Official → candidate |
| --- | ---: | ---: | ---: | ---: |
| Exact Core | 573 | 109 | 363 | 399 |
| Authentic MEL | 154 | 70 | 90 | 113 |

No files were added or removed. In the candidate column versus starting
main, the only changes are the independently checked source-page insertions
and their existing manifest hashes. In the official-to-main comparison,
removing only reciprocal correspondence blocks and native body links
restored all changed HTML: 72 source pages and 36 native pages for Core;
46 source pages and 23 native pages for MEL. Other than the presentation
manifests, no other files differed. Full filename/hash maps and browser
evidence are in `core-audit.json`, `mel-audit.json`, and the associated logs
and screenshots in the evidence directory. None of the consumer trees or
official release assets was modified.

Source-disabled Core (210 files) and authentic MEL (64 files) are
byte-identical across all three engines. The independently inventoried
retained profiles likewise have no candidate delta with source view disabled:

| Retained input | Schema 1 verified (each of plain and highlighted) | Schema 2 specifications | Schema 2 bodies | Schema 2 verified |
| --- | ---: | ---: | ---: | ---: |
| Core | 195 / 195 | 195 | 1 | 196 / 196 |
| MEL | 42 / 42 | 42 | 39 | 81 / 81 |
| MEL Scheduling Commands | 46 / 46 | 46 | 40 | 86 / 86 |

All profiles preserved the complete inventories. In enabled modes, the
candidate changed one file per source page plus the presentation manifest,
and no other bytes. No invalid or missing links remained. The six enabled
highlighted profiles passed 48 offline Chromium scenario groups. Separate
Chromium runs verified the `OpenCV.Core.Float16_Vec2` generic instance and
direct `file:` navigation from both the `OpenCV.Core` spec and body with
JavaScript and network access disabled.

## Local verification and delivery gate

- All 47 source-view tests passed in both normal and optimized Python 3.13,
  including GNAT-backed controls and the new dual-schema tests. The focused
  tests also passed against the installed canonical wheel.
- The complete suite passed in all 18 distribution cells: Python 3.11,
  3.12 and 3.13, normal and optimized, from the checkout, installed wheel,
  and installed wheel rebuilt from the sdist. Each cell passed 1,008 tests,
  with GNAT and live Chromium controls enabled and zero skips.
- Python 3.11, 3.12 and 3.13 built canonical wheels and sdists. Strict Twine
  checks, archive/member checks, wheel RECORD verification, reconstruction
  from each sdist and installed CLI conformance passed. The version remains
  unchanged on this feature branch; these are not release assets.
- Independent fresh Core builds and rerunning enhancement produced identical
  files. Authentic MEL likewise passed fresh-build and repeat verification.
- Core search, synthetic Chromium, authored-source-block (308 checks),
  verified-example (8 cases), example presentation (24 browser cases and
  24 visual comparisons), capture reproducibility (134 comparisons),
  resizable sidebar (60 checks), MEL search (348 native navigations), and
  predecessor source browsing (1,944 source checks) passed locally.
- Historical compiler-backed BODY-004A, BODY-004B, BODY-004C and BODY-005
  qualification ran against their original pinned authorities; normal and
  optimized compiler ledgers agreed where required. The authentic MEL E9
  Chromium replay passed 112 journeys and 344 body checks. The released
  body-browsing replay passed 56 journeys and 640 body checks. Historical
  release comparison replayed 17 source-disabled profiles with only the
  expected historical version change.

Runtime and test implementation was committed at
`9a1c9302fe5b07a92b64d3ae7cb70d70c0cea633` (tree
`d137734e4f7d27d9c968b2c4fa4c263bead24fe8`). The qualification log directory
records the exact tested tree for every distribution cell. PR metadata
should identify the delivered commit and tree (including this record) and
the separate hosted CI result. No hosted result or independent approval is
claimed by this record.

## Release follow-up

Do not replace the v0.1.9 assets or publish from this feature branch. The
next numerical patch is v0.1.10, but it is already proposed by the separate
REL-022 PR #52. If that candidate ships without this change, qualify the next
unused patch (expected v0.1.11) from independently reviewed merged main. If
REL-022 is explicitly retargeted before publication, requalify its full new
tree and assets before using v0.1.10. Recheck tags and published releases
after merge. Follow the separate checksum, archive/RECORD, provenance and
exact-head approval gates in [releasing.md](releasing.md). Release is not
authorized by this task. CORE-DOC-SOURCE-001 remains blocked until the
corrected official assets are independently acquired and verified.

## R1 — Restore candidate qualification in PR #53

The reviewed head was `8250bae4c4eaeb5caf85b002ecb347436d891029`.
The corrective branch merged refreshed `main`
(`4605667a21326b37c9df7dabf4d7124b36e9979d`, tree
`61b85ca40b5d28379432c80738f2cbacb3ea6a30`) without rewriting the PR branch.
The R1 implementation tested locally is
`2950ae2db938a238ba469fe7204c7bda0d62219c` (tree
`7678ea004a16066f6b67c3d3d4b396bb3e7e9deb`). The qualifier changes add no
production renderer changes relative to the merge of the reviewed head and
current `main`.

The earlier workflow ran three former candidate checks only against frozen
main. R1 keeps those replays unchanged and also runs the original BODY-005,
expression compatibility, and source-view publication and Chromium scenarios
on the candidate. The BODY-005 candidate gate covers the three `Standard`
collision fixtures, compiler-confirmed visibility, stale public source pins,
and the private-child fixture with and without supplemental evidence.

The comparison starts with the existing compiler-backed or release byte
projection. A separate oracle reads each pinned original source, native
package heading and compilation-unit entry. It requires the projected source
page inventory to equal the authorized inventory, inserts the one literal
relative backlink immediately after the source header, and recomputes only
those source-page hashes in the canonical presentation manifest. Nothing is
stripped from the candidate. All candidate files are compared with that
projection. Historical calls that do not supply a backlink oracle still
require the original exact bytes. Schema 0 has an empty authority and gets no
insertion or manifest adjustment.

Normal and optimized candidate BODY-005 compiler ledgers and qualification
reports, including the three collision subreports, agree byte-for-byte. The
two expression reports also agree, and all 11 historical expression mutants
are still rejected by both authorities. Normal and optimized language-mode
qualification passed with identical reports. The frozen BODY-005 and
expression reports are byte-identical to their pre-R1 reports. On the
candidate, the BODY-005 comparator and verifier independently reject a
missing, wrong-package, external, or duplicated backlink with a recomputed
output hash in either schema. The candidate supplemental fixture also
rejects all nine invalid authority cases, including stale native and
supplemental bindings and resealed output. A portable regression verifies
that even a correct return link cannot authorize a renumbered source anchor.

The reports and logs for this round are retained separately under
`/tmp/gnatdoc-source-return-001-r1/`. To replay the restored CI gates with the
same checksum-qualified predecessor installations, use the args in
`.github/workflows/ci.yml` for `qualify_body_use_visibility.py fixture`,
`qualify_expression_compatibility.py`, and `qualify_source_view.py --browser`.
The original and candidate reports are uploaded separately. The retained
schema matrix uses the freshly incorporated `main` as its byte authority.

Fresh Core and MEL runs on the exact original consumer inputs verified
362/362 and 89/89 backlinks, respectively, with no missing or invalid
destinations. Both source-navigation ledgers were byte-equivalent to the
reviewed candidate's; Core retains 1,287 declaration specification links
and 724 callable body links. Rebuilding the pages verified unchanged source
bytes and physical line anchors. The full enabled byte comparisons allow
only the originally approved source-page insertions and manifest hashes;
source-disabled Core and MEL are unchanged. Eight Chromium scenario groups
per consumer passed without console or network failures. The new complete
audit SHA-256 values are `23d0f0bd281e7b546a495de2e31757a268d9638b6d27cacd7014d51f9c5af86c`
for Core and `52546db14783762d80dd0e75d87f3a78744cdc8d0126525aa74d38f845de0799`
for MEL.

The refreshed `main` reproduces the previous no-backlink authority byte for
byte for both exact consumers, enabled and disabled. The restored candidate
source-view gate passed its retained Core and MEL release comparisons,
independent declaration-line checks and deterministic rebuilds. Chromium
passed all 1,944 source checks and 20 navigation cases on that candidate,
without unexpected requests or runtime errors. The compiler-backed authentic
MEL BODY-005 replay passed in both interpreter modes: 1,107 of 1,108
callables with supplemental authority and 1,105 without it, with identical
normal and optimized compiler ledgers and qualification reports.

All 18 R1 distribution cells passed **1,048 tests each, zero skips**: Python
3.11, 3.12 and 3.13, normal and optimized, from checkout, the installed wheel,
and the installed wheel rebuilt from the sdist. The three archive/RECORD
audits, strict Twine checks, and all six installed CLI runs passed. The
retained Core, MEL, and Scheduling qualification reproduced the previous
publication report byte-for-byte (SHA-256
`80936ec59d1cadebbdd573faf64a01e1fe075b81af29c0126c9c64c39540be64`), and
the six browser profiles again passed 48 scenario groups. The retained
BODY-005 compiler replays also passed in both modes with identical
qualification reports: 272 Core, 1,027 MEL, and 1,044 Scheduling callable
body destinations. The candidate authentic MEL body-navigation campaign
passed 112 Chromium journeys and 344 body checks, with no unmatched
history-restoration cancellations. The frozen original source-view campaign
also repeated its 1,944 source checks and 20 navigation cases.