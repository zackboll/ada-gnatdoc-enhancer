# Hosted qualification (GNATDOC-CI-004)

## Trigger policy

| Event | Full qualification | Source checked out |
| --- | --- | --- |
| Ordinary feature-branch push (with or without an open PR) | No push run | — |
| PR opened, synchronized or reopened (any base, no path filter) | Yes | Event's PR head SHA |
| Push to `main`, including a merge | Yes | Event SHA on `main` |
| Push to `release/**` | Yes, in addition to PR qualification | Event SHA on the release branch |
| Tag push (any tag) | Yes | Tagged source |
| Manual dispatch | Yes, on request | SHA selected by GitHub for the requested ref when dispatched |

All enabled events run the same jobs, including aggregates, under the same
workflow and check names. No gate is replaced by a no-op success, skipped based
on event, or satisfied by an earlier run. The PR's workflow definition comes
from GitHub's prospective merge, but every candidate checkout explicitly uses
the PR **head** SHA, not the prospective merge SHA. The two trees must agree
before merging. The post-merge run qualifies the resulting `main` commit on
its own, even when its tree equals the reviewed head tree.

For a standalone branch that has no PR, a maintainer can use the Actions UI
**Run workflow** menu or run:

```sh
gh workflow run ci.yml --repo zackboll/ada-gnatdoc-enhancer --ref "$branch"
```

Record the resulting run ID, event, head and tree; check them against the
intended commit because the branch can move between selection and dispatch.
Manual qualification is supplemental: it does not replace a PR run, a `main`
push run, or either of the required historical release-candidate runs. The
workflow must exist on the default branch for dispatch to be available.

GitHub evaluates a push with the workflow on that ref. Branches still carrying
the old unfiltered workflow can still launch a push run until updated. Do not
rebase existing qualification heads just to roll out these filters. Skip-CI
markers, merge conflicts, and fork runs awaiting approval can also leave a PR
without results; none counts as qualification.

## Before accepting a development candidate

GitHub reported no branch protection, ruleset, required contexts, or merge
queue on `main` during the audit. Check contexts still come from GitHub Actions;
unchanged PR triggering and check names preserve their availability. There is
no server-side merge block to rely on. Use the following maintainer procedure
from a trusted checkout, not a copy of the checker supplied by an unreviewed PR:

1. Record the independently reviewed full head SHA and the expected job
   inventory from the reviewed workflow (`source-view`: 18 jobs after #60;
   `examples`: 27 jobs with #62). Select the PR's qualification run ID, not a
   push or dispatch run, and require one complete successful attempt with
   every expected job successful. A green aggregate or a green check on another
   SHA is not sufficient. Do not combine partial reruns or evidence across
   runs. If partial reruns are insufficient, rerun **all** jobs.
2. Run `python scripts/check_ci_candidate.py PR RUN REVIEWED_HEAD INVENTORY`
   immediately before merging. It checks the repository, workflow, PR
   association, event, run/attempt, expected jobs, exact head and tree, and
   verifies the prospective merge parents against the current base and head.
   It rejects missing or ambiguous PR association in the API (fork or deleted
   branches can lack it), a changed snapshot, unavailable metadata, or a
   differing prospective merge tree. The API's PR association is not an
   immutable record of the event-time base. Use the checked-out head/tree as
   the qualification subject and verify the current prospective merge. If that
   merge tree differs, update the branch and qualify and review the new head.
   Do not fall back to matching just a branch name or check name.
3. Record the checker result and serialize changes to `main` during the final
   check and merge. Use GitHub's merge-commit option with the reviewed head
   guard (`gh pr merge PR --merge --match-head-commit REVIEWED_HEAD`). The
   head guard does not lock `main`; stop and recheck if the base changes.
   This is a maintainer control, not an atomic GitHub enforcement rule. If
   native required checks or a merge queue are adopted, validate those settings
   separately before relying on them.
4. Confirm the actual merged tree equals the reviewed tree. Record and require
   the full, successful `push` run on `main` for the actual merged SHA and tree
   before treating the integrated result as qualified. Manual dispatch or PR
   evidence cannot take its place.

## Cancellation and releases

Do not add automatic concurrency cancellation in this change. Grouping by
branch or PR can replace pending runs even with `cancel-in-progress: false`;
same-PR campaigns can also depend on an incomplete run's eventual evidence.
Completed evidence remains subject to the original retention policy, not to
whether a newer commit exists. If manual cancellation is considered later,
first confirm the specific run is incomplete and superseded by a new head, is
ordinary PR work (not main, release, tag or dispatch), and is not reserved or
needed by another campaign. Leave both runs of #58 and #62 untouched. Do not
delete completed runs or artifacts to reclaim runner capacity.

Release branch pushes, release PRs, tag qualification, and merged-main
qualification stay in place. The frozen release evidence, auditors, authorities
and two-exact-head release acceptance rule are unchanged. The development PR
checker is not a release auditor. [Issue #61](https://github.com/zackboll/ada-gnatdoc-enhancer/issues/61)
tracks future-release audit work; this policy does not waive or replace it.

## Audit evidence

The old `push` trigger covered every branch and tag; `pull_request` used its
default activities and `workflow_dispatch` was available (no dispatch runs
found in the audit). Run metadata and the checkout expression identify the
following same-head/same-tree pairs. Each pair is two distinct runs, not two
attempts of one run:

| Candidate | PR run | Push run | Commit / tree |
| --- | --- | --- | --- |
| #60 | [51731544363](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51731544363) | [51731516742](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51731516742) | `91e30d4` / `55e1b28` |
| #62 | [51890877929](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51890877929) | [51890873325](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51890873325) | `4047a5c` / `7c4ba58` |
| #58 | [51893755639](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51893755639) | [51893749952](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51893749952) | `5e411c5` / `fb65ac4` |
| v0.1.11 release #59 (retained pair) | [51494886082](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51494886082) | [51494873020](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51494873020) | `0e25aa6` / `5df2841` |

The completed #60 runs each had 18 successful jobs and 15 artifacts. Summing
job start-to-completion times (not queue or workflow wall time) gives 46,097
runner-seconds (PR) and 42,006 (push), so dropping the duplicate push would
have saved **47.7%** of that pair's runner time. This is an estimate from
existing job durations, not a billing measurement or a claim about #58 or #62
completion times. The [#60 main run](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51889706061)
is a separate qualification of `233027f` with the same tree. The historical
[v0.1.11 main run](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/51724049011)
qualified `fab97ae` with the same tree as its release candidate, with 10
successful jobs and 7 artifacts; the tag push on that commit is also retained.