#!/usr/bin/env python3
"""Independent compiler and exact publication qualification for E9."""
import argparse
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from body_package_compiler import CrossReferences, profiles, sha
from compare_body_aliased_formals import compare as compare_aliases
from compare_body_package_resolution import compare as compare_prior
from compare_expression_destinations import project_additions
from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest
from compare_release_0111_0112 import release_transition
from qualify_body_aliased_formals import (BASELINE, calls, expect_rejection, fingerprint, fixture_acquisition,
                                         previous_publications, prior_options, read)
from qualify_body_package_mel import check_frozen, render, runtime_sources
from qualify_source_return import backlink_mutations, configured_authority, project_backlinks


REPOSITORY = Path(__file__).resolve().parents[1]
FROZEN_C = '6b0781e35548fe05b3ca73c923533b8eed578a88'
TREE_C = '682c2d0c65fcabb8e5ee040476f187b0c2544436'
MEL = 'e108396b95d3d8515618fd34087cb31632f47a70'
MEL_TREE = '6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027'
TRANSITIONS = {'implementation-expression', 'unsupported-or-nonconformant-body-profile',
               'unsupported-or-unresolved-profile', 'ambiguous-body-candidates', 'ambiguous-specification-candidates'}
COMMANDS = 'ams-mel-ir-scheduling-commands'
CHANNEL = 'ams-mel-ir-channel.ads'
OWNER = 'ams.mel.ir.channel'
RETAINED_COMMANDS = ((90, 79, 'Status', 'Outcome'), (94, 82, 'Value', 'Command_Return'),
                     (99, 85, 'Rejection_Code', 'Error_Code'), (131, 117, 'Status', 'Outcome'),
                     (135, 119, 'Value', 'Command_Return'), (140, 126, 'Rejection_Code', 'Error_Code'))


def write(path, record):
    path.write_text(json.dumps(record, sort_keys=True, indent=2, ensure_ascii=False)+'\n')


def compiler_fixture(work):
    sys.path.insert(0, str(REPOSITORY/'tests'))
    from test_body_use_visibility import STANDARD_KIND, STANDARD_PROFILES, cases, inputs

    report = {}
    for label, spec, body, extras, _, rows, valid in cases():
        target = work/label
        target.mkdir()
        key, spec_name, sources = inputs(spec, body, extras)
        body_name = spec_name[:-1]+'b'
        for filename, text in sources.items():
            (target/filename).write_text(text)
        proc = subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', body_name],
                              cwd=target, capture_output=True, text=True)
        (target/'compiler.log').write_text(proc.stdout+proc.stderr)
        require((proc.returncode == 0) == valid, f'GNAT outcome differs: {label}: {proc.stderr}')
        if not valid:
            if label == 'standard-hidden-mismatch':
                require(f'expected type "Standard.{STANDARD_KIND}"' in proc.stderr and
                        f'found type "{STANDARD_KIND}" defined at e9-kinds.ads:2' in proc.stderr,
                        'GNAT did not distinguish the competing package type from Standard')
            else:
                require(re.search(r'ambiguous|not visible|invalid|conflicts|limited|undefined', proc.stderr, re.I),
                        'unexpected GNAT failure: '+label)
        verified = []
        expected = STANDARD_PROFILES.get(label, rows)
        if expected:
            paths = {p.name: p for p in target.glob('*.ad?')}
            ali = CrossReferences((target/body_name).with_suffix('.ali'), paths)
            for sl, bl, owner in expected:
                record = profiles(ali, (spec_name, sl, 13), (body_name, bl, 13), 'Pick')
                for site in ('specification', 'implementation'):
                    result = record['result'][site]
                    correct = (result.get('descriptor') == STANDARD_KIND.lower() and 'definition' not in result
                               if owner is None else result.get('definition') == (owner, 2, 9))
                    require(correct,
                            f'wrong independently expected type: {label}/{site}')
                verified.append(record)
        report[label] = dict(compiled=valid, profiles=verified)
    write(work/'compiler-ledger.json', report)


