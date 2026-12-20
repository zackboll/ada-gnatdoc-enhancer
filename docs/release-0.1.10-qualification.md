# GNATDOC-REL-022 — v0.1.10 release preparation and qualification record

**Status: historical qualification record.** v0.1.10 was published from
`9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`. The original candidate provenance
kept `publication_authorized: false`; publication was separate. This record
authorizes no new tag, release, registry upload or downstream change.
Measured results, artifact hashes and hosted-run identities belong to the
pull request and the external evidence store, not to this file.

## Authorities

| Authority | Identity |
| --- | --- |
| Official v0.1.9 release (latest published, 2026-12-11) | annotated tag `e48e4b8f02c42ed3467663ec6c54c20ae9a56373`, commit `39198ef71aa15b1b237c26742cd2bcf98d1ba008`, tree `706f983f337fbb53949f264e2bad897f836d0610` |
| Official v0.1.9 wheel | `62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811` |
| Official v0.1.9 sdist | `d1bb5ff9772a7d8493babe14d3b9c828d951ef4c1842c5e2e5651457391535c2` |
| Official v0.1.9 `release-provenance.json` | `7cce77b011ff627946106a216ad7e96a4274b5ab0c8f828958ca2ca756dfa02f` |
| Official v0.1.9 `SHA256SUMS` | `4c61110d1348ef06041cdcde407bd5a1fc1d86d6ceff01536af1d1f3b2a5139c` |
| Frozen feature-complete main (including #51, #53 and #54) | commit `ece4ffc4b4739a7dd8d4d484b56878c8c06690c6`, tree `e032592fdc1fe2c921d3919d418988d80fe52484` |
| Previous REL-022-R1 frozen main (#51 and #53; historical) | commit `36528746b2d27d9e1b901522dbfd0863b5212f27`, tree `3470bc2329619246b38edc1ec8b2b5e14c115a01` |
| Historical REL-022 frozen main | commit `7a4765c7b1e7ce72c07d7055c7d24bc0ff2aa3a7`, tree `511345ba616a4a814b52d32969b025787ee0c288` |
| v0.1.10 release candidate, merged on main (#52; same tree as its R2 head `3a5dcdec8996e7fcb86946c22c6213caf8312e64`) | commit `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, tree `75b4918e6a66670fd7ce1181ed208ca6f93043b9` |

Acquire the four official assets with `gh release download v0.1.9` and check
the GitHub asset digests, `SHA256SUMS` and the annotated tag. The candidate's
runtime tree (`src/ada_gnatdoc_enhancer`, `pyproject.toml`) must equal frozen
main except the two exact version lines (`release_0110_authorities.check_runtime`).
The scope is frozen at BODY-004A/B/C, BODY-005/006, PUBLICATION-001 to -004 and
SOURCE-RETURN-001. PUBLICATION-005 and other enhancements follow v0.1.10. Each
earlier frozen main and official v0.1.9 remain independent authorities; the
previous R1 authority is replayed for the retained disabled profiles
(`qualify_release_019_0110.py --previous-main`). Qualification of an earlier
candidate revision is evidence for that revision only.

### Release candidate and later revisions of main

The release qualification applies to the pinned candidate only
(`release_0110_authorities.RELEASE`). Its CI step checks out `9dbc8bc` in its
own worktree and imports that worktree's engine. The qualifier refuses any other
commit or tree, a dirty checkout, and an engine imported from elsewhere. The
runtime check against frozen main is unchanged. Later changes on main do not
replace the candidate; each is qualified as its successor
(`qualify_release_019_0110.py --release-candidate`):

* the pinned candidate is checked as above, including its version-only runtime
  against frozen main;
* the successor's runtime tree must equal the candidate's with exactly the
  reviewed changes in `release_0110_authorities.SUCCESSORS` applied. Each entry
  records a runtime file's sha256 before and after one change. An unlisted
  file, other content, or an added or removed file is an unclassified delta;
* every retained disabled profile of the successor must still be version-only
  against official v0.1.9, frozen main and the R1 authority.

A change to the runtime tree after the candidate therefore adds its entry to
`SUCCESSORS` (GNATDOC-PUBLICATION-005 is the first). Entries apply in merge
order: GNATDOC-PUBLICATION-006 records every "before" hash from the merged
PUBLICATION-005 runtime (`b510c98`), not from the candidate, and leaves the
PUBLICATION-005 entry unchanged. This release
qualification covers the pinned candidate only; it does not cover assets built
from a later main.

PUBLICATION-005-R2 adds `check_inputs` to both subject checks. It compares the
files actually on disk under `src` and the project metadata against the
subject's committed blobs, including ignored inputs. Unexpected packaging
configuration and editable-install metadata are rejected. Bytecode for the
running interpreter must match compilation of the committed source. CI runs
the historical and successor engines from separate worktrees with only the
pinned guide dependencies in their environment. This does not change the
release pin, version-only runtime constraint or publication comparisons. See
[the successor qualification record](evidence/publication005/README.md#r2).

## Change inventory since v0.1.9

### Production functionality

New implementation destinations require the existing explicit schema-2
`[source_view]` opt-in. They are lexical and conservative: an ambiguous or
unsupported profile is omitted, never guessed. Source browsing stays off by
default.

| Change | Stage | What newly works |
| --- | --- | --- |
| Expanded profile and default conformance | BODY-004A (PR #43) | String and simple decimal-real defaults; defaults naming `Standard` Boolean literals, directly owned public constants or enumeration literals; class-wide `T'Class` marks; anonymous access-to-subprogram formals with explicit designated profiles (rules E3–E6) |
| Package prefixes, renamings, instance members | BODY-004B (PR #44) | Type marks abbreviated through an enclosing library unit (E1), through a unique direct package renaming (E2), and member types of a unique public specification-owned generic instance (E8) |
| Explicitly aliased formals | BODY-004C (PR #46) | `aliased [in\|out\|in out]` takes part in full conformance; a body-only helper overload stops blocking once its type is independently resolved and differs (E7) |
| Supplemental evidence | BODY-004C (PR #46) | Optional `[source_view.supplemental_evidence]`: a separately reviewed pin that supplies private-child type facts to E7 only. It never publishes, indexes or admits private declarations; the five-field native manifest is unchanged |
| Conservative USE-package visibility | BODY-005 (PR #47) | Bare subtype marks made visible by an enumerable `use` package clause (E9). Competing direct declarations, `Standard` homonyms, multiple suppliers and opaque implicit declarations block |
| Declaration-marker compatibility | PUBLICATION-001 (PR #48) | Overriding indicators and `is abstract` / `is null` completions, which GNATdoc 26.0.0 never renders, are source-owned omissions of an otherwise exact declaration |
| Commented-enumeration compatibility | PUBLICATION-002 (PR #50) | The lone `,` lines GNATdoc 26.0.0 leaves in an abbreviated enumeration with commented literals are accepted when they equal GNATdoc's own abbreviation replayed on the source |
| Language-mode-aware parsing | PUBLICATION-003 (PR #51) | `sources.language_mode` selects the GNAT reserved words; a leading version pragma overrides it. This permits `Parallel` as an identifier with `gnat2012` or `gnat2022` |
| Source returns | SOURCE-RETURN-001 (PR #53) | Each standalone specification or body has a static, verified **Back to API documentation** link to its package, including with JavaScript disabled |
| Cross-package subprogram renamings | PUBLICATION-004 (PR #54) | A renaming of another package's subprogram (expanded renamed name that cannot denote the declaring package by its own name) is reconciled when GNATdoc's rendering is exactly the source specification. It keeps its own anchor, specification link and search entry; `source_target` is null, no target or body link is published, and no overload is resolved |

Details: [BODY-004A](body-profile-conformance-004a.md),
[BODY-004B](body-profile-resolution-004b.md),
[BODY-004C](body-profile-conformance-004c.md),
[BODY-005](body-use-visibility-005.md),
[declaration markers](declaration-markers-publication-001.md),
[abbreviated enumerations](enumeration-commas-publication-002.md),
[language modes](language-modes-publication-003.md),
[source returns](source-return-001-qualification.md), and
[cross-package renamings](cross-package-renamings-publication-004.md).
E10 (conformance-based candidate exclusion) is **not** implemented.

### Qualification tooling (no runtime effect)

* BODY-003 (PR #42): research inventory of the 114 v0.1.9 MEL omissions.
* BROWSER-001 (PR #45): stabilized independent Chromium screenshot captures.
* BODY-006 (PR #49): independent per-callable GNAT correspondence audit and
  campaign ledger (`docs/evidence/body006/`), Chromium history-restoration
  correlation from raw CDP evidence (`scripts/restoration_ledger.py`),
  deterministic reconstruction of historical inputs
  (`scripts/reconstruct_campaign.sh`, `scripts/compare_reconstruction.py`) and
  the [qualification runbook](body-navigation-qualification.md).
* PUBLICATION-001/002: compiler-backed fixtures, the GNATdoc layout survey,
  `check_declaration_markers_browser.py` and `probe_publication.py`.
* PUBLICATION-004: `qualify_renamings.py` and the renaming fixture site
  (23 cases, 15 compiler-confirmed targets) with GNAT cross-references.
* REL-022: `release_0110_authorities.py`, `compare_release_019_0110.py`,
  `qualify_release_019_0110.py`, `tests/test_release_019_0110.py`, and the
  release-engine transition (`release=True`) of the BODY projections.

The runtime changes since v0.1.9 cover implementation matching, native
declaration comparison, language-mode propagation and source rendering. Browser
assets (CSS, JavaScript) are byte-identical to v0.1.9.
The core still has no runtime dependencies; the `guides` extra still pins
`markdown-it-py==3.0.0` and `mdurl==0.1.2`.

## Permitted publication differences from official v0.1.9

Publication bytes are **not** universally unchanged. With identical inputs:

| Configuration | Permitted difference | Gate |
| --- | --- | --- |
| Browsing disabled (no `[source_view]`) | Only the serialized `enhancer_version` line of `api/presentation.json` | `qualify_release_019_0110.py` (every retained profile, both authorities) |
| Schema 1 | `enhancer_version`, one exact independently identified backlink per source page, and the corresponding source-page hashes | `qualify_source_view.py`, `qualify_expression_compatibility.py` |
| Schema 2 | Schema-1 changes plus independently compiler-verified BODY-004A–BODY-005 destinations, their native **View body** links, reciprocal operation rows, the corresponding omission transitions, counts and affected output hashes | BODY-004A/B/C/005 projections and the BODY-006 audit |
| Schema 2 with supplemental evidence | Additionally the two E7 `AMS.MEL.IR.Image.Close` destinations and the `source_view.supplemental_evidence` identity | BODY-006 isolation audit |
| Newly supported inputs | Source-owned declaration markers, commented enumerations, identifiers permitted by the selected GNAT mode, and renamings of another package's subprogram (own anchor only, no target or body link) | PUBLICATION-001/002/003/004 compiler fixtures, framework closures and Chromium checks |

Against frozen main every configuration is version-only. Against the previous
R1 frozen main, every retained disabled profile is also version-only. Source-page
inventories, published source text and line anchors, native anchors, browser
assets and every previously qualified destination are preserved.

## Measured on pinned inputs (not a general coverage guarantee)

MEL Bridge `e108396b95d3d8515618fd34087cb31632f47a70`, independently
reconciled against GNAT 16.1.0:

| Gate | Required |
| --- | ---: |
| Native-backed MEL callables (470 ordinary, 637 expression, 1 renaming) | 1,108 |
| Authorized destinations (reviewed supplemental evidence) | 1,107 |
| Unpinned destinations (no supplemental evidence) | 1,105 |
| Preserved official v0.1.9 destinations | 994 |
| Preserved existing package-body links, counted separately | 43 |
| Verified additions (46 A / 51 B / 2 C / 14 BODY-005) | 113 |
| Incorrect destinations in the six audited publications | 0 |
| Intentional omission (`AMS.MEL.RF.C2.Add_Job_Intervals`, renaming-as-declaration) | 1 |
| Forged auditor controls rejected | 6 / 6 |
| Retained MEL / Scheduling overlay / OpenCV.Core destinations | 1,027 / 1,044 / 272 |

The 99.91% (1,107 / 1,108) figure describes this one corpus. Other Ada
projects using renaming chains, `use all type`, derived-type primitives,
generic formal packages, separate subunits or real exponent defaults will see
conservative omissions and possibly much lower coverage. See
[release readiness](body-navigation-release-readiness.md).
Without a language-mode setting the conservative reserved-word list still
applies. The setting does not validate Ada legality or support `parallel for`,
`parallel do`, or Ada 83/95. The framework's `Market.Optimization.Parallel`
declaration can now be published; its particular implementation link is still
omitted because its default is an unsupported untyped named number.
With `language_mode = "gnat2022"` all nine Ada Market Framework closures,
Validation included, publish with schema 2 at the retained input `e73e82c` and
at `e904cde`. Validation's `Own` renaming publishes at its own declaration,
without a body or target link.

## Qualification gates

The [runbook](body-navigation-qualification.md) reconstructs the immutable
inputs. For this release, reuse is allowed only after hash verification of the
retained reconstruction (`RECONSTRUCTION-SHA256SUMS`, `native-SHA256SUMS`,
`E9-SHA256SUMS`) and of the official assets.

1. **Merged-main integration hold (BODY-006).** On exact `7a4765c`, normal
   and `-O`: BODY-005 pinned-MEL and retained replays and the correspondence
   audit, compared with the retained BODY-006 evidence by
   `compare_reconstruction.py`; the published `callables.json` must equal the
   tracked ledger byte for byte. Complete unmodified suite with GNAT and
   Chromium controls enabled.
2. **Compiler correspondence on the candidate**, normal and `-O`, with
   byte-identical ledgers and per-callable identity equal to the tracked
   BODY-006 ledger; retained checkpoints; existing omission and ambiguity
   safeguards; marker and enumeration compiler fixtures
   (`qualify_declaration_markers.py`, both fixtures).
3. **Dual-authority publication parity**: `qualify_release_019_0110.py`
   (with `--previous-main` for the R1 authority),
   active `qualify_source_view.py` and `qualify_expression_compatibility.py`
   against official v0.1.9 and frozen main; pinned historical copies replay the
   v0.1.8 gates. Also run PUBLICATION-003's GNAT and GNATdoc checks and all nine
   Ada Market Framework closures, plus exact SOURCE-RETURN-001 backlink
   projections against pre-return main and version-only parity against frozen main.
   PUBLICATION-004: `qualify_renamings.py` normal and `-O` with identical
   reports (23 cases, 15 compiler-confirmed targets), its `LiveBrowser`
   controls, and the 33 recorded mutation controls.
4. **Chromium**: E9 exact-token campaign (112 journeys, 224 defining-token
   checks, 344 whole-body checks, every cancellation correlated from raw CDP
   evidence, zero unmatched failures or unexpected network/HTTP/runtime
   errors; the number of cancellations is timing dependent and not fixed);
   declaration-marker and commented-enumeration `LiveBrowser` controls;
   BROWSER-001 150 exact and 8 expected-negative screenshot comparisons.
5. **Distribution**: 18 cells (Python 3.11/3.12/3.13 × source, canonical
   wheel, sdist-rebuilt wheel × normal/`-O`) with zero failures, errors or
   unexplained skips and identical test inventories; strict Twine; archive and
   RECORD audit; canonical versus rebuilt payload equality; installs outside
   the checkout with `PYTHONPATH` unset; package, CLI and distribution
   version `0.1.10`; dependency-free core and exact optional guide pins.
   Actual test counts are recorded with the run, not assumed.
6. **Upgrade** from the installed official v0.1.9 wheel (see
   [migration](migration.md)).
7. **Artifacts**: wheel, sdist, `release-provenance.json`
   (`record_candidate_provenance.py --qualification`, `publication_authorized:
   false`) and `SHA256SUMS`, built from a clean `git archive` of the exact
   committed candidate. Rebuilt wheels and raw evidence stay separate.
8. **Hosted**: both exact-head workflows (push and pull_request), synthetic
   merge tree equal to the candidate tree, artifacts downloaded and audited.

## Upgrading from v0.1.9

No configuration change is required; v0.1.9 configurations, native pins and
supplemental pins remain valid. Regenerate from pristine GNATdoc 26.0.0 output
and never carry the old version-bound presentation manifest forward: `verify`
rejects a 0.1.9 manifest. Consumers using schema 2 must requalify, because
additional destinations change schema-2 bytes and manifest hashes.
Supplemental evidence stays optional and must be generated and reviewed
against the consumer's own current tree, never copied.

## Known limitations

* Lexical, conservative subset of Ada 2022 RM 6.3 and 6.3.1; not name
  resolution, overload resolution or a compiler. Qualified against GNATdoc
  26.0.0 only.
* PUBLICATION-004 does not resolve package renamings (a same-package subprogram
  reached through a package renaming is read as another package's and claims
  nothing), does not model name hiding, and does not check Ada legality of the
  renaming. Compile the project.
* S1 (open, separate task): schema-2 body parsing rejects a package body that
  declares an identifier spelled `Parallel`, which Ada 2022 reserves but GNAT
  accepts. Affected sites publish without source browsing or with schema 1.
* U3 (characterized GNATdoc renderer limitation) is unchanged.
* Chromium/Linux evidence is not cross-browser or cross-platform
  certification. Coverage figures describe pinned inputs only.
