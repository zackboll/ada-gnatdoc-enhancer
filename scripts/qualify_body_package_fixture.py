#!/usr/bin/env python3
"""Mandatory compiler, dual-authority and resealed publication controls."""
import argparse
from dataclasses import replace
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.source_view import source_navigation
from ada_gnatdoc_enhancer.util import digest, sorted_json
from body_package_compiler import CrossReferences, profiles
from compare_body_package_resolution import compare
from compare_release_016_017 import require
from pin_source_view import pin
from qualify_body_profile_conformance import check_official
from qualify_body_package_mel import MANIFEST, REPOSITORY, check_frozen, render, runtime_sources


FIXTURE = REPOSITORY/'tests/fixtures/body-package-resolution'
SPEC, BODY = 'lab-client.ads', 'lab-client.adb'
ROWS = ((10, 14, 'Visit', 9, 14), (11, 14, 'Visit', 4, 14), (12, 13, 'Size', 15, 13),
        (13, 13, 'Size', 14, 13), (14, 14, 'Combined', 17, 14), (16, 14, 'Unsupported', 23, 14),
        (17, 13, 'Historic', 28, 13), (18, 14, 'Frozen', 29, 14))
NEW = {10, 11, 12, 13, 14}
OMISSION = 'unsupported-or-unresolved-profile'
NATIVE = 'api/'+digest(b'Lab.Client')+'.html'


def compiler(work):
    work.mkdir()
    subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', str(FIXTURE/BODY)], cwd=work, check=True)
    paths = {p.name: p for root in (runtime_sources(), FIXTURE) for p in root.glob('*.ad?')}
    ali = CrossReferences(work/'lab-client.ali', paths)
    ledger = []
    for sl, sc, name, bl, bc in ROWS:
        a, b = (SPEC, sl, sc), (BODY, bl, bc)
        profile = profiles(ali, a, b, name)
        require(profile['form'] == ('expression-function' if sl in {12, 13, 17} else 'ordinary-body'),
                'unexpected fixture compiler completion form')
        ledger.append(dict(anchor=digest(str(sl).encode()), name=name, omission=OMISSION,
                           specification=('src/'+SPEC, sl, sc), implementation=('src/'+BODY, bl, bc), profile=profile))
    # Negative controls replace only a subtype at one site. A compiler must
    # reject the incompatible completion for conformance, not for bad syntax.
    cases = {'wrong-library-owner': ('Value : Renamed.Item) is', 'Value : Lab.Other.Item) is'),
             'wrong-renamed-target': ('package Renamed renames Types;', 'package Renamed renames Other;'),
             'wrong-instance': ('return First.Vector) is', 'return Second.Vector) is'),
             'wrong-class-wide': ("Renamed.Item'Class", 'Renamed.Item'),
             'wrong-nested-formal': ('Item : Lab.Types.Item)', 'Item : Lab.Other.Item)')}
    for label, (before, after) in cases.items():
        folder = work/label; shutil.copytree(FIXTURE, folder)
        path = folder/BODY; source = path.read_text()
        require(source.count(before) == 1, 'incorrect negative Ada preimage: '+label)
        path.write_text(source.replace(before, after))
        result = subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', BODY], cwd=folder,
                                text=True, capture_output=True)
        log = result.stdout+result.stderr
        (folder/'compiler.log').write_text(log)
        require(result.returncode and any(w in log for w in ('missing body', 'not fully conformant',
                'not type conformant', 'conflicts with declaration')), f'bad negative compiler result {label}: {log}')
    (work/'ledger.json').write_text(sorted_json(dict(negative=list(cases), destinations=ledger,
        sources={p.name: digest(p.read_bytes()) for p in sorted(FIXTURE.glob('*.ad?'))})))
    return ledger


