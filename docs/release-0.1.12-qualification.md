# GNATDOC-REL-026 — v0.1.12 release qualification record

**Status: release candidate.** This record defines the authorities, the change
inventory, the permitted publication differences and the gates for v0.1.12.
Measured results, artifact hashes and hosted-run identities belong to the pull
request and the external evidence store (`~/gnatdoc-rel-026/`), not to this
file. Candidate provenance keeps `publication_authorized: false`. Official
assets are rebuilt and requalified from the approved merged commit after
independent review, the maintainer's merge and explicit publication
authorization.

## Authorities

| Authority | Identity |
| --- | --- |
| Official v0.1.11 release (latest published, 2026-12-26) | annotated tag `bc043f2ed428f44983b2f39e8b21890abdc289f9`, commit `fab97ae8fa546f82cdf2fe3b0e4b59b89f1b0c8e`, tree `5df2841f4abdf8242dfcd07dc9835862c367c69b` |
| Official v0.1.11 wheel | `ebe60b3edc7caa1491f58411847633c28dfe8649cb04e271646239f6241d1f1b` (183,162 bytes) |
| Official v0.1.11 sdist | `5369c62bb56077a7cabf84c612c14bd3175b8868e948bc7003909bc38232c9ca` (6,946,178 bytes) |
| Official v0.1.11 `release-provenance.json` | `7643a9ac456547ce78d952f0a9c478029d55bed8125b0ac465a157e34b36f1bb` |
| Official v0.1.11 `SHA256SUMS` | `46916e0d07ab34bebf53e11b108ebd691fced3d13474d79ce8b023bc55d7d96a` |
| Frozen merged main (PR #66) | commit `4877922c7844c0b5d39b313f58838bc0aa1b4bbd`, tree `72e40b9d2e95a416a7dab3934e2f136381920518` (the same tree as #66's qualified head `a8e34e8`) |

Both authorities are pinned in `scripts/release_0112_authorities.py`, never
read from the candidate. The official engine runs from an isolated installation
of the verified wheel. The official schema pins are made with the
`pin_source_view.py` of the verified official sdist. Frozen main runs from a
clean checkout whose runtime inputs are exactly its committed ones.

The candidate's runtime tree (`src/ada_gnatdoc_enhancer`, `pyproject.toml`)
must equal frozen main except the two exact version lines (`check_runtime`).

The v0.1.10 and v0.1.11 release qualifications, their authority ledgers and
their evidence are historical and unchanged. CI runs each with the engine and
scripts of its own pinned commit (v0.1.11's from the published `fab97ae`), never
with the v0.1.12 engine. `scripts/check_release_0111_successor.py` classifies
every runtime byte that differs from published v0.1.11.

The candidate's own CI gates are one step of each `examples-current-release`
job: `qualify_release_0111_0112.py`, expression compatibility and the source
view, against the official v0.1.11 wheel and frozen main. The step retains no
artifact, so the audited inventory of 27 jobs and 25 artifacts is unchanged.

## Change inventory since v0.1.11

### Production functionality

Two fixed-matrix implementation steps are classified:

| Change | Stage | What newly works |
| --- | --- | --- |
| Qualified fixed matrices | GNATDOC-GENERIC-MATRIX-001 (PR #58) | Schema-2 generic qualification records describe Float32 and Float64 fixed matrices of any positive dimensions, with an explicit, verified Mat-copy relationship (`mat_conversion`). Instances get summaries and incoming type links |
| Consecutive `with` clauses | GNATDOC-GENERIC-MATRIX-001-R2 (PR #66) | In schema-2 publications with a matrix entry, types imported by every second consecutive context clause are linked. The commits had been omitted from PR #58 |

Schema-1 records keep the released behavior, including that import omission.
Records without a matrix entry also keep the released reading. Schema-1
generic qualification now rejects duplicate JSON keys.

### Delivery and qualification tooling (no runtime effect)

* Parallel source-view (PR #60) and examples (PR #62) qualification: 27 jobs
  and 25 artifacts per workflow.
* Redundant feature-push workflows removed (PR #63).
* Hardened hosted release auditor, `scripts/audit_release_hosted.py` (PR #65).
  The auditor and its contract are unchanged by this release preparation.
* `release_0112_authorities.py`, `compare_release_0111_0112.py`,
  `qualify_release_0111_0112.py` and `tests/test_release_0111_0112.py`.
* Active candidate gates advance to the v0.1.12 engine: the BODY projections'
  release transition, `qualify_source_view.py`,
  `qualify_expression_compatibility.py`, `qualify_source_return.py --retained`,
  and the installed-package and archive version checks.

Browser assets are byte-identical to v0.1.11. The core still has no runtime
dependencies; the `guides` extra still pins `markdown-it-py==3.0.0` and
`mdurl==0.1.2`.

## Permitted publication differences

| Input | Against frozen main | Against official v0.1.11 |
| --- | --- | --- |
| Every input that v0.1.11 publishes (retained profiles, source views, source returns, expression controls, character literals, nested packages, schema-1 generic instances) | Version line only; pins byte-identical | Version line only; pins byte-identical |
| Schema-2 fixed-matrix records | Version line only | v0.1.11 rejects them with `empty/invalid generic qualification inventory`. Against its publication without them, only the additions below |
| A schema-1 record moved to schema 2 | Version line only | Against its schema-1 publication, only instance type links that GNAT resolves; every released link kept |

`compare_matrices` in `scripts/compare_release_0111_0112.py` authorizes
exactly:

* one summary per instance page, rebuilt from the sources and the released
  native anchors, inserted before the description;
* instance type links in declarations: exactly the references in GNAT's
  cross-reference, in order, with each destination on that instance's own page;
* the index's hidden instance metadata and the official v0.1.11 instance
  router;
* the counts and output hashes those changes determine.

Candidate output is never its own authority, and a resealed manifest cannot
authorize any other byte. Declarations that cannot be matched to exactly one
source declaration must carry no instance type and no link.

## Measured on pinned inputs (not a general coverage guarantee)

The corrected publications of OpenCV Core `9bfd4e2`, and of the retained
quaternion (`6cf35d1`) and affine (`5d0d2b0`) fixtures, restore the links that
were missing on frozen main before PR #66:

| Corpus | Restored links | Declaration anchors |
| --- | ---: | ---: |
| Core | 10 | 1,338 |
| Quaternion fixture | 10 | 1,338 |
| Affine fixture | 26 | 1,380 |

MEL Bridge `e108396b95d3d8515618fd34087cb31632f47a70` must keep its authorities:
1,108 callables, 994 preserved destinations, 1,105 unpinned and 1,107
authorized destinations, zero incorrect destinations, 43 unchanged package-body
links and retained MEL / Scheduling / Core counts of 1,027 / 1,044 / 272.

## Qualification gates

1. **Baseline:** merged-main CI (27 jobs, 25 artifacts, single-run audit),
   frozen identity, integration freeze, official v0.1.11 assets and tag, and no
   v0.1.12 tag or release.
2. **Release compatibility:** `qualify_release_0111_0112.py`, normal and `-O`,
   including the compiled matrix corpora and every rejection control.
3. **Historical contracts:** the v0.1.10 and v0.1.11 replays, PUBLICATION-001
   to -006, BODY-005 and BODY-006, SOURCE-RETURN-001, nested generic packages,
   character literals, language modes, renamings, markers and enumerations,
   OpenCL Ada, the Ada Market Framework closures, and the 17-profile replay
   (1,688 publication files, 1,689 hashes with the report).
4. **Chromium:** authentic navigation, source view, search, restoration with
   cancellation accounting, JavaScript-disabled navigation and the screenshot
   gate with its expected-negative controls.
5. **Distribution:** 18 cells (Python 3.11/3.12/3.13 × source, canonical wheel,
   sdist-rebuilt wheel × normal/`-O`), every skip accounted for, strict Twine,
   archive and RECORD audit, canonical versus rebuilt payload equality.
6. **Upgrade** from the installed official v0.1.11 wheel, normal and `-O`.
7. **Artifacts:** wheel, sdist, `release-provenance.json` and `SHA256SUMS` from
   a clean `git archive` of the exact candidate. Compressed archives are not
   claimed to be byte-identical between builds.
8. **Hosted:** distinct exact-head `push` and `pull_request` runs, audited with
   `scripts/audit_release_hosted.py candidate`. The report and its separately
   recorded SHA-256 are kept before merging.

## Upgrading from v0.1.11

No configuration change is required. Regenerate from pristine GNATdoc 26.0.0
output; `verify` rejects a carried-over 0.1.11 manifest. See
[migration](migration.md).

## Known limitations

* Formal-package generic instances are unsupported. The quaternion (`6afa115`),
  affine (`a131c6a`) and dual-quaternion (`67ec316`) consumer heads remain
  blocked by them; v0.1.12 does not unblock them.
* The separate `inventory.py` reader still omits a context clause that follows
  another on the same line.
* Schema-1 and non-matrix records keep the released context-clause reading.
* A partial workflow rerun cannot be audited (issue #64).
* No general Ada semantic resolver: lexical, conservative matching, qualified
  against GNATdoc 26.0.0 only. Chromium/Linux evidence is not cross-browser or
  cross-platform certification.
