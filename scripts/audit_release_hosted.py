#!/usr/bin/env python3
"""Audit hosted release qualification: 27 jobs and 25 artifacts (issue #61).

``fetch`` saves one completed run attempt from GitHub. ``run``, ``candidate`` and
``merged`` audit saved records against the Git objects of the exact subject;
``controls`` checks that damaged copies of a passing record are rejected.
``merged`` qualifies a historical merge commit; only ``preflight`` checks that
``main`` still is that commit. Read-only on GitHub. A pass never authorizes
publication, merging or tagging.

Lane and archive rules are read from the ``--contract`` revision, which must be
independently reviewed because its scripts are executed. The audited commit must
carry identical contract files, and in the release stages an identical auditor.
See docs/release-hosted-audit.md.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import types
import zipfile


ROOT = Path(__file__).resolve().parents[1]
REPO = 'zackboll/ada-gnatdoc-enhancer'
WORKFLOW_ID = 387356475
WORKFLOW_PATH = '.github/workflows/ci.yml'
WORKFLOW_NAME = 'Python toolkit qualification'
CONTRACT = (WORKFLOW_PATH, 'scripts/check_distributions.py', 'scripts/examples_ci.py',
            'scripts/source_view_ci.py')
AUDITOR = 'scripts/audit_release_hosted.py'
RELEASE_STAGES = ('candidate', 'merged', 'preflight')
# The exact fields of the reports that are handed from one stage to the next.
RUN_FIELDS = frozenset({'passed', 'run', 'attempt', 'event', 'branch', 'head', 'tree', 'version', 'jobs',
                        'job_names', 'artifacts', 'publication_content', 'publication_authorized'})
CANDIDATE_FIELDS = frozenset({'passed', 'stage', 'pr', 'branch', 'base', 'head', 'tree', 'version',
                              'publication_content', 'runs', 'publication_authorized', 'contract',
                              'auditor_sha256'})
MERGED_FIELDS = frozenset({'passed', 'stage', 'qualifies', 'pr', 'approved_head', 'head', 'tree', 'version',
                           'candidate_report_sha256', 'publication_content', 'runs',
                           'publication_authorized', 'contract', 'auditor_sha256'})
PYTHONS = ('3.11', '3.12', '3.13')
MODES = ('normal', 'optimized')

# Lane name to evidence file count. The contract revision must agree.
SOURCE_LANES = {'release-return': 7, 'candidate-return': 55, 'body-navigation': 2,
                'release-view': 3, 'historical-view': 11, 'candidate-view': 10,
                'body': 655, 'compiler': 8}
EXAMPLES_LANES = {
    'replay': 'examples-release-replay',
    **{f'{subject}-{mode}': f'examples-replay-qualification ({subject}, {mode})'
       for subject in ('successor', 'retained') for mode in MODES},
    **{f'current-{mode}': f'examples-current-release ({mode})' for mode in MODES},
    'legacy-chromium': 'examples-legacy-chromium',
    'independent-chromium': 'examples-independent-chromium',
}
EXAMPLES_FILES = 869
# Every artifact and the one job that uploads it.
ARTIFACT_JOBS = {
    **{f'release-candidate-python-{v}': f'wheel ({v})' for v in PYTHONS},
    'opencl-nested-publication': 'nested-packages',
    'documentation-search-browser': 'search-browser',
    **{f'source-view-lane-{lane}': f'source-view-lane ({lane})' for lane in SOURCE_LANES},
    'source-view-qualification': 'source-view-browser',
    'examples-replay-input': 'examples-release-replay',
    **{f'examples-evidence-{lane}': job for lane, job in EXAMPLES_LANES.items()},
    'ada-example-qualification': 'examples-browser',
}
JOBS = frozenset(ARTIFACT_JOBS.values()) | {f'test ({v})' for v in PYTHONS}
# Only these matrix jobs have steps conditional on the matrix value. Their lane
# manifests and evidence layout prove which steps ran.
CONDITIONAL_JOBS = ('source-view-lane (', 'examples-replay-qualification (')
# Aggregate steps that must have run, not merely a successful job conclusion.
GATES = {
    'source-view-browser': (
        'Require every lane, step, comparison and evidence file for this exact source',
        'Retain complete publication fingerprints and browser evidence'),
    'examples-browser': (
        'Require complete lane evidence and assemble the original artifact layout',
        'Retain structured comparisons and representative screenshots',
        'Require all qualification jobs to succeed'),
}
# The immutable v0.1.10 replay subject and three-authority report (issue #61).
REPLAY = dict(sha256='3fa253fe6a5843dc3af264624672f66d089a4807e34d531ea58c7203d95488b7',
              publications=17, files=1688,
              commit='9dbc8bc91a0f916d033c62a5f2e106bf44036e2a',
              tree='75b4918e6a66670fd7ce1181ed208ca6f93043b9')
# File count and SHA-256 of the sorted names, one per line.
BROWSER_INVENTORY = {
    'documentation-search-browser': (41, '5e8e878c559fe93184026ae223ce7f95492b1cfccd79ae348624463756d26797'),
    'opencl-nested-publication': (24, 'accf5b54ddae4a6709e3b4cd9f765d30516ca0abf97cf092d653af11e29d4977'),
}
OPENCL_COMMIT = '610728ca84865e96f92fa5420e7414cd34aecffd'
DIST = 'ada-gnatdoc-enhancer/ada-gnatdoc-enhancer/dist/'
CONTENT_AUDIT = '_temp/content-audit.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(mapping):
    return sha(json.dumps(mapping, sort_keys=True).encode())


def git(repository, *words, **options):
    return subprocess.run(['git', '-C', str(repository), *words], check=True,
                          stdout=subprocess.PIPE, **options).stdout


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{REPO}/{path}']))


# ---------------------------------------------------------------- Git subject

def subject_files(repository, commit, tree):
    """Return ``{name: (mode, blob, bytes)}`` for the exact commit and tree."""
    require(git(repository, 'rev-parse', commit+'^{commit}', commit+'^{tree}').decode().split()
            == [commit, tree], 'local Git commit/tree differs from the audited subject')
    entries = []
    for entry in git(repository, 'ls-tree', '-rz', commit).split(b'\0'):
        if entry:
            header, name = entry.split(b'\t', 1)
            mode, kind, blob = header.decode().split()
            require(kind == 'blob' and mode in ('100644', '100755'), 'nonregular source member')
            entries.append((name.decode(), mode, blob))
    stream = io.BytesIO(git(repository, 'cat-file', '--batch',
                            input=''.join(blob+'\n' for _, _, blob in entries).encode()))
    files = {}
    for name, mode, blob in entries:
        identity, _, size = stream.readline().decode().split()
        data = stream.read(int(size))
        require(identity == blob and stream.read(1) == b'\n', 'incomplete Git blob: '+name)
        files[name] = (mode, blob, data)
    return files


def load_contract(sources):
    """Execute the reviewed contract scripts from their exact bytes."""
    def module(path):
        value = types.ModuleType(Path(path).stem)
        value.__file__ = path
        exec(compile(sources[path], path, 'exec'), value.__dict__)
        return value

    return types.SimpleNamespace(distributions=module('scripts/check_distributions.py'),
                                 examples=module('scripts/examples_ci.py'),
                                 source_view=module('scripts/source_view_ci.py'))


def contract_for(repository, revision, files):
    sources = {path: git(repository, 'show', f'{revision}:{path}') for path in CONTRACT}
    for path, data in sources.items():
        require(path in files and files[path][2] == data,
                f'audited commit differs from the reviewed contract: {path}')
    return load_contract(sources)


def check_auditor(repository, revision, files):
    """Require the running auditor to be the reviewed and the audited one."""
    running = Path(__file__).read_bytes()
    require(AUDITOR in files and files[AUDITOR][2] == running,
            'the audited commit does not carry the running auditor')
    require(git(repository, 'show', f'{revision}:{AUDITOR}') == running,
            'the running auditor differs from the reviewed contract revision')


def reviewed_identity(files):
    """Hashes of the contract files and of the running auditor."""
    return dict(contract={path: sha(files[path][2]) for path in CONTRACT},
                auditor_sha256=sha(Path(__file__).read_bytes()))


def check_version(files, contract, version):
    project = files['pyproject.toml'][2].decode()
    package = files['src/ada_gnatdoc_enhancer/__init__.py'][2].decode()
    require(re.findall(r'(?m)^version = "([^"]+)"$', project) == [version]
            and re.findall(r'(?m)^__version__ = [\'"]([^\'"]+)[\'"]$', package) == [version]
            and contract.distributions.VERSION == version, 'wrong release version')


# ---------------------------------------------------------- Run and artifacts

def load_record(directory):
    def read(name):
        return json.loads((directory/name).read_bytes())

    return dict(run=read('run.json'), latest=read('latest.json'), jobs=read('jobs.json'),
                artifacts=read('artifacts.json'),
                zips={p.stem: p for p in (directory/'zips').glob('*.zip')})


def check_latest(latest, expect):
    require((latest['id'], latest['run_attempt'], latest['status'], latest['conclusion'])
            == (expect['run'], expect['attempt'], 'completed', 'success'),
            'the audited attempt is not the latest successful attempt')


def check_run(record, expect):
    run = record['run']
    require(run['id'] == expect['run'] and run['run_attempt'] == expect['attempt'],
            'wrong run or attempt')
    require(run['repository']['full_name'] == REPO and run['head_repository']['full_name'] == REPO,
            'wrong repository')
    require((run['workflow_id'], run['path'], run['name']) == (WORKFLOW_ID, WORKFLOW_PATH, WORKFLOW_NAME),
            'wrong workflow')
    require(expect['event'] in ('push', 'pull_request') and run['event'] == expect['event'], 'wrong event')
    require(run['head_branch'] == expect['branch'], 'wrong branch')
    require(run['head_sha'] == expect['head'] and run['head_commit']['tree_id'] == expect['tree'],
            'wrong run commit or tree')
    require((run['status'], run['conclusion']) == ('completed', 'success'),
            'run did not complete successfully')
    check_latest(record['latest'], expect)


def check_jobs(record, expect):
    jobs = record['jobs']['jobs']
    named = {job['name']: job for job in jobs}
    require(record['jobs']['total_count'] == len(jobs) == len(named) and set(named) == JOBS,
            f'wrong job inventory (missing: {sorted(JOBS - set(named))}, '
            f'unexpected: {sorted(set(named) - JOBS)}; duplicates or truncation not allowed)')
    started = record['run']['run_started_at']
    for name, job in named.items():
        require((job['run_id'], job['run_attempt'], job['head_sha'], job['status'], job['conclusion'])
                == (expect['run'], expect['attempt'], expect['head'], 'completed', 'success'),
                f'{name}: not successful in this exact attempt and head')
        require(job['started_at'] >= started,
                f'{name}: carried over from an earlier attempt; rerun all jobs')
        allowed = ('success', 'skipped') if name.startswith(CONDITIONAL_JOBS) else ('success',)
        require(job['steps'] and all(step['conclusion'] in allowed for step in job['steps']),
                f'{name}: unsuccessful or skipped step')
    for name, gates in GATES.items():
        steps = {step['name']: step['conclusion'] for step in named[name]['steps']}
        require(all(steps.get(gate) == 'success' for gate in gates), f'{name}: aggregate gate did not run')
    return named


def zip_members(name, data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        require(len(infos) == len({i.filename.removesuffix('/') for i in infos}), name+': duplicate ZIP entries')
        for info in infos:
            parts = info.orig_filename.removesuffix('/').split('/')
            require(all(p and p not in ('.', '..') and '\\' not in p and '\0' not in p for p in parts),
                    name+': unsafe ZIP path')
            require(stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG, stat.S_IFDIR),
                    name+': nonregular ZIP entry')
        members = {i.filename: archive.read(i) for i in infos if not i.is_dir()}
    require(members, name+': empty artifact')
    for member, content in members.items():
        if member.endswith('.json'):
            try:
                json.loads(content)
            except ValueError as error:
                raise ValueError(f'{name}: malformed JSON: {member}') from error
        elif member.endswith('.png'):
            require(content.startswith(b'\x89PNG\r\n\x1a\n'), f'{name}: malformed PNG: {member}')
    return members


def read_artifacts(record, expect, jobs):
    listed = record['artifacts']['artifacts']
    names = [a['name'] for a in listed]
    require(record['artifacts']['total_count'] == len(listed) == len(set(names))
            == len({a['id'] for a in listed}) and set(names) == set(ARTIFACT_JOBS),
            f'wrong artifact inventory (missing: {sorted(set(ARTIFACT_JOBS) - set(names))}, '
            f'unexpected: {sorted(set(names) - set(ARTIFACT_JOBS))}; duplicates or truncation not allowed)')
    require(set(record['zips']) == set(ARTIFACT_JOBS), 'downloaded artifact files differ from the inventory')
    repository = record['run']['repository']['id']
    contents, identities = {}, {}
    for artifact in listed:
        name, source = artifact['name'], artifact['workflow_run']
        require(artifact['expired'] is False, name+': expired artifact')
        require((source['id'], source['head_sha'], source['head_branch'],
                 source['repository_id'], source['head_repository_id'])
                == (expect['run'], expect['head'], expect['branch'], repository, repository),
                name+': artifact belongs to another run or source')
        job = jobs[ARTIFACT_JOBS[name]]
        require(job['started_at'] <= artifact['created_at'] <= job['completed_at'],
                name+': artifact was not uploaded by this attempt of its job')
        data = record['zips'][name].read_bytes()
        require(len(data) == artifact['size_in_bytes'], name+': wrong artifact size')
        require('sha256:'+sha(data) == artifact['digest'], name+': wrong artifact digest')
        contents[name] = zip_members(name, data)
        identities[name] = dict(id=artifact['id'], bytes=len(data), sha256=sha(data),
                                files=len(contents[name]))
    return contents, identities


# ------------------------------------------------------------------- Contents

def check_distribution(dist, members, source, files, expect):
    """Check one Python cell and return its decompressed archive fingerprints."""
    version, stem = expect['version'], dist.STEM
    wheel_name, sdist_name = stem+'-py3-none-any.whl', stem+'.tar.gz'
    require(set(members) == {DIST+wheel_name, DIST+sdist_name, DIST+'release-provenance.json',
                             DIST+'SHA256SUMS', CONTENT_AUDIT}, 'wrong release bundle inventory')
    wheel, sdist, provenance_bytes = (members[DIST+n] for n in
                                      (wheel_name, sdist_name, 'release-provenance.json'))
    require(members[DIST+'SHA256SUMS'] == ''.join(
        f'{sha(data)}  {name}\n' for name, data in
        ((wheel_name, wheel), (sdist_name, sdist), ('release-provenance.json', provenance_bytes))).encode(),
        'wrong SHA256SUMS')
    provenance = json.loads(provenance_bytes)
    require(provenance['schema_version'] == 1 and provenance['release_version'] == version,
            'wrong provenance version')
    require(provenance['publication_authorized'] is False,
            'hosted candidate provenance must not authorize publication')
    require((provenance['expected_source_commit'], provenance['expected_source_tree'])
            == (expect['head'], expect['tree']), 'wrong provenance commit or tree')
    require(provenance['source_files'] == {
        name: dict(git_blob=blob, git_mode=mode, sha256=sha(data), bytes=len(data))
        for name, (mode, blob, data) in files.items()}, 'provenance source inventory differs from Git')
    content_audit = json.loads(members[CONTENT_AUDIT])
    require(content_audit == provenance['distribution_content_audit'],
            'content audit differs from provenance')

    with tempfile.TemporaryDirectory() as temporary:
        wheel_path, sdist_path = Path(temporary, wheel_name), Path(temporary, sdist_name)
        wheel_path.write_bytes(wheel)
        sdist_path.write_bytes(sdist)
        # The independently rebuilt wheel is not uploaded; the canonical one stands in.
        repeated = dist.audit(source, wheel_path, sdist_path, wheel_path)
        installed, packaged = dist.wheel_files(wheel_path), dist.sdist_files(sdist_path)
    repeated['archives']['rebuilt_wheel'] = content_audit['archives']['rebuilt_wheel']
    require(repeated == content_audit, 'hosted content audit cannot be reproduced')

    def identity(mapping):
        return {n: dict(sha256=sha(d), bytes=len(d)) for n, d in mapping.items()}

    rows = dict(wheel=identity(installed), sdist=identity({f'{stem}/{n}': d for n, d in packaged.items()}))
    archives = provenance['archives']
    for label, name, data in (('wheel', wheel_name, wheel), ('sdist', sdist_name, sdist)):
        require(archives[label] == dict(name=name, bytes=len(data), sha256=sha(data), members=rows[label]),
                label+': archive differs from provenance')
    require(archives['rebuilt_wheel'] == dict(content_audit['archives']['rebuilt_wheel'], members=rows['wheel']),
            'rebuilt wheel differs from provenance')
    # Cross-run comparison omits build-tool identity: RECORD is verified above and
    # the WHEEL Generator line names the unpinned build backend.
    info = stem+'.dist-info/'
    content = {n: d for n, d in installed.items() if n != info+'RECORD'}
    if info+'WHEEL' in content:
        content[info+'WHEEL'] = re.sub(rb'(?m)^Generator: .*\n', b'', content[info+'WHEEL'])
    return dict(wheel=fingerprint(identity(content)), sdist=fingerprint(rows['sdist']))


def check_distributions(contract, contents, files, expect):
    with tempfile.TemporaryDirectory() as temporary:
        source = Path(temporary)
        for name, (_, _, data) in files.items():
            (source/name).parent.mkdir(parents=True, exist_ok=True)
            (source/name).write_bytes(data)
        cells = [check_distribution(contract, contents[f'release-candidate-python-{v}'],
                                    source, files, expect) for v in PYTHONS]
    require(all(cell == cells[0] for cell in cells), 'archive contents differ between Python versions')
    return cells[0]


def check_source_view(contract, contents, expect):
    require({name: spec['count'] for name, spec in contract.LANES.items()} == SOURCE_LANES,
            'source-view lane contract differs from the required eight lanes')
    combined, manifests = {}, {}
    with tempfile.TemporaryDirectory() as temporary:
        for lane in SOURCE_LANES:
            members = contents[contract.PREFIX+lane]
            require('manifest.json' in members, lane+': missing lane manifest')
            root = Path(temporary, lane)
            for name, data in members.items():
                (root/name).parent.mkdir(parents=True, exist_ok=True)
                (root/name).write_bytes(data)
            manifest = contract.check_lane(lane, root, expect['head'], expect['tree'], str(expect['run']))
            require(set(members) == {'manifest.json'} | {'files/'+n for n in manifest['files']},
                    lane+': unexpected lane artifact member')
            manifests[f'lanes/{lane}.json'] = manifest
            for name in manifest['files']:
                require(name not in combined, 'lanes retained overlapping evidence: '+name)
                combined[name] = members['files/'+name]
    aggregate = contents['source-view-qualification']
    require(set(aggregate) == set(combined) | set(manifests), 'source-view aggregate inventory differs from lanes')
    require(all(aggregate[n] == d for n, d in combined.items()), 'source-view aggregate content differs from lanes')
    require(all(json.loads(aggregate[n]) == m for n, m in manifests.items()),
            'source-view aggregate manifest differs from lane')
    return {n: sha(d) for n, d in combined.items() if n.endswith('/publication.json')}


def check_examples(contract, contents, expect):
    require(set(contract.LANES) == set(EXAMPLES_LANES),
            'examples lane contract differs from the required nine lanes')
    combined = {}
    for lane in EXAMPLES_LANES:
        members = dict(contents[f'examples-evidence-{lane}'])
        require(contract.META in members, lane+': missing lane manifest')
        manifest = json.loads(members.pop(contract.META))
        inventory = {n: sha(d) for n, d in members.items()}
        require(manifest == dict(run=str(expect['run']), head=expect['head'], tree=expect['tree'],
                                 lane=lane, files=inventory),
                lane+': wrong identity or missing, extra or changed evidence')
        contract.validate_layout(lane, inventory)
        require(not set(members) & set(combined), 'duplicate examples evidence')
        combined.update(members)
    aggregate = contents['ada-example-qualification']
    require(len(combined) == EXAMPLES_FILES and set(aggregate) == set(combined),
            'examples aggregate inventory differs from lanes')
    require(aggregate == combined, 'examples aggregate content differs from lanes')
    # Publication reports only: captures, timings and lane manifests are run-specific.
    return {n: sha(d) for n, d in combined.items()
            if n.endswith(('/release-compatibility.json', '/subject.json', '/qualification.json'))}


def check_replay(contents):
    members = contents['examples-replay-input']
    report = members.get('release-compatibility.json', b'')
    require(sha(report) == REPLAY['sha256'], 'wrong three-authority replay report')
    expected, publications = {'release-compatibility.json': REPLAY['sha256']}, 0
    for name, profiles in json.loads(report).items():
        for profile, authorities in profiles.items():
            publications += 1
            require(set(authorities) == {'official', 'frozen', 'previous'}, 'replay report lacks an authority')
            hashes = authorities['official']['candidate_sha256']
            require(all(a['candidate_sha256'] == hashes for a in authorities.values()),
                    'replay authorities disagree')
            expected.update({f'candidate/{name}/{profile}/{p}': h for p, h in hashes.items()})
    require((publications, len(expected)) == (REPLAY['publications'], REPLAY['files']+1),
            'wrong replay publication or file count')
    require({n: sha(d) for n, d in members.items()} == expected, 'replay has missing, extra or changed files')

    historical = dict(commit=REPLAY['commit'], tree=REPLAY['tree'])
    lane = contents['examples-evidence-replay']
    require(json.loads(lane['release-0110-sites/subject.json'])
            == dict(mode='release-candidate', release_candidate=historical), 'wrong historical replay subject')
    require(lane['release-0110-sites/release-compatibility.json'] == report, 'replay lane report differs')
    for mode in MODES:
        value = json.loads(contents[f'examples-evidence-successor-{mode}']
                           [f'historical-0110-{mode}/successor/subject.json'])
        require(value['release_candidate'] == historical, 'wrong historical successor subject')
    return fingerprint(expected)


def check_browsers(contents):
    for name, (count, digest) in BROWSER_INVENTORY.items():
        members = contents[name]
        require(len(members) == count and sha(''.join(n+'\n' for n in sorted(members)).encode()) == digest,
                name+': missing or unexpected evidence files')
    search = contents['documentation-search-browser']
    for path in ('search-evidence/browser-search.json', 'resize-evidence/browser.json',
                 'mel-search-evidence/browser.json'):
        report = json.loads(search[path])
        require(report['status'] == 'passed' and report['runtime_errors'] == report['external_requests'] == [],
                'failed search browser evidence: '+path)
    inventory = json.loads(search['mel-search-evidence/inventory.json'])
    require(inventory['status'] == 'passed' and inventory['byte_reproducible'] is True,
            'failed search inventory evidence')

    opencl = contents['opencl-nested-publication']
    normal = opencl['opencl-normal/qualification.json']
    require(normal == opencl['opencl-optimized/qualification.json'], 'OpenCL normal/optimized publications differ')
    value = json.loads(normal)
    require(value['opencl_commit'] == OPENCL_COMMIT and value['profiles'] and
            all(p['deterministic'] is True and p['byte_idempotent'] is True for p in value['profiles'].values()),
            'failed OpenCL qualification')
    browser = json.loads(opencl['opencl-browser/browser.json'])
    require(browser['errors'] == browser['external_requests'] == [], 'failed OpenCL browser evidence')
    return sha(normal)


def audit_run(record, expect, files, contract):
    """Audit one complete attempt; ``expect`` is supplied independently of the record."""
    check_version(files, contract, expect['version'])
    check_run(record, expect)
    jobs = check_jobs(record, expect)
    contents, identities = read_artifacts(record, expect, jobs)
    publication = dict(distributions=check_distributions(contract.distributions, contents, files, expect),
                       source_view=check_source_view(contract.source_view, contents, expect),
                       examples=check_examples(contract.examples, contents, expect),
                       replay=check_replay(contents), opencl=check_browsers(contents))
    return dict(passed=True, **expect, jobs=len(jobs), job_names=sorted(jobs), artifacts=identities,
                publication_content=publication, publication_authorized=False)


# ------------------------------------------------------------- Report handoff

def positive(value):
    return type(value) is int and value > 0


def hexadecimal(value, length):
    return isinstance(value, str) and re.fullmatch(f'[0-9a-f]{{{length}}}', value) is not None


def check_fields(value, fields, label):
    require(isinstance(value, dict), label+' is not an object')
    require(set(value) == set(fields),
            f'{label} has missing or unexpected fields (missing: {sorted(set(fields) - set(value))}, '
            f'unexpected: {sorted(set(value) - set(fields))})')


def read_report(data, digest, label):
    """Parse a retained report only if it has the independently recorded digest."""
    require(hexadecimal(digest, 64), f'the independently recorded SHA-256 of the {label} is required')
    require(sha(data) == digest, f'the {label} differs from the recorded SHA-256')

    def unique(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), f'the {label} has duplicate keys')
        return value

    return json.loads(data, object_pairs_hook=unique)


def check_publication_content(value):
    label = 'report publication content'
    check_fields(value, ('distributions', 'source_view', 'examples', 'replay', 'opencl'), label)
    check_fields(value['distributions'], ('wheel', 'sdist'), label+' distributions')
    digests = [value['replay'], value['opencl'], *value['distributions'].values()]
    for key in ('source_view', 'examples'):
        require(isinstance(value[key], dict) and value[key], f'{label} has no {key} reports')
        digests.extend(value[key].values())
    require(all(hexadecimal(digest, 64) for digest in digests), label+' has an invalid fingerprint')


def check_run_report(run, approved, label):
    check_fields(run, RUN_FIELDS, label)
    require(run['passed'] is True, label+' did not pass')
    require(run['publication_authorized'] is False, label+' must not authorize publication')
    require(positive(run['run']) and positive(run['attempt']), label+' has an invalid run or attempt identity')
    require(run['event'] in ('push', 'pull_request'), label+' has an invalid event')
    for key in ('branch', 'head', 'tree', 'version'):
        require(run[key] == approved[key], f'{label} has another {key} than the report')
    require(type(run['jobs']) is int and run['jobs'] == len(JOBS), label+' has a wrong job count')
    require(run['job_names'] == sorted(JOBS), label+' has a wrong job inventory')
    check_fields(run['artifacts'], ARTIFACT_JOBS, label+' artifact inventory')
    for name, artifact in run['artifacts'].items():
        check_fields(artifact, ('id', 'bytes', 'sha256', 'files'), f'{label} artifact {name}')
        require(all(positive(artifact[key]) for key in ('id', 'bytes', 'files')),
                f'{label} artifact {name} has an invalid identity or size')
        require(hexadecimal(artifact['sha256'], 64), f'{label} artifact {name} has an invalid SHA-256')
    require(run['publication_content'] == approved['publication_content'],
            label+' publication content differs from the report')


def check_candidate_report(approved, identity):
    """Require a complete, consistent report from this auditor and contract."""
    check_fields(approved, CANDIDATE_FIELDS, 'candidate report')
    require(approved['passed'] is True and approved['stage'] == 'release-candidate',
            'a passing release-candidate report is required')
    require(approved['publication_authorized'] is False, 'candidate report must not authorize publication')
    require(approved['auditor_sha256'] == identity['auditor_sha256'],
            'candidate report was produced by a different auditor')
    require(approved['contract'] == identity['contract'], 'candidate report used a different contract')
    require(positive(approved['pr']), 'candidate report has an invalid PR number')
    require(isinstance(approved['branch'], str) and approved['branch'].startswith('release/'),
            'candidate report branch is not release/**')
    require(all(hexadecimal(approved[key], 40) for key in ('base', 'head', 'tree')),
            'candidate report has an invalid object ID')
    require(isinstance(approved['version'], str) and approved['version'], 'candidate report has no version')
    check_publication_content(approved['publication_content'])
    runs = approved['runs']
    require(isinstance(runs, list) and len(runs) == 2, 'candidate report must contain exactly two runs')
    for number, run in enumerate(runs, 1):
        check_run_report(run, approved, f'candidate run {number}')
    require({run['event'] for run in runs} == {'push', 'pull_request'},
            'candidate report needs exactly one push and one pull_request run')
    require(runs[0]['run'] != runs[1]['run'], 'candidate report repeats a workflow run')
    artifacts = [artifact['id'] for run in runs for artifact in run['artifacts'].values()]
    require(len(artifacts) == len(set(artifacts)), 'candidate report repeats an artifact identity')


# ------------------------------------------------------------- Release stages

def observed(jobs, artifacts):
    """The GitHub facts the audit relies on, without fields such as URLs."""
    job_keys = ('name', 'run_id', 'run_attempt', 'head_sha', 'status', 'conclusion', 'started_at',
                'completed_at')
    artifact_keys = ('id', 'name', 'size_in_bytes', 'digest', 'expired', 'created_at', 'workflow_run')
    return (jobs['total_count'],
            sorted(json.dumps([[job[k] for k in job_keys],
                               [(step['name'], step['conclusion']) for step in job['steps']]])
                   for job in jobs['jobs']),
            artifacts['total_count'],
            sorted(json.dumps([a[k] for k in artifact_keys], sort_keys=True) for a in artifacts['artifacts']))


def check_live(record, expect):
    """Bind a saved record to what GitHub reports now."""
    path = f'actions/runs/{expect["run"]}'
    run = api(path)
    check_latest(run, expect)
    for key in ('workflow_id', 'path', 'event', 'head_branch', 'head_sha', 'run_started_at'):
        require(run[key] == record['run'][key], 'saved run record differs from GitHub: '+key)
    require(observed(api(f'{path}/attempts/{expect["attempt"]}/jobs?per_page=100'),
                     api(f'{path}/artifacts?per_page=100'))
            == observed(record['jobs'], record['artifacts']),
            'saved job or artifact records differ from GitHub (expired, replaced or altered)')
    return run


def check_release_pr(pull, merge, main, run, number, expect):
    require(pull['number'] == number and pull['state'] == 'open' and pull['mergeable'] is True,
            'release PR is not open and mergeable')
    require(pull['base']['ref'] == 'main' and pull['base']['repo']['full_name'] == REPO
            and pull['head']['repo']['full_name'] == REPO, 'wrong release PR repository or base')
    require((pull['head']['ref'], pull['head']['sha']) == (expect['branch'], expect['head']),
            'release PR head differs from the reviewed candidate')
    base = pull['base']['sha']
    require(main['object']['sha'] == base, 'main moved; requalify the release candidate')
    require(merge['sha'] == pull['merge_commit_sha']
            and [p['sha'] for p in merge['parents']] == [base, expect['head']]
            and merge['tree']['sha'] == expect['tree'], 'prospective merge differs from the candidate')
    associated = run['pull_requests']
    require(len(associated) == 1 and associated[0]['number'] == number
            and associated[0]['head']['sha'] == expect['head']
            and (associated[0]['base']['ref'], associated[0]['base']['sha']) == ('main', base),
            'PR run is not uniquely associated with this release PR')
    return base


def candidate(push_record, pr_record, push_expect, pr_expect, files, contract, number):
    require(push_expect['branch'].startswith('release/'), 'release candidates require a release/** branch')
    require(push_expect['run'] != pr_expect['run'], 'push and pull_request qualification must be distinct runs')
    require((push_expect['event'], pr_expect['event']) == ('push', 'pull_request')
            and all(push_expect[k] == pr_expect[k] for k in ('branch', 'head', 'tree', 'version')),
            'push and pull_request runs must qualify the same release head')

    def snapshot():
        check_live(push_record, push_expect)
        live = check_live(pr_record, pr_expect)
        pull = api(f'pulls/{number}')
        return check_release_pr(pull, api(f'git/commits/{pull["merge_commit_sha"]}'),
                                api('git/ref/heads/main'), live, number, pr_expect)

    base = snapshot()
    runs = [audit_run(r, e, files, contract) for r, e in ((push_record, push_expect), (pr_record, pr_expect))]
    require(runs[0]['publication_content'] == runs[1]['publication_content'],
            'push and pull_request publication content differs')
    require(snapshot() == base, 'PR changed during audit')
    report = dict(passed=True, stage='release-candidate', pr=number, branch=push_expect['branch'],
                  base=base, **{k: push_expect[k] for k in ('head', 'tree', 'version')},
                  publication_content=runs[0]['publication_content'], runs=runs, publication_authorized=False,
                  **reviewed_identity(files))
    # This stage cannot be repeated after merging: hold it to the reader's rules now.
    check_candidate_report(report, reviewed_identity(files))
    return report


def merged(record, expect, files, contract, report, digest, parents):
    """Qualify a historical merge commit. Where ``main`` is now is not checked."""
    approved = read_report(report, digest, 'candidate report')
    check_candidate_report(approved, reviewed_identity(files))
    require((expect['event'], expect['branch']) == ('push', 'main'), 'expected the merged-main push run')
    require((expect['tree'], expect['version']) == (approved['tree'], approved['version']),
            'merged tree or version differs from the approved candidate')
    require(parents == [approved['base'], approved['head']],
            'merged commit does not merge the approved head into the audited base')
    require(expect['run'] not in {run['run'] for run in approved['runs']}, 'candidate runs cannot qualify main')

    def snapshot():
        check_live(record, expect)
        pull = api(f'pulls/{approved["pr"]}')
        require(pull['merged'] is True and pull['merge_commit_sha'] == expect['head'],
                'commit is not the actual merge of the release PR')
        require((pull['base']['ref'], pull['head']['ref'], pull['head']['sha'])
                == ('main', approved['branch'], approved['head']),
                'merged PR head differs from the candidate report')

    snapshot()
    run = audit_run(record, expect, files, contract)
    require(run['publication_content'] == approved['publication_content'],
            'merged-main publication content differs from the approved candidate')
    snapshot()
    return dict(passed=True, stage='merged-main', qualifies='historical-merge', pr=approved['pr'],
                approved_head=approved['head'], head=expect['head'], tree=expect['tree'],
                version=expect['version'], candidate_report_sha256=digest,
                publication_content=run['publication_content'], runs=[run], publication_authorized=False,
                **reviewed_identity(files))


def preflight(report, digest, expect, files):
    """Require ``main`` still to be the qualified release merge, just before publication."""
    qualified = read_report(report, digest, 'merged-main report')
    check_fields(qualified, MERGED_FIELDS, 'merged-main report')
    require(qualified['passed'] is True and qualified['stage'] == 'merged-main'
            and qualified['qualifies'] == 'historical-merge', 'a passing merged-main report is required')
    require(positive(qualified['pr']) and hexadecimal(qualified['approved_head'], 40),
            'merged-main report does not identify the release PR')
    require(qualified['publication_authorized'] is False, 'merged-main report must not authorize publication')
    require({key: qualified[key] for key in ('contract', 'auditor_sha256')} == reviewed_identity(files),
            'merged-main report used a different auditor or contract')
    require(all(qualified[key] == expect[key] for key in ('head', 'tree', 'version')),
            'merged-main report qualifies another commit, tree or version')
    require(hexadecimal(qualified['candidate_report_sha256'], 64),
            'merged-main report does not bind a candidate report')
    check_publication_content(qualified['publication_content'])
    require(isinstance(qualified['runs'], list) and len(qualified['runs']) == 1,
            'merged-main report must contain exactly one run')
    run = qualified['runs'][0]
    check_run_report(run, dict(qualified, branch='main'), 'merged-main run')
    require(run['event'] == 'push', 'merged-main run is not a push run')
    check_latest(api(f'actions/runs/{run["run"]}'), run)
    # Read last, so that nothing slow separates this from the publication step.
    require(api('git/ref/heads/main')['object']['sha'] == expect['head'],
            'main moved since this release merge was qualified; do not publish')
    return dict(passed=True, stage='release-preflight', head=expect['head'], tree=expect['tree'],
                version=expect['version'], run=run['run'], attempt=run['attempt'],
                merged_report_sha256=digest, publication_authorized=False)


# ------------------------------------------------------------------- Controls

def damaged_cases(expect, temporary):
    """``{label: (required rejection message, mutation of a passing record)}``."""
    def listed(value, name):
        return next(a for a in value['artifacts']['artifacts'] if a['name'] == name)

    def job(value, name):
        return next(j for j in value['jobs']['jobs'] if j['name'] == name)

    def reseal(name, edit):
        """Alter members and the recorded GitHub digest, to reach the content checks."""
        def change(value):
            with zipfile.ZipFile(value['zips'][name]) as archive:
                members = {n: archive.read(n) for n in archive.namelist() if not n.endswith('/')}
            edit(members)
            path = Path(temporary, name+'.zip')
            with zipfile.ZipFile(path, 'w') as archive:
                for member, data in members.items():
                    archive.writestr(member, data)
            value['zips'][name] = path
            data = path.read_bytes()
            listed(value, name).update(size_in_bytes=len(data), digest='sha256:'+sha(data))
        return change

    def first(members, suffix):
        return min(n for n in members if n.endswith(suffix))

    def alter(name, suffix):
        return reseal(name, lambda m: m.update({first(m, suffix): m[first(m, suffix)]+b' '}))

    def drop(name, suffix):
        return reseal(name, lambda m: m.pop(first(m, suffix)))

    def rewrite(name, member, **changes):
        return reseal(name, lambda m: m.update(
            {member: json.dumps(dict(json.loads(m[member]), **changes)).encode()}))

    def inventory(key, change):
        def apply(value):
            change(value[key][key])
            value[key]['total_count'] = len(value[key][key])
        return apply

    def extra(rows):
        rows.append(dict(rows[0], name='unexpected', id=0))

    def artifact(**changes):
        return lambda v: v['artifacts']['artifacts'][0].update(changes)

    def run(**changes):
        return lambda v: v['run'].update(changes)

    def corrupt(value):
        name = 'ada-example-qualification'
        path = Path(temporary, 'corrupt.zip')
        data = bytearray(value['zips'][name].read_bytes())
        data[len(data)//2] ^= 1
        path.write_bytes(data)
        value['zips'][name] = path

    def fail_step(name, gate, conclusion):
        def change(value):
            next(s for s in job(value, name)['steps'] if s['name'] == gate)['conclusion'] = conclusion
        return change

    def authorize(members):
        path = DIST+'release-provenance.json'
        before = sha(members[path])
        members[path] = json.dumps(dict(json.loads(members[path]), publication_authorized=True)).encode()
        members[DIST+'SHA256SUMS'] = members[DIST+'SHA256SUMS'].replace(
            before.encode(), sha(members[path]).encode())

    view, examples = 'source-view-qualification', 'ada-example-qualification'
    return {
        'missing artifact': ('wrong artifact inventory', inventory('artifacts', lambda r: r.pop())),
        'unexpected artifact': ('wrong artifact inventory', inventory('artifacts', extra)),
        'duplicate artifact': ('wrong artifact inventory', inventory('artifacts', lambda r: r.append(dict(r[0])))),
        'expired artifact': ('expired artifact', artifact(expired=True)),
        'wrong-run artifact': ('another run', lambda v: v['artifacts']['artifacts'][0]['workflow_run'].update(id=1)),
        'wrong artifact size': ('wrong artifact size', artifact(size_in_bytes=1)),
        'altered artifact bytes': ('wrong artifact digest', corrupt),
        'missing job': ('wrong job inventory', inventory('jobs', lambda r: r.pop())),
        'unexpected job': ('wrong job inventory', inventory('jobs', extra)),
        'failed job': ('not successful', lambda v: job(v, 'test (3.11)').update(conclusion='failure')),
        'partial rerun': ('carried over',
                          lambda v: job(v, 'test (3.11)').update(started_at='2000-01-01T00:00:00Z')),
        'newer attempt': ('latest successful attempt',
                          lambda v: v['latest'].update(run_attempt=expect['attempt']+1)),
        'wrong head': ('wrong run commit', run(head_sha='0'*40)),
        'wrong tree': ('wrong run commit', run(head_commit=dict(tree_id='0'*40))),
        'wrong event': ('wrong event', run(event='workflow_dispatch')),
        'wrong branch': ('wrong branch', run(head_branch='other')),
        'wrong workflow': ('wrong workflow', run(workflow_id=1)),
        'wrong repository': ('wrong repository', lambda v: v['run']['repository'].update(full_name='x/y')),
        'failed source-view gate': ('unsuccessful or skipped step',
                                    fail_step('source-view-browser', GATES['source-view-browser'][0], 'failure')),
        'skipped examples gate': ('unsuccessful or skipped step',
                                  fail_step('examples-browser', GATES['examples-browser'][-1], 'skipped')),
        'missing source-view gate': ('aggregate gate did not run', lambda v: job(v, 'source-view-browser')
                                     .update(steps=[dict(name='Set up job', conclusion='success')])),
        'incorrect replay hash': ('replay has missing', alter('examples-replay-input', '.html')),
        'missing replay file': ('replay has missing', drop('examples-replay-input', '.html')),
        'altered replay report': ('wrong three-authority',
                                  alter('examples-replay-input', 'release-compatibility.json')),
        'missing source-view lane file': ('evidence files differ', drop('source-view-lane-body', '.ali')),
        'other-run source-view lane': ('another workflow run',
                                       rewrite('source-view-lane-compiler', 'manifest.json', run='1')),
        'altered source-view aggregate': ('aggregate content differs', alter(view, '.ali')),
        'incomplete source-view aggregate': ('aggregate inventory differs', drop(view, '.ali')),
        'other-run examples lane': ('wrong identity',
                                    rewrite('examples-evidence-replay', 'lane.json', run='1')),
        'altered examples aggregate': ('aggregate content differs', alter(examples, '.json')),
        'incomplete examples aggregate': ('aggregate inventory differs', drop(examples, '.png')),
        'publication authorized': ('must not authorize publication',
                                   reseal('release-candidate-python-3.11', authorize)),
    }


def controls(record, expect, files, contract):
    """Require each damaged copy of a passing record to fail for its own reason."""
    audit_run(record, expect, files, contract)
    with tempfile.TemporaryDirectory() as temporary:
        cases = damaged_cases(expect, temporary)
        for label, (message, change) in cases.items():
            value = copy.deepcopy(record)
            change(value)
            try:
                audit_run(value, expect, files, contract)
            except ValueError as error:
                require(message in str(error), f'{label}: rejected for another reason: {error}')
            else:
                raise ValueError(label+': damaged record was accepted')
    return dict(passed=True, stage='controls', head=expect['head'], tree=expect['tree'],
                run=expect['run'], rejected=sorted(cases))


# ------------------------------------------------------------------------ CLI

def fetch(run, attempt, directory):
    """Save GitHub's records of one attempt. Never overwrites retained evidence."""
    directory.mkdir(parents=True, exist_ok=False)
    (directory/'zips').mkdir()

    def save(name, path):
        value = api(path)
        (directory/name).write_text(json.dumps(value, indent=1, sort_keys=True)+'\n')
        return value

    save('run.json', f'actions/runs/{run}/attempts/{attempt}')
    save('latest.json', f'actions/runs/{run}')
    save('jobs.json', f'actions/runs/{run}/attempts/{attempt}/jobs?per_page=100')
    for artifact in save('artifacts.json', f'actions/runs/{run}/artifacts?per_page=100')['artifacts']:
        name = artifact['name']
        require(PurePosixPath(name).name == name and name not in ('.', '..'), 'unsafe artifact name')
        with (directory/'zips'/(name+'.zip')).open('xb') as stream:
            subprocess.run(['gh', 'api', f'repos/{REPO}/actions/artifacts/{int(artifact["id"])}/zip'],
                           check=True, stdout=stream)


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    command = commands.add_parser('fetch')
    command.add_argument('run', type=int)
    command.add_argument('attempt', type=int)
    command.add_argument('directory', type=Path)

    def add(name):
        command = commands.add_parser(name)
        command.add_argument('--repository', type=Path, default=ROOT, help='Git repository with the subject')
        command.add_argument('--contract', required=True, help='reviewed revision defining the lane rules')
        command.add_argument('--output', type=Path, required=name in ('candidate', 'merged'),
                             help='new JSON report file')
        for key in ('head', 'tree', 'version'):
            command.add_argument('--'+key, required=True)
        return command

    def add_run(command, prefix=''):
        command.add_argument(f'--{prefix}record', type=Path, required=True, help='directory written by fetch')
        command.add_argument(f'--{prefix}run', type=int, required=True)
        command.add_argument(f'--{prefix}attempt', type=int, required=True)

    for name in ('run', 'controls'):
        command = add(name)
        add_run(command)
        command.add_argument('--event', choices=('push', 'pull_request'), required=True)
        command.add_argument('--branch', required=True)
    command = add('candidate')
    command.add_argument('--branch', required=True)
    command.add_argument('--pr', type=int, required=True)
    add_run(command, 'push-')
    add_run(command, 'pr-')
    command = add('merged')
    add_run(command)
    command.add_argument('--candidate-report', type=Path, required=True)
    command.add_argument('--candidate-report-sha256', required=True,
                         help='digest recorded before merging, kept apart from the report')
    command = add('preflight')
    command.add_argument('--merged-report', type=Path, required=True)
    command.add_argument('--merged-report-sha256', required=True,
                         help='digest recorded after the merged-main audit')
    args = parser.parse_args(argv)
    if args.command != 'fetch':
        for key in ('head', 'tree'):
            if not re.fullmatch(r'[0-9a-f]{40}', getattr(args, key)):
                parser.error(f'--{key} must be a full object ID')
    return args


