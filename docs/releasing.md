# Auditable release preparation and later publication

## Hosted audit from v0.1.12 (GNATDOC-REL-025)

Audit hosted qualification with `scripts/audit_release_hosted.py`, following
the [release hosted audit](release-hosted-audit.md): the distinct exact-head
`push` and `pull_request` runs before merging, then the merged-main run. It
requires 27 jobs and 25 artifacts.

* Before merging the release PR, keep the candidate report and record its
  SHA-256 apart from it. The merged-main audit requires both, and the candidate
  stage cannot be repeated after merging.
* A merged-main pass qualifies a historical merge commit and never authorizes
  publication.
* Immediately before publication, `preflight` must pass, and `origin/main` must
  still be the qualified release merge. Otherwise do not publish, unless a
  separate release policy has been explicitly authorized.

The sections below record earlier releases.

## GNATDOC-REL-026: v0.1.12 qualification (current)

Start from merged main `4877922c7844c0b5d39b313f58838bc0aa1b4bbd`. If `main`
advances, stop with `INTEGRATION_STALE`. Follow the
[v0.1.12 release record](release-0.1.12-qualification.md). Stop at
`READY_FOR_INDEPENDENT_RELEASE_REVIEW`. Merged-main qualification, publication
preflight, publication and verification of the public assets are a separate task
(GNATDOC-REL-027) that needs review, the maintainer's merge and explicit
publication authorization.

## Historical GNATDOC-REL-024: v0.1.11 qualification and publication

Refresh `main` and confirm PRs #55 and #57 in merged main
`f203d5d62efe9a7e1b52b68b605676a3bd9f4953` (tree
`441f02e0c688b5d18aa682dccdec21d909342914`; #57's reviewed head `9e013a8` has
the same tree). Require the exact merged-main workflow to succeed, then request
an integration freeze; if `main` advances, stop with `INTEGRATION_STALE` instead
of requalifying automatically. Independently download all four official
v0.1.10 assets and verify their GitHub digests, `SHA256SUMS` and the annotated
tag (`e4f686ba`, peeling to `9dbc8bc`). Check that no v0.1.11 tag or release
exists. Follow the [v0.1.11 release record](release-0.1.11-qualification.md)
for the authorities, permitted differences and gates.

The only runtime change from frozen main is the two version lines
(`release_0111_authorities.check_runtime`). Qualify against the installed
official v0.1.10 wheel and frozen main with
`qualify_release_0110_0111.py`, including pinned OpenCL Ada; replay the
historical PUBLICATION, BODY, SOURCE-RETURN and release gates; run the
18-cell distribution matrix and the official-upgrade campaign. Reuse only
hash-verified immutable inputs, never unverified earlier outcomes. Build
candidate wheel and sdist from a clean `git archive`, and record provenance
with `scripts/record_candidate_provenance.py --qualification`
(`publication_authorized: false`).

Open one non-draft PR against refreshed main with auto-merge disabled. Require
both exact-head workflows, verify the synthetic merge tree and audit the
downloaded artifacts. Then request independent manual technical review and
stop: there is no approval on your own behalf, automated review, merge or
publication before review. Zack's authorization covers publication of this
exact qualified release after review and his merge. Publication then rebuilds
fresh official artifacts from an immutable export of the approved merged
commit, requalifies them, sets `publication_authorized: true` only in the new
official provenance, creates annotated tag `v0.1.11` and a stable GitHub
release with exactly four assets, and verifies the public bytes. GitHub is the
only destination: no PyPI or other registry, no consumer change, and no
historical release, tag or asset is modified.

## Historical GNATDOC-REL-022: v0.1.10 preparation (subsequently published)

Refresh `main` and confirm PRs #51, #53 and #54 in merged main
`ece4ffc4b4739a7dd8d4d484b56878c8c06690c6` (tree
`e032592fdc1fe2c921d3919d418988d80fe52484`). Request an integration freeze; if
`main` advances, report `INTEGRATION_STALE` instead of requalifying
automatically. Independently acquire all four official v0.1.9 assets, verify
their digests and the annotated tag, and check that no v0.1.10 tag or release
exists. Preserve the BODY-006 integration evidence from historical main
`7a4765c7b1e7ce72c07d7055c7d24bc0ff2aa3a7`. Follow the
[v0.1.10 release record](release-0.1.10-qualification.md) for authorities,
the change inventory, permitted publication differences and the gates.

The only runtime change from frozen merged main is the version literal
(`release_0110_authorities.check_runtime`). Reuse hash-verified immutable
historical inputs instead of reconstructing them. Run the compiler,
dual-authority, Chromium, BROWSER-001, 18-cell distribution and upgrade gates
against the exact committed candidate; build wheel and sdist from a clean
`git archive`; record provenance with
`scripts/record_candidate_provenance.py --qualification`.

