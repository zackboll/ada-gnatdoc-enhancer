#!/usr/bin/env python3
"""Qualify the v0.1.11 candidate against both independent v0.1.10 authorities.

Authorities: the independently acquired official v0.1.10 wheel and frozen
feature-complete merged main (``release_0111_authorities``). The candidate is
the repository, a clean checkout whose engine this process imports; its runtime
tree must equal frozen main apart from the two version lines.

retained   every retained disabled profile (17): version-only against both
new        the inputs PUBLICATION-005/006 newly support, in schemas 0, 1 and 2:
           version-only against frozen main (pins byte-identical); official
           v0.1.10 either publishes them incompletely (character literals:
           every v0.1.10 destination kept, every addition in the compiler
           inventory recorded by frozen main) or rejects them (nested generic
           packages: rejection reproduced, native bytes unchanged, no pin)
opencl     with --opencl-source/--opencl-pristine: the pinned OpenCL Ada site,
           schemas 0, 1 and 2 version-only against frozen main, official
           rejection reproduced, and its qualification reconciled with the
           committed PUBLICATION-006 evidence (only presentation.json hashes,
           each exactly the version transition of frozen main's manifest)
controls   resealed and structural mutations of real outputs must be rejected
           by the stated rule; an infrastructure failure is never a detection

Writes ``release-compatibility.json``. Candidate bytes never authorize a delta.
"""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile

from compare_release_0110_0111 import CANDIDATE, MANIFEST, Oracle, advance, compare, compare_new_inputs, require
from release_0111_authorities import (FROZEN, GNAT_INVENTORY, OFFICIAL_SDIST, RELEASED, TREE, check_candidate,
                                      check_engine, check_frozen, check_runtime, render)


SCRIPTS = Path(__file__).resolve().parent
OPENCL = ('610728ca84865e96f92fa5420e7414cd34aecffd', 'b8807d02127f6c72e5adf111c29d42036ee45ef4')
NESTED_REJECTION = 'unrecognized or duplicated native package: '
PROFILES = ('site', 'enabled', 'none', 'symbol')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tree(root):
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in sorted(Path(root).rglob('*')) if p.is_file()}


def subject(repository, frozen):
    """Bind the qualification to its subject and authorities before anything is rendered."""
    check_engine(repository)
    check_frozen(frozen)
    runtime = check_runtime(frozen, repository)
    inputs = check_candidate(repository)
    return dict(candidate_version=CANDIDATE, released_version=RELEASED,
                frozen_main=dict(commit=FROZEN, tree=TREE), runtime=runtime, runtime_inputs=inputs)


def profiles(repository, workspace, variant):
    """The 17 retained disabled profiles of the v0.1.10 qualification, rendered by this process's engine."""
    from qualify_release_014_015 import run
    from qualify_release_017_018 import run_extra_profiles

    reports = run(repository, workspace, variant)
    run_extra_profiles(repository, workspace, variant, reports)
    return reports


def retained(repository, workspace, frozen, official):
    engines = {'official': {'official': official}, 'feature-main': {'frozen': frozen}}
    for label, engine in engines.items():
        render(f'\nimport sys; sys.path.insert(0, {str(SCRIPTS)!r}); from pathlib import Path\n'
               'from qualify_release_0110_0111 import profiles\n'
               f'profiles(Path({str(repository)!r}), Path({str(workspace)!r}), {label!r})\n', workspace, **engine)
    reports = profiles(repository, workspace, 'release-0111')
    results = {}
    for name in reports:
        for profile in PROFILES:
            published = workspace/'release-0111'/name/profile
            baselines = {'official': workspace/'official'/name/profile, 'frozen': workspace/'feature-main'/name/profile}
            require(all(p.is_dir() == published.is_dir() for p in baselines.values()), 'profile inventory differs')
            if published.is_dir():
                results[f'{name}/{profile}'] = {a: compare(p, published, authority=a, schema=0)['changed_files']
                                                for a, p in baselines.items()}
    require(len(results) == 17, 'incorrect retained profile count: %d' % len(results))
    require(all(c == [MANIFEST] for r in results.values() for c in r.values()), 'retained delta beyond the version line')
    return results


