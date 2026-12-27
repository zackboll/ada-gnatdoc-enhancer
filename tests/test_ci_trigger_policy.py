"""Offline controls for qualification routing and exact-candidate acceptance."""

import copy
import importlib.util
import re
import unittest
from fnmatch import fnmatchcase
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('check_ci_candidate', ROOT/'scripts/check_ci_candidate.py')
ci = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ci)

HEAD, TREE, BASE, MERGE = ('a'*40, 'b'*40, 'c'*40, 'd'*40)
PR, RUN, ATTEMPT = 64, 100, 1
STARTED = '2026-12-26T04:00:00Z'


class TriggerPolicy(unittest.TestCase):
    def test_event_routing_with_no_pr_filters_or_concurrency(self):
        text = (ROOT/'.github/workflows/ci.yml').read_text()
        match = re.search(
            r"(?m)^on:\n  push:\n    branches: \[(.*)\]\n    tags: \[(.*)\]\n"
            r"  pull_request:\n  workflow_dispatch:\n\S", text)
        self.assertIsNotNone(match, 'expected filtered pushes and unfiltered PR/manual triggers')
        patterns = [pattern.strip(" '") for pattern in match[1].split(',')]
        tags = [match[2].strip(" '")]
        self.assertEqual((patterns, tags), (['main', 'release/**'], ['**']))
        self.assertNotRegex(text, r'(?m)^concurrency:')
        self.assertNotRegex(text, r'(?m)^    concurrency:')
        # For this restricted pattern set, fnmatchcase has the same behavior
        # as Actions: literal names and ** spanning any number of slashes.
        for kind, ref, expected in (
                ('branches', 'main', True), ('branches', 'release', False),
                ('branches', 'release/gnatdoc-v0.1.12', True),
                ('branches', 'release/maintenance/v1', True),
                ('branches', 'feature/ci', False), ('branches', 'fix', False),
                ('tags', 'v0.1.12', True), ('tags', 'archive/v0.1.11', True)):
            with self.subTest(kind=kind, ref=ref):
                filters = patterns if kind == 'branches' else tags
                self.assertEqual(any(fnmatchcase(ref, pattern) for pattern in filters), expected)

    def test_no_per_event_job_routing_or_mutable_checkout(self):
        text = (ROOT/'.github/workflows/ci.yml').read_text()
        self.assertNotRegex(text, r'github\.(event_name|ref|head_ref|base_ref)\b')
        checkouts = re.findall(r'(?m)^ *ref: (.+)$', text)
        self.assertTrue(checkouts)
        self.assertEqual(set(checkouts), {'${{ github.event.pull_request.head.sha || github.sha }}'})
        self.assertEqual(len(checkouts), text.count('uses: actions/checkout@'))