def fixture_publication(work, frozen, *, compilers):
    from ada_gnatdoc_enhancer.config import load
    from ada_gnatdoc_enhancer.pipeline import enhance, verify
    from qualify_body_aliased_formals import options_for

    sys.path.insert(0, str(REPOSITORY/'tests'))
    from test_body_use_visibility import BODY, SPEC, inputs

    root = work/'authority'
    source = root/'src'; source.mkdir(parents=True)
    _, spec, texts = inputs(SPEC, BODY, {})
    for n, text in texts.items():
        (source/n).write_text(text)
    filename = 'project.toml'
    (root/filename).write_text('''schema_version = 1
project = "USE visibility qualification"
[gnatdoc]
version = "26.0.0"
[sources]
directories = ["src"]
comment_style = "leading"
[navigation]
mode = "packages"
[presentation]
theme = true
syntax_highlighting = true
type_links = true
''')
    pages = [('E9', 'e9.ads', []), ('E9.Kinds', 'e9-kinds.ads', [(2, 2, 'Outcome')]),
             ('E9.Other', 'e9-other.ads', [(2, 2, 'Outcome')]), ('E9.Empty', 'e9-empty.ads', []),
             ('E9.Client', spec, [(3, 3, 'Pick')])]
    native = fixture_acquisition(work/'native', source, pages)
    settings = load(root, filename)
    report = {}
    for schema in (0, 1, 2):
        config = replace(settings, source_view=options_for(root, filename, native, schema))
        backlinks = configured_authority(root, native, config.source_view)
        candidate, rebuilt, old = [work/f'{k}-{schema}' for k in ('candidate', 'rebuilt', 'frozen')]
        for p in (candidate, rebuilt, old):
            shutil.copytree(native, p)
        render(frozen, work, root, filename, config.source_view, config, old)
        for p in (candidate, rebuilt):
            enhance(config, p); verify(config, p)
        initial = fingerprint(candidate)
        enhance(config, candidate); verify(config, candidate)
        require(initial == fingerprint(candidate) == fingerprint(rebuilt), 'fixture reconstruction differs')
        rows = []
        if schema == 2:
            prior, = calls(old).values()
            obj = compilers/'expression'
            reader = CrossReferences(obj/'e9-client.ali', {p.name: p for p in obj.glob('*.ad?')})
            profile = profiles(reader, ('e9-client.ads', 3, 13), ('e9-client.adb', 3, 13), 'Pick')
            use = use_at(reader, obj/'e9-client.adb', 2, 'E9.Kinds', 'e9.kinds')
            rows = [dict(anchor=prior['anchor'], specification=('src/e9-client.ads', 3, 13),
                         implementation=('src/e9-client.adb', 3, 13), name='Pick', omission=prior['body_omission'],
                         profile=profile, visibility=dict(use=use))]
            report['negative_controls'] = mutation_controls(work, old, candidate, rows, backlinks=backlinks)
            supplier = source/'e9-kinds.ads'
            original = supplier.read_text()
            supplier.write_text(original.replace('end E9.Kinds;', 'private\n   type Unreviewed is range 0..1;\nend E9.Kinds;'))
            mutant = work/'compiler-valid-mutation'; shutil.copytree(source, mutant)
            with (mutant/'compiler.log').open('w') as log:
                subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', 'e9-client.adb'], cwd=mutant,
                               stdout=log, stderr=subprocess.STDOUT, check=True)
            pristine = work/'unpinned-mutation'; shutil.copytree(native, pristine)
            expect_rejection(lambda: enhance(config, pristine), 'specifications differ from independently pinned input', 'enhance')
            expect_rejection(lambda: verify(config, candidate), 'source differs from qualified presentation manifest', 'verify')
            require(initial == fingerprint(candidate) and fingerprint(pristine) == fingerprint(native),
                    'failed evidence check modified a publication')
            supplier.write_text(original)
            report['compiler_valid_stale_pin_rejected'] = ['enhance', 'verify']
        report[str(schema)] = compare(old, candidate, rows, compile_evidence=rows, schema=schema, backlinks=backlinks)
        if schema:
            # Require both the compiler-backed projection and the installed
            # candidate verifier to reject each independently resealed forgery.
            report[str(schema)]['backlink_mutations'] = {}
            for label in backlink_mutations(candidate, backlinks):
                expect_rejection(lambda: compare(old, candidate, rows, compile_evidence=rows,
                                                schema=schema, backlinks=backlinks),
                                 'unclassified ', label)
                expect_rejection(lambda: verify(config, candidate), 'enhanced output does not match source/manifest', label)
                report[str(schema)]['backlink_mutations'][label] = True
            require(fingerprint(candidate) == initial, 'backlink controls did not restore the candidate')
    write(work/'qualification.json', report)