ENGINE = '''
import contextlib, importlib.util, io, json
from dataclasses import replace
from pathlib import Path
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.util import digest

def publish(root, config, pristine, site, schema, pin_script, report):
    """Pin (schema 1/2) with this engine and the given pin script, enhance, verify; record the outcome."""
    root, site = Path(root), Path(site)
    try:
        settings = load(root, config)
        if schema:
            spec = importlib.util.spec_from_file_location('pin_source_view', pin_script)
            pinning = importlib.util.module_from_spec(spec); spec.loader.exec_module(pinning)
            pin = root/f'pin-{schema}.json'
            with contextlib.redirect_stdout(io.StringIO()):
                pinning.pin(root, config, Path(pristine), pin, schema)
            settings = replace(settings, source_view=dict(
                schema_version=schema, mode='public-specifications' + ('-and-bodies' if schema == 2 else ''),
                native_manifest=pin.name, native_manifest_sha256=digest(pin.read_bytes())))
        enhance(settings, site); verify(settings, site)
        outcome = dict(outcome='accept')
    except EnhancementError as error:
        outcome = dict(outcome='reject', reason=str(error))
    Path(report).write_text(json.dumps(outcome, sort_keys=True))
'''


def engine_publish(engine, root, config, pristine, site, schema, report):
    """Publish with one v0.1.10 authority (official wheel or frozen main), never the candidate."""
    pin_script = Path(engine['frozen'])/'scripts/pin_source_view.py' if 'frozen' in engine else engine['pin_script']
    call = (ENGINE + f'publish({str(root)!r}, {config!r}, {str(pristine)!r}, {str(site)!r}, {schema}, '
            f'{str(pin_script)!r}, {str(report)!r})\n')
    render(call, Path(site).parent, **{k: v for k, v in engine.items() if k != 'pin_script'})
    return json.loads(Path(report).read_text())


def candidate_publish(repository, root, config, pristine, site, schema, report):
    namespace = {}
    exec(ENGINE, namespace)
    namespace['publish'](root, config, pristine, site, schema, repository/'scripts/pin_source_view.py', report)
    return json.loads(Path(report).read_text())


def official_pin_script(workspace):
    """The pin script of the official v0.1.10 sdist, extracted after its digest is checked."""
    return workspace/'official-sdist'/f'ada_gnatdoc_enhancer-{RELEASED}'/'scripts/pin_source_view.py'


def extract_official_sdist(sdist, workspace):
    require(sha(Path(sdist).read_bytes()) == OFFICIAL_SDIST, 'not the official v0.1.10 sdist')
    target = workspace/'official-sdist'
    with tarfile.open(sdist) as archive:
        archive.extractall(target, filter='data')
    return official_pin_script(workspace)


def character_inputs(repository, frozen):
    """The PUBLICATION-005 fixture sites, each with GNAT's inventory and its specification sources.

    Both are read from frozen main, never from the candidate, which must carry the same fixtures.
    """
    from qualify_character_literals import configuration

    fixtures = Path(frozen)/'tests/character-literal-fixtures'
    require(tree(fixtures) == tree(repository/'tests/character-literal-fixtures'), 'character-literal fixtures changed')
    raw = (fixtures/'gnat-inventory.json').read_bytes()
    require(sha(raw) == GNAT_INVENTORY, 'not the pinned GNAT inventory')
    sites = {}
    for label, source, pristine in (('character-literals', 'site/source/src', 'site/pristine'),
                                    ('character-literals-empty', 'empty/source/src', 'empty/pristine')):
        names = sorted(html.unescape(re.findall(r'<h1>([^<]+)</h1>', p.read_text())[0])
                       for p in (fixtures/pristine/'api').glob('*.html') if p.name != 'index.html')
        oracle = Oracle(json.loads(raw), {n: (fixtures/source/(n.lower().replace('.', '-')+'.ads')).read_text()
                                          for n in names})
        sites[label] = (fixtures/source, fixtures/pristine, configuration(names, 'gnat2022'), oracle)
    return sites


