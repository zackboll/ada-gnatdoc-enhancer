#!/usr/bin/env python3
"""Complete synthetic publication comparison and mutation controls for BODY-004A."""
import argparse
from dataclasses import replace
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.source_view import source_navigation
from ada_gnatdoc_enhancer.util import digest, sorted_json
from compare_body_profile_conformance import compare
from compare_release_016_017 import require
from pin_source_view import pin
from qualify_body_profile_compiler import ADDED, BODY, FIXTURE, ROWS, SPEC, compile_fixture
from qualify_body_navigation import MANIFEST, browser

WHEEL = '62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811'
RELEASE = '39198ef71aa15b1b237c26742cd2bcf98d1ba008'
TREE = '706f983f337fbb53949f264e2bad897f836d0610'
PACKAGE = 'Profile_Conformance'
NATIVE = 'api/'+digest(PACKAGE.encode())+'.html'
OFFICIAL_CHECK = f'''
import importlib.metadata as md, json, sys
from pathlib import Path
from ada_gnatdoc_enhancer import __file__ as module, __version__
d = md.distribution('ada-gnatdoc-enhancer')
origin = json.loads(d.read_text('direct_url.json'))
if (__version__ != '0.1.9' or d.version != __version__ or 'dir_info' in origin or
    not Path(module).resolve().is_relative_to(Path(sys.prefix).resolve()) or
    Path(module).resolve() != Path(d.locate_file('ada_gnatdoc_enhancer/__init__.py')).resolve() or
    origin.get('archive_info', {{}}).get('hashes', {{}}).get('sha256') != {WHEEL!r}):
    raise ValueError('expected independently installed official v0.1.9')
'''


def official_run(python, cwd, code):
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONOPTIMIZE')}
    flags = ['-O'] if not __debug__ else []
    return subprocess.check_output([str(python), '-I', *flags, '-c', OFFICIAL_CHECK+code], cwd=cwd, env=env)


def check_official(python, cwd, repository):
    result = official_run(python, cwd, '''
import hashlib
root = Path(module).parent
print(json.dumps(dict(origin=str(root), files={p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts})))
''')
    identity = json.loads(result)
    git = lambda *args: subprocess.check_output(['git', '-C', str(repository), *args])
    require(git('rev-parse', RELEASE+'^{tree}').decode().strip() == TREE, 'official release tree changed')
    prefix = 'src/ada_gnatdoc_enhancer/'
    paths = git('ls-tree', '-r', '--name-only', RELEASE, prefix).decode().splitlines()
    require(identity['files'] == {p.removeprefix(prefix): digest(git('show', RELEASE+':'+p)) for p in paths},
            'official installed payload differs from frozen release source')
    return dict(identity, commit=RELEASE, tree=TREE, wheel_sha256=WHEEL)


def pristine(workspace):
    api = workspace/'pristine/api'; api.mkdir(parents=True)
    (api/'gnatdoc.css').write_text('/* Synthetic native GNATdoc stylesheet. */\n')
    (api/'index.html').write_text('''<!DOCTYPE html><html class=main>
<link rel=stylesheet href=gnatdoc.css><body class=main><div class=side-navigation>
<ul class=tab-bar><li class=tab><a href=#compilation-units>Compilation Units</a>
<li class=tab><a href=#tagged-types>Tagged Types</a></ul><div class=content-column>
<h2 id=compilation-units>Compilation Units</h2><ul><li><a href='''+Path(NATIVE).name+
        ''' target=document-content>Profile_Conformance</a></ul><h2 id=tagged-types>Tagged types</h2><ul></ul>
</div></div><div class=document-content><iframe name=document-content></iframe></div></body></html>\n''')
    lines = (FIXTURE/SPEC).read_text().splitlines()
    sections = []
    headings = [(line, name) for line, _, name, *_ in ROWS]
    headings += [(2, 'Item'), (3, 'Other_Item'), (4, 'Mode'), (5, 'Default_Count'), (6, 'Deferred_Count')]
    for line, name in sorted(headings, reverse=True):
        profile = lines[line-1].strip().removesuffix(';')
        sections.append(f'<h4 id={digest(str(line).encode())}>{name}</h4>'
                        f'<pre class=ada-code-snippet><code>{escape(profile)}\n</code></pre>')
    (api/Path(NATIVE).name).write_text('<!DOCTYPE html><html><link rel=stylesheet href=gnatdoc.css>'
        '<body class=content><h1>Profile_Conformance</h1><h2>Description</h2><p>Profile conformance control</p>'
        + ''.join(sections) + '</body></html>\n')
    return api.parent


