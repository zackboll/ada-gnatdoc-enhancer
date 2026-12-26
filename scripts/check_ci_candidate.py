"""Check one reviewed development PR candidate before merging (read-only)."""

import argparse
import json
import re
import subprocess
import sys


REPO = 'zackboll/ada-gnatdoc-enhancer'
WORKFLOW_ID = 387356475
EXPECTED_JOBS = frozenset({
    'nested-packages', 'search-browser', 'source-view-browser', 'examples-browser',
    *(f'{job} ({version})' for job in ('test', 'wheel')
      for version in ('3.11', '3.12', '3.13')),
    *(f'source-view-lane ({lane})' for lane in (
        'release-return', 'candidate-return', 'body-navigation', 'release-view',
        'historical-view', 'candidate-view', 'body', 'compiler')),
    'examples-release-replay', 'examples-legacy-chromium', 'examples-independent-chromium',
    *(f'examples-replay-qualification ({subject}, {mode})'
      for subject in ('successor', 'retained') for mode in ('normal', 'optimized')),
    *(f'examples-current-release ({mode})' for mode in ('normal', 'optimized')),
})


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{REPO}/{path}']))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pr_snapshot(pr, reviewed_head):
    require(pr['state'] == 'open' and pr['mergeable'] is True,
            'PR is not open and mergeable (or GitHub is still computing the merge)')
    require(pr['base']['repo']['full_name'] == REPO and pr['base']['ref'] == 'main',
            'expected a PR targeting this repository’s main')
    require(not pr['head']['ref'].startswith('release/'),
            'release PRs require the separate release audit')
    require(pr['head']['sha'] == reviewed_head, 'PR head differs from the reviewed SHA')
    return pr['base']['sha'], pr['head']['repo']['full_name'], pr['merge_commit_sha']


def verify_run(run, run_id, pr_number, head_repo, head, tree, base):
    require(run['id'] == run_id and run['workflow_id'] == WORKFLOW_ID
            and run['event'] == 'pull_request', 'expected the qualification PR run')
    require(run['head_repository']['full_name'] == head_repo and run['head_sha'] == head
            and run['head_commit']['tree_id'] == tree, 'wrong run repository, head or tree')
    associations = run['pull_requests']
    require(len(associations) == 1 and associations[0]['number'] == pr_number,
            'run metadata does not uniquely associate this run with the PR')
    pr = associations[0]
    require(pr['base']['ref'] == 'main' and pr['base']['sha'] == base and pr['head']['sha'] == head,
            'run PR metadata does not match the current base and reviewed head')
    require(run['status'] == 'completed' and run['conclusion'] == 'success',
            'qualification run did not complete successfully')


def verify_jobs(result, run_id, attempt, head, attempt_started):
    jobs = result['jobs']
    names = {job['name'] for job in jobs}
    require(result['total_count'] == len(jobs) == len(names) and names == EXPECTED_JOBS,
            f'wrong job inventory (missing: {sorted(EXPECTED_JOBS - names)}, '
            f'unexpected: {sorted(names - EXPECTED_JOBS)}; duplicates or truncation not allowed)')
    for job in jobs:
        require((job['run_id'], job['run_attempt'], job['head_sha'],
                 job['status'], job['conclusion']) == (run_id, attempt, head, 'completed', 'success'),
                f'{job["name"]}: not successful in this exact attempt and head')
        # "Re-run failed jobs" also lists carried-over successes under the new
        # attempt number, but they keep their original execution times.
        require(job['started_at'] >= attempt_started,
                f'{job["name"]}: carried over from an earlier attempt; rerun all jobs')


def check_candidate(pr_number, run_id, head):
    pr_path = f'pulls/{pr_number}'
    run_path = f'actions/runs/{run_id}'
    snapshot = pr_snapshot(api(pr_path), head)
    base, head_repo, merge_sha = snapshot
    tree = api(f'git/commits/{head}')['tree']['sha']
    run = api(run_path)
    verify_run(run, run_id, pr_number, head_repo, head, tree, base)
    attempt = run['run_attempt']
    verify_jobs(api(f'{run_path}/attempts/{attempt}/jobs?per_page=100'),
                run_id, attempt, head, run['run_started_at'])

    merge = api(f'git/commits/{merge_sha}')
    require([parent['sha'] for parent in merge['parents']] == [base, head],
            'prospective merge was not computed from the current base and reviewed head')
    require(merge['tree']['sha'] == tree, 'prospective merge tree differs from the qualified tree')
    latest = api(run_path)
    verify_run(latest, run_id, pr_number, head_repo, head, tree, base)
    require(latest['run_attempt'] == attempt, 'run was reattempted during verification')
    require(pr_snapshot(api(pr_path), head) == snapshot, 'PR changed during verification')
    require(api('git/ref/heads/main')['object']['sha'] == base, 'main moved; recheck the PR')
    return base, tree, attempt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pr', type=int)
    parser.add_argument('run', type=int)
    parser.add_argument('reviewed_head', help='full SHA independently reviewed for this PR')
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.reviewed_head):
        parser.error('reviewed_head must be a full commit SHA')
    try:
        base, tree, attempt = check_candidate(args.pr, args.run, args.reviewed_head)
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError) as error:
        print(f'NOT QUALIFIED: {error}', file=sys.stderr)
        return 1
    print(f'QUALIFIED SNAPSHOT: PR #{args.pr}, run {args.run}, attempt {attempt}, '
          f'head {args.reviewed_head}, base {base}, tree {tree}')
    return 0


if __name__ == '__main__':
    sys.exit(main())