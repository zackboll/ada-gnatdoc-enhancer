"""Offline controls for the release hosted auditor (issue #61).

The record is synthetic: 27 jobs and 25 artifacts with small inventories. The
real lane checkers run on it with their evidence pins replaced; the archive
content audit is stubbed. Retained hosted runs exercise the real pins.
"""

import base64
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('audit_release_hosted', ROOT/'scripts/audit_release_hosted.py')
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)

HEAD, TREE, BASE, MERGE, MERGED = (c*40 for c in 'abcde')
VERSION = '9.9.9'
BRANCH = 'release/v9.9.9'
PR, PUSH_RUN, PR_RUN, MAIN_RUN = 70, 100, 200, 300
STARTED, UPLOADED, DONE = '2027-01-01T00:00:00Z', '2027-01-01T00:01:00Z', '2027-01-01T00:02:00Z'
PNG = b'\x89PNG\r\n\x1a\n'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True).encode()


def names_digest(names):
    return sha(''.join(n+'\n' for n in sorted(names)).encode())


def view_files(lane):
    files = {f'{lane}/publication.json': encode(dict(lane=lane))}
    if lane == 'body':
        files[f'{lane}/unit.ali'] = b'ALI\n'
    return files


def contract():
    """The checked-in lane rules with their evidence pins replaced by small ones."""
    value = audit.load_contract({path: (ROOT/path).read_bytes() for path in audit.CONTRACT})
    dist, views, examples = value.distributions, value.source_view, value.examples
    dist.VERSION, dist.STEM = VERSION, 'ada_gnatdoc_enhancer-'+VERSION
    for lane, spec in views.LANES.items():
        files = view_files(lane)
        spec.update(count=len(files), names=names_digest(files), steps=(), files=(lane+'/*',))
    examples.BROWSER_PATHS = {prefix: names_digest(['shot.png', 'result.json'])
                              for prefix in ('capture-evidence', 'example-evidence')}

    def reproduced(source, wheel, sdist, rebuilt):
        return dict(version=VERSION, archives={label: dict(name=p.name, sha256=sha(p.read_bytes()))
                                               for label, p in [('wheel', wheel), ('sdist', sdist),
                                                                ('rebuilt_wheel', rebuilt)]})

    dist.audit = reproduced
    return value


def source_files():
    names = {'pyproject.toml': f'[project]\nversion = "{VERSION}"\n'.encode(),
             'src/ada_gnatdoc_enhancer/__init__.py': f"__version__ = '{VERSION}'\n".encode(),
             **{path: (ROOT/path).read_bytes() for path in audit.CONTRACT}}
    return {name: ('100644', hashlib.sha1(data).hexdigest(), data) for name, data in names.items()}


def rows(mapping):
    return {n: dict(sha256=sha(d), bytes=len(d)) for n, d in mapping.items()}


def bundle(dist, files, expect, generator='setuptools (1.0)'):
    """One wheel-job artifact built from the synthetic subject."""
    info = dist.STEM+'.dist-info/'
    wheel_name, sdist_name = dist.STEM+'-py3-none-any.whl', dist.STEM+'.tar.gz'
    content = {'ada_gnatdoc_enhancer/__init__.py': files['src/ada_gnatdoc_enhancer/__init__.py'][2],
               info+'METADATA': f'Metadata-Version: 2.4\nVersion: {VERSION}\n'.encode(),
               info+'WHEEL': f'Wheel-Version: 1.0\nGenerator: {generator}\nTag: py3-none-any\n'.encode()}
    record = ''.join(f'{n},sha256={base64.urlsafe_b64encode(hashlib.sha256(d).digest()).rstrip(b"=").decode()},'
                     f'{len(d)}\n' for n, d in content.items())
    content[info+'RECORD'] = (record+info+'RECORD,,\n').encode()
    packaged = {name: data for name, (_, _, data) in files.items()}
    wheel, sdist = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(wheel, 'w') as archive:
        for name, data in content.items():
            archive.writestr(name, data)
    with tarfile.open(fileobj=sdist, mode='w:gz') as archive:
        for name, data in packaged.items():
            member = tarfile.TarInfo(f'{dist.STEM}/{name}')
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    archives = {wheel_name: wheel.getvalue(), sdist_name: sdist.getvalue()}

    audited = dict(version=VERSION, archives={
        label: dict(name=name, sha256=sha(archives[name])) for label, name in
        [('wheel', wheel_name), ('sdist', sdist_name), ('rebuilt_wheel', wheel_name)]})
    entries = {'rebuilt_wheel': dict(audited['archives']['rebuilt_wheel'], members=rows(content))}
    for label, name, members in [('wheel', wheel_name, content),
                                 ('sdist', sdist_name, {f'{dist.STEM}/{n}': d for n, d in packaged.items()})]:
        entries[label] = dict(name=name, bytes=len(archives[name]), sha256=sha(archives[name]),
                              members=rows(members))
    provenance = encode(dict(
        schema_version=1, release_version=VERSION, publication_authorized=False,
        expected_source_commit=expect['head'], expected_source_tree=expect['tree'],
        source_files={n: dict(git_blob=b, git_mode=m, **rows({n: d})[n]) for n, (m, b, d) in files.items()},
        archives=entries, distribution_content_audit=audited))
    sums = ''.join(f'{sha(d)}  {n}\n' for n, d in [*archives.items(), ('release-provenance.json', provenance)])
    return {**{audit.DIST+n: d for n, d in archives.items()},
            audit.DIST+'release-provenance.json': provenance, audit.DIST+'SHA256SUMS': sums.encode(),
            audit.CONTENT_AUDIT: encode(audited)}