def nested_inputs(repository):
    sys.path.insert(0, str(repository/'tests'))
    from test_nested_packages import CONFIG

    combined = repository/'tests/nested-package-fixtures/combined'
    return {'nested-combined': (combined/'src', combined/'pristine', CONFIG, None)}


def new_inputs(repository, workspace, frozen, official, pin_script):
    """PUBLICATION-005/006 inputs in schemas 0, 1 and 2 against both authorities."""
    sites = {**character_inputs(repository, frozen), **nested_inputs(repository)}
    authorities = {'official': dict(official=official, pin_script=pin_script), 'frozen': dict(frozen=frozen)}
    results = {}
    for label, (source, pristine, config, oracle) in sites.items():
        for schema in (0, 1, 2):
            work = workspace/'new'/f'{label}-{schema}'
            outcomes, roots = {}, {}
            for who in ('candidate', *authorities):
                root = roots[who] = work/who
                shutil.copytree(source, root/'src')
                (root/'project.toml').write_text(config)
                shutil.copytree(pristine, root/'site')
                report = work/f'{who}.json'
                outcomes[who] = (candidate_publish(repository, root, 'project.toml', pristine, root/'site', schema, report)
                                 if who == 'candidate' else
                                 engine_publish(authorities[who], root, 'project.toml', pristine, root/'site', schema,
                                                report))
            require(outcomes['candidate']['outcome'] == 'accept', f'{label}/{schema}: candidate rejected: {outcomes}')
            require(outcomes['frozen']['outcome'] == 'accept', f'{label}/{schema}: frozen main rejected: {outcomes}')
            if schema:
                require((roots['frozen']/f'pin-{schema}.json').read_bytes() ==
                        (roots['candidate']/f'pin-{schema}.json').read_bytes(), f'{label}/{schema}: pin differs')
            record = dict(frozen=compare(roots['frozen']/'site', roots['candidate']/'site',
                                         authority='frozen', schema=schema)['changed_files'])
            if label.startswith('nested'):
                # v0.1.10 rejects the supported nested generic package; nothing is published or pinned.
                official_outcome = outcomes['official']
                require(official_outcome['outcome'] == 'reject' and
                        official_outcome['reason'].startswith(NESTED_REJECTION) and
                        tree(roots['official']/'site') == tree(pristine) and
                        not (roots['official']/f'pin-{schema}.json').exists(),
                        f'{label}/{schema}: official v0.1.10 rejection not reproduced: {official_outcome}')
                record['official'] = dict(rejected=official_outcome['reason'], native_unchanged=True, pin=False)
            else:
                require(outcomes['official']['outcome'] == 'accept', f'{label}/{schema}: official rejected')
                if schema:
                    require((roots['official']/f'pin-{schema}.json').read_bytes() ==
                            (roots['candidate']/f'pin-{schema}.json').read_bytes(), f'{label}/{schema}: official pin differs')
                record['official'] = compare_new_inputs(roots['official']/'site', roots['candidate']/'site',
                                                        schema=schema, oracle=oracle)
                record['official'].pop('changed_files')
            results[f'{label}/{schema}'] = record
    return results