class CandidateAcceptance(unittest.TestCase):
    def setUp(self):
        def ref(name, sha):
            return dict(ref=name, sha=sha, repo=dict(full_name=ci.REPO))

        self.pr = dict(state='open', mergeable=True, merge_commit_sha=MERGE,
                       base=ref('main', BASE), head=ref('feature/current', HEAD))
        self.run = dict(id=RUN, workflow_id=ci.WORKFLOW_ID, event='pull_request',
                        head_repository=dict(full_name=ci.REPO), head_sha=HEAD,
                        head_commit=dict(tree_id=TREE), pull_requests=[dict(
                            number=PR, base=dict(ref='main', sha=BASE), head=dict(sha=HEAD))],
                        status='completed', conclusion='success', run_attempt=ATTEMPT,
                        run_started_at=STARTED)
        self.merge = dict(tree=dict(sha=TREE), parents=[dict(sha=BASE), dict(sha=HEAD)])
        self.jobs = [dict(name=name, run_id=RUN, run_attempt=ATTEMPT, head_sha=HEAD,
                          status='completed', conclusion='success', started_at=STARTED)
                     for name in sorted(ci.EXPECTED_JOBS)]
        self.responses = {
            f'pulls/{PR}': self.pr,
            f'git/commits/{HEAD}': dict(tree=dict(sha=TREE)),
            f'git/commits/{MERGE}': self.merge,
            'git/ref/heads/main': dict(object=dict(sha=BASE)),
            f'actions/runs/{RUN}': self.run,
            f'actions/runs/{RUN}/attempts/{ATTEMPT}/jobs?per_page=100':
                dict(total_count=len(self.jobs), jobs=self.jobs),
        }

    def check(self, api=None):
        with patch.object(ci, 'api', side_effect=api or self.responses.__getitem__):
            return ci.check_candidate(PR, RUN, HEAD)

    def test_complete_current_candidate_qualifies(self):
        self.assertEqual(self.check(), (BASE, TREE, ATTEMPT))

    def test_push_manual_wrong_workflow_and_unrelated_pr_are_rejected(self):
        for field, value in (('event', 'push'), ('event', 'workflow_dispatch'),
                             ('workflow_id', 99), ('pull_requests', []),
                             ('pull_requests', [dict(number=PR+1)]),
                             ('pull_requests', [dict(number=PR), dict(number=PR+1)])):
            with self.subTest(field=field, value=value), \
                    patch.dict(self.run, {field: value}), self.assertRaises(ValueError):
                self.check()

    def test_incomplete_or_unsuccessful_runs_are_rejected(self):
        for status, conclusion in (('in_progress', None), ('completed', 'cancelled'),
                                   ('completed', 'failure'), ('completed', 'skipped')):
            with self.subTest(status=status, conclusion=conclusion), \
                    patch.dict(self.run, status=status, conclusion=conclusion), \
                    self.assertRaisesRegex(ValueError, 'did not complete successfully'):
                self.check()

    def test_stale_head_wrong_run_tree_and_nonidentical_merge_are_rejected(self):
        for record, field, value, error in (
                (self.pr['head'], 'sha', BASE, 'differs from the reviewed SHA'),
                (self.run, 'head_sha', BASE, 'wrong run repository, head or tree'),
                (self.run['head_commit'], 'tree_id', BASE, 'wrong run repository, head or tree'),
                (self.run['pull_requests'][0]['base'], 'sha', HEAD, 'run PR metadata'),
                (self.merge['tree'], 'sha', HEAD, 'merge tree differs'),
                (self.merge['parents'][0], 'sha', HEAD, 'current base and reviewed head')):
            with self.subTest(field=field), patch.dict(record, {field: value}), \
                    self.assertRaisesRegex(ValueError, error):
                self.check()

    def test_job_inventory_rejects_missing_duplicate_extra_or_truncated_rows(self):
        path = f'actions/runs/{RUN}/attempts/{ATTEMPT}/jobs?per_page=100'
        for rows, count in ((self.jobs[:-1], len(self.jobs)-1),
                            (self.jobs[:-1] + [self.jobs[0]], len(self.jobs)),
                            (self.jobs[:-1] + [dict(name='unexpected')], len(self.jobs)),
                            (self.jobs, len(self.jobs)+1)):
            with self.subTest(count=count, last=rows[-1]['name']), \
                    patch.dict(self.responses, {path: dict(total_count=count, jobs=rows)}), \
                    self.assertRaisesRegex(ValueError, 'wrong job inventory'):
                self.check()

    def test_inventory_is_the_27_jobs_of_the_current_workflow(self):
        jobs = (ROOT/'.github/workflows/ci.yml').read_text().split('\njobs:\n')[1]
        self.assertEqual(set(re.findall(r'(?m)^  ([\w-]+):$', jobs)),
                         {name.split(' (')[0] for name in ci.EXPECTED_JOBS})
        self.assertEqual(len(ci.EXPECTED_JOBS), 27)
        self.assertLessEqual({'source-view-browser', 'examples-browser'}, ci.EXPECTED_JOBS)

    def test_missing_or_failed_aggregate_is_rejected(self):
        path = f'actions/runs/{RUN}/attempts/{ATTEMPT}/jobs?per_page=100'
        for name in ('source-view-browser', 'examples-browser'):
            others = [job for job in self.jobs if job['name'] != name]
            failed = dict(next(j for j in self.jobs if j['name'] == name), conclusion='failure')
            for rows, error in ((others, 'wrong job inventory'),
                                (others + [failed], 'not successful in this exact attempt')):
                with self.subTest(name=name, error=error), \
                        patch.dict(self.responses, {path: dict(total_count=len(rows), jobs=rows)}), \
                        self.assertRaisesRegex(ValueError, error):
                    self.check()

    def test_partial_rerun_cannot_carry_jobs_into_a_later_attempt(self):
        # GitHub relabels carried-over jobs with the new attempt number.
        self.run.update(run_attempt=2, run_started_at='2026-12-26T06:00:00Z')
        for job in self.jobs:
            job.update(run_attempt=2, started_at='2026-12-26T06:00:05Z')
        self.responses[f'actions/runs/{RUN}/attempts/2/jobs?per_page=100'] = dict(
            total_count=len(self.jobs), jobs=self.jobs)
        self.assertEqual(self.check(), (BASE, TREE, 2))
        with patch.dict(self.jobs[0], started_at=STARTED), \
                self.assertRaisesRegex(ValueError, 'carried over from an earlier attempt'):
            self.check()

    def test_job_rejects_wrong_attempt_sha_or_non_success(self):
        for field, value in (('conclusion', 'skipped'), ('conclusion', 'cancelled'),
                             ('run_attempt', ATTEMPT+1), ('run_id', RUN+1), ('head_sha', BASE)):
            with self.subTest(field=field, value=value), patch.dict(self.jobs[0], {field: value}), \
                    self.assertRaisesRegex(ValueError, 'not successful in this exact attempt'):
                self.check()

    def test_release_pr_is_not_accepted_by_development_checker(self):
        self.pr['head']['ref'] = 'release/v0.1.12'
        with self.assertRaisesRegex(ValueError, 'separate release audit'):
            self.check()

    def test_main_tip_must_match_the_pr_base(self):
        self.responses['git/ref/heads/main']['object']['sha'] = 'e'*40
        with self.assertRaisesRegex(ValueError, 'main moved'):
            self.check()

    def test_pr_or_run_change_during_verification_requires_recheck(self):
        for path, replacement, message in (
                (f'pulls/{PR}', dict(merge_commit_sha='e'*40), 'PR changed'),
                (f'actions/runs/{RUN}', dict(run_attempt=2), 'run was reattempted')):
            responses = [self.responses[path], dict(copy.deepcopy(self.responses[path]), **replacement)]

            def api(request):
                return responses.pop(0) if request == path else self.responses[request]

            with self.subTest(path=path), self.assertRaisesRegex(ValueError, message):
                self.check(api=api)


if __name__ == '__main__':
    unittest.main()