def standard_publication(work, frozen, compilers, project):
    """No E9 projection is authorized for any Standard collision case."""
    from ada_gnatdoc_enhancer.config import load
    from ada_gnatdoc_enhancer.pipeline import enhance, verify
    from qualify_body_aliased_formals import options_for
    from test_body_use_visibility import STANDARD_KIND, STANDARD_PROFILES

    for label, profiles in STANDARD_PROFILES.items():
        stage = work/label
        root = stage/'authority'
        source = root/'src'
        shutil.copytree(compilers/label, source, ignore=shutil.ignore_patterns('*.ali', 'compiler.log'))
        shutil.copyfile(project, root/project.name)
        pages = [('E9', 'e9.ads', []), ('E9.Kinds', 'e9-kinds.ads', [(2, 2, STANDARD_KIND)]),
                 ('E9.Other', 'e9-other.ads', [(2, 2, 'Outcome')]), ('E9.Empty', 'e9-empty.ads', []),
                 ('E9.Client', 'e9-client.ads', [(sl, sl, 'Pick') for sl, _, _ in profiles])]
        native = fixture_acquisition(stage/'native', source, pages)
        config = load(root, project.name)
        report = {}
        for schema in (0, 1, 2):
            config = replace(config, source_view=options_for(root, project.name, native, schema))
            backlinks = configured_authority(root, native, config.source_view)
            old, site = [stage/f'{name}-{schema}' for name in ('frozen', 'candidate')]
            for path in (old, site):
                shutil.copytree(native, path)
            render(frozen, stage, root, project.name, config.source_view, config, old)
            enhance(config, site); verify(config, site)
            report[str(schema)] = compare(old, site, [], compile_evidence=[], schema=schema, backlinks=backlinks)
        write(stage/'qualification.json', report)


def use_at(ali, path, line, written, owner):
    """Independently verify the selected package occurrence in a USE item."""
    text = path.read_text().splitlines()[line-1]
    match = re.fullmatch(r'\s*use\s+('+re.escape(written)+r')\s*;\s*', text, re.I)
    require(match is not None, 'unexpected USE source preimage')
    last = written.rsplit('.', 1)[-1].lower()
    record = ali.qualifier((last, (path.name, line, match.end(1)-len(last)+1)))
    require(record['unit'] == owner and 'renaming_target' not in record and 'generic' not in record,
            'GNAT did not identify the expected public USE package')
    return record


def candidate_release():
    """The release of the in-process candidate engine, or None for a v0.1.9 engine (never read from candidate bytes)."""
    from ada_gnatdoc_enhancer import __version__

    require(__version__ in ('0.1.9', '0.1.10', '0.1.11', '0.1.12'), 'unexpected candidate engine version')
    return None if __version__ == '0.1.9' else __version__


def compare(baseline, candidate, rows, *, compile_evidence, schema=2, backlinks=None):
    """Project bytes only from independently reconstructed compiler evidence.

    Baselines are frozen v0.1.9 engines; the candidate is produced in-process.
    A release engine (v0.1.10 to v0.1.12) additionally carries exactly its
    release-version line transitions, nothing else.
    """
    release = candidate_release()
    if schema != 2:
        require(not rows and not compile_evidence, 'E9 is schema 2 only')
        return compare_prior(baseline, candidate, schema=schema, release=release, backlinks=backlinks)
    require(rows == compile_evidence, 'forged E9 visibility or compiler evidence')
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys() and MANIFEST in old, 'E9 publication inventory changed')
    data = manifest(old[MANIFEST], '0.1.9')
    view = data['source_view']
    require(view['schema_version'] == 2, 'wrong frozen schema for E9')
    entries = calls(baseline)
    proven, reasons = {}, {}
    for row in rows:
        source, line, _ = row['specification']
        body, dest, _ = row['implementation']
        entry = entries[row['anchor']]
        require((source, line, row['omission']) == (entry['source'], entry['line'], entry.get('body_omission')) and
                row['omission'] in TRANSITIONS and (source, line) not in proven and
                any(b['package'] == entry['package'] and b['source'] == body for b in view['bodies']),
                'unauthorized E9 omission transition or source ownership')
        proven[source, line], reasons[source, line] = dest, row['omission']
    for spec in view['files']:
        occupied = {e['body_line'] for e in spec['declarations'] if 'body_line' in e and e['anchor']}
        additions = [n for (path, _), n in proven.items() if path == spec['source']]
        require(len(additions) == len(set(additions)) and not occupied.intersection(additions),
                'E9 destination collides with historical destination')
    projected = project_additions(old, data, schema=2, destinations=proven, omission=reasons,
                                  kinds=('function', 'procedure'))
    if release:
        projected[MANIFEST] = release_transition(projected[MANIFEST], release)
    if backlinks is not None:
        projected = project_backlinks(projected, backlinks)
    changed = sorted(n for n in old if old[n] != new[n])
    wrong = sorted(n for n in projected if projected[n] != new[n])
    require(not wrong, 'unclassified E9 publication delta: '+repr(wrong))
    return dict(files=len(old), additions=len(rows), changed_files=changed, candidate_sha256=fingerprint(candidate))