Open one non-draft PR against refreshed main. Require both exact-head hosted
workflows, verify the synthetic merge tree and audit downloaded artifacts.
Request independent technical review. Keep `publication_authorized: false`;
no approval on your own behalf, auto-merge, merge, tag, release, registry
upload or consumer change. Publication and downstream adoption are separately
authorized tasks that rebuild and requalify from approved merged main.

v0.1.10 was published on 2026-12-19 from merged `9dbc8bc` (annotated tag
`e4f686ba80b6514e62de655d40756258643b2dcd`).

## Historical GNATDOC-REL-021: v0.1.9 preparation (subsequently published)

Refresh `main` and verify PR #40's reviewed tree and all nine jobs of the exact
merged-main run. Independently acquire all four v0.1.8 assets, verify their
digests and annotated tag, and check that no v0.1.9 tag or release exists.
Follow the [v0.1.9 qualification record](release-0.1.9-qualification.md) for
pinned inputs, the version audit, exact compatibility contracts, and replay.
Keep the independently installed release wheel separate from the frozen
feature-complete source tree, even though both identify as 0.1.8.

Use a clean immutable Git export for the wheel and sdist; validate and rebuild
the sdist independently. Run strict archive, installed-content and normal and
optimized nine-environment qualification. Repeat retained and disposable
consumer checks, historical compatibility, mandatory compiler and real
Chromium campaigns. Investigate and retain failed attempts. Record external
evidence with `scripts/record_candidate_provenance.py --qualification`; make only
the canonical wheel, sdist, provenance and `SHA256SUMS` candidate public assets.

Open one non-draft PR against refreshed main and request independent technical
review. Require all nine exact-head jobs and verify retained artifact digests.
Report `MAIN_CI_PENDING`, `HOSTED_CI_PENDING`, `LOCAL_QUALIFICATION_BLOCKED`, or
`CHANGES_REQUIRED` for outstanding gates. `READY_FOR_INDEPENDENT_REVIEW` requires
every mandatory gate; it is not publication authorization. No approval on your
own behalf, auto-merge, merge, tag, release, registry upload or site change.
Keep `publication_authorized: false`. Rebuild and requalify final assets from
approved merged main in a separate task.

## Historical GNATDOC-REL-018: v0.1.8 preparation (subsequently published)

Start with merged PRs #37 and #38 at `502bcae9c0194642394347ba7347c28c0af4b90a`.
Require all nine jobs in [exact-main run 45068563086](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/45068563086).
Acquire and verify all four official v0.1.7 assets independently. Reconstruct
source-disabled and schema-1 publications using the official wheel. Separately
reconstruct all three modes using the pinned feature-complete merged main;
require exact parity except the serialized version field, even for schema 2.
Retain the authentic source, body, search, resize, authored HTML, examples and
navigation Chromium campaigns and normal/optimized verification controls.

Build wheel and sdist from a clean Git export of the committed candidate.
Validate the sdist before extraction, independently rebuild its wheel, and run
strict Twine plus the complete archive, installed-content and nine-environment
tests on Python 3.11–3.13. Record source commit/tree separately from archives;
pass external tool, installed-content and test results to
`scripts/record_candidate_provenance.py --qualification`.
Only the wheel, sdist, `release-provenance.json` and `SHA256SUMS` are candidate
public assets; rebuilt wheel and test evidence stay separate.

One non-draft PR against refreshed main, normal pushes, no auto-merge. Check
individual conclusions of all nine jobs on the exact PR head. Request independent
technical review under the existing maintainer-led policy. No tag, merge, release,
deployment, registry upload or consumer change. Candidate provenance must retain
`publication_authorized: false`. Fresh assets and full qualification of approved
merged main, followed by separate maintainer authorization, are required for publication.
See [qualification record](release-0.1.8-qualification.md).

## Historical GNATDOC-REL-017: v0.1.7 preparation (subsequently published)

Start from refreshed main `d17570c33743103018900376f07364a95523ff08`, tree
`e5f005c7ec66c1dc577dac682dc3e6821b7da74d`, containing merged PR #35 and
feature commit `f0b5b425bd43382a3f587035ef3372c356928114`. Require all nine jobs
in exact merged-main run **44020954054** to succeed; pending is `MAIN_CI_PENDING`.
Preserve the official v0.1.6 release, independently acquiring and verifying its
wheel, sdist, provenance and SHA256SUMS. Audit active version authorities before
updating them; preserve historical release comparators, tests and evidence.

Require complete official 016/017 byte parity with source view disabled except
the serialized release version, and independent enabled-feature reconstruction.
Qualify authentic MEL/Core source pages, source text, anchors, overloads, ownership,
hashes, security mutations, determinism, idempotence and atomic failure. Chromium
must cover MEL lines 663/775, distinct Core Create overloads, history/reload/direct
links/fresh tabs/keyboard, desktop/mobile, light/dark and JavaScript disabled.
Retain all existing search, resize and authored-HTML browser gates.