def opencl(repository, workspace, frozen, official, pin_script, source, pristine):
    """The pinned OpenCL Ada site: frozen-main version parity, official rejection, committed-evidence reconciliation."""
    require(subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD', 'HEAD^{tree}'],
                                    text=True).split() == list(OPENCL), 'wrong OpenCL Ada commit/tree')
    require(not subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--', 'src']),
            'modified OpenCL Ada sources')
    native = tree(pristine)
    work = workspace/'opencl'
    work.mkdir()
    render(f'\nimport sys; sys.path.insert(0, {str(Path(frozen)/"scripts")!r}); from pathlib import Path\n'
           'import qualify_nested_opencl as q\n'
           f'q.run(Path({str(source)!r}), Path({str(pristine)!r}), Path({str(work/"frozen")!r}))\n', work, frozen=frozen)
    sys.path.insert(0, str(repository/'tests'))
    from qualify_nested_opencl import run
    run(source, pristine, work/'candidate')
    first = json.loads((work/'frozen/qualification.json').read_bytes())
    second = json.loads((work/'candidate/qualification.json').read_bytes())
    committed = json.loads((repository/'docs/evidence/publication006/opencl.json').read_bytes())
    require(first == committed, 'frozen main no longer reproduces the committed PUBLICATION-006 OpenCL evidence')
    hashes = {}
    for schema in ('0', '1', '2'):
        a, b = first['profiles'][schema], second['profiles'][schema]
        require({k: v for k, v in a.items() if k != 'files_sha256'} == {k: v for k, v in b.items() if k != 'files_sha256'},
                'OpenCL qualification differs beyond output hashes: schema '+schema)
        changed = sorted(n for n in a['files_sha256'].keys() | b['files_sha256'].keys()
                         if a['files_sha256'].get(n) != b['files_sha256'].get(n))
        require(changed == [MANIFEST], 'OpenCL output hashes differ beyond the manifest: '+repr(changed))
        compare(work/'frozen'/f'schema{schema}-1', work/'candidate'/f'schema{schema}-1', authority='frozen',
                schema=int(schema))
        raw = (work/'frozen'/f'schema{schema}-1'/MANIFEST).read_bytes()
        require(sha(advance(raw)) == b['files_sha256'][MANIFEST], 'OpenCL manifest hash is not the version transition')
        hashes[schema] = dict(frozen=a['files_sha256'][MANIFEST], candidate=b['files_sha256'][MANIFEST])
    rejected = {}
    for schema in (0, 2):
        root = work/f'official-{schema}'
        shutil.copytree(work/'candidate/authority/src', root/'src')
        (root/'project.toml').write_text((work/'candidate/authority/project.toml').read_text())
        shutil.copytree(pristine, root/'site')
        outcome = engine_publish(dict(official=official, pin_script=pin_script), root, 'project.toml', pristine,
                                 root/'site', schema, work/f'official-{schema}.json')
        require(outcome['outcome'] == 'reject' and outcome['reason'] == NESTED_REJECTION + 'OpenCL.Results.Sequences'
                and tree(root/'site') == native and not (root/f'pin-{schema}.json').exists(),
                'official v0.1.10 OpenCL rejection not reproduced')
        rejected[schema] = outcome['reason']
    require(tree(pristine) == native, 'OpenCL pristine output changed')
    nested = second['profiles']['2']['nested']
    require(nested['OpenCL.Results.Scalars']['Scalars'] == 48 and nested['OpenCL.Results.Sequences']['Sequences'] == 90,
            'nested Results generic packages do not navigate to lines 48 and 90')
    return dict(opencl=dict(commit=OPENCL[0], tree=OPENCL[1]), counts=second['profiles']['2']['counts'],
                nested=nested, manifest_sha256=hashes, official_rejection=rejected,
                committed_evidence_reproduced_by_frozen_main=True)


def reseal(site):
    """Recompute every output hash so that only content, not stale hashes, can reveal a mutation."""
    path = site/MANIFEST
    data = json.loads(path.read_bytes())
    data['output_sha256'] = {n: sha((site/n).read_bytes()) for n in data['output_sha256'] if (site/n).is_file()}
    path.write_text(json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2)+'\n')


def expect(label, message, action, controls):
    """A detection is a ValueError with the stated rule; any other failure is infrastructure, not a detection."""
    try:
        action()
    except ValueError as error:
        require(str(error).startswith(message), f'control {label} rejected for the wrong reason: {error}')
        controls[label] = str(error)[:160]
        return
    raise AssertionError(f'control {label} was accepted')