def ledger(work, sources, ali_path, baseline, *, retained):
    paths = {p.name: p for root in (runtime_sources(), sources/'ada/src') for p in root.glob('*.ad?')}
    spec, body = COMMANDS+'.ads', COMMANDS+'.adb'
    inventory = calls(baseline)
    ali = CrossReferences(ali_path, paths)
    use = use_at(ali, paths[body], 6 if retained else 9, OWNER, OWNER)
    if retained:
        wanted = [(sl, bl, name, typ, None) for sl, bl, name, typ in RETAINED_COMMANDS]
        lines = dict(outcome=473, error_code=478, command_return=499)
    else:
        research = REPOSITORY/'research/gnatdoc-body-003/omissions.json'
        require(sha(research) == '9f55cf9d0b87ae87ae4b81b91c1967dc6c067574e9a45577824d30310828f04e',
                'BODY-003 authority changed')
        wanted = [(r['line'], r['compiler']['line'], r['name'], r['declaration'].rsplit('.', 1)[1][:-1], r['anchor'])
                  for r in read(research)['omissions'] if r['root_cause'] == 'C4']
        require(len(wanted) == 14, 'wrong frozen E9 research inventory')
        lines = dict(outcome=480, error_code=485, command_return=506)
    rows = []
    for sl, bl, name, typ, anchor in wanted:
        source = 'ada/src/'+spec
        entry, = [e for e in inventory.values() if e['source'] == source and e['line'] == sl]
        require((anchor is None or entry['anchor'] == anchor) and entry['name'].rsplit('.', 1)[1] == name,
                'baseline differs from independent E9 inventory')
        a, b = (spec, sl, 13), (body, bl, 13)
        profile = profiles(ali, a, b, name)
        lhs, rhs = (profile['result'][site] for site in ('specification', 'implementation'))
        identity = (CHANNEL, lines[typ.lower()], 9)
        require(lhs['definition'] == rhs['definition'] == identity and lhs['qualifiers'] and
                not rhs['qualifiers'] and rhs['declaring_unit'] == OWNER and rhs['instance'] is None,
                'GNAT did not establish independently expected USE subtype')
        rows.append(dict(anchor=entry['anchor'], package=entry['package'], name=name,
                         specification=('ada/src/'+spec, sl, 13), implementation=('ada/src/'+body, bl, 13),
                         omission=entry['body_omission'], profile=profile, resolved_type=identity,
                         visibility=dict(use=use, region=entry['package'], view='public', callable_site='body',
                                         qualified_site='specification'), ali_sha256=sha(ali_path)))
    write(work/'compiler-ledger.json', dict(destinations=rows, sources={n: sha(paths[n]) for n in
          (spec, body, CHANNEL, 'ams.ads', 'ams-mel.ads', 'ams-mel-ir.ads', 'ams-mel-ir-scheduling.ads')}))
    return rows