def replay():
    """A three-authority report and publications of the pinned shape."""
    members, report = {}, {}
    for name in ('core', 'mel'):
        page = f'<p>{name}</p>'.encode()
        members[f'candidate/{name}/site/index.html'] = page
        authority = dict(candidate_sha256={'index.html': sha(page)})
        report[name] = dict(site={key: authority for key in ('official', 'frozen', 'previous')})
    members['release-compatibility.json'] = encode(report)
    pins = dict(audit.REPLAY, sha256=sha(members['release-compatibility.json']), publications=2, files=2)
    return members, pins


def chromium_names(lane):
    if lane == 'legacy-chromium':
        return ([f'{p}/{n}' for p in ('capture-evidence', 'example-evidence') for n in ('shot.png', 'result.json')]
                + [f'example-sites/{n}.json' for n in
                   ('baseline', 'feature-main', 'release-019', 'release-compatibility')]
                + [f'historical-example-sites/{n}.json' for n in ('baseline', 'candidate', 'frozen')])
    return (['source-block-browser/browser.json', 'verified-example-evidence/results.json']
            + [f'verified-example-evidence/landing-{w}-{t}-js{j}.png'
               for w in (390, 1280) for t in ('dark', 'light') for j in (0, 1)])


def artifact_members(rules, files, expect):
    """``{artifact name: {member: bytes}}`` for a passing attempt."""
    result = {f'release-candidate-python-{v}': bundle(rules.distributions, files, expect)
              for v in audit.PYTHONS}
    identity = dict(run=str(expect['run']), head=expect['head'], tree=expect['tree'])

    aggregate = result['source-view-qualification'] = {}
    for lane in audit.SOURCE_LANES:
        evidence = view_files(lane)
        steps = [dict(sha256=s, exit=0, seconds=1.0) for s in rules.source_view.SETUP]
        manifest = encode(dict(lane=lane, commit=expect['head'], tree=expect['tree'], run=str(expect['run']),
                               modified=[], steps=steps, files={n: sha(d) for n, d in evidence.items()}))
        result[f'source-view-lane-{lane}'] = {'manifest.json': manifest,
                                              **{'files/'+n: d for n, d in evidence.items()}}
        aggregate.update(evidence)
        aggregate[f'lanes/{lane}.json'] = manifest

    publications, _ = replay()
    result['examples-replay-input'] = publications
    historical = dict(commit=audit.REPLAY['commit'], tree=audit.REPLAY['tree'])
    examples = result['ada-example-qualification'] = {}
    for lane in audit.EXAMPLES_LANES:
        names = chromium_names(lane) if lane.endswith('chromium') else rules.examples.LANES[lane]
        evidence = {n: PNG if n.endswith('.png') else encode(dict(evidence=n)) for n in names}
        if lane == 'replay':
            evidence['release-0110-sites/release-compatibility.json'] = publications['release-compatibility.json']
            evidence['release-0110-sites/subject.json'] = encode(
                dict(mode='release-candidate', release_candidate=historical))
        elif lane.startswith('successor-'):
            mode = lane.removeprefix('successor-')
            evidence[f'historical-0110-{mode}/successor/subject.json'] = encode(
                dict(mode='successor', release_candidate=historical))
        result[f'examples-evidence-{lane}'] = {**evidence, 'lane.json': encode(
            dict(identity, lane=lane, files={n: sha(d) for n, d in evidence.items()}))}
        examples.update(evidence)

    search = {path: encode(dict(status='passed', runtime_errors=[], external_requests=[])) for path in (
        'search-evidence/browser-search.json', 'resize-evidence/browser.json', 'mel-search-evidence/browser.json')}
    search['mel-search-evidence/inventory.json'] = encode(dict(status='passed', byte_reproducible=True))
    result['documentation-search-browser'] = search
    qualified = encode(dict(opencl_commit=audit.OPENCL_COMMIT,
                            profiles={'0': dict(deterministic=True, byte_idempotent=True)}))
    result['opencl-nested-publication'] = {
        'opencl-normal/qualification.json': qualified, 'opencl-optimized/qualification.json': qualified,
        'opencl-browser/browser.json': encode(dict(errors=[], external_requests=[]))}
    return result