def native(work):
    api = work/'api'; api.mkdir(parents=True)
    (api/'gnatdoc.css').write_text('/* Fixture GNATdoc stylesheet. */\n')
    docs = {'Lab': [], 'Lab.Types': [('Item', 2, 2)], 'Lab.Other': [('Item', 2, 2)],
            'Lab.Client': [(name, sl, sl+int(sl == 14)) for sl, _, name, *_ in ROWS]}
    links = []
    for package, rows in docs.items():
        page = digest(package.encode())+'.html'
        links.append(f'<li><a href={page} target=document-content>{package}</a></li>')
        source = (FIXTURE/(package.lower().replace('.', '-')+'.ads')).read_text().splitlines()
        sections = []
        for name, a, b in rows:
            profile = '\n'.join(line.strip() for line in source[a-1:b]).removesuffix(';')
            sections.append(f'<h4 id={digest(str(a).encode())}>{name}</h4>'
                            f'<pre class=ada-code-snippet><code>{escape(profile)}\n</code></pre>')
        (api/page).write_text('<!DOCTYPE html><html><link rel=stylesheet href=gnatdoc.css>'
            f'<body class=content><h1>{package}</h1><h2>Description</h2><p>Package resolution control</p>'
            + ''.join(sections) + '</body></html>\n')
    (api/'index.html').write_text('''<!DOCTYPE html><html class=main>
<link rel=stylesheet href=gnatdoc.css><body class=main><div class=side-navigation>
<ul class=tab-bar><li class=tab><a href=#compilation-units>Compilation Units</a>
<li class=tab><a href=#tagged-types>Tagged Types</a></ul><div class=content-column>
<h2 id=compilation-units>Compilation Units</h2><ul>'''+''.join(links)+'''</ul>
<h2 id=tagged-types>Tagged types</h2><ul></ul></div></div>
<div class=document-content><iframe name=document-content></iframe></div></body></html>\n''')
    return work


def mutations(work, official, frozen, candidate, t1, additions):
    changes = {'wrong-library-ownership': {11: 9}, 'wrong-renaming-target': {10: 4},
               'wrong-instance': {12: 14}, 'swap-same-member': {12: 14, 13: 15},
               'wrong-implementation-line': {14: 18}, 'displaced-frozen': {18: None},
               'displaced-released': {17: None}, 'fabricated-expression': {16: 15}}
    rejected = {}
    for label in (*changes, 'unaffected-omission', 'source-page', 'source-text', 'resealed-count'):
        target = work/'mutated'; shutil.copytree(candidate, target)
        data = json.loads((target/MANIFEST).read_bytes())
        identity = data['source_view']; body, = identity['bodies']
        spec, = [f for f in identity['files'] if f['source'] == 'src/'+SPEC]
        entries = {e['line']: e for e in spec['declarations']}
        text = (target/NATIVE).read_bytes()

        def link(line):
            return (f' <a class="view-source" target="_top" href="source/{body["source"]}.html#L{line}">'
                    'View body</a>').encode() if line is not None else b''

        for line, dest in changes.get(label, {}).items():
            entry = entries[line]; prior = entry.pop('body_line', None)
            marker = (rb'<h4 id="?'+entry['anchor'].encode()+rb'"?>[^<]+</h4>'
                      rb'<a [^>]+>View specification</a>') + re.escape(link(prior))
            text, count = re.subn(marker, lambda m: m[0].removesuffix(link(prior))+link(dest), text)
            require(count == 1, 'incorrect native mutation preimage')
            if dest is None:
                entry.pop('body_source'); entry['body_omission'] = OMISSION
            else:
                entry.pop('body_omission', None); entry.update(body_line=dest, body_source=body['source'])
            delta = int(dest is not None)-int(prior is not None)
            data['counts']['body_operation_links'] += delta
            data['counts']['body_operation_omissions'] -= delta
        if label in changes:
            (target/NATIVE).write_bytes(text)
            paired = [e for e in entries.values() if 'body_line' in e]
            for local, remote, reverse in ((spec, body, False), (body, spec, True)):
                page = target/local['page']
                nav = source_navigation(local['page'], remote['page'], paired, reverse=reverse)
                after, count = re.subn(rb'<nav aria-label="Ada source correspondence">.*?</nav>',
                                       lambda _: nav.encode(), page.read_bytes())
                require(count == 1, 'incorrect reciprocal mutation preimage')
                page.write_bytes(after)
        elif label == 'unaffected-omission':
            entries[16]['body_omission'] = 'ambiguous-body-candidates'
        elif label == 'source-page':
            shutil.copyfile(target/body['page'], target/'api/source/extra.adb.html')
        elif label == 'source-text':
            page = target/body['page']; page.write_bytes(page.read_bytes().replace(b'Combined', b'Fabricated'))
        elif label == 'resealed-count':
            data['counts']['body_operation_links'] += 1
        data['output_sha256'] = {name: digest((target/name).read_bytes()) for name in data['output_sha256']}
        (target/MANIFEST).write_text(sorted_json(data))
        for authority, rows in ((official, t1+additions), (frozen, additions)):
            try:
                compare(authority, target, schema=2, authorized=rows)
            except ValueError as error:
                require(str(error).startswith(('unclassified BODY-004B', 'publication file inventory changed')),
                        f'unexpected mutation failure {label}: {error}')
            else:
                raise ValueError('accepted resealed mutation: '+label)
        rejected[label] = 'rejected by both authorities'
        shutil.rmtree(target)
    return rejected