Build from a clean immutable source commit/tree. Require the full source/wheel/
rebuilt-sdist matrix on Python 3.11/3.12/3.13, non-editable installed execution
outside checkout with PYTHONPATH unset, strict Twine, safe archive inventories,
complete RECORD, metadata, CLI and exact source/module/asset/input identities.
Prepare exactly wheel, sdist, `release-provenance.json` and `SHA256SUMS`; record
qualification, inventories and tools. Keep `publication_authorized: false`.

One non-draft PR targets refreshed main, with auto-merge disabled and normal push.
Record exact-HEAD hosted results separately; only all mandatory technical passes
allow `READY_FOR_MAINTAINER_REVIEW`. No additional review ceremony is required.
Do not merge, approve, tag, publish, deploy, upload or edit MEL Bridge. After merge,
final official assets need a fresh approved merged-main build and qualification;
publication requires separate explicit maintainer authorization.
See [qualification status](release-0.1.7-qualification.md).

## Historical GNATDOC-037: v0.1.6 preparation (subsequently published)

Start from refreshed main `a4befbec2ac8b40e7a0234853aa204e90d13a19c`, tree
`7802f094fe9f2d3e4c5ea4549a4c17881fe8f588`. PRs #31 and #32 are merged.
Exact-merged-main workflow **43659846712** succeeded in all eight jobs.
Official v0.1.5 acquisition and current-version audit are retained independently;
do not replace any official asset, tag, historical comparator or authentic oracle.

Advance active authorities to 0.1.6; consolidate the completed Unreleased entries.
Qualify official 015/016 compatibility using the fail-closed comparator described
in [release compatibility](release-compatibility.md). Retain complete source/native
verification, schema-3 nine-output parity, recovered-declaration browser checks,
Core navigation/history/themes/guides, compiler controls where inputs exist,
determinism, idempotence, atomic failure and publication reconstruction.

Require source, non-editable wheel and independently rebuilt-sdist suites on
Python 3.11/3.12/3.13, outside-checkout installed execution with PYTHONPATH unset,
strict Twine, safe archive inventories, full RECORD and exact module/asset/input
identity audits. Build four candidate assets from an immutable qualified source
commit/tree; provenance must keep `publication_authorized: false`.

Only after applicable local gates pass, open one focused non-draft PR with normal
checks unchanged. Record exact-HEAD hosted results separately from local source
and candidate-artifact qualification; pending is not passing. No additional roles
or CI governance are introduced. Do not merge, auto-merge, tag, publish, deploy,
upload to PyPI/Alire or edit consumers. Final public assets require a fresh build
and qualification from approved merged-main source after maintainer authorization.
See [qualification status](release-0.1.6-qualification.md).

## Historical GNATDOC-035: v0.1.5 preparation (subsequently published)