def write_record(directory, members, expect):
    """Write artifact ZIPs and the matching GitHub API records."""
    repository = dict(id=1, full_name=audit.REPO)
    run = dict(id=expect['run'], run_attempt=1, repository=repository, head_repository=repository,
               workflow_id=audit.WORKFLOW_ID, path=audit.WORKFLOW_PATH, name=audit.WORKFLOW_NAME,
               event=expect['event'], head_branch=expect['branch'], head_sha=expect['head'],
               head_commit=dict(tree_id=expect['tree']), status='completed', conclusion='success',
               run_started_at=STARTED, pull_requests=[dict(
                   number=PR, head=dict(sha=expect['head']), base=dict(ref='main', sha=BASE))])
    jobs = [dict(name=name, run_id=expect['run'], run_attempt=1, head_sha=expect['head'],
                 status='completed', conclusion='success', started_at=STARTED, completed_at=DONE,
                 steps=[dict(name=step, conclusion='success')
                        for step in audit.GATES.get(name, ('Set up job',))])
            for name in sorted(audit.JOBS)]
    directory.mkdir()
    artifacts, zips = [], {}
    for number, (name, content) in enumerate(sorted(members.items())):
        path = zips[name] = directory/(name+'.zip')
        with zipfile.ZipFile(path, 'w') as archive:
            for member, data in content.items():
                archive.writestr(member, data)
        data = path.read_bytes()
        artifacts.append(dict(id=expect['run']*100+number, name=name, expired=False, created_at=UPLOADED,
                              size_in_bytes=len(data), digest='sha256:'+sha(data),
                              workflow_run=dict(id=expect['run'], head_sha=expect['head'],
                                                head_branch=expect['branch'], repository_id=1,
                                                head_repository_id=1)))
    return dict(run=run, latest=copy.deepcopy(run), jobs=dict(total_count=len(jobs), jobs=jobs),
                artifacts=dict(total_count=len(artifacts), artifacts=artifacts), zips=zips)


def expected(run, event, branch=BRANCH, head=HEAD):
    return dict(run=run, attempt=1, event=event, branch=branch, head=head, tree=TREE, version=VERSION)


class Synthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.rules, cls.files = contract(), source_files()
        opencl = ['opencl-browser/browser.json', 'opencl-normal/qualification.json',
                  'opencl-optimized/qualification.json']
        search = ['mel-search-evidence/browser.json', 'mel-search-evidence/inventory.json',
                  'resize-evidence/browser.json', 'search-evidence/browser-search.json']
        cls.expect = {'push': expected(PUSH_RUN, 'push'), 'pr': expected(PR_RUN, 'pull_request'),
                      'main': expected(MAIN_RUN, 'push', 'main', MERGED)}
        members = {key: artifact_members(cls.rules, cls.files, value) for key, value in cls.expect.items()}
        for name, value in (
                ('REPLAY', replay()[1]),
                ('SOURCE_LANES', {lane: len(view_files(lane)) for lane in audit.SOURCE_LANES}),
                ('EXAMPLES_FILES', len(members['push']['ada-example-qualification'])),
                ('BROWSER_INVENTORY', {
                    'documentation-search-browser': (len(search), names_digest(search)),
                    'opencl-nested-publication': (len(opencl), names_digest(opencl))})):
            replaced = patch.object(audit, name, value)
            replaced.start()
            cls.addClassCleanup(replaced.stop)
        cls.records = {key: write_record(Path(temporary.name, key), members[key], value)
                       for key, value in cls.expect.items()}


class RunAudit(Synthetic):
    def run_audit(self, record=None, **changes):
        return audit.audit_run(record or self.records['push'], dict(self.expect['push'], **changes),
                               self.files, self.rules)

    def test_complete_record_passes(self):
        report = self.run_audit()
        self.assertEqual((report['passed'], report['jobs'], len(report['artifacts'])), (True, 27, 25))
        self.assertIs(report['publication_authorized'], False)

    def test_every_damaged_record_is_rejected_for_its_own_reason(self):
        report = audit.controls(self.records['push'], self.expect['push'], self.files, self.rules)
        self.assertEqual(len(report['rejected']), 32)

    def test_build_backend_identity_is_not_publication_content(self):
        def fingerprints(generator):
            cell = bundle(self.rules.distributions, self.files, self.expect['push'], generator)
            contents = {f'release-candidate-python-{v}': cell for v in audit.PYTHONS}
            return audit.check_distributions(self.rules.distributions, contents, self.files, self.expect['push'])

        self.assertEqual(fingerprints('setuptools (1.0)'), fingerprints('setuptools (2.0)'))

    def test_expectations_are_independent_of_the_record(self):
        for message, changes in (('wrong release version', dict(version='9.9.8')),
                                 ('wrong run or attempt', dict(attempt=2)),
                                 ('wrong run or attempt', dict(run=PR_RUN)),
                                 ('wrong event', dict(event='workflow_dispatch')),
                                 ('wrong branch', dict(branch='main')),
                                 ('wrong run commit', dict(head='f'*40))):
            with self.subTest(changes), self.assertRaisesRegex(ValueError, message):
                self.run_audit(**changes)

    def test_missing_download(self):
        record = copy.deepcopy(self.records['push'])
        del record['zips']['source-view-lane-body']
        with self.assertRaisesRegex(ValueError, 'downloaded artifact files differ'):
            self.run_audit(record)