def controls(repository, workspace, frozen):
    """Resealed mutations of real outputs and of a copy of the runtime tree."""
    from compare_release_017_018 import manifest

    oracle = character_inputs(repository, frozen)['character-literals'][3]
    found = {}
    work = workspace/'controls'
    retained_old = workspace/'feature-main/core/site'
    retained_new = workspace/'release-0111/core/site'
    nested = workspace/'new/nested-combined-2'
    literal = workspace/'new/character-literals-2'
    cases = []

    def mutated(label, source, change):
        target = work/label
        shutil.copytree(source, target)
        change(target)
        return target

    def first_page(site):
        return next(p for p in sorted((site/'api').glob('*.html')) if p.name != 'index.html')

    def edit(path, old, new):
        raw = path.read_bytes()
        require(raw.count(old) >= 1, 'control precondition failed: '+str(path))
        path.write_bytes(raw.replace(old, new, 1))

    cases.append(('missing-file', 'publication file inventory changed', retained_old, retained_new, 0,
                  lambda s: first_page(s).unlink()))
    cases.append(('added-file', 'publication file inventory changed', retained_old, retained_new, 0,
                  lambda s: (s/'api/extra.html').write_bytes(b'')))
    cases.append(('unrelated-output-change-resealed', 'unclassified v0.1.11 publication delta', retained_old,
                  retained_new, 0, lambda s: (edit(first_page(s), b'</h1>', b' </h1>'), reseal(s))))
    cases.append(('manipulated-manifest-counts', 'unclassified v0.1.11 publication delta', retained_old, retained_new,
                  0, lambda s: edit(s/MANIFEST, b'"public_packages": ', b'"public_packages": 1')))
    cases.append(('stale-manifest-version', 'unexpected baseline/candidate version', retained_old, retained_new, 0,
                  lambda s: edit(s/MANIFEST, b'"enhancer_version": "0.1.11"', b'"enhancer_version": "0.1.10"')))
    cases.append(('noncanonical-manifest', 'unclassified v0.1.11 publication delta', retained_old, retained_new, 0,
                  lambda s: edit(s/MANIFEST, b'"enhancer_version": "0.1.11"', b'"enhancer_version":"0.1.11"')))

    def swap_nested(site):
        data = json.loads((site/MANIFEST).read_bytes())
        owners = [s for f in data['source_view']['files'] for s in f.get('nested_packages', [])]
        left, right = (next(s for s in owners if s['package'] == p) for p in ('Probe.Left', 'Probe.Right'))
        left['declarations'][-1]['name'], right['declarations'][-1]['name'] = (
            right['declarations'][-1]['name'], left['declarations'][-1]['name'])
        (site/MANIFEST).write_text(json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2)+'\n')
        reseal(site)
    cases.append(('incorrect-nested-ownership', 'unclassified v0.1.11 publication delta', nested/'frozen/site',
                  nested/'candidate/site', 2, swap_nested))
    cases.append(('nested-destination-line', 'unclassified v0.1.11 publication delta', nested/'frozen/site',
                  nested/'candidate/site', 2, lambda s: (edit(s/MANIFEST, b'"line": 9,', b'"line": 10,'), reseal(s))))
    for label, message, old, new, schema, change in cases:
        target = mutated(label, new, change)
        expect(label, message, lambda: compare(old, target, authority='frozen', schema=schema), found)

    def declared(lookup, **changes):
        """Change one published specification entry, found by its name ``lookup``; counts and hashes stay consistent."""
        def change(site):
            data = json.loads((site/MANIFEST).read_bytes())
            next(e for f in data['source_view']['files'] for e in f['declarations']
                 if e['name'] == lookup).update(changes)
            (site/MANIFEST).write_text(json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2)+'\n')
        return change

    def resealed(name, old, new):
        return lambda s: (edit(s/name, old, new), reseal(s))
    search = 'api/gnatdoc-search-index.json'
    published = {n: (p.relative_to(literal/'candidate/site').as_posix()) for p in
                 (literal/'candidate/site/api').glob('*.html') if p.name != 'index.html'
                 for n in re.findall(r'<h1>([^<]+)</h1>', p.read_text())}
    official_old = literal/'official/site'
    for label, message, change in (
            ('moved-official-destination', 'a v0.1.10 destination was lost, moved or reassigned',
             declared('Identifier_Controls.Put_Open', line=1)),
            ('unauthorized-addition', 'added declaration is not in the independent compiler inventory',
             declared('Qualified_Literals.Put_Space', name='Qualified_Literals.Put_Forged')),
            ('addition-at-wrong-line', 'added declaration is not in the independent compiler inventory',
             declared('Qualified_Literals.Put_Space', line=1)),
            ('addition-with-wrong-body', 'added declaration has an unproven body',
             declared('Character_Defaults.Get', body_line=5)),
            ('addition-with-wrong-omission', 'added declaration has an unproven body',
             declared('Entity_Kinds.Reset', body_omission='unsupported-or-unresolved-profile')),
            ('lost-search-record', 'a v0.1.10 search record was lost or changed',
             resealed(search, b'"Identifier_Controls.Put_Open"', b'"Identifier_Controls.Put_Opel"')),
            ('unauthorized-search-record', 'added search record',
             resealed(search, b'function Get return', b'function Got return')),
            ('changed-native-text', 'native page text changed',
             resealed(published['Character_Defaults'], b'<h2>Description</h2>', b'<h2>Descriptions</h2>')),
            ('redirected-source-link', 'source links are not exactly those of the verified declarations',
             resealed(published['Character_Defaults'], b'character_defaults.adb.html#L11', b'character_defaults.adb.html#L5')),
            ('changed-correspondence', 'source correspondence is not that of the verified declarations',
             resealed('api/source/src/character_defaults.ads.html', b'at line 11', b'at line 12')),
            ('changed-index', 'index page differs beyond the verified search authority',
             resealed('api/index.html', b'</title>', b' </title>')),
            ('changed-counts', 'manifest counts are not those of the verified publication',
             lambda s: edit(s/MANIFEST, b'"linked_types": ', b'"linked_types": 1')),
            ('changed-source-text', 'published source text changed',
             resealed('api/source/src/character_defaults.ads.html', b'Put', b'Pot')),
            ('changed-asset', 'unclassified publication delta', resealed('api/gnatdoc.css', b'{', b'{ '))):
        target = mutated(label, literal/'candidate/site', change)
        expect(label, message, lambda: compare_new_inputs(official_old, target, schema=2, oracle=oracle), found)
    found.update(runtime_controls(repository, work/'runtime', frozen))
    return found