def publications(python, root, filename, native, workspace, independent):
    config = load(root, filename)
    comparisons = {}
    for schema in (0, 1, 2):
        options = {}
        if schema:
            path = root/f'native-{schema}.json'
            pin(root, filename, native, path, schema)
            options = dict(schema_version=schema, native_manifest=path.name,
                           native_manifest_sha256=digest(path.read_bytes()),
                           mode='public-specifications'+('-and-bodies' if schema == 2 else ''))
        official, candidate = workspace/f'official-{schema}', workspace/(f'candidate-{schema}' if schema != 2 else 'profile')
        for site in (official, candidate):
            shutil.copytree(native, site)
        official_run(python, workspace, f'''
from dataclasses import replace
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
config = replace(load(Path({str(root)!r}), {filename!r}), source_view={options!r}, search=True, resizable_sidebar=True)
site = Path({str(official)!r})
enhance(config, site); verify(config, site)
''')
        settings = replace(config, source_view=options, search=True, resizable_sidebar=True)
        enhance(settings, candidate); verify(settings, candidate)
        comparisons[schema] = compare(official, candidate, schema=schema,
                                      destinations=independent if schema == 2 else None)
    initial = hashes(candidate)
    repeat = workspace/'repeat'; shutil.copytree(native, repeat)
    enhance(settings, candidate); enhance(settings, repeat); verify(settings, repeat)
    require(hashes(candidate) == initial == hashes(repeat), 'BODY-004A idempotence/rebuild mismatch')
    return comparisons, official, candidate


def mutations(old, candidate, independent, workspace):
    rejected = {}
    changes = {'wrong-new-line': {8: 48}, 'swap-access-overloads': {11: 31, 12: 35},
               'wrong-existing-line': {18: 8}, 'fabricate-named-default': {16: 15},
               'wrong-class-wide': {10: 40}, 'wrong-access-profile': {11: 27}, 'remove-existing': {18: None},
               'remove-expression': {19: None}}
    for case in (*changes, 'omission-reason', 'source-text', 'source-page', 'manifest-count', 'manifest-hash'):
        target = workspace/'mutated'
        shutil.copytree(candidate, target)
        data = json.loads((target/MANIFEST).read_bytes())
        spec, = data['source_view']['files']; body, = data['source_view']['bodies']
        entries = {e['line']: e for e in spec['declarations']}
        native = (target/NATIVE).read_bytes()

        def link(line):
            return (f' <a class="view-source" target="_top" href="source/{body["source"]}.html#L{line}">'
                    'View body</a>').encode() if line is not None else b''

        for line, destination in changes.get(case, {}).items():
            e = entries[line]; prior = e.pop('body_line', None)
            marker = (rb'<h4 id="?'+e['anchor'].encode()+rb'"?>[^<]+</h4>'
                      rb'<a [^>]+>View specification</a>') + re.escape(link(prior))
            native, count = re.subn(marker, lambda m: m[0].removesuffix(link(prior))+link(destination), native)
            require(count == 1, 'missing mutation native target')
            if destination is None:
                e.pop('body_source'); e['body_omission'] = 'unsupported-or-unresolved-profile'
            else:
                e.pop('body_omission', None); e.update(body_line=destination, body_source=body['source'])
            delta = int(destination is not None) - int(prior is not None)
            data['counts']['body_operation_links'] += delta
            data['counts']['body_operation_omissions'] -= delta
        if case in changes:
            (target/NATIVE).write_bytes(native)
            paired = [e for e in entries.values() if 'body_line' in e]
            for local, remote, reverse in ((spec, body, False), (body, spec, True)):
                page = target/local['page']
                nav = source_navigation(local['page'], remote['page'], paired, reverse=reverse)
                value, count = re.subn(rb'<nav aria-label="Ada source correspondence">.*?</nav>',
                                       lambda _: nav.encode(), page.read_bytes())
                require(count == 1, 'missing mutation navigation')
                page.write_bytes(value)
        elif case == 'omission-reason':
            entries[15]['body_omission'] = 'unsupported-or-nonconformant-body-profile'
        elif case == 'source-text':
            page = target/body['page']; page.write_bytes(page.read_bytes().replace(b'Default_Count', b'Fake_Count'))
        elif case == 'source-page':
            shutil.copyfile(target/body['page'], target/'api/source/unauthorized.adb.html')
        elif case == 'manifest-count':
            data['counts']['body_operation_links'] += 1
        data['output_sha256'] = {n: digest((target/n).read_bytes()) for n in data['output_sha256']}
        if case == 'manifest-hash':
            data['output_sha256'][NATIVE] = '0'*64
        (target/MANIFEST).write_text(sorted_json(data))
        try:
            compare(old, target, schema=2, destinations=independent)
        except ValueError as error:
            require(str(error).startswith(('unclassified BODY-004A', 'publication file inventory changed')),
                    f'{case}: rejected for wrong reason: {error}')
            rejected[case] = str(error)
        else:
            raise ValueError('complete comparison accepted mutation: '+case)
        shutil.rmtree(target)
    return rejected