class ReleaseStages(Synthetic):
    def setUp(self):
        self.pr = dict(number=PR, state='open', mergeable=True, merged=False, merge_commit_sha=MERGE,
                       base=dict(ref='main', sha=BASE, repo=dict(full_name=audit.REPO)),
                       head=dict(ref=BRANCH, sha=HEAD, repo=dict(full_name=audit.REPO)))
        self.merge = dict(sha=MERGE, tree=dict(sha=TREE), parents=[dict(sha=BASE), dict(sha=HEAD)])
        self.main = dict(object=dict(sha=BASE))
        live = {value['run']['id']: value for value in self.records.values()}
        self.latest = {run: value['latest'] for run, value in live.items()}
        self.live = {path: copy.deepcopy(data) for run, value in live.items() for path, data in (
            (f'actions/runs/{run}/attempts/1/jobs?per_page=100', value['jobs']),
            (f'actions/runs/{run}/artifacts?per_page=100', value['artifacts']))}
        replaced = patch.object(audit, 'api', side_effect=self.api)
        replaced.start()
        self.addCleanup(replaced.stop)

    def api(self, path):
        responses = {f'pulls/{PR}': self.pr, f'git/commits/{MERGE}': self.merge, 'git/ref/heads/main': self.main,
                     **{f'actions/runs/{run}': value for run, value in self.latest.items()}, **self.live}
        return copy.deepcopy(responses[path])

    def candidate(self, push=None, pr=None):
        return audit.candidate(self.records['push'], self.records['pr'], push or self.expect['push'],
                               pr or self.expect['pr'], self.files, self.rules, PR)

    def merged(self, approved, parents=(BASE, HEAD), expect=None, **recorded):
        """Read a retained report; by default its digest was recorded as it is."""
        data = approved if isinstance(approved, bytes) else encode(approved)
        self.pr.update(state='closed', merged=True, merge_commit_sha=MERGED)
        return audit.merged(self.records['main'], expect or self.expect['main'], self.files, self.rules,
                            data, recorded.get('digest', sha(data)), list(parents))

    def test_candidate_then_merged_main(self):
        approved = self.candidate()
        self.assertEqual((approved['stage'], approved['base'], len(approved['runs'])),
                         ('release-candidate', BASE, 2))
        report = self.merged(approved)
        self.assertEqual((report['stage'], report['head'], report['approved_head']), ('merged-main', MERGED, HEAD))
        self.assertEqual((report['qualifies'], report['candidate_report_sha256']),
                         ('historical-merge', sha(encode(approved))))
        self.assertIs(report['publication_authorized'], False)
        self.assertEqual(set(report), audit.MERGED_FIELDS)

    def test_candidate_needs_two_distinct_runs_on_one_release_head(self):
        for message, change in (('distinct runs', dict(run=PUSH_RUN)),
                                ('same release head', dict(head='f'*40)),
                                ('same release head', dict(event='push'))):
            with self.subTest(change), self.assertRaisesRegex(ValueError, message):
                self.candidate(pr=dict(self.expect['pr'], **change))
        with self.assertRaisesRegex(ValueError, 'release/'):
            self.candidate(push=dict(self.expect['push'], branch='feature/x'))

    def test_candidate_pull_request_provenance(self):
        for message, target, change in (
                ('not open and mergeable', self.pr, dict(state='closed')),
                ('main moved', self.main, dict(object=dict(sha='f'*40))),
                ('prospective merge', self.merge, dict(tree=dict(sha='f'*40))),
                ('reviewed candidate', self.pr, dict(head=dict(self.pr['head'], sha='f'*40)))):
            original = dict(target)
            target.update(change)
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.candidate()
            target.update(original)

    def test_candidate_rejects_a_newer_attempt(self):
        self.latest[PR_RUN] = dict(self.latest[PR_RUN], run_attempt=2)
        with self.assertRaisesRegex(ValueError, 'latest successful attempt'):
            self.candidate()

    def test_saved_records_must_match_github(self):
        approved = self.candidate()
        for run in (PR_RUN, MAIN_RUN):
            path = f'actions/runs/{run}/artifacts?per_page=100'
            original = copy.deepcopy(self.live[path])
            self.live[path]['artifacts'][0]['expired'] = True
            with self.subTest(run=run), self.assertRaisesRegex(ValueError, 'differ from GitHub'):
                self.candidate() if run == PR_RUN else self.merged(approved)
            self.live[path] = original
        self.pr.update(state='open', merged=False, merge_commit_sha=MERGE)
        self.latest[PR_RUN] = dict(self.latest[PR_RUN], pull_requests=[])
        with self.assertRaisesRegex(ValueError, 'not uniquely associated'):
            self.candidate()
        self.latest[PUSH_RUN] = dict(self.latest[PUSH_RUN], head_sha='f'*40)
        with self.assertRaisesRegex(ValueError, 'saved run record differs'):
            self.candidate()

    def test_merged_main_requires_the_approved_merge(self):
        approved = self.candidate()
        for message, arguments in (
                ('audited base', dict(parents=('f'*40, HEAD))),
                ('audited base', dict(parents=(BASE, 'f'*40))),
                ('expected the merged-main push run', dict(expect=dict(self.expect['main'], branch=BRANCH))),
                ('differs from the approved', dict(expect=dict(self.expect['main'], tree='f'*40))),
                ('differs from the approved', dict(expect=dict(self.expect['main'], version='9.9.8'))),
                ('cannot qualify main', dict(expect=dict(self.expect['main'], run=PUSH_RUN))),
                ('cannot qualify main', dict(expect=dict(self.expect['main'], run=PR_RUN)))):
            with self.subTest(arguments), self.assertRaisesRegex(ValueError, message):
                self.merged(approved, **arguments)

    def rejected(self, approved, cases):
        """Each altered report is rejected even with a digest recorded for it."""
        for label, (message, change) in cases.items():
            altered = copy.deepcopy(approved)
            change(altered)
            with self.subTest(label), self.assertRaisesRegex(ValueError, message):
                self.merged(altered)

    def test_candidate_report_needs_two_successful_distinct_runs(self):
        def runs(*indices):
            return lambda r: r.update(runs=[copy.deepcopy(r['runs'][i]) for i in indices])

        def run(index, **changes):
            return lambda r: r['runs'][index].update(changes)

        self.rejected(self.candidate(), {
            'empty runs': ('exactly two runs', lambda r: r.update(runs=[])),
            'runs not a list': ('exactly two runs', lambda r: r.update(runs={})),
            'missing push run': ('exactly two runs', runs(1)),
            'missing PR run': ('exactly two runs', runs(0)),
            'extra run': ('exactly two runs', runs(0, 1, 1)),
            'two push runs': ('one push and one pull_request', runs(0, 0)),
            'two PR runs': ('one push and one pull_request', runs(1, 1)),
            'duplicate event': ('one push and one pull_request', run(1, event='push')),
            'unknown event': ('invalid event', run(1, event='workflow_dispatch')),
            'duplicate run ID': ('repeats a workflow run', run(1, run=PUSH_RUN)),
            'failed run': ('did not pass', run(0, passed=False)),
            'truthy pass flag': ('did not pass', run(1, passed=1)),
            'failed report': ('passing release-candidate', lambda r: r.update(passed=False)),
            'wrong stage': ('passing release-candidate', lambda r: r.update(stage='single-run')),
            'missing run ID': ('missing or unexpected fields', lambda r: r['runs'][0].pop('run')),
            'missing attempt': ('missing or unexpected fields', lambda r: r['runs'][0].pop('attempt')),
            'zero attempt': ('invalid run or attempt', run(0, attempt=0)),
            'text attempt': ('invalid run or attempt', run(0, attempt='1')),
            'boolean run ID': ('invalid run or attempt', run(0, run=True)),
            'unexpected run field': ('missing or unexpected fields', run(0, note='x')),
            'unexpected report field': ('missing or unexpected fields', lambda r: r.update(note='x')),
            'no PR number': ('invalid PR number', lambda r: r.update(pr=None)),
        })

    def test_candidate_report_identities_must_agree(self):
        def run(**changes):
            return lambda r: r['runs'][1].update(changes)

        def everywhere(**changes):
            def change(report):
                for value in (report, *report['runs']):
                    value.update(changes)
            return change

        self.rejected(self.candidate(), {
            'run commit': ('another head', run(head='f'*40)),
            'run tree': ('another tree', run(tree='f'*40)),
            'run branch': ('another branch', run(branch='release/other')),
            'run version': ('another version', run(version='9.9.8')),
            'report commit': ('another head', lambda r: r.update(head='f'*40)),
            'consistent wrong commit': ('does not merge the approved head', everywhere(head='f'*40)),
            'consistent wrong tree': ('tree or version differs', everywhere(tree='f'*40)),
            'consistent wrong version': ('tree or version differs', everywhere(version='9.9.8')),
            'consistent wrong branch': ('merged PR head differs', everywhere(branch='release/other')),
            'not a release branch': ('not release', everywhere(branch='feature/x')),
            'abbreviated commit': ('invalid object ID', everywhere(head='f'*7)),
            'wrong base': ('does not merge the approved head', lambda r: r.update(base='f'*40)),
        })

    def test_candidate_report_needs_complete_inventories(self):
        name = 'ada-example-qualification'

        def run(**changes):
            return lambda r: r['runs'][0].update(changes)

        def artifact(**changes):
            return lambda r: r['runs'][0]['artifacts'][name].update(changes)

        def rows(report):
            return report['runs'][0]['artifacts']

        self.rejected(self.candidate(), {
            'missing job': ('wrong job count', run(jobs=26)),
            'extra job': ('wrong job count', run(jobs=28)),
            'wrong job name': ('wrong job inventory', run(job_names=sorted(audit.JOBS)[1:]+['z'])),
            'repeated job name': ('wrong job inventory', run(job_names=sorted(audit.JOBS)[1:]*2)),
            'missing artifact': ('artifact inventory', lambda r: rows(r).pop(name)),
            'extra artifact': ('artifact inventory', lambda r: rows(r).update(extra=rows(r)[name])),
            'no artifacts': ('artifact inventory', run(artifacts={})),
            'repeated artifact ID': ('repeats an artifact identity', lambda r: rows(r)[name].update(
                id=rows(r)['source-view-qualification']['id'])),
            'artifact shared by runs': ('repeats an artifact identity', lambda r: r['runs'][1].update(
                artifacts=copy.deepcopy(rows(r)))),
            'invalid artifact ID': ('invalid identity or size', artifact(id=0)),
            'empty artifact': ('invalid identity or size', artifact(bytes=0)),
            'text size': ('invalid identity or size', artifact(bytes='12')),
            'no members': ('invalid identity or size', artifact(files=0)),
            'short digest': ('invalid SHA-256', artifact(sha256='0'*63)),
            'prefixed digest': ('invalid SHA-256', artifact(sha256='sha256:'+'0'*64)),
            'missing digest': ('missing or unexpected fields', lambda r: rows(r)[name].pop('sha256')),
        })

    def test_candidate_report_content_flags_and_hashes(self):
        def differs(report):
            report['runs'][1]['publication_content']['replay'] = '0'*64

        def everywhere(change):
            def apply(report):
                for value in (report, *report['runs']):
                    change(value['publication_content'])
            return apply

        def top(**changes):
            return lambda r: r.update(changes)

        approved = self.candidate()
        self.rejected(approved, {
            'one run differs': ('publication content differs from the report', differs),
            'report differs': ('publication content differs from the report',
                               lambda r: r['publication_content'].update(opencl='0'*64)),
            'empty content': ('missing or unexpected fields', everywhere(lambda c: c.clear())),
            'no source-view reports': ('no source_view reports', everywhere(lambda c: c.update(source_view={}))),
            'invalid fingerprint': ('invalid fingerprint', everywhere(lambda c: c.update(replay='x'))),
            'consistent wrong content': ('differs from the approved candidate',
                                         everywhere(lambda c: c.update(replay='0'*64))),
            'report authorizes': ('must not authorize', top(publication_authorized=True)),
            'falsy authorization': ('must not authorize', top(publication_authorized=0)),
            'run authorizes': ('must not authorize', lambda r: r['runs'][1].update(publication_authorized=True)),
            'missing auditor hash': ('missing or unexpected fields', lambda r: r.pop('auditor_sha256')),
            'wrong auditor hash': ('different auditor', top(auditor_sha256='0'*64)),
            'missing contract': ('missing or unexpected fields', lambda r: r.pop('contract')),
            'empty contract': ('different contract', top(contract={})),
            'wrong contract hash': ('different contract',
                                    lambda r: r['contract'].update({audit.WORKFLOW_PATH: '0'*64})),
            'missing contract hash': ('different contract',
                                      lambda r: r['contract'].pop(audit.WORKFLOW_PATH)),
        })

    def test_candidate_report_digest_is_required_and_independent(self):
        approved = self.candidate()
        data = encode(approved)
        recorded = sha(data)
        for digest in (None, '', recorded[:12], recorded.upper()):
            with self.subTest(digest=digest), self.assertRaisesRegex(ValueError, 'recorded SHA-256 of the'):
                self.merged(data, digest=digest)
        changed = copy.deepcopy(approved)
        changed['runs'][0]['artifacts']['ada-example-qualification']['bytes'] += 1
        for label, altered in (('consistent edit', encode(changed)), ('added newline', data+b'\n'),
                               ('not JSON', b'{')):
            with self.subTest(label), self.assertRaisesRegex(ValueError, 'differs from the recorded SHA-256'):
                self.merged(altered, digest=recorded)
        with self.assertRaisesRegex(ValueError, 'candidate report is not an object'):
            self.merged(b'[]')
        entry = encode(approved['runs'][0]['artifacts']['ada-example-qualification'])
        for label, old, new in (
                ('duplicate flag', b'"pr": ', b'"passed": false, "pr": '),
                ('duplicate artifact entry', b'"ada-example-qualification": ',
                 b'"ada-example-qualification": '+entry+b', "ada-example-qualification": ')):
            repeated = data.replace(old, new, 1)
            self.assertNotEqual(repeated, data)
            with self.subTest(label), self.assertRaisesRegex(ValueError, 'duplicate keys'):
                self.merged(repeated)

    def qualified(self):
        return self.merged(self.candidate())

    def preflight(self, report, **changes):
        data = encode(report)
        expect = dict(head=MERGED, tree=TREE, version=VERSION)
        return audit.preflight(data, changes.pop('digest', sha(data)), dict(expect, **changes), self.files)

    def test_historical_merge_is_not_current_main(self):
        approved = self.candidate()
        self.main = dict(object=dict(sha=MERGED))
        report = self.merged(approved)
        passed = self.preflight(report)
        self.assertEqual((passed['stage'], passed['head'], passed['publication_authorized']),
                         ('release-preflight', MERGED, False))
        self.main = dict(object=dict(sha='f'*40))
        self.assertEqual(self.merged(approved)['qualifies'], 'historical-merge')
        with self.assertRaisesRegex(ValueError, 'main moved'):
            self.preflight(report)

    def test_preflight_reads_main_last(self):
        report = self.qualified()
        self.main = dict(object=dict(sha=MERGED))
        seen = []
        with patch.object(audit, 'api', side_effect=lambda path: seen.append(path) or self.api(path)):
            self.preflight(report)
        self.assertEqual(seen, [f'actions/runs/{MAIN_RUN}', 'git/ref/heads/main'])

    def test_preflight_fails_closed(self):
        report = self.qualified()
        self.main = dict(object=dict(sha=MERGED))
        for message, changes in (('recorded SHA-256 of the', dict(digest=None)),
                                 ('differs from the recorded', dict(digest='0'*64)),
                                 ('another commit', dict(head=HEAD)),
                                 ('another commit', dict(tree='f'*40)),
                                 ('another commit', dict(version='9.9.8'))):
            with self.subTest(changes), self.assertRaisesRegex(ValueError, message):
                self.preflight(report, **changes)
        for message, altered in (
                ('missing or unexpected fields', self.candidate_again()),
                ('passing merged-main', dict(report, passed=False)),
                ('passing merged-main', dict(report, stage='single-run')),
                ('passing merged-main', dict(report, qualifies='current-main')),
                ('release PR', dict(report, pr=0)),
                ('release PR', dict(report, approved_head='')),
                ('invalid fingerprint', dict(report, publication_content=dict(
                    report['publication_content'], replay=''))),
                ('must not authorize', dict(report, publication_authorized=True)),
                ('different auditor or contract', dict(report, auditor_sha256='0'*64)),
                ('different auditor or contract', dict(report, contract={})),
                ('does not bind', dict(report, candidate_report_sha256='')),
                ('exactly one run', dict(report, runs=[])),
                ('did not pass', dict(report, runs=[dict(report['runs'][0], passed=False)])),
                ('another branch', dict(report, runs=[dict(report['runs'][0], branch=BRANCH)])),
                ('not a push run', dict(report, runs=[dict(report['runs'][0], event='pull_request')]))):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.preflight(altered)
        self.latest[MAIN_RUN] = dict(self.latest[MAIN_RUN], run_attempt=2)
        with self.assertRaisesRegex(ValueError, 'latest successful attempt'):
            self.preflight(report)

    def candidate_again(self):
        self.pr.update(state='open', merged=False, merge_commit_sha=MERGE)
        self.main = dict(object=dict(sha=BASE))
        report = self.candidate()
        self.main = dict(object=dict(sha=MERGED))
        return report

    def test_command_line_hands_off_recorded_digests(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        candidate, merged = Path(temporary.name, 'candidate.json'), Path(temporary.name, 'merged.json')

        def git(repository, *words):
            return f'{MERGED} {BASE} {HEAD}\n'.encode()

        reviewed = []

        for name, value in (('subject_files', lambda *a: self.files), ('contract_for', lambda *a: self.rules),
                            ('check_auditor', lambda *a: reviewed.append(a[1])), ('git', git),
                            ('load_record', lambda path: self.records[path.name])):
            replaced = patch.object(audit, name, value)
            replaced.start()
            self.addCleanup(replaced.stop)

        def command(name, head, *words):
            output, errors = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                code = audit.main([name, '--contract', HEAD, '--head', head, '--tree', TREE,
                                   '--version', VERSION, *map(str, words)])
            return code, output.getvalue(), errors.getvalue()

        code, output, errors = command(
            'candidate', HEAD, '--branch', BRANCH, '--pr', PR, '--push-record', 'push', '--push-run', PUSH_RUN,
            '--push-attempt', 1, '--pr-record', 'pr', '--pr-run', PR_RUN, '--pr-attempt', 1, '--output', candidate)
        self.assertEqual(code, 0, errors)
        digest = sha(candidate.read_bytes())
        self.assertIn('report SHA-256 (record it apart from the report): '+digest, output)

        self.pr.update(state='closed', merged=True, merge_commit_sha=MERGED)
        self.main = dict(object=dict(sha=MERGED))
        arguments = ('--record', 'main', '--run', MAIN_RUN, '--attempt', 1, '--candidate-report', candidate)
        code, output, errors = command('merged', MERGED, *arguments, '--candidate-report-sha256', digest,
                                       '--output', merged)
        self.assertEqual(code, 0, errors)
        self.assertIn('Historical merge only', output)
        self.assertEqual(json.loads(merged.read_bytes())['candidate_report_sha256'], digest)

        preflight = ('--merged-report', merged, '--merged-report-sha256', sha(merged.read_bytes()))
        code, output, errors = command('preflight', MERGED, *preflight)
        self.assertEqual(code, 0, errors)
        self.assertIn('PREFLIGHT PASSED', output)
        self.assertEqual(reviewed, [HEAD]*3, 'every release stage must check the running auditor')
        self.main = dict(object=dict(sha='f'*40))
        code, output, errors = command('preflight', MERGED, *preflight)
        self.assertEqual(code, 1)
        self.assertIn('main moved', errors)

        for missing in (('merged', MERGED, *arguments, '--output', merged),
                        ('merged', MERGED, *arguments, '--candidate-report-sha256', digest),
                        ('preflight', MERGED, '--merged-report', merged)):
            with self.subTest(missing[0]), self.assertRaises(SystemExit) as stopped:
                command(*missing)
            self.assertEqual(stopped.exception.code, 2)

        candidate.write_bytes(candidate.read_bytes().replace(b'"pr": 70', b'"pr": 71'))
        code, output, errors = command('merged', MERGED, *arguments, '--candidate-report-sha256', digest,
                                       '--output', Path(temporary.name, 'again.json'))
        self.assertEqual(code, 1)
        self.assertIn('candidate report differs from the recorded SHA-256', errors)
        self.assertFalse(Path(temporary.name, 'again.json').exists())


class ContractAndCommandLine(unittest.TestCase):
    def test_inventory_matches_the_checked_in_workflow(self):
        self.assertEqual((len(audit.JOBS), len(audit.ARTIFACT_JOBS)), (27, 25))
        real = audit.load_contract({path: (ROOT/path).read_bytes() for path in audit.CONTRACT})
        self.assertEqual(set(real.examples.LANES), set(audit.EXAMPLES_LANES))
        self.assertEqual({name: spec['count'] for name, spec in real.source_view.LANES.items()},
                         audit.SOURCE_LANES)
        self.assertEqual(real.examples.REPLAY_REPORT_SHA, audit.REPLAY['sha256'])
        spec = importlib.util.spec_from_file_location('check_ci_candidate', ROOT/'scripts/check_ci_candidate.py')
        ci = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ci)
        self.assertEqual((audit.JOBS, audit.WORKFLOW_ID, audit.REPO),
                         (ci.EXPECTED_JOBS, ci.WORKFLOW_ID, ci.REPO))
        workflow = (ROOT/audit.WORKFLOW_PATH).read_text()
        for name, gates in audit.GATES.items():
            for gate in gates:
                self.assertIn('- name: '+gate, workflow, name)

    def test_subject_and_contract_bytes_come_from_git(self):
        with tempfile.TemporaryDirectory() as temporary:
            def git(*words):
                return subprocess.check_output(
                    ['git', '-C', temporary, '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
                     '-c', 'commit.gpgsign=false', '-c', 'core.autocrlf=false', *words], text=True).strip()

            git('init', '-q')
            for path in audit.CONTRACT:
                Path(temporary, path).parent.mkdir(parents=True, exist_ok=True)
                Path(temporary, path).write_bytes((ROOT/path).read_bytes())
            git('add', '.')
            git('commit', '-qm', 'reviewed')
            reviewed = git('rev-parse', 'HEAD')
            Path(temporary, 'scripts/source_view_ci.py').write_bytes(b'LANES = {}\n')
            git('commit', '-qam', 'unreviewed')
            head, tree = git('rev-parse', 'HEAD', 'HEAD^{tree}').split()
            files = audit.subject_files(temporary, head, tree)
            self.assertEqual(files['scripts/source_view_ci.py'][2], b'LANES = {}\n')
            with self.assertRaisesRegex(ValueError, 'differs from the audited subject'):
                audit.subject_files(temporary, head, 'f'*40)
            with self.assertRaisesRegex(ValueError, 'differs from the reviewed contract'):
                audit.contract_for(temporary, reviewed, files)

    def test_release_stages_require_the_reviewed_auditor(self):
        running = (ROOT/audit.AUDITOR).read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            def git(*words):
                return subprocess.check_output(
                    ['git', '-C', temporary, '-c', 'user.name=t', '-c', 'user.email=t@example.invalid',
                     '-c', 'commit.gpgsign=false', '-c', 'core.autocrlf=false', *words], text=True).strip()

            def commit(data):
                Path(temporary, audit.AUDITOR).parent.mkdir(exist_ok=True)
                Path(temporary, audit.AUDITOR).write_bytes(data)
                git('add', '.')
                git('commit', '-qm', 'auditor')
                head, tree = git('rev-parse', 'HEAD', 'HEAD^{tree}').split()
                return head, audit.subject_files(temporary, head, tree)

            git('init', '-q')
            reviewed, files = commit(running)
            audit.check_auditor(temporary, reviewed, files)
            migrated, changed = commit(running+b'# migrated\n')
            with self.assertRaisesRegex(ValueError, 'does not carry the running auditor'):
                audit.check_auditor(temporary, reviewed, changed)
            with self.assertRaisesRegex(ValueError, 'differs from the reviewed contract revision'):
                audit.check_auditor(temporary, migrated, files)

    def test_fetch_keeps_existing_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            def api(path):
                return dict(total_count=1, artifacts=[dict(id=7, name='../escape')]) if 'artifacts' in path else {}

            with patch.object(audit, 'api', side_effect=api):
                with self.assertRaisesRegex(ValueError, 'unsafe artifact name'):
                    audit.fetch(1, 1, Path(temporary, 'record'))
                with self.assertRaises(FileExistsError):
                    audit.fetch(1, 1, Path(temporary, 'record'))

    def test_command_line_fails_closed(self):
        errors = io.StringIO()
        with patch.object(audit, 'subject_files', side_effect=ValueError('unknown subject')), \
                contextlib.redirect_stderr(errors):
            code = audit.main(['run', '--contract', 'HEAD', '--head', HEAD, '--tree', TREE, '--version', VERSION,
                               '--record', 'absent', '--run', '1', '--attempt', '1', '--event', 'push',
                               '--branch', 'main'])
        self.assertEqual(code, 1)
        self.assertIn('NOT QUALIFIED: ValueError: unknown subject', errors.getvalue())


if __name__ == '__main__':
    unittest.main()