def runtime_controls(repository, work, frozen):
    """Committed copies of the candidate runtime with one unclassified change each, and a stale pin."""
    found = {}
    package = 'src/ada_gnatdoc_enhancer'

    def copy(label, change):
        root = work/label
        shutil.copytree(repository/package, root/package, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copyfile(repository/'pyproject.toml', root/'pyproject.toml')
        change(root)
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(root), '-c', 'user.name=control', '-c', 'user.email=control@invalid',
                        '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', label], check=True)
        return root

    accepted = copy('unchanged', lambda root: None)
    check_runtime(frozen, accepted)
    for label, message, change in (
            ('unclassified-runtime-change', 'unclassified runtime package delta: src/ada_gnatdoc_enhancer/inventory.py',
             lambda r: (r/package/'inventory.py').write_bytes((r/package/'inventory.py').read_bytes()+b'\n')),
            ('added-runtime-module', 'runtime package inventory changed',
             lambda r: (r/package/'extra.py').write_text('X = 1\n')),
            ('removed-runtime-module', 'runtime package inventory changed',
             lambda r: (r/package/'nested_packages.py').unlink()),
            ('version-not-advanced', 'unclassified runtime package delta: pyproject.toml',
             lambda r: (r/'pyproject.toml').write_text((r/'pyproject.toml').read_text().replace(CANDIDATE, RELEASED))),
            ('extra-version-change', 'unclassified runtime package delta: src/ada_gnatdoc_enhancer/__init__.py',
             lambda r: (r/package/'__init__.py').write_text((r/package/'__init__.py').read_text()+'# 0.1.11\n'))):
        root = copy(label, change)
        expect(label, message, lambda: check_runtime(frozen, root), found)
    stale = copy('uncommitted-runtime-input', lambda root: None)
    (stale/package/'stray.py').write_text('X = 1\n')
    expect('uncommitted-runtime-input', 'unexpected runtime input', lambda: check_candidate_inputs(stale), found)
    return found


def check_candidate_inputs(root):
    from release_0110_authorities import check_inputs
    return check_inputs(root)