def pinned_compile(work, export, repository):
    git = lambda *cmd: subprocess.check_output(['git', '-C', str(repository), *cmd])
    require(git('rev-parse', MEL+'^{tree}').decode().strip() == MEL_TREE, 'wrong MEL authority tree')
    names = git('ls-tree', '-r', '--name-only', MEL, 'ada/src').decode().splitlines()
    expected = {n.removeprefix('ada/src/'): hashlib.sha256(git('show', MEL+':'+n)).hexdigest() for n in names}
    require(fingerprint(export/'ada/src') == expected, 'export is not the immutable MEL corpus')
    for name in ('ada/ams_mel.gpr', 'native/ams_mel_c.gpr'):
        require((export/name).read_bytes() == git('show', MEL+':'+name), 'project compiler context differs')
    shutil.copytree(export/'ada', work/'ada', ignore=shutil.ignore_patterns('obj', 'lib'))
    native = work/'native-project'; native.mkdir()
    shutil.copyfile(export/'native/ams_mel_c.gpr', native/'ams_mel_c.gpr')
    for name in ('obj', 'lib'):
        (native/'build'/name).mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if k not in {'ADA_INCLUDE_PATH', 'ADA_OBJECTS_PATH',
                                                            'GPR_PROJECT_PATH', 'GCC_EXEC_PREFIX', 'COMPILER_PATH'}}
    with (work/'compiler.log').open('w') as log:
        for cmd in (['gnatmake', '--version'], ['gprbuild', '--version'],
                    ['gprbuild', '-p', '-f', '-P', 'ada/ams_mel.gpr', '-aP', str(native), '-c', '-u',
                     COMMANDS+'.adb', '-cargs:Ada', '-gnatc']):
            log.write(repr(cmd)+'\n'); log.flush()
            subprocess.run(cmd, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    require(fingerprint(work/'ada/src') == expected, 'compiler source differs from pinned MEL')
    return work/'ada/obj'/(COMMANDS+'.ali')


def mutation_controls(work, baseline, candidate, rows, *, backlinks):
    if not rows:
        return {}
    rejected = {}
    source = 'api/source/'+rows[0]['implementation'][0]+'.html'
    for name in ('destination', 'source-text', 'metadata'):
        target = work/('mutation-'+name)
        shutil.copytree(candidate, target)
        values = read(target/MANIFEST)
        if name == 'source-text':
            p = target/source
            raw = p.read_bytes().replace(b'function', b'FUNCTION', 1)
            require(raw != p.read_bytes(), 'source text mutation missing preimage')
            p.write_bytes(raw)
            values['output_sha256'][source] = hashlib.sha256(raw).hexdigest()
        elif name == 'metadata':
            values['native_css_sha256'] = '0'*64
        else:
            item, = [e for f in values['source_view']['files'] for e in f['declarations'] if e['anchor'] == rows[0]['anchor']]
            item['body_line'] += 1
        write(target/MANIFEST, values)
        expect_rejection(lambda: compare(baseline, target, rows, compile_evidence=rows, backlinks=backlinks),
                         'unclassified E9', name)
        rejected[name] = True
    forged = deepcopy(rows)
    forged[0]['visibility']['use']['unit'] = 'unreviewed'
    expect_rejection(lambda: compare(baseline, candidate, forged, compile_evidence=rows, backlinks=backlinks),
                     'forged E9', 'visibility')
    return dict(rejected, visibility=True)


def replay(work, root, filename, native, historical, predecessors, python, rows, *, unpinned=None, guide_sha=None):
    from ada_gnatdoc_enhancer.config import load
    from ada_gnatdoc_enhancer.pipeline import enhance, verify

    report = {}
    config = load(root, filename)
    if guide_sha is not None:
        config = replace(config, guide_sha256=guide_sha)
    original = read(historical/'candidate-2'/MANIFEST)
    identity = original['source_view']
    settings = [('0', 0, False), ('1', 1, False), ('2', 2, 'supplemental_evidence' in identity)]
    if unpinned is not None:
        settings.append(('2-unpinned', 2, False))
    back = {}
    for label, schema, supplemental in settings:
        reference = unpinned if label == '2-unpinned' else historical/f'candidate-{schema}'
        options = prior_options(root, filename, native, schema, reference)
        if supplemental:
            options = dict(options, supplemental_evidence=identity['supplemental_evidence'])
        binding = replace(config, source_view=options)
        back[label] = configured_authority(root, native, options)
        frozen, candidate, rebuilt = [work/f'{s}-{label}' for s in ('frozen-c', 'candidate', 'rebuilt')]
        for target in (frozen, candidate, rebuilt):
            shutil.copytree(native, target)
        render(python, work, root, filename, options, binding, frozen)
        compare_prior(reference, frozen, schema=schema)
        for target in (candidate, rebuilt):
            enhance(binding, target); verify(binding, target)
        initial = fingerprint(candidate)
        enhance(binding, candidate); verify(binding, candidate)
        require(initial == fingerprint(candidate) == fingerprint(rebuilt), 'non-idempotent E9 or independent rebuild')
        additions = rows if schema == 2 else []
        report[label] = compare(frozen, candidate, additions, compile_evidence=additions,
                                schema=schema, backlinks=back[label])
        if schema != 2:
            for name, paths in predecessors.items():
                report[label][name] = compare_prior(paths[schema], candidate, schema=schema,
                                                    release=candidate_release(), backlinks=back[label])['files']
    report['negative_controls'] = mutation_controls(work, work/'frozen-c-2', work/'candidate-2', rows,
                                                    backlinks=back['2'])
    return report


def coverage(site, checkpoint, rows):
    before, after = calls(checkpoint), calls(site)
    require(before.keys() == after.keys(), 'callable inventory changed')
    expected = deepcopy(before)
    for row in rows:
        entry = expected[row['anchor']]
        del entry['body_omission']
        entry.update(body_source=row['implementation'][0], body_line=row['implementation'][1])
    require(expected == after, 'unclassified callable reconciliation change')
    return dict(callables=len(after), previous=sum('body_line' in e for e in before.values()),
                final=sum('body_line' in e for e in after.values()),
                omissions={e['anchor']: e['body_omission'] for e in after.values() if 'body_omission' in e})


def authentic(args, work):
    c = check_frozen(args.frozen_c_python, work, commit=FROZEN_C, tree=TREE_C)
    previous, b = args.historical, args.historical_b
    root = work/'source'
    shutil.copytree(previous/'source', root)
    native = (args.export/'_site').resolve()
    ali = pinned_compile(work, args.export, args.mel_repository)
    require(fingerprint(root/'ada/src') == fingerprint(args.export/'ada/src'), 'pin and compiler source differ')
    rows = ledger(work, root, ali, previous/'candidate-2', retained=False)
    old = previous_publications(b, pinned=True)
    released = calls(old['official'][2])
    a_rows = [dict(r, omission=released[r['anchor']]['body_omission']) for r in read(b/'authorized-destinations.json')]
    b_rows = read(b/'compiler-ledger.json')['destinations']
    c_rows = read(previous/'compiler-ledger.json')['destinations']
    supplemental = read(previous/'candidate-2'/MANIFEST)['source_view']['supplemental_evidence']
    predecessor_projection = dict(
        official_to_a=compare_prior(old['official'][2], old['a'][2], schema=2, authorized=a_rows),
        a_to_b=compare_prior(old['a'][2], old['b'][2], schema=2, authorized=b_rows),
        b_to_c=compare_aliases(old['b'][2], previous/'candidate-2', schema=2, authorized=c_rows,
                               supplemental=supplemental))
    report = replay(work, root, 'docs/gnatdoc-body-effective.toml', native, previous, old,
                    args.frozen_c_python, rows, unpinned=previous/'without-private-evidence',
                    guide_sha=read(b/'official-identity.json')['guide_sha256'])
    authorized = coverage(work/'candidate-2', previous/'candidate-2', rows)
    unpinned = coverage(work/'candidate-2-unpinned', b/'candidate-2', rows)
    require((authorized['callables'], authorized['previous'], authorized['final'],
             unpinned['previous'], unpinned['final']) == (1108, 1093, 1107, 1091, 1105), 'unexpected MEL coverage')
    omitted = [e for e in calls(work/'candidate-2').values() if 'body_omission' in e]
    require(len(omitted) == 1 and omitted[0]['name'] == 'AMS.MEL.RF.C2.Add_Job_Intervals' and
            omitted[0]['body_omission'] == 'specification-renaming', 'unexpected MEL omission')
    forms = [r['profile']['form'] for r in rows]
    require(forms.count('ordinary-body') == 4 and forms.count('expression-function') == 10, 'unexpected E9 forms')
    write(work/'qualification.json', dict(comparisons=report, predecessor_projection=predecessor_projection,
          authorized=authorized, unpinned=unpinned,
          frozen_c=c, mel_commit=MEL, mel_tree=MEL_TREE, ordinary=470, expressions=637))


def retained(args, work):
    from qualify_body_package_retained import FIXTURE

    authority = check_frozen(args.frozen_c_python, work, commit=FROZEN_C, tree=TREE_C)
    provenance = read(FIXTURE/'provenance.json')
    report = {}
    for name, checkpoint, after in (('mel', 1027, 1027), ('commands', 1038, 1044), ('core', 272, 272)):
        historical = args.historical/name
        prior = (args.historical_core if name == 'core' else args.historical_b)/name
        old_summary = read(prior.parent/'retained.json')['corpora'][name]
        require(old_summary['compiled_tree'] == provenance[name]['tree'] and
                fingerprint(prior/'compiled-source') == old_summary['compiled_source_sha256'],
                'retained compiled sources do not match qualified evidence')
        native = (prior/'native').resolve()
        output = work/name; output.mkdir()
        root = output/'source'; shutil.copytree(historical/'source', root)
        rows = []
        if name == 'commands':
            # Fresh compiler records from the independent frozen retained gate.
            compiled = prior/'compiled-source'
            require(all(p.read_bytes() == (compiled/p.relative_to(root)).read_bytes()
                        for p in (root/'ada/src').glob('*.ad?')), 'retained source and GNAT input differ')
            ali_path = prior/'ali'/(COMMANDS+'.ali')
            shutil.copyfile(ali_path, output/ali_path.name)
            rows = ledger(output, root, output/ali_path.name, historical/'candidate-2', retained=True)
        comparison = replay(output, root, BASELINE['core' if name == 'core' else 'mel'], native, historical,
                            previous_publications(prior, pinned=False), args.frozen_c_python, rows,
                            unpinned=historical/'without-private-evidence' if name != 'core' else None)
        measured = coverage(output/'candidate-2', historical/'candidate-2', rows)
        require((measured['previous'], measured['final']) == (checkpoint, after), 'retained checkpoint differs: '+name)
        report[name] = dict(coverage=measured, comparisons=comparison, compiler_authority=old_summary)
    write(work/'qualification.json', dict(corpora=report, frozen_c=authority))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('compiler', 'fixture', 'pinned-mel', 'retained'))
    parser.add_argument('--workspace', required=True, type=Path)
    for name in ('frozen-c-python', 'frozen-b-python', 'historical', 'historical-b', 'historical-core', 'export', 'mel-repository'):
        parser.add_argument('--'+name, type=Path)
    args = parser.parse_args()
    work = args.workspace.resolve()
    work.mkdir(parents=True)
    if args.mode == 'compiler':
        compiler_fixture(work)
    elif args.mode == 'fixture':
        require(args.frozen_c_python is not None, 'fixture requires independently installed frozen BODY-004C')
        check_frozen(args.frozen_c_python, work, commit=FROZEN_C, tree=TREE_C)
        compilers = work/'compiler'; compilers.mkdir()
        compiler_fixture(compilers)
        fixture_publication(work, args.frozen_c_python, compilers=compilers)
        standard_publication(work, args.frozen_c_python, compilers, work/'authority/project.toml')
        if args.frozen_b_python:
            from qualify_body_aliased_formals import FROZEN_B, TREE_B
            from qualify_body_private_evidence import qualify
            check_frozen(args.frozen_b_python, work, commit=FROZEN_B, tree=TREE_B)
            write(work/'private-evidence.json', qualify(work/'private-evidence', {'b': args.frozen_b_python},
                                                        source_returns=True))
    elif args.mode == 'pinned-mel':
        require(all(getattr(args, key) is not None for key in ('frozen_c_python', 'historical', 'historical_b',
                    'export', 'mel_repository')), 'pinned-mel requires frozen and compiler authorities')
        authentic(args, work)
    else:
        require(all(getattr(args, key) is not None for key in ('frozen_c_python', 'historical', 'historical_b',
                    'historical_core')), 'retained replay requires all frozen authorities')
        retained(args, work)


if __name__ == '__main__':
    main()