#!/usr/bin/env python3
"""Replay E7 against GNAT, three isolated authorities, and complete publications."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import asdict, replace
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from ada_gnatdoc_enhancer.body_destinations import AMBIGUOUS, BODY_RULES, package_reconciliation
from ada_gnatdoc_enhancer.body_sources import inventory
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.source_view import source_navigation
from ada_gnatdoc_enhancer.util import digest, sorted_json
from body_package_compiler import Callable, CrossReferences, helper_profile, profiles, sha
from compare_body_aliased_formals import compare
from compare_body_package_resolution import compare as compare_package
from compare_release_016_017 import require
from pin_source_view import pin, pin_supplemental
from qualify_body_navigation import BASELINE
from qualify_body_package_mel import MANIFEST, OMISSIONS, REPOSITORY, check_frozen, check_official, render, runtime_sources
from qualify_body_package_retained import FIXTURE as RETAINED


FROZEN_B = 'efbb7cf5f2cc5eda535327968171beb1fb4a4114'
TREE_B = '12aa9459d18bb030f24832727fec54ae3d7d11f9'
FIXTURE = REPOSITORY/'tests/fixtures/body-aliased-formals'
SPEC, BODY = 'leases.ads', 'leases.adb'
NATIVE = 'api/'+digest(b'Leases')+'.html'
ROWS = ((5, 15, 'Close'), (6, 10, 'Close'), (7, 20, 'Modes'), (11, 30, 'Text'),
        (13, 35, 'Retained'), (14, 37, 'Ordinary'))
RESEARCH_SHA = '9f55cf9d0b87ae87ae4b81b91c1967dc6c067574e9a45577824d30310828f04e'
MEL = 'e108396b95d3d8515618fd34087cb31632f47a70'
MEL_TREE = '6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027'
PRIVATE_MEL = 'ada/src/ams-mel_c_api.ads'
REVIEWED_PRIVATE = {
    'pinned': ('5b09b96793c91165fac51e158bb9bd4e5239c208771e1164b34549f6913676dc',
               '6460ccb38a8d5de75067fca35d219a3c8ce1040fad8dfe09bb118586839cfaf6'),
    'mel': ('30f1f81c00631f63134707c3c511eedb775cf8cf63246954ea946172d23de565',
            '2e2ad7f898dd74cc560487a3fd01f32431526164051724e69ad181083b839363'),
    'commands': ('66b7492cabd29328bf29b77da681c16edd7c4c1fcdbe222c9e621878e4f75b28',
                 'e9cf5a7247b60d2fbbb09b64c3b8cade933dec7f0079a197f557a5c7917644e1'),
}


def read(path):
    return json.loads(path.read_bytes())


def authorities(work, official, frozen_a, frozen_b):
    result = dict(official=check_official(official, work, REPOSITORY),
                  a=check_frozen(frozen_a, work), b=check_frozen(frozen_b, work, commit=FROZEN_B, tree=TREE_B))
    require(len({r['origin'] for r in result.values()}) == 3, 'authority installs are not isolated')
    return result


def compile_fixture(work):
    work.mkdir()
    def compile_at(source, where):
        return subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', str(source)],
                              cwd=where, capture_output=True, text=True)

    positive = compile_at(FIXTURE/BODY, work)
    (work/'compiler.log').write_text(positive.stdout+positive.stderr)
    require(positive.returncode == 0, 'valid E7 fixture did not compile')
    paths = {p.name: p for p in FIXTURE.glob('*.ad?')}
    ali = CrossReferences(work/'leases.ali', paths)
    rows = []
    helper = helper_profile(ali, (BODY, 5, 14), 'Close')
    for sl, bl, name in ROWS:
        col = 13 if name == 'Retained' else 14
        record = profiles(ali, (SPEC, sl, col), (BODY, bl, col), name)
        row = dict(anchor=digest(str(sl).encode()), name=name, specification=('src/'+SPEC, sl, col),
                   implementation=('src/'+BODY, bl, col), profile=record)
        if name == 'Close':
            row.update(omission=AMBIGUOUS[1], blocker=helper)
            audit_distinct(row, (SPEC, sl-3, 9), ('kinds.ads', 2, 9), ('kinds.ads', 1, 9))
        rows.append(row)
    modes = rows[2]['profile']['formals']
    require([(m['name'], m['mode'], m['aliased']) for m in modes] ==
            list(zip('abcde', [('in',)]*3+[('out',), ('in', 'out')], [True]*5)), 'wrong aliased designation/mode')
    literal = '"Case ""Ada"" -- inside"'
    require(rows[3]['profile']['formals'][0]['default'] == literal, 'default literal spelling changed')
    source = (FIXTURE/BODY).read_text()
    rejected = {}
    for label, old, new in (
            ('remove-input-aliasing', 'A : aliased in Frame_Lease', 'A : in Frame_Lease'),
            ('remove-output-aliasing', 'D : aliased out Frame_Lease', 'D : out Frame_Lease'),
            ('remove-in-out-aliasing', 'E : aliased in out Frame_Lease', 'E : in out Frame_Lease'),
            ('add-aliasing', 'Frame : in out Frame_Lease', 'Frame : aliased in out Frame_Lease'),
            ('different-string', literal, literal.replace('Ada', 'GNAT')),
            ('different-string-case', literal, literal.replace('Case', 'case')),
            ('different-doubled-quote-content', literal, literal.replace('""Ada""', 'Ada'))):
        require(source.count(old) == 1, 'compiler control source preimage changed')
        path = work/label; shutil.copytree(FIXTURE, path)
        (path/BODY).write_text(source.replace(old, new))
        control = compile_at(path/BODY, path)
        (path/'compiler.log').write_text(control.stdout+control.stderr)
        require(control.returncode != 0 and re.search(r'not (fully |mode )?conform|does not match', control.stderr),
                'GNAT did not reject conformance mutation: '+label)
        sl, bl = (11, 30) if label.startswith('different-') else (7, 20)
        if label == 'add-aliasing':
            sl, bl = 5, 15
        name = {5: 'Close', 7: 'Modes', 11: 'Text'}[sl]
        a, b = [Callable(p, (p.name, line, 14), name) for p, line in ((FIXTURE/SPEC, sl), (path/BODY, bl))]
        require([f.designation for f in a.formals] != [f.designation for f in b.formals],
                'independent reader missed conformance mutation: '+label)
        rejected[label] = 'GNAT and profile designations reject'
    report = dict(profiles=rows, rejected=rejected, source_sha256={n: sha(p) for n, p in paths.items()})
    (work/'ledger.json').write_text(sorted_json(report))
    return report


def audit_distinct(row, spec_type, helper_type, alias_target):
    """Audit the exact E7 witness from source occurrences, not completion references."""
    profile, helper = row['profile'], row['blocker']
    require(profile['form'] == helper['form'] == 'ordinary-body' and
            profile['result'] is None and helper['result'] is None and
            len(profile['formals']) == len(helper['formals']) == 1, 'unexpected Close profile shape')
    main, blocker = profile['formals'][0], helper['formals'][0]
    require(main['mode'] == blocker['mode'] == ('in', 'out') and not main['aliased'] and blocker['aliased'] and
            not main['subtype']['class_wide'] and not blocker['class_wide'] and
            main['default'] is None and blocker['default'] is None and blocker['name'] == 'handle',
            'wrong Close formal designation')
    a, b, c = main['subtype']['specification'], main['subtype']['implementation'], blocker['subtype']
    require(a['definition'] == b['definition'] == spec_type and c['definition'] == helper_type and
            spec_type != helper_type and a['instance'] is b['instance'] is c['instance'] is None,
            'incorrect helper or overload subtype identity')
    require(len(c['qualifiers']) == 1 and c['qualifiers'][0]['renaming_target'] == alias_target,
            'wrong independent package renaming target')


def options_for(root, filename, pristine, schema, manifest_name=None):
    if schema == 0:
        return {}
    path = root/(manifest_name or f'profile-e7-native-{schema}.json')
    if path.exists():
        with TemporaryDirectory(prefix='e7-pin-', dir=root) as directory:
            rebuilt = Path(directory)/'native.json'
            pin(root, filename, pristine, rebuilt, schema)
            require(path.read_bytes() == rebuilt.read_bytes(), 'retained native evidence differs from fresh pin')
    else:
        pin(root, filename, pristine, path, schema)
    return dict(schema_version=schema, native_manifest=path.name, native_manifest_sha256=sha(path),
                mode='public-specifications'+('-and-bodies' if schema == 2 else ''))


def publications(work, root, filename, pristine, config, interpreters, additions, *, prior_a=(), prior_b=()):
    comparisons = {}
    for schema in (0, 1, 2):
        options = options_for(root, filename, pristine, schema)
        sites = {name: work/f'{name}-{schema}' for name in (*interpreters, 'candidate', 'rebuilt')}
        for path in sites.values():
            shutil.copytree(pristine, path)
        for label, python in interpreters.items():
            render(python, work, root, filename, options, config, sites[label])
        settings = replace(config, source_view=options)
        site, rebuilt = sites['candidate'], sites['rebuilt']
        enhance(settings, site); verify(settings, site)
        initial = hashes(site)
        enhance(settings, site); verify(settings, site)
        enhance(settings, rebuilt); verify(settings, rebuilt)
        require(initial == hashes(site) == hashes(rebuilt), 'E7 idempotence or independent rebuild differs')
        comparisons[schema] = dict(official_to_a=compare_package(sites['official'], sites['a'], schema=schema,
                                                                  authorized=prior_a if schema == 2 else ()),
                                   a_to_b=compare_package(sites['a'], sites['b'], schema=schema,
                                                          authorized=prior_b if schema == 2 else ()),
                                   b_to_c=compare(sites['b'], site, schema=schema,
                                                  authorized=additions if schema == 2 else ()))
    return comparisons


def fixture_acquisition(root, inputs, pages):
    api = root/'api'; api.mkdir(parents=True)
    (api/'gnatdoc.css').write_text('/* Fixture GNATdoc stylesheet. */\n')
    links = []
    for package, source, entries in pages:
        filename = digest(package.encode())+'.html'
        lines = (inputs/source).read_text().splitlines()
        sections = []
        for start, end, name in entries:
            code = '\n'.join(line.strip() for line in lines[start-1:end])
            if not code.startswith('type '):
                code = code.removesuffix(';')
            sections.append(f'<h4 id={digest(str(start).encode())}>{name}</h4>'
                            f'<pre class=ada-code-snippet><code>{escape(code)}\n</code></pre>')
        (api/filename).write_text('<!DOCTYPE html><html><link rel=stylesheet href=gnatdoc.css>'
                        f'<body class=content><h1>{package}</h1><h2>Description</h2><p>E7 fixture</p>'
                        + ''.join(sections) + '</body></html>\n')
        links.append(f'<li><a href={filename} target=document-content>{package}</a></li>')
    inventory_html = '\n'.join(links)
    (api/'index.html').write_text(f'''<!DOCTYPE html><html class=main>
<link rel=stylesheet href=gnatdoc.css><body class=main><div class=side-navigation>
<ul class=tab-bar><li class=tab><a href=#compilation-units>Compilation Units</a>
<li class=tab><a href=#tagged-types>Tagged Types</a></ul><div class=content-column>
<h2 id=compilation-units>Compilation Units</h2><ul>
{inventory_html}</ul>
<h2 id=tagged-types>Tagged types</h2><ul></ul></div></div>
<div class=document-content><iframe name=document-content></iframe></div></body></html>
''')
    return root


def native_fixture(root):
    return fixture_acquisition(root, FIXTURE, [
        ('Kinds', 'kinds.ads', [(2, 2, 'Handle')]),
        ('Leases', SPEC, [(2, 2, 'Frame_Lease'), (3, 3, 'Navigation_Request'), (15, 15, 'Unsupported')]+
         [(a, 10 if name == 'Modes' else a, name) for a, _, name in ROWS])])


def mutations(work, baseline_site, site, additions):
    rejected = {}
    for label, changes in (
            ('swapped-close', {5: 10, 6: 15}), ('helper-link', {5: 5}), ('wrong-line', {5: 16}),
            ('unauthorized-transition', {15: 42}), ('displaced-ordinary', {14: None}),
            ('displaced-expression', {13: None}), ('unaffected-omission', {}), ('resealed-navigation', {})):
        with TemporaryDirectory(dir=work) as temp:
            target = Path(temp)/'site'; shutil.copytree(site, target)
            data = read(target/MANIFEST)
            spec, = [s for s in data['source_view']['files'] if s['source'] == 'src/'+SPEC]
            body, = data['source_view']['bodies']
            entries = {e['line']: e for e in spec['declarations']}
            text = (target/NATIVE).read_bytes()

            def link(line):
                return (f' <a class="view-source" target="_top" href="source/{body["source"]}.html#L{line}">'
                        'View body</a>').encode() if line is not None else b''

            for line, dest in changes.items():
                entry = entries[line]; prior = entry.pop('body_line', None)
                marker = (rb'<h4 id="?'+entry['anchor'].encode()+rb'"?>[^<]+</h4>'
                          rb'<a [^>]+>View specification</a>') + re.escape(link(prior))
                text, count = re.subn(marker, lambda m: m[0].removesuffix(link(prior))+link(dest), text)
                require(count == 1, 'incorrect native mutation preimage')
                if dest is None:
                    entry.pop('body_source'); entry['body_omission'] = AMBIGUOUS[1]
                else:
                    entry.pop('body_omission', None); entry.update(body_line=dest, body_source=body['source'])
                delta = int(dest is not None)-int(prior is not None)
                data['counts']['body_operation_links'] += delta
                data['counts']['body_operation_omissions'] -= delta
            if changes or label == 'resealed-navigation':
                (target/NATIVE).write_bytes(text)
                paired = [dict(e) for e in entries.values() if 'body_line' in e]
                if label == 'resealed-navigation':
                    next(e for e in paired if e['line'] == 5)['body_line'] = 16
                for local, remote, reverse in ((spec, body, False), (body, spec, True)):
                    path = target/local['page']
                    nav = source_navigation(local['page'], remote['page'], paired, reverse=reverse)
                    text, count = re.subn(rb'<nav aria-label="Ada source correspondence">.*?</nav>',
                                          lambda _: nav.encode(), path.read_bytes())
                    require(count == 1, 'incorrect reciprocal mutation preimage')
                    path.write_bytes(text)
            else:
                entries[15]['body_omission'] = 'unsupported-or-unresolved-profile'
            data['output_sha256'] = {name: sha(target/name) for name in data['output_sha256']}
            (target/MANIFEST).write_text(sorted_json(data))
            expect_rejection(lambda: compare(baseline_site, target, schema=2, authorized=additions),
                             'unclassified BODY-004C', label)
            rejected[label] = 'rejected by exact projection after resealing'
    bad = deepcopy(additions[0])
    bad['blocker']['formals'][0]['subtype']['definition'] = (SPEC, 2, 9)
    expect_rejection(lambda: audit_distinct(bad, (SPEC, 2, 9), ('kinds.ads', 2, 9), ('kinds.ads', 1, 9)),
                     'incorrect helper or overload subtype identity', 'wrong-helper-subtype')
    rejected['wrong-helper-subtype'] = 'rejected by independent compiler evidence'
    return rejected


def expect_rejection(check, message, label):
    try:
        check()
    except ValueError as error:
        require(str(error).startswith(message), f'unexpected {label} rejection: {error}')
    else:
        raise ValueError('accepted mutation: '+label)


def fixture(work, interpreters):
    ledger = compile_fixture(work/'compiler')
    additions = [r for r in ledger['profiles'] if r['name'] == 'Close']
    modes, = [r for r in ledger['profiles'] if r['name'] == 'Modes']
    additions.append(dict(modes, omission='unsupported-or-unresolved-profile'))
    text, = [r for r in ledger['profiles'] if r['name'] == 'Text']
    root = work/'authority'; shutil.copytree(FIXTURE, root/'src')
    filename = 'project.toml'
    (root/filename).write_text('''schema_version = 1
project = "Aliased formals qualification"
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
    report = publications(work, root, filename, native_fixture(work/'native'), load(root, filename), interpreters,
                          additions, prior_a=[dict(text, omission='unsupported-or-unresolved-profile')])
    stages = reconciliation(load(root, filename), calls(work/'official-2'), calls(work/'a-2'),
                            calls(work/'b-2'), additions)
    require(len([e for e in stages.values() if e['blockers']]) == 2, 'fixture lacks both blocker witnesses')
    rejected = mutations(work, work/'b-2', work/'candidate-2', additions)
    from qualify_body_private_evidence import qualify
    private = qualify(work/'private-evidence', interpreters)
    return dict(comparisons=report, reconciliation=stages, mutations=rejected, compiler_controls=ledger['rejected'],
                private_evidence=private)


def calls(site):
    return {e['anchor']: dict(e, source=f['source'], package=f['package'])
            for f in read(site/MANIFEST)['source_view']['files'] for e in f['declarations']
            if e['kind'] in ('function', 'procedure')}


def reconciliation(config, official, prior_a, prior_b, additions):
    packages_by_name = packages(config)
    _, bodies, units = inventory(config, packages_by_name)
    wanted = {row['anchor']: row for row in additions}
    require(len(wanted) == len(additions) and official.keys() == prior_a.keys() == prior_b.keys(),
            'callable inventory differs across authorities')
    groups = defaultdict(list)
    for e in official.values():
        groups[e['package'].lower()].append(e)
    rows = {}
    for key, entries in groups.items():
        ops = [SimpleNamespace(declaration=SimpleNamespace(kind=e['kind'], name=e['name'].rsplit('.', 1)[1],
                               source_line=e['line']), section=SimpleNamespace(anchor=e['anchor'])) for e in entries]
        spec, body = units[key], bodies[key].unit if key in bodies else None
        args = packages_by_name[key], ops, spec, body, units
        result = package_reconciliation(*args)
        without_e2 = package_reconciliation(*args, rules=BODY_RULES - {'E2'}) if wanted.keys() & {
            e['anchor'] for e in entries} else None
        if without_e2 is not None:
            without_e7 = package_reconciliation(*args, rules=BODY_RULES - {'E7'})
            without_private = package_reconciliation(*args[:-1], dict(units)) if units.private_libraries else None
        reversed_units = type(units)()
        reversed_units.update(reversed(list(units.items())))
        reversed_units.private_libraries.update(reversed(list(units.private_libraries.items())))
        reverse = package_reconciliation(args[0], reversed(ops), replace(spec, headers=spec.headers[::-1]) if spec else None,
                                         replace(body, headers=body.headers[::-1]) if body else None, reversed_units)
        require(result == reverse, 'E7 depends on inventory order')
        for e in entries:
            anchor = e['anchor']
            observed = [result.released[anchor], result.frozen[anchor], result.package_final[anchor]]
            prior = [(a[anchor].get('body_line'), a[anchor].get('body_omission')) for a in (official, prior_a, prior_b)]
            require(observed == prior, 'historical stages differ from isolated publications: '+anchor)
            row = wanted.get(anchor)
            raw, final = result.raw[anchor], result.final[anchor]
            require(final == ((row['implementation'][1], None) if row else prior[-1]),
                    f'candidate differs from independently authorized destinations: {anchor}: {final}')
            evidence = result.blockers.get(anchor, ())
            record = dict(official=prior[0], frozen_a_raw=result.frozen_raw[anchor], frozen_a=prior[1],
                          frozen_b_raw=result.package_raw[anchor], frozen_b=prior[2], raw=raw, final=final,
                          blockers=[asdict(w) for w in evidence])
            if row and 'blocker' in row:
                require(raw == final and prior[-1] == result.package_raw[anchor] == AMBIGUOUS and
                        without_e2.raw[anchor] == without_e2.final[anchor] ==
                        without_e7.raw[anchor] == without_e7.final[anchor] == AMBIGUOUS,
                        'missing E7/E2 causal regression: '+anchor)
                witness, = evidence
                helper = row['blocker']
                formal, = helper['formals']
                diff, = witness.differences
                spec_type = row['profile']['formals'][0]['subtype']['specification']
                expected_spec = spec_type['declaring_unit']+'.'+row['spec_type_name'] if 'spec_type_name' in row else (
                    'leases.'+('frame_lease' if e['line'] == 5 else 'navigation_request'))
                expected_spec = row.get('spec_identity', expected_spec)
                expected_helper = formal['subtype']['declaring_unit']+'.'+row.get('helper_type_name', 'handle')
                require(witness.header.line == helper['declaration'][1] and witness.header.name == row['name'].lower() and
                        witness.rules == ('E2', 'E7') and diff.formal_index == 0 and
                        (diff.specification, diff.blocker) == (expected_spec, expected_helper),
                        'matcher blocker subtype differs from independent GNAT evidence: '+anchor)
                record.update(without_E2=without_e2.final[anchor], without_E7=without_e7.final[anchor])
                if without_private is not None:
                    require(without_private.raw[anchor] == without_private.final[anchor] == AMBIGUOUS,
                            'missing private authorization causal regression: '+anchor)
                    record['without_private_evidence'] = without_private.final[anchor]
            rows[anchor] = record
    require(wanted.keys() <= rows.keys(), 'independently authorized callable missing')
    return rows


def fingerprint(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}


def research():
    require(sha(OMISSIONS) == RESEARCH_SHA, 'immutable BODY-003 inventory changed')
    rows = [r for r in read(OMISSIONS)['omissions'] if {'E2', 'E7'} in map(set, r['required_extensions'])]
    require(len(rows) == 2 and all(r['name'] == 'Close' and r['released_omission'] == AMBIGUOUS[1] for r in rows),
            'incomplete independent target inventory')
    return rows


def mel_compiler(work, root, ali_path, baseline_calls, *, pinned):
    """BODY-003 selects native identities; GNAT independently selects retained lines."""
    rows = research()
    bf = rows[0]['compiler']['body']; bn = Path(bf).name
    sf = rows[0]['specification']; sn = Path(sf).name
    paths = {p.name: p for p in (root/'ada/src').glob('*.ad?')}
    ali = CrossReferences(ali_path, paths)
    require(ali.units[bn] == ali.units[sn] == 'ams.mel.ir.image', 'wrong compiled MEL unit')
    helpers = [e.definition for e in ali.entities.values() if e.name == 'close' and e.kind == 'U' and
               e.definition[0] == bn and any(f.aliased for f in Callable(paths[bn], e.definition, 'Close').formals)]
    require(len(helpers) == 1 and (not pinned or helpers[0] == (bn, 142, 14)), 'wrong body-only helper definition')
    blocker = helper_profile(ali, helpers[0], 'Close')
    additions = []
    for r in rows:
        accessor = baseline_calls[r['anchor']]
        require(accessor['source'] == sf and accessor['package'] == r['package'] and
                accessor.get('body_omission') == r['released_omission'], 'wrong independent native declaration')
        defining = [e for e in ali.entities.values() if e.definition[:2] == (sn, accessor['line']) and
                    e.kind == 'U' and e.name == 'close']
        require(len(defining) == 1, 'wrong or ambiguous Close defining coordinate')
        ent, = defining
        a = ent.definition
        b, = [p for p, role, _ in ent.refs if role == 'b']
        require(b[0] == bn, 'completion outside Image body')
        name = re.search(r'\(\w+ : in out (\w+)\)', r['declaration'])[1].lower()
        target = r['compiler']
        if pinned:
            require(a == (sn, r['line'], r['defining_column']) and b == (bn, target['line'], target['column']),
                    'fresh compiler disagrees with immutable research coordinates')
            native = [e for e in read(root/'obj/docs/native-anchors.json').values() if e['anchor'] == r['anchor']]
            require(len(native) == 1 and native[0]['signature'].rstrip(';') == r['declaration'].rstrip(';') and
                    re.search(r'\bid=["\']?'+re.escape(r['anchor'])+r'(?=["\'\s>])',
                              (root/'_site/api'/native[0]['page']).read_text()),
                    'fresh GNATdoc anchor differs from immutable research')
        c_api = 'ams-mel_c_api.ads'
        resolved = profiles(ali, a, b, 'Close')
        form, = resolved['formals']
        require(form['name'] == ('frame' if name == 'frame_lease' else 'request'), 'wrong Close formal')
        kinds = [(sn, name), (c_api, 'frame_snapshot_handle'), (c_api, 'mel_c_api')]
        definitions = []
        for filename, defining_name in kinds:
            options = [e.definition for e in ali.entities.values() if e.definition[0] == filename and
                       e.name == defining_name and (e.kind in 'Kk' if defining_name == 'mel_c_api' else e.kind.isupper())]
            require(len(options) == 1, 'missing or ambiguous type/package defining token: '+defining_name)
            definitions.append(options[0])
        row = dict(anchor=r['anchor'], package=r['package'], name='Close', omission=r['released_omission'],
                   specification=(sf, *a[1:]), implementation=(bf, *b[1:]), profile=resolved, blocker=blocker,
                   spec_type_name=name, helper_type_name='frame_snapshot_handle')
        audit_distinct(row, *definitions)
        additions.append(row)
    require(len({r['profile']['formals'][0]['subtype']['specification']['definition'] for r in additions}) == 2,
            'Close overloads do not have distinct subtype identities')
    shutil.copyfile(ali_path, work/ali_path.name)
    (work/'compiler-ledger.json').write_text(sorted_json(dict(ali_sha256=sha(ali_path), destinations=additions,
            sources=fingerprint(root/'ada/src'), runtime_sources=fingerprint(runtime_sources()))))
    return additions


def reviewed_mel_pin(root, filename, options, corpus):
    native_sha, private_sha = REVIEWED_PRIVATE[corpus]
    require(options['native_manifest_sha256'] == native_sha and sha(root/PRIVATE_MEL) == private_sha,
            'reviewed MEL private source or native authority changed')
    out = root/'private-dependencies.json'
    expected = sorted_json(dict(schema_version=1, native_manifest_sha256=native_sha, private_children={
        PRIVATE_MEL: dict(package='ams.mel_c_api', sha256=private_sha)})).encode()
    recorded = pin_supplemental(root, filename, options['native_manifest'], native_sha, out, [PRIVATE_MEL])
    require(out.read_bytes() == expected and recorded == dict(manifest=out.name, sha256=digest(expected)),
            'MEL supplemental manifest differs from independent review projection')
    return recorded


def replay(work, root, filename, pristine, config, previous, additions, *, schema2=None, supplemental=None):
    """Compare with already fully qualified, independently rendered historical inputs."""
    result = {}
    for schema in (0, 1, 2):
        options = prior_options(root, filename, pristine, schema, previous['b'][schema])
        require(schema != 2 or schema2 is None or options == schema2, 'historical schema-2 configuration differs')
        if schema == 2 and supplemental is not None:
            unapproved = work/'without-private-evidence'; shutil.copytree(pristine, unapproved)
            settings = replace(config, source_view=options)
            enhance(settings, unapproved); verify(settings, unapproved)
            result['without_private_evidence'] = compare(previous['b'][2], unapproved, schema=2)
            options = dict(options, supplemental_evidence=supplemental)
        settings = replace(config, source_view=options)
        site, rebuilt = work/f'candidate-{schema}', work/f'rebuilt-{schema}'
        for target in (site, rebuilt):
            shutil.copytree(pristine, target)
        enhance(settings, site); verify(settings, site)
        initial = hashes(site)
        enhance(settings, site); verify(settings, site)
        enhance(settings, rebuilt); verify(settings, rebuilt)
        require(initial == hashes(site) == hashes(rebuilt), 'E7 idempotence or independent rebuild differs')
        b = previous['b'][schema]
        result[str(schema)] = compare(b, site, schema=schema, authorized=additions if schema == 2 else (),
                                      supplemental=supplemental if schema == 2 else None)
        if schema != 2:
            for label in ('official', 'a'):
                compare(previous[label][schema], site, schema=schema)
    return result


def stats(stages, inventory, additions, *, expression_count=None):
    reasons = Counter(e['final'][1] for e in stages.values() if e['final'][1])
    before = sum(e['frozen_b'][0] is not None for e in stages.values())
    after = sum(e['final'][0] is not None for e in stages.values())
    named = Counter(e['name'] for e in inventory.values())
    overloaded = sum(stages[a]['final'][0] is not None and named[e['name']] > 1 for a, e in inventory.items())
    require(after == before + len(additions), 'unexpected destination displacement')
    result = dict(callables=len(stages), before=before, after=after, omissions=reasons,
                  coverage=round(100*after/len(stages), 2), overloaded=overloaded,
                  raw_final_differences={a: e for a, e in stages.items() if e['raw'] != e['final']})
    if expression_count is not None:
        result.update(expressions=expression_count, ordinary=after-expression_count)
    return result


def previous_publications(prior, *, pinned):
    prefix = 'release' if pinned else 'released'
    official = {n: prior/f'{prefix}-{n}' for n in (0, 1, 2)}
    if pinned:
        official[2] = prior/'official-schema2'
    return dict(official=official, a={n: prior/f'frozen-{n}' for n in (0, 1, 2)},
                b={n: prior/f'candidate-{n}' for n in (0, 1, 2)})


def prior_options(root, filename, pristine, schema, site):
    if not schema:
        return {}
    options = read(site/MANIFEST)['source_view']['native_evidence']
    configured = load(root, filename).source_view
    if configured == options:
        # For the already bound authentic schema-2 context, enhance/verify
        # independently recheck all native and owned-source bytes.
        require(sha(root/options['native_manifest']) == options['native_manifest_sha256'],
                'configured historical native evidence bytes differ')
        verified = configured
    else:
        verified = options_for(root, filename, pristine, schema, options['native_manifest'])
    require(verified == options, 'historical native source evidence differs')
    return verified


def pinned_mel(work, export, prior, mel_repository, interpreters):
    git = lambda *args: subprocess.check_output(['git', '-C', str(mel_repository), *args])
    require(git('rev-parse', MEL+'^{tree}').decode().strip() == MEL_TREE, 'wrong pinned MEL authority')
    sources = git('ls-tree', '-r', '--name-only', MEL, 'ada/src').decode().splitlines()
    source_hashes = {p: digest(git('show', MEL+':'+p)) for p in sources}
    require(source_hashes == {'ada/src/'+p: h for p, h in fingerprint(export/'ada/src').items()} ==
            {'ada/src/'+p: h for p, h in fingerprint(prior/'source/ada/src').items()}, 'pinned source bytes differ')
    for name in ('ada/ams_mel.gpr', 'native/ams_mel_c.gpr', 'docs_api.gpr', 'docs_internal.gpr'):
        require(digest(git('show', MEL+':'+name)) == sha(export/name), 'pinned project context differs')
    # Compile in the pinned library project, not an approximation of its source path.
    shutil.copytree(export/'ada', work/'ada', ignore=shutil.ignore_patterns('obj', 'lib'))
    native_project = work/'native-project'; native_project.mkdir()
    shutil.copyfile(export/'native/ams_mel_c.gpr', native_project/'ams_mel_c.gpr')
    for name in ('obj', 'lib'):
        (native_project/'build'/name).mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if k not in {'ADA_INCLUDE_PATH', 'ADA_OBJECTS_PATH',
                                                            'GPR_PROJECT_PATH', 'GCC_EXEC_PREFIX', 'COMPILER_PATH'}}
    with (work/'project-compile.log').open('w') as log:
        for cmd in (['gnatmake', '--version'], ['gprbuild', '--version'],
                    ['gprbuild', '-p', '-f', '-P', 'ada/ams_mel.gpr', '-aP', str(native_project), '-c', '-u',
                     'ams-mel-ir-image.adb', '-cargs:Ada', '-gnatc']):
            log.write(repr(cmd)+'\n'); log.flush()
            subprocess.run(cmd, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    baseline_sites = previous_publications(prior, pinned=True)
    # Re-render B from its separately installed and verified payload, then
    # compare all bytes to the historical B qualification before reusing it.
    root = work/'source'; shutil.copytree(prior/'source', root)
    filename = 'docs/gnatdoc-body-effective.toml'
    prior_identity = read(prior/'official-identity.json')
    config = replace(load(root, filename), guide_sha256=prior_identity['guide_sha256'])
    native = export/'_site'
    for schema in (0, 1, 2):
        options = prior_options(root, filename, native, schema, baseline_sites['b'][schema])
        site = work/f'b-authority-{schema}'; shutil.copytree(native, site)
        render(interpreters['b'], work, root, filename, options, config, site)
        compare_package(baseline_sites['b'][schema], site, schema=schema)
    prev = {label: calls(paths[2]) for label, paths in baseline_sites.items()}
    arows = [dict(row, omission=prev['official'][row['anchor']]['body_omission']) for row in
             read(prior/'authorized-destinations.json')]
    prior_ledger = read(prior/'compiler-ledger.json')
    runtime = runtime_sources()
    for file in prior_ledger['sources'].values():
        path = runtime/Path(file['path']).name if file['path'].startswith('gnat-adainclude/') else export/file['path']
        require(sha(path) == file['sha256'], 'prior compiler source differs: '+file['path'])
    b_rows = prior_ledger['destinations']
    for row in [*arows, *b_rows]:
        ali = prior/'compiled'/(Path(row['implementation'][0]).stem+'.ali')
        require(sha(ali) == row['ali_sha256'], 'prior raw compiler evidence differs: '+ali.name)
    cumulative = dict(official_to_a=compare_package(baseline_sites['official'][2], baseline_sites['a'][2],
                                                     schema=2, authorized=arows),
                      a_to_b=compare_package(baseline_sites['a'][2], baseline_sites['b'][2],
                                              schema=2, authorized=b_rows))
    bf = 'ams-mel-ir-image.ali'
    destinations = mel_compiler(work, export, work/'ada/obj'/bf, prev['b'], pinned=True)
    require(fingerprint(work/'ada/src') == fingerprint(export/'ada/src'), 'project compiler source bytes differ')
    supplemental = reviewed_mel_pin(root, filename, prior_identity['source_view'], 'pinned')
    settings = replace(config, source_view=dict(config.source_view, supplemental_evidence=supplemental))
    stages = reconciliation(settings, prev['official'], prev['a'], prev['b'], destinations)
    b_stats = read(prior/'body-package-mel.json')['stats']
    # BODY-003 independently established the official 591 expression completions.
    expressions = 591 + b_stats['additions']['expression-function']
    coverage = stats(stages, prev['b'], destinations, expression_count=expressions)
    require((coverage['callables'], coverage['before'], coverage['after'], coverage['overloaded']) ==
            (1108, 1091, 1093, 261), 'unexpected pinned MEL coverage')
    require(coverage['expressions'] == 627 and coverage['ordinary'] == 466 and coverage['omissions'] == {
        'implementation-expression': 10, 'unsupported-or-nonconformant-body-profile': 4, 'specification-renaming': 1},
        'unexpected pinned MEL omission distribution')
    comparisons = replay(work, root, filename, native, config, baseline_sites, destinations,
                         schema2=prior_identity['source_view'], supplemental=supplemental)
    require(len(comparisons['2']['changed_files']) == 4, 'unexpected pinned publication delta')
    (work/'reconciliation.json').write_text(sorted_json(stages))
    print('pinned MEL:', coverage['before'], '+', len(destinations), '=', coverage['after'], flush=True)
    return dict(stats=coverage, comparisons=comparisons, cumulative=cumulative, supplemental_evidence=supplemental, source_tree=MEL_TREE,
                source_commit=MEL, source_sha256=source_hashes)


def retained(work, prior, interpreters, *, core_prior=None):
    measurements = {}
    provenance = read(RETAINED/'provenance.json')
    report = read(prior/'retained.json')['corpora'] | (
        read(core_prior/'retained.json')['corpora'] if core_prior is not None else {})
    for name in ('mel', 'commands', 'core'):
        previous = (core_prior if name == 'core' and core_prior is not None else prior)/name
        out = work/name; out.mkdir()
        origin = 'core' if name == 'core' else 'mel'
        root = out/'source'; shutil.copytree(previous/'authority', root)
        filename = BASELINE[origin]
        config = load(root, filename)
        native = previous/'native'
        sites = previous_publications(previous, pinned=False)
        compiled = previous/'compiled-source'
        require(report[name]['compiled_tree'] == provenance[name]['tree'] and
                fingerprint(compiled) == report[name]['compiled_source_sha256'], 'retained compiler inputs changed')
        by_name = {p.name: p for p in compiled.rglob('*.ad?')}
        require(all(by_name[p.name].read_bytes() == p.read_bytes()
                    for p in (root/('public' if name == 'core' else 'ada/src')).glob('*.ad?')),
                'retained publication sources differ from compiled bytes')
        for schema in (0, 1, 2):
            site = out/f'b-authority-{schema}'; shutil.copytree(native, site)
            render(interpreters['b'], out, root, filename, prior_options(root, filename, native, schema, sites['b'][schema]),
                   config, site)
            compare_package(sites['b'][schema], site, schema=schema)
        prev = {label: calls(paths[2]) for label, paths in sites.items()}
        destinations = [] if name == 'core' else mel_compiler(out, compiled,
            previous/'ali/ams-mel-ir-image.ali', prev['b'], pinned=False)
        supplemental = None
        settings = config
        if destinations:
            options = prior_options(root, filename, native, 2, sites['b'][2])
            supplemental = reviewed_mel_pin(root, filename, options, name)
            settings = replace(config, source_view=dict(options, supplemental_evidence=supplemental))
        stages = reconciliation(settings, prev['official'], prev['a'], prev['b'], destinations)
        coverage = stats(stages, prev['b'], destinations)
        require(coverage['before'] == {'mel': 1025, 'commands': 1036, 'core': 272}[name],
                'wrong retained BODY-004B total')
        if name == 'core':
            exponent, = [a for a, e in prev['b'].items() if e['source'] == 'public/opencv-core.ads' and e['line'] == 1011]
            require(stages[exponent]['final'] == (None, 'unsupported-or-unresolved-profile'),
                    'Core exponent default is no longer unsupported')
        comparisons = replay(out, root, filename, native, config, sites, destinations, supplemental=supplemental)
        (out/'reconciliation.json').write_text(sorted_json(stages))
        measurements[name] = dict(stats=coverage, comparisons=comparisons, supplemental_evidence=supplemental,
                                  prior_qualification=report[name])
        print(name+':', coverage['before'], '+', len(destinations), '=', coverage['after'], flush=True)
    return measurements


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('corpus', choices=('fixture', 'pinned-mel', 'retained'))
    for key in ('official-python', 'frozen-a-python', 'frozen-b-python', 'workspace'):
        parser.add_argument('--'+key, type=Path, required=True)
    for key in ('historical', 'historical-core', 'export', 'mel-repository'):
        parser.add_argument('--'+key, type=Path)
    cli = parser.parse_args()
    work = cli.workspace.resolve(); work.mkdir(parents=True)
    interpreters = dict(official=cli.official_python.absolute(), a=cli.frozen_a_python.absolute(),
                        b=cli.frozen_b_python.absolute())
    identity = authorities(work, *interpreters.values())
    if cli.corpus == 'fixture':
        data = fixture(work, interpreters)
    elif cli.corpus == 'pinned-mel':
        require(cli.historical and cli.export and cli.mel_repository, 'pinned MEL requires export and authorities')
        data = pinned_mel(work, cli.export.resolve(), cli.historical.resolve(), cli.mel_repository.resolve(), interpreters)
    else:
        require(cli.historical, 'retained corpora require a frozen retained replay')
        data = retained(work, cli.historical.resolve(), interpreters,
                        core_prior=cli.historical_core.resolve() if cli.historical_core else None)
    (work/'qualification.json').write_text(sorted_json(dict(authorities=identity, **data)))