def execute(args):
    files = subject_files(args.repository, args.head, args.tree)
    contract = contract_for(args.repository, args.contract, files)
    if args.command in RELEASE_STAGES:
        check_auditor(args.repository, args.contract, files)

    def expected(event, branch, run, attempt):
        return dict(run=run, attempt=attempt, event=event, branch=branch,
                    head=args.head, tree=args.tree, version=args.version)

    if args.command == 'candidate':
        report = candidate(load_record(args.push_record), load_record(args.pr_record),
                           expected('push', args.branch, args.push_run, args.push_attempt),
                           expected('pull_request', args.branch, args.pr_run, args.pr_attempt),
                           files, contract, args.pr)
    elif args.command == 'merged':
        parents = git(args.repository, 'rev-list', '--parents', '-n', '1', args.head).decode().split()[1:]
        report = merged(load_record(args.record), expected('push', 'main', args.run, args.attempt),
                        files, contract, args.candidate_report.read_bytes(), args.candidate_report_sha256,
                        parents)
    elif args.command == 'preflight':
        report = preflight(args.merged_report.read_bytes(), args.merged_report_sha256,
                           dict(head=args.head, tree=args.tree, version=args.version), files)
    else:
        expect = expected(args.event, args.branch, args.run, args.attempt)
        if args.command == 'controls':
            report = controls(load_record(args.record), expect, files, contract)
        else:
            report = dict(audit_run(load_record(args.record), expect, files, contract), stage='single-run')
    report.update(reviewed_identity(files))
    return report