def stale_pin_controls(repository, workspace):
    """A pin changed after review, and a carried-over v0.1.10 manifest, are refused without mutation."""
    from ada_gnatdoc_enhancer.config import load
    from ada_gnatdoc_enhancer.pipeline import enhance, verify

    found = {}
    source = workspace/'new/character-literals-2/candidate'
    root = workspace/'controls/stale-pin'
    shutil.copytree(source, root)
    data = json.loads((root/'site'/MANIFEST).read_bytes())['source_view']['native_evidence']
    pin = root/data['native_manifest']
    pin.write_bytes(pin.read_bytes().replace(b'}', b' }', 1))
    text = (root/'project.toml').read_text() + ''.join(
        f'\n[source_view]\nschema_version = 2\nmode = "{data["mode"]}"\nnative_manifest = "{pin.name}"\n'
        f'native_manifest_sha256 = "{data["native_manifest_sha256"]}"\n')
    (root/'pinned.toml').write_text(text)
    before = tree(root/'site')
    expect('stale-native-pin', 'native source-view evidence hash mismatch', lambda: load(root, 'pinned.toml'), found)
    carried = workspace/'controls/carried-manifest'
    shutil.copytree(workspace/'new/character-literals-0/candidate', carried)
    (carried/'site'/MANIFEST).write_bytes((workspace/'new/character-literals-0/official/site'/MANIFEST).read_bytes())
    config = load(carried, 'project.toml')
    published = tree(carried/'site')
    expect('carried-v0110-manifest', 'presentation schema/tool/project mismatch',
           lambda: verify(config, carried/'site'), found)
    require(tree(root/'site') == before and tree(carried/'site') == published, 'a rejected control mutated output')
    return found


def qualify(repository, workspace, frozen, official, official_sdist, opencl_source=None, opencl_pristine=None):
    identity = subject(repository, frozen)
    workspace.mkdir(parents=True, exist_ok=False)
    (workspace/'subject.json').write_text(json.dumps(identity, indent=2, sort_keys=True)+'\n')
    pin_script = extract_official_sdist(official_sdist, workspace)
    report = dict(subject=identity, optimized=bool(sys.flags.optimize))
    report['retained'] = retained(repository, workspace, frozen, official)
    print(f'retained: {len(report["retained"])} profiles version-only against official v0.1.10 and frozen main',
          flush=True)
    report['new_inputs'] = new_inputs(repository, workspace, frozen, official, pin_script)
    print(f'new inputs: {len(report["new_inputs"])} publications qualified', flush=True)
    if opencl_source is not None:
        report['opencl'] = opencl(repository, workspace, frozen, official, pin_script, opencl_source, opencl_pristine)
        print('opencl: version-only against frozen main; official v0.1.10 rejection reproduced', flush=True)
    report['controls'] = controls(repository, workspace, frozen)
    report['controls'].update(stale_pin_controls(repository, workspace))
    print(f'controls: {len(report["controls"])} mutations rejected by their stated rule', flush=True)
    # The subject is re-checked after rendering: the qualification wrote nothing into it.
    require(subject(repository, frozen)['runtime'] == identity['runtime'], 'subject changed during qualification')
    check_candidate(repository)
    (workspace/'release-compatibility.json').write_text(json.dumps(report, indent=1, sort_keys=True)+'\n')
    print('RELEASE-0111-QUALIFIED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('repository', 'workspace', 'frozen-main', 'official-python', 'official-sdist'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--opencl-source', type=Path, help='clean checkout of pinned OpenCL Ada, built')
    parser.add_argument('--opencl-pristine', type=Path, help='its pristine GNATdoc 26.0.0 output')
    args = parser.parse_args()
    if (args.opencl_source is None) != (args.opencl_pristine is None):
        parser.error('--opencl-source and --opencl-pristine go together')
    qualify(args.repository.resolve(), args.workspace.resolve(), args.frozen_main.resolve(),
            args.official_python.absolute(), args.official_sdist.resolve(),
            args.opencl_source.resolve() if args.opencl_source else None,
            args.opencl_pristine.resolve() if args.opencl_pristine else None)