Fetch main before branching. Starting commit is
`4be96483ef0d38ac78669e18b4910d0f711c5d86`, tree
`b0338f6467c9740e7c1d8b90cdee3d37fa2ce50e` (merged PR #29).
Require completion of exact-main CI run **41340729620**; successful PR-head
checks do not substitute. Record any main advancement independently.

Independently retrieve all four official v0.1.4 assets; verify GitHub digests,
SHA256SUMS, metadata and release commit/tree. Classify all version occurrences
before changing current authorities to 0.1.5. Preserve historical tests/evidence,
assets and comparators. Add an explicit 014/015 comparison: with verification
disabled allow only the manifest version, including existing highlighting, search,
navigation, guides and themes. With verification enabled authenticate only the
four Core call links and dependent presentation metadata. Preserve five guides,
38 Ada fences, two lexical Mat links and mixed-fragment conservative behavior.

Run all applicable 031/032/033/034 regressions with actual skips reported, the
qualified private compiler environment, all nine source/wheel/rebuilt-sdist
Python 3.11–3.13 environments, installed compiler-free execution, authentic
consumer comparisons, Chromium/navigation/clipboard/focus/native anchors,
unchanged strict screenshot gates and archive/RECORD/metadata/license/Twine audits.
Retain zero mandatory dependencies and the existing exact optional renderer pins.

Build candidates from an immutable verified commit/tree; retain exact sizes,
digests, source/module/asset identities and `publication_authorized = false`.
Open one non-draft PR, ordinary pushes only, auto-merge disabled. Use
`HOSTED_CI_PENDING` for incomplete CI, `CORRECTIVE_WORK_REQUIRED` for unresolved
technical failures, and `READY_FOR_MAINTAINER_REVIEW` only after every gate passes.
Record final commit/tree, changed-file inventory and exact-head CI in the PR body,
avoiding self-referential commit evidence. Do not merge, tag, publish, deploy,
upload to PyPI/Alire or modify consumers. After maintainer merge, regenerate and
qualify final public assets against the exact approved merged-main source.
The existing maintainer-led policy below applies without additional roles.

## Historical GNATDOC-028: v0.1.4 preparation (subsequently published)

Verify merged PR #24 commit `6c448f6bcd99ca47fd9b54444cb26d91f71fdc13`
and tree `d0766f709db2623a9b1ed3f1f1a9f292f8cf2804` against the reviewed
implementation head. Independently qualify merged-main CI run 41220092687;
PR-head CI is not a substitute. If it remains incomplete, use `MAIN_CI_PENDING`.

Independently download/hash all four official v0.1.3 assets and verify published
commit `ce117aedc7eeb8c45aafc07dea9357166caadf0d` and tree
`e87c8500165c119753843f71e34868b7133523d1`. Do not modify that release.
Update current version authorities to 0.1.4, retaining historical evidence and
the 012/013 comparator. Run the explicit 013/014 comparator on identical qualified
inputs: only manifest version may differ with examples off, including Core search.
Keep historical 1,462 and current 1,487 Core records separate.

Run the full source/wheel/rebuilt-sdist suite on Python 3.11/3.12/3.13, strict
archive/content/RECORD/metadata/Twine audits, installed CLI and conformance,
authentic guides/real sites and security mutations. Preserve all 24 example
browser cases and 24 feature-off screenshot controls, search/navigation/history,
clipboard, keyboard focus and actual native-anchor arrival. Retain evidence.

Build candidates from an immutable verified commit/tree, recording actual hashes
and `publication_authorized = false`. Open one non-draft PR against main with
auto-merge disabled. Record exact base/head/tree and exact-head hosted CI in its
body (not self-referential evidence). Failed mandatory gates require
`CORRECTIVE_WORK_REQUIRED`; incomplete candidate CI requires `HOSTED_CI_PENDING`
once predecessor main passes. Only all passed gates warrant
`READY_FOR_MAINTAINER_REVIEW`. Never tag, publish, merge or modify consumers here.
Final public assets must be regenerated/requalified from approved merged main.
See [GNATDOC-028 evidence](evidence/gnatdoc028/README.md).

## Historical GNATDOC-024: v0.1.3 preparation only

Start from freshly fetched `main`; record commit/tree, PR #22 tree parity and
all seven successful exact-main CI jobs, including `search-browser`. Incomplete
required CI means `HOSTED_CI_PENDING`, not readiness. Confirm no v0.1.3 tag or
release exists. Prepare one non-draft PR on `release/024-v0.1.3-preparation`, with
auto-merge disabled. Do not merge, tag, publish, deploy or migrate consumers.

Version authorities, CLI/module/distribution/archive/presentation metadata and
negative previous-release tests must agree on 0.1.3. Independently download and
hash official v0.1.2 artifacts. Compare complete generated publications: without
search, permit only version and the exact legacy filter label plus its dependent
hash, preserving legacy router bytes; with search, reconstruct native-approved
declarations/guides, inventory and custom themes. Reject unclassified changes.

Build clean wheel/sdist archives from an immutable commit/tree snapshot. Run the
complete suite under Python 3.11/3.12/3.13 for source, installed canonical wheel
and independently rebuilt-sdist wheel (nine environments); strict Twine, RECORD,
archive/path/symlink/content/metadata audits, installed CLI/module checks,
conformance, real-consumer and Chromium search suites remain mandatory. Report
the actual test count, not a fixed target if tests are added. Preserve historical
evidence and dependency pins. Record exact-head hosted CI and remaining limits
in the PR; only complete qualification warrants `READY_FOR_MAINTAINER_REVIEW`.

Current results: [GNATDOC-024 evidence](evidence/gnatdoc024/README.md). The older
procedures below are historical release records, not current version identities.
Final public assets must be freshly regenerated and audited from the eventual
approved **merged-main** source; PR-head preparation archives are not assumed
identical. The maintainer-led policy below applies without extra approval roles.

## Maintainer-led release governance (current repository policy)

This is a maintainer-operated project. The repository maintainer makes PR merge,
qualification-exception and release decisions, subject to actual GitHub branch
rules and any applicable external obligations. A PR comment or maintainer merge
action is a sufficient decision record; separate release-authority appointments,
signed declarations, approval dossiers, repeated permission requests, and a
mandatory independent human reviewer are **not** repository requirements.
Technical peer review is welcome, but is not an additional gate unless required
by an applicable external commitment or GitHub rule. An agent's report is
evidence, not a human review or an assertion that the maintainer approved it.

**Do not remove objective technical gates:** required CI, regression/security
checks, version/source provenance, archive and installed-content audits, browser
compatibility where applicable, and checksums remain mandatory. Failed or
unexplained tests or content mismatches block the change. For documentation-only
edits, record source/runtime input identity and run required exact-head CI;
repeat expensive functional campaigns only if relevant inputs or contracts changed.
A maintainer may merge after these requirements and applicable GitHub rules pass;
no extra READY_FOR_INDEPENDENT_REVIEW or multi-role approval ceremony is needed.

### Expired hosted publisher artifact policy

A GitHub Actions artifact can expire under retention settings. Expiration is an
evidence-availability issue, not proof of a compatibility defect. If an expired
published-site artifact cannot be freshly retrieved, a maintainer may accept
**documented alternative evidence** for that acquisition requirement, provided
it includes all of the following:

1. Source/build/artifact/deploy provenance from original authenticated run logs
   and deployment records, with immutable revision and recorded digest identities.
2. Fresh verification of available original-run corroborating artifacts (keeping
   each artifact's identity distinct); never relabel a review ZIP as a Pages ZIP.
3. Fresh live HTTPS body/hash verification of the complete approved published-file
   inventory, before and after applicable browser checks, plus source/router/native
   contract and deployment identity verification.
4. A complete record of missing historical evidence, observed limitations and
   any unclassified differences. Cached bytes are not a fresh GitHub download.

If the provenance or published-content parity cannot be established, **stop**.
The maintainer records a concise, scope-specific acceptance or rejection in the
PR; no reconstruction of an unattested historical runner, special release-authority
appointment, or second approval dossier is required. This alternative **does not**
establish reacquisition of the expired artifact. It does not waive any other
technical gate or imply permission to publish.

## GNATDOC-020: preparation only

GNATDOC-020 is a preparation PR, not a publication event. While it remains
under review, do not tag, publish, deploy, or migrate consumers. The maintainer
may merge it when the technical gates above, applicable GitHub requirements and
any documented publisher-alternative review are satisfied. Never add publishing
credentials to a PR workflow. Historical evidence and prior blocker reports
remain preserved under
[`docs/evidence/gnatdoc020/`](evidence/gnatdoc020/README.md).

Require the freshly fetched starting main commit
`8527052b43af06a5fefd74428a07342022469ff3`, tree
`6a63cef9f131e08069d8a4a01329e80e2cf7f634`, the three feature merge ancestors,
and successful merged-main workflow `40628001480`, all six mandatory jobs.
If main advances, reconcile without rewriting published preparation history.
Run exact-head CI and repeat affected qualification when relevant technical
inputs change. Preserve historical feature evidence.

All active authorities must say `0.1.2`: project/module/distribution/CLI,
wheel METADATA and dist-info, sdist root/PKG-INFO/egg-info, generated manifests,
auditor and provenance. Keep Python >=3.11 (3.11/3.12/3.13), GNATdoc HTML 26.0.0,
Apache-2.0, dependency-free core, `py3-none-any`, optional
`markdown-it-py==3.0.0` and `mdurl==0.1.2`. Node is a test prerequisite only.

Retain all 653 predecessor test identities and run the complete suite in all
nine Python × source/canonical-wheel/rebuilt-sdist-wheel environments, zero
failures/errors/unexpected skips. Installed campaigns use isolated non-editable
environments outside the checkout, unset `PYTHONPATH`, verify imports and versions,
all bundled bytes, four conformance profiles, source/native and mutation controls.
Build from a clean immutable Git snapshot, audit archive safety before extraction,
rebuild from that independently extracted sdist, verify full member identities,
wheel RECORD hashes/sizes, license/entry point/dependencies and Git source inventory.
Keep original/rebuilt archives, logs, tool versions, SHA-256 and provenance.

Independently compare at least 26 complete profiles and relevant opt-ins against
both merged GNATDOC-019 and actual publicly downloaded v0.1.1. Use
`scripts/compare_release_outputs.py`: merged-main permits only `enhancer_version`;
official default-router profiles additionally permit the approved navigation
asset and its manifest hash. Other official profiles permit only the version.
Custom themes and external stable bookmarks are merged-source comparisons, not
official-v0.1.1 capabilities. Unclassified differences block preparation.

Requalify pinned authentic consumer inputs, refreshed Imgproc PR #81, source/native
declarations, exact external destinations, 25 Core summaries/102 links/242 incoming
references, guides, compiled examples, warning/coverage ratchets, determinism,
idempotence and Chromium matrix. Custom-theme computed style parity, stable/direct/
mixed/_top external policies and default-router real Back/Forward are independent
gates. Synthetic `pageshow` is not BFCache certification. Freshly determine the actual Core deployment, not main: source/workflow,
available original-run artifact identities, complete 209-member authority
reconciliation, approved Core-v1 router, source/native profiles, symbol index,
and HTTPS bodies/origin/redirect policy before and after browsers. An expired
Pages artifact may use the documented alternative-evidence policy above.
Changed referenced contracts require explicit technical reconciliation and a
maintainer disposition; they are not cleared by a policy exception.

The exact final pushed head must pass all six source/wheel hosted jobs. Download
all three candidates by immutable artifact ID; verify GitHub ZIP digest, internal
SHA256SUMS, head/tree provenance, archive members, RECORD, installed modules/assets
and independently rebuilt-sdist contents. Evidence-only commits require proving
distribution inputs unchanged **and** exact-final-head hosted/archive reruns.
Report `READY_FOR_MAINTAINER_REVIEW` when the applicable technical gates pass;
otherwise record the precise pending/blocked disposition and unexecuted gates
honestly. Independent human approval is optional unless independently required
by a GitHub rule or external obligation.

## Post-merge v0.1.2 GitHub release (maintainer-initiated)

1. Require maintainer review and merge of GNATDOC-020, respecting GitHub-required
   checks and approvals. Record the reviewed PR head/tree and actual merged source
   commit/tree. Merging alone does not authorize publication.
2. Require successful exact-merged-main hosted CI, all six jobs, and independently
   inspect its artifacts. Earlier PR-head success is not merged-main success.
3. Rebuild from a clean immutable snapshot of that exact approved merged source:
   `python -m build --wheel --sdist`, then `python -m twine check --strict dist/*`.
   Produce `ada_gnatdoc_enhancer-0.1.2-py3-none-any.whl` and
   `ada_gnatdoc_enhancer-0.1.2.tar.gz` and retain the full regular-file Git inventory.
4. Complete archive, nine-environment installed-package, two-baseline compatibility,
   authentic consumer/security and real-browser qualification again. Rebuild the
   wheel from audited extracted sdist and compare complete members, not compressed
   archive hashes. No unclassified difference or missing gate is permitted.
5. Run `scripts/record_candidate_provenance.py` with maintainer-confirmed
   `--expected-source-commit` and `--expected-source-tree`, explicit repository,
   source, wheel, sdist and rebuilt paths. Prepare final `release-provenance.json`;
   its `publication_authorized: false` records that the audit itself is not approval.
   Keep the subsequent publication authorization separately. Do not infer source
   approval from candidate contents or self-assert final identities inside a commit.
6. Prepare exactly four public assets: wheel, sdist, `release-provenance.json`,
   and `SHA256SUMS` covering the other three. Generate **new** hashes for the exact
   final bytes. Never carry preparation hashes forward if merged source identity
   changes. Retain rebuilt archives and audit logs separately as qualification inputs.
7. The maintainer verifies final source, qualification and all four asset identities
   and explicitly authorizes publication before creating an annotated `v0.1.2`
   tag. No separate approval-role ceremony is required. Stop on an existing
   conflicting tag; never move or replace tags or v0.1.1 assets.
8. Verify annotation, tag-object SHA, peeled commit and source tree with
   `git cat-file -t v0.1.2` and
   `git rev-parse v0.1.2 v0.1.2^{commit} v0.1.2^{tree}`; verify signatures if required.
9. Only then publish the GitHub release with **exactly** the four qualified assets.
   Release notes must explain opt-ins, default-router change, pristine regeneration,
   version-bound manifests, JS-disabled stable limitations and adoption boundaries.
10. Independently download all four public assets, verify checksums and tag/source,
    and freshly install wheel and sdist non-editably in isolated environments outside
    source. Verify CLI/module/distribution, bundled content, complete tests and
    conformance. Record URLs and logs. Do not silently replace defective release bits.

PyPI and Alire remain explicitly out of scope. Toolkit release does not approve
consumer production adoption or Pages deployment. Missing exact-source CI,
source/archive drift, changed publisher contract, failed tests or browsers,
unapproved differences, credentials in PR workflows or incomplete evidence are
mandatory stop conditions, not waivers.

## Historical v0.1.1 publication procedure (GNATDOC-015)

The historical steps below describe earlier release tasks, not additional
current-repository approval roles. The maintainer-led governance above applies
to current and future release decisions; historic published evidence is unchanged.

GNATDOC-015 authorizes release preparation only. Leave its PR open, non-draft,
unmerged and with auto-merge disabled. The following publication steps require a
**subsequent explicitly authorized task**. No PyPI or Alire publication is
authorized. Never add publishing credentials to a PR workflow.

1. Require independent approval and merge of GNATDOC-015. Record the reviewed
   final PR head/tree and the actual merged-main commit/tree. Reconcile changes
   since starting main `5ac7be66d23169dba7f9d13187a3eec5c8caee3c`, tree
   `fd6c94ed68e0e9e70e48e0b8ac6e26952e9d4f10`.
2. Require all six Python 3.11–3.13 source/wheel jobs on the **exact merged-main
   commit**, not a previous PR run. Retain run URLs, SHA, jobs and conclusions;
   download CI artifacts and inspect actual content/digests.
3. Build official distributions from a clean checkout or `git archive` of that
   exact approved merged source. Inventory source bytes against its Git tree.
   Record Python patch versions, pip, build, setuptools (including isolated build
   backends), twine, Node.js, Playwright and browser versions and complete logs.
   Run `python -m build --wheel --sdist --outdir /absolute/candidate`, producing
   exactly `ada_gnatdoc_enhancer-0.1.1-py3-none-any.whl` and
   `ada_gnatdoc_enhancer-0.1.1.tar.gz`; run `python -m twine check --strict` on both.
4. Independently audit complete archive membership and paths before extraction:
   reject symlinks, hardlinks, devices, FIFOs, sockets, duplicates and traversal.
   Extract the sdist, rebuild its wheel and run `scripts/check_distributions.py`
   with `--source`, `--wheel`, `--sdist` and `--rebuilt` absolute paths. Require
   exact source/module/CSS/JavaScript identity, complete tests/fixtures including
   GNATDOC-014, and exclusion of generated products/large historical evidence.
   Keep Python `>=3.11`, Apache-2.0, dependency-free core and the optional guides
   pins unchanged. Compare complete content, not compressed archive bytes.
5. Independently requalify all nine Python 3.11/3.12/3.13 × source/canonical
   wheel/rebuilt-sdist environments. Require all 576 retained tests plus added
   release tests, zero failures/errors/skips, security/mutation, native identity,
   generic-instance and authored-guide controls. Install both wheels non-editably;
   run outside the source checkout with `PYTHONPATH` unset. Run installed smoke,
   CLI help/version, bundled assets, dependency checks and four-profile conformance.
   Independently require source, wheel/sdist/rebuilt metadata, sdist directory,
   installed module/distribution, CLI and manifest versions all equal `0.1.1`.
6. Reconstruct default output using the **original official v0.1.0 installation**
   and equivalent pristine native inputs. Permit only `enhancer_version` changing
   to 0.1.1 in presentation metadata; no other output, native declaration, anchor,
   link, rendered source, default navigation or asset drift. Compare opt-in output
   with verified merged GNATDOC-014: exactly 586 `_top` attributes and unchanged
   destinations, apart from that same manifest-version transition.
7. Recheck read-only Imgproc PR #81 source/native/Core identities. Qualify both
   actual installed official and rebuilt wheels: 329 declarations and source-owned
   operation destinations, 586 external occurrences / 14 types, 350 local links,
   1,596/1,596 documented elements, two-copy determinism, idempotence and installed
   CLI `verify`. Execute fresh live Core HTTPS browser campaigns, 224 top-level
   traces each: exact visible declaration, direct fragments, mouse/keyboard,
   Back/Forward, JS on/off, desktop/mobile and light/dark. Recheck hosted bytes and
   deployment identity; Pages is mutable. Explicitly distinguish historical
   native evidence reuse from freshly executed checks. Do not modify PR #81;
   Core policy approval, authored-site parity, full consumer production browser/
   security qualification and deployment remain separate consumer gates.
8. Prepare `release-provenance.json` with approved source commit/tree, full source
   inventory, archive SHA-256 hashes/sizes, content inventories, toolchains,
   qualification results and hosted links. Authorize identities from approved
   source/review records, not an archive's own claims. Rebuild and requalify after
   any final source/evidence change; preparation hashes do not authorize merged
   release artifacts. Avoid self-referential commit/hash claims. Hash the exact
   wheel, sdist and provenance JSON in `SHA256SUMS`; record the checksum file's
   digest independently in the handoff.
9. Only after explicit release authorization and all gates, create **one annotated
   `v0.1.1` tag** at the approved source commit. Verify annotation/tag-object SHA,
   peeled commit and tree with `git cat-file -t v0.1.1` and
   `git rev-parse v0.1.1 v0.1.1^{commit} v0.1.1^{tree}`; verify signatures if policy
   requires them. Stop on a conflicting existing tag; never move/force-push tags.
10. Publish exactly the qualified wheel, sdist, `release-provenance.json` and
    `SHA256SUMS` on the GitHub release for that tag, not the rebuilt test wheel.
    Notes must explain opt-in/default behavior and consumer/publication boundaries.
11. Download all four public assets into a fresh directory. Independently verify
    hashes, sizes, tag/source identities and content inventories. Smoke-test public
    wheel and public sdist installations non-editably outside the checkout with
    `PYTHONPATH` unset: CLI/version, assets, verify and conformance. Record URLs/logs.
12. Preserve existing v0.1.0 tag/assets unchanged and recheck their identities.
    Never silently replace published bits; use the approved incident procedure.

Stop on dirty/unreviewed/superseded source, failed or missing exact-SHA CI,
archive/content/version drift, unexpected dependencies/assets, any failed
test/parity/source/native/browser gate, unavailable fresh execution represented as
completed, or unauthorized consumer/publication changes. Report
`HOSTED_CI_PENDING` if only CI remains; otherwise `CORRECTIVE_WORK_REQUIRED` with
the actual blocker. `READY_FOR_INDEPENDENT_REVIEW` requires every preparation
gate, not permission to publish.

## Historical v0.1.0 procedure (GNATDOC-013; retained, not current instructions)

GNATDOC-012 prepares a PR, not a tag, release, merge or registry publication.
This procedure requires independent approval after review. There is no automatic
publishing workflow; ordinary PR CI has read-only repository permissions.

## Source and hosted qualification

1. Review existing PR #14's GNATDOC-012R2 reconciliation against merged R3 main
   `524b7610e21e9a7b87e8e0761580ed59a3b0295c` (reviewed tree
   `90288aa10b7cc18989f595f8195d4c431129596f`), and confirm its ancestry.
   The original release head `d8d73eb677952ce83a8188b8c20a7c032580409e`
   predates R3; its 543-test evidence and artifact hashes are superseded, not
   authorization for the corrected candidate. Use the new source/artifact identities
   in `docs/evidence/gnatdoc012r2/`, never the historical GNATDOC-012 hashes.
   Record the final reviewed PR head **and tree** using `git rev-parse HEAD HEAD^{tree}`.
   Read [qualification evidence](release-0.1.0-qualification.md), hashes and
   [consumer boundaries](release-compatibility.md). Do not infer consumer adoption.
2. Require successful Python 3.11/3.12/3.13, installed wheel, extracted-sdist
   rebuilt-wheel and archive-audit jobs on that exact final SHA, not an earlier
   head. Record workflow URLs, run IDs, head SHA and conclusions. Download the
   retained CI artifacts. Verify their uploaded hashes independently.
3. After approved merge, record the exact merge/source commit and tree. If merge
   changes the reviewed tree, requalify it. Build from a clean detached checkout
   or `git archive` of that exact commit, never an editable developer worktree.
   Compare all inputs to the reviewed tree. Record Python, build frontend,
   backend versions and full build/install/test logs.

## Build and independently qualify

4. Run `python -m build --wheel --sdist --outdir /absolute/path/to/candidate`
   from the clean source. Expected release names:
   * `ada_gnatdoc_enhancer-0.1.0-py3-none-any.whl`
   * `ada_gnatdoc_enhancer-0.1.0.tar.gz`
   Use `python -m twine check --strict` for metadata/rendering validation.
5. For each Python 3.11, 3.12 and 3.13, create fresh isolated source, wheel and
   rebuilt-wheel qualification environments. Provide Node.js explicitly for the
   packaged JavaScript writer regressions; it is not a core runtime dependency.
   Require 564 distinct tests (561 retained plus three malformed-wheel regression
   contracts) with zero failures, errors or unexpected skips.
   Install the wheel non-editably in
   one. Extract the sdist, build a new wheel **from that extraction**, and
   install it non-editably in the other. Install the pinned guide extra in both.
   With `PYTHONPATH` unset and working directory outside the checkout, run CLI
   help/version, `scripts/test_installed.py`, the complete shipped test suite
   and four-profile conformance for each installation. Verify optional dependency
   versions, installed module paths, native preservation, mutation tests and
   real Core/browser campaigns or explicitly reviewed pinned evidence reuse.
6. Run `scripts/check_distributions.py --source /absolute/source --wheel
   /absolute/candidate.whl --sdist /absolute/candidate.tar.gz --rebuilt
   /absolute/rebuilt.whl`. Retain its module/asset identities and archive inventory.
   Core has no runtime dependencies; `guides` pins markdown-it-py 3.0.0 and mdurl
   0.1.2. LICENSE must be included with SPDX Apache-2.0 metadata. CLI, module,
   source metadata and installed metadata must all report `0.1.0`.
7. Hash the exact upload artifacts with SHA-256 and write `SHA256SUMS`. Record
   filenames, byte sizes, source commit/tree and audit output in a release
   Candidate hashes in GNATDOC-012R2 identify those candidate files;
   rebuilding for a merged commit requires **new** hashes. Compressed archives
   are not promised byte-identical across builds. Compare installed modules and
   assets independently; never substitute one archive's hash for another.

## Authorized tag and GitHub release

8. Only with explicit GNATDOC-013 authorization, create an annotated `v0.1.0`
   tag at the qualified source commit (sign if the approved policy requires it).
   Record the tag-object SHA, peeled commit and tree. Confirm
   `git rev-parse v0.1.0^{commit} v0.1.0^{tree}` matches the reviewed identities;
   validate annotation/version and signature if signed. Stop if a tag already
   exists with a different identity. Never move, replace or force-push a tag.
9. Publish a GitHub release against that verified tag, uploading the exact wheel,
   sdist, `SHA256SUMS` and source/qualification manifest. Release notes must link
   evidence, supported GNATdoc/Python versions, optional dependencies, known
   R3 symbol-only canonicalization correction, migration instructions and exclusions.
   Do not publish PyPI or Alire as part of this procedure.
10. Download the **published** artifacts to another clean directory, verify hashes
    and tag/source identities, and repeat non-editable wheel/sdist installations,
    `--help`, `--version` and installed smoke/conformance from outside the source.
    Record URLs and logs. If a published defect is found, follow the approved
    incident/yank/superseding-release policy; do not silently replace release bits.

## Mandatory stop conditions

Stop for dirty/unreviewed source; superseding work; version mismatch; failed or
missing exact-SHA hosted CI; missing/tampered artifacts or evidence; archive
identity/content drift; unexpected dependency/path/build products; any failed
test, byte-parity, source/native inventory/destination or determinism gate; an
unavailable real campaign represented as reproduced; unauthorized consumer or
router changes; unapproved known limitations; or tag/source mismatch. Retain
logs and report `CORRECTIVE_WORK_REQUIRED` (or `HOSTED_CI_PENDING` when only CI
is outstanding). Never treat green synthetic conformance as full-site proof.

Any future release automation needs an explicitly authorized release event and
trusted reviewed source. Untrusted PR execution must never obtain publication
credentials or publish artifacts as releases.