def main(argv=None):
    args = parse(argv)
    try:
        if args.command == 'fetch':
            fetch(args.run, args.attempt, args.directory)
            print(f'saved run {args.run} attempt {args.attempt} to {args.directory}')
            return 0
        report = execute(args)
        encoded = (json.dumps(report, indent=1, sort_keys=True)+'\n').encode()
        if args.output:
            with args.output.open('xb') as stream:
                stream.write(encoded)
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError,
            StopIteration, zipfile.BadZipFile) as error:
        print(f'NOT QUALIFIED: {type(error).__name__}: {error}', file=sys.stderr)
        return 1
    if args.command == 'controls':
        print(f'CONTROLS PASSED: {len(report["rejected"])} damaged records rejected')
    elif args.command == 'run':
        print(f'SINGLE RUN VERIFIED (not release acceptance): run {args.run}, {report["head"]} '
              f'tree {report["tree"]}')
    elif args.command == 'preflight':
        print(f'PREFLIGHT PASSED: main is {report["head"]} tree {report["tree"]} now; '
              'publication is not authorized')
    else:
        print(f'AUDIT PASSED ({report["stage"]}): {report["head"]} tree {report["tree"]}; '
              'publication is not authorized')
        if args.command == 'merged':
            print('Historical merge only: current main was not checked; run preflight before publication.')
        print(f'report SHA-256 (record it apart from the report): {sha(encoded)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
