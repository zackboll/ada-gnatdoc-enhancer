# Release hosted audit (GNATDOC-REL-025, issue #61)

`scripts/audit_release_hosted.py` audits hosted qualification for releases from
v0.1.12: **27 jobs and 25 artifacts**, the inventory in
[hosted qualification](hosted-qualification.md#job-and-artifact-inventory).
It does not replace or edit any earlier release auditor, authority or evidence.
The development checker `check_ci_candidate.py` checks one PR and no artifacts;
it is not a release audit.

A pass is evidence for review. It never authorizes publication, merging or
tagging, and it requires `publication_authorized: false` in every hosted
provenance and every report.

## Procedure

Run from a trusted checkout with `gh`, Git and Python 3.11 or later. Keep records
and reports outside the repository, on storage that survives the campaign.
Commit and tree IDs are full object IDs supplied by the review, never read from
the artifacts. The subject commits must exist in the local clone
(`git fetch origin`).

Download each run attempt once. `fetch` refuses to overwrite a directory.
Artifacts expire after 30 days.

```sh
audit=scripts/audit_release_hosted.py
python "$audit" fetch PUSH_RUN 1 "$evidence/push"
python "$audit" fetch PR_RUN 1 "$evidence/pr"
```

### 1. Release candidate, before merging

The release PR must still be open: this stage needs its prospective merge and
the run-to-PR association, which GitHub did not return for any closed PR run
inspected. It cannot be repeated after merging, so **keep its report and its
digest**.

```sh
python "$audit" candidate --contract REVIEWED_HEAD --head REVIEWED_HEAD --tree TREE --version 0.1.12 \
  --branch release/BRANCH --pr PR \
  --push-record "$evidence/push" --push-run PUSH_RUN --push-attempt 1 \
  --pr-record "$evidence/pr" --pr-run PR_RUN --pr-attempt 1 \
  --output "$evidence/candidate.json"
sha256sum "$evidence/candidate.json"
```

This requires two distinct successful runs, one `push` and one `pull_request`,
on the same `release/**` head and tree; an open, mergeable PR to `main`; the
prospective merge of the current `main` and that head, with the same tree; and
equal publication content in both runs. `main`, the PR and both runs are read
again after the artifact checks.

#### Retain the report and its digest before merging

`--output` is required for `candidate` and `merged`, and never overwrites a file.
The command prints the SHA-256 of the report it wrote; `sha256sum` must agree.
Before merging the release PR:

1. Keep `candidate.json`, unchanged, with the two saved records on storage that
   survives the campaign. Do not reformat, re-encode or re-save it: the digest
   covers its exact bytes.
2. Record the digest **apart from that storage**, for example in a comment on
   the release PR with the head, tree and both run IDs.

Later, take `CANDIDATE_SHA256` from that separate record. Do not recompute it
from the file you are about to verify, which would accept any change to it. A
report holds no digest of itself. The digest detects changes made after it was
recorded; it cannot show that the recorded report was honestly produced, so the
storage, the record and the auditing checkout must all be trusted.

### 2. Merged main, after the maintainer merges

```sh
python "$audit" fetch MAIN_RUN 1 "$evidence/main"
python "$audit" merged --contract REVIEWED_HEAD --head MERGED_SHA --tree TREE --version 0.1.12 \
  --record "$evidence/main" --run MAIN_RUN --attempt 1 \
  --candidate-report "$evidence/candidate.json" --candidate-report-sha256 CANDIDATE_SHA256 \
  --output "$evidence/merged.json"
sha256sum "$evidence/merged.json"
```

Here `--contract` stays the reviewed candidate head and `--head` is the merge
commit. The PR is expected to be merged by now; it does not have to be open.

The candidate report is parsed only if it has the recorded digest, and is then
rejected unless all of this holds (`passed: true` alone is not enough):

* exactly the expected fields, with no duplicate JSON keys;
* `stage: release-candidate`, a PR number, a `release/**` branch and full base,
  head and tree IDs;
* exactly two passing runs with distinct run IDs, one `push` and one
  `pull_request`, each with a valid attempt and the report's branch, head, tree
  and version;
* per run, 27 jobs with the required names and the 25 required artifacts, each
  with an ID not used elsewhere in the report, a positive size and member count
  and a SHA-256;
* equal publication content in both runs and the report;
* `publication_authorized: false` in the report and in both runs;
* the auditor and contract hashes of this audit.

The stage then requires a `push` run on `main`, other than the candidate runs,
for the actual merge of that PR, branch and head, with the audited base and
reviewed head as parents, the approved tree and version, and the same
publication content. `candidate` applies the same report rules to its own output.

The result says `qualifies: historical-merge` and binds
`candidate_report_sha256`. It qualifies that commit **whether or not `main` has
since moved**, and by itself never permits publication.

### 3. Release preflight, immediately before publication

Record the digest of `merged.json` apart from the file, as above. Then, as the
last step before publishing the tag or release:

```sh
python "$audit" preflight --contract REVIEWED_HEAD --head MERGED_SHA --tree TREE --version 0.1.12 \
  --merged-report "$evidence/merged.json" --merged-report-sha256 MERGED_SHA256
```

This verifies the merged-main report against its recorded digest, this auditor
and contract and the given commit, tree and version; requires its run attempt to
still be the latest successful one; and then reads `main` from GitHub. It fails
unless `main` is exactly the qualified merge. There is no override. Publishing
anything else needs a separate release policy, explicitly authorized; after a
failure, stop.

Publish only after `PREFLIGHT PASSED`, and check the remote once more in the
same shell command as the first publishing step, for example:

```sh
test "$(git ls-remote origin refs/heads/main | cut -f1)" = MERGED_SHA && git push origin refs/tags/v0.1.12
```

Run the preflight again after any delay or interruption. It cannot lock `main`,
so the maintainer must not merge into `main` while publishing. A preflight pass
still needs the maintainer's publication authorization.

### Single runs and negative controls

`run` audits one attempt (`--event`, `--branch`, `--record`, `--run`,
`--attempt`). It is offline and is **not release acceptance**. `controls` takes
the same arguments and requires 32 damaged copies of that passing record to be
rejected, each for its own reason.

## The contract revision

The auditor **executes** `check_distributions.py`, `examples_ci.py` and
`source_view_ci.py` as they are at `--contract`, and requires the audited commit
to carry those files and `ci.yml` unchanged. Name only an independently reviewed
revision; for a release this is normally the reviewed candidate head. The report
records the hashes of those four files and of the auditor.

`candidate`, `merged` and `preflight` also require the running auditor to be
byte-identical to `scripts/audit_release_hosted.py` at `--contract` and in the
audited commit, and a retained report must carry the same auditor and contract
hashes. **There is no migration between auditors or contracts.** Use the same
reviewed revision for all three stages; keep its checkout with the evidence. If
it has to change after `candidate`, stop: the retained report will be rejected,
and a new release candidate has to be qualified.

The job and artifact names, the eight source-view and nine examples lanes, their
file counts, the 869-file examples aggregate, the browser evidence file names
and the replay identity are fixed in the auditor itself. A release that changes
any of them needs a reviewed auditor change.

## What is checked

| Area | Requirement |
| --- | --- |
| Run | Exact repository, workflow ID, path and name, event, branch, run, attempt, head and tree; completed successfully; still the latest attempt. |
| Jobs | Exactly the 27 names, all successful in that attempt, none started before it. Steps may be skipped only in the matrix jobs with per-lane conditions; both aggregate gates' steps must have succeeded. |
| Artifacts | Exactly the 25 names with unique IDs, not expired, from that run and source, created while their job ran; size and SHA-256 equal to GitHub's; safe ZIP members, parseable JSON and PNG signatures. |
| GitHub agreement | `candidate` and `merged` compare the saved job and artifact records with GitHub again, so deleted, expired or replaced artifacts fail. |
| Distributions | Version; `publication_authorized: false`; source commit, tree and every file identity equal to Git; `SHA256SUMS`; the content audit repeated on the wheel and sdist; equal decompressed contents on 3.11, 3.12 and 3.13. |
| Source view | Each of the eight lane manifests with its pinned steps and files; the aggregate holds exactly the union of the lanes, byte for byte, plus their manifests. |
| Examples | Each of the nine lane manifests and layouts; the aggregate holds exactly the union of the lanes, byte for byte. |
| Replay | Report SHA-256 `3fa253fe6a5843dc3af264624672f66d089a4807e34d531ea58c7203d95488b7`; 17 publications, 1,688 publication files, 1,689 file hashes with the report; all three authorities agree; subject `9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, tree `75b4918e6a66670fd7ce1181ed208ca6f93043b9`. |
| Search and OpenCL | Exact file names, passing browser reports, and equal deterministic normal and optimized OpenCL qualification. |

The independently rebuilt wheel is not uploaded. Its member hashes and archive
identity are checked against the hosted provenance and content audit, but the
auditor cannot read its bytes.

Partial reruns are rejected. After a failure, rerun **all** jobs, and audit that
attempt alone. Reusing evidence from a partial rerun is deferred to issue #64.

A full rerun has not been observed. The three `wheel`, `nested-packages` and
`search-browser` uploads do not set `overwrite: true`, so a second attempt may
fail to upload or list duplicate artifact names, which the auditor rejects. If
that happens, qualify a new run instead of relaxing the audit.

## Limitations of retained evidence

* Hosted artifacts expire 30 days after upload. `candidate` and `merged` compare
  the saved records with GitHub, so both fail once an audited run's artifacts
  have expired, even with every ZIP saved. Merge and audit merged main in time;
  a saved copy does not replace the live comparison.
* `merged` does not download or compare the candidate runs again. It relies on
  the retained report and its recorded digest.
* `preflight` does not repeat the artifact audit and does not need unexpired
  artifacts. It relies on the retained merged-main report.
* A newer attempt of an audited run, including a full rerun of all jobs, makes
  the earlier attempt unusable. Whether a full rerun of this workflow can
  complete and be audited is unmeasured, as described above.

## Publication content and run metadata

Between runs, only publication content must match:

* decompressed wheel and sdist members (without the wheel `RECORD` and the
  build backend's `Generator` line, which are checked within each run);
* source-view `publication.json` files;
* examples `release-compatibility.json`, `subject.json` and
  `qualification.json`;
* the replay publications and the OpenCL qualification.

Not compared: ZIP and tar compression, artifact IDs and digests, lane manifests,
run IDs, timings, commit-bearing provenance, screenshots, browser captures and
logs, compiler ledgers and `.ali` files. These are still checked within their
own run.

## Qualification results

Measured on 2026-12-27 against retained GitHub records, without restarting or
dispatching any workflow. Each run is audited against its own commit as the
contract revision. These runs qualified v0.1.11 development sources; they are
calibration, not v0.1.12 evidence.

| Run | Source | Event | Head / tree | `run`, normal and `-O` | `controls` |
| --- | --- | --- | --- | --- | --- |
| [51890877929](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51890877929) | #62 | PR | `4047a5c` / `7c4ba58` | pass | 32 rejected, normal and `-O` |
| [51890873325](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51890873325) | #62 | push | `4047a5c` / `7c4ba58` | pass | 32 rejected, normal and `-O` |
| [51984101673](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51984101673) | #63 | PR | `1dfef7c` / `3e1b8ff` | pass | 32 rejected, normal and `-O` |

* The #62 PR and push runs have equal publication content. Their release
  archives, lane manifests, ledgers, `.ali` files and captures differ, as
  expected for run metadata.
* The job check rejects the interim 18-job run 51731544363 and the 10-job
  v0.1.11 runs 51494873020, 51494886082 and 51724049011. The interim 18/15
  contract is not supported: #62 is on `main`.
* The GitHub agreement check accepted the three records above and rejected a
  copy of each with one artifact marked expired.
* `candidate`, `merged` and `preflight` are exercised only by the synthetic
  controls in `tests/test_release_hosted_audit.py`. No 27-job `release/**` pair
  exists yet.
* No retained run has a second attempt, so attempt handling is also exercised
  only synthetically.

### Handoff correction (GNATDOC-REL-025-R1)

The independent review of `0106cd9` found that `merged` accepted a candidate
report with no runs, two copies of the push run, a failed run, an authorizing
flag or other auditor and contract hashes. The rules under
[merged main](#2-merged-main-after-the-maintainer-merges) now reject each.

Measured on 2026-12-29 with the corrected auditor, on retained records, normal
and `-O`:

* all three runs above, merged-main run
  [52177986965](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/52177986965)
  (`9b60f83` / `3e1b8ff`) and PR #65 run
  [52182608410](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/52182608410)
  (`0106cd9` / `8067408`) pass `run`, and each has all 32 damaged copies rejected;
* the handoff rules accept the five authentic run reports. They also accept the
  #62 push and PR reports assembled into a candidate report with a substituted
  `release/` branch name and placeholder base, and reject it with the push run
  twice. This is a shape check, **not a candidate qualification**.

The v0.1.11 campaign's `hosted_audit.py` and workstation evidence were not
found on this workstation and are not recreated. GitHub's records of those runs
were saved separately, labelled as retrieved later.