def qualify(python, workspace, repository, *, chromium=False):
    root = workspace/'profile-authority'; root.mkdir(parents=True)
    identity = check_official(python, workspace, repository)
    compiler = compile_fixture(workspace/'compiler')
    independent = {(s, l): b for s, l, b in compiler['additions']}
    sources = root/'src'; sources.mkdir()
    for name in (SPEC, BODY):
        shutil.copyfile(FIXTURE/name, sources/name)
    filename = 'project.toml'
    (root/filename).write_text('''schema_version = 1
project = "Profile conformance"
[gnatdoc]
version = "26.0.0"
[sources]
directories = ["src"]
packages = ["Profile_Conformance"]
comment_style = "leading"
[navigation]
mode = "packages"
[presentation]
theme = true
syntax_highlighting = true
type_links = true
''')
    comparisons, old, candidate = publications(python, root, filename, pristine(workspace), workspace, independent)
    rejected = mutations(old, candidate, independent, workspace)
    data = json.loads((candidate/MANIFEST).read_bytes())['source_view']
    spec, = data['files']; body, = data['bodies']
    body_lines = (sources/BODY).read_text().splitlines()
    journeys = [dict(api=NATIVE, package=PACKAGE, symbol=name, anchor=digest(str(s).encode()),
                     spec=spec['page'], body=body['page'], spec_line=s, body_line=b,
                     expression=s == 19, profile=body_lines[b-1].strip())
                for s, _, name, b, _ in ROWS if s in ADDED | {18, 19}]
    if chromium:
        browser(workspace, {'profile': dict(source_view=data, journeys=journeys)})
    result = dict(release=identity, compiler=compiler, comparisons=comparisons, mutations=rejected,
                  idempotent=True, rebuild_identical=True, journeys=journeys if chromium else [])
    (workspace/'body-profile-conformance.json').write_text(sorted_json(result))
    print('BODY-004A synthetic: exact schema parity, 5 additions and', len(rejected), 'rejected mutations')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--official-python', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--repository', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--browser', action='store_true')
    args = parser.parse_args()
    require(not args.workspace.exists(), 'workspace must be fresh')
    qualify(args.official_python.absolute(), args.workspace.resolve(), args.repository.resolve(), chromium=args.browser)