def qualify(official, frozen, work):
    work.mkdir(parents=True)
    authorities = dict(official=check_official(official, work, REPOSITORY), frozen=check_frozen(frozen, work))
    ledger = compiler(work/'compiler')
    t1 = [row for row in ledger if row['specification'][1] == 18]
    new = [row for row in ledger if row['specification'][1] in NEW]
    root = work/'authority'; shutil.copytree(FIXTURE, root/'src')
    filename = 'project.toml'
    (root/filename).write_text('''schema_version = 1
project = "Body package resolution"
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
    pristine = native(work/'native')
    config = load(root, filename)
    comparisons = {}
    for schema in (0, 1, 2):
        options = {}
        if schema:
            path = root/f'native-{schema}.json'
            pin(root, filename, pristine, path, schema)
            options = dict(schema_version=schema, native_manifest=path.name, native_manifest_sha256=digest(path.read_bytes()),
                           mode='public-specifications'+('-and-bodies' if schema == 2 else ''))
        rel, base, site, repeat = [work/f'{name}-{schema}' for name in ('release', 'frozen', 'candidate', 'repeat')]
        for target in (rel, base, site, repeat):
            shutil.copytree(pristine, target)
        render(official, work, root, filename, options, config, rel)
        render(frozen, work, root, filename, options, config, base)
        settings = replace(config, source_view=options)
        enhance(settings, site); verify(settings, site)
        initial = hashes(site)
        enhance(settings, site); verify(settings, site); enhance(settings, repeat); verify(settings, repeat)
        require(initial == hashes(site) == hashes(repeat), 'fixture idempotence/rebuild mismatch')
        comparisons[schema] = dict(official=compare(rel, site, schema=schema, authorized=t1+new if schema == 2 else None),
                                   frozen=compare(base, site, schema=schema, authorized=new if schema == 2 else None))
    rejected = mutations(work, rel, base, site, t1, new)
    (work/'qualification.json').write_text(sorted_json(dict(authorities=authorities, comparisons=comparisons,
                                                            mutations=rejected, additions=len(new))))
    print(f'{len(ledger)} compiler profiles, {len(new)} additions, {len(rejected)} resealed mutation controls')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('official-python', 'frozen-python', 'workspace'):
        parser.add_argument('--'+name, type=Path, required=True)
    a = parser.parse_args()
    qualify(a.official_python.absolute(), a.frozen_python.absolute(), a.workspace.resolve())