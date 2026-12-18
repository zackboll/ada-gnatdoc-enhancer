#!/usr/bin/env python3
"""Replay complete synthetic BODY-002-R1 publications against both v0.1.9 authorities.

The official v0.1.9 wheel already publishes the two compiler-qualified overload
destinations. Only the version and exact source returns may differ from it;
against frozen feature-complete main, only the version may differ. The
historical official-v0.1.8 expression-addition gate is replayed separately.
"""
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
from compare_release_019_0110 import compare, NEW
from compare_release_016_017 import require
from pin_source_view import pin
from qualify_body_navigation import MANIFEST
from qualify_source_return import configured_authority
from release_0110_authorities import check_frozen, render


FIXTURE = Path(__file__).resolve().parents[1]/'tests/fixtures/expression-completions'
SPEC = 'collision_fixture.ads'
BODY = 'collision_fixture.adb'
PACKAGE = 'Collision_Fixture'
NATIVE = 'api/' + digest(PACKAGE.encode()) + '.html'
XREFS = [
    (2, 13, 'Ordinary_First', 3, 13), (3, 13, 'Expression_Second', 3, 91),
    (4, 13, 'Expression_First', 4, 13), (5, 13, 'Ordinary_Second', 4, 62),
    (6, 13, 'Collision_First', 5, 13), (7, 13, 'Collision_Second', 5, 61),
    (8, 13, 'Local_Declaration', 6, 13), (9, 13, 'Unsupported_Aspect', 7, 13),
    (11, 13, 'Read', 9, 13), (12, 13, 'Read', 8, 13),
]


def compile_fixture(sources, workspace):
    """Pin both defining-token coordinates; never use candidate navigation data."""
    version = subprocess.check_output(['gnatmake', '--version'], text=True).splitlines()[0]
    subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', str(sources/BODY)],
                   cwd=workspace, check=True)
    ali = (workspace/'collision_fixture.ali').read_text()
    deps = re.findall(r'^D (\S+)', ali, re.M)
    require(deps.count(SPEC) == deps.count(BODY) == 1, 'unexpected ALI dependencies')
    index, body_index = deps.index(SPEC)+1, deps.index(BODY)+1
    section = ali.split(f'\nX {index} {SPEC}\n')[1].split('\nX ')[0]
    pattern = rf'^(\d+)V(\d+)\*(\w+)[^\n]*?\b{body_index}\|(\d+)b(\d+)\b'
    rows = [(int(s), int(c), name, int(b), int(d))
            for s, c, name, b, d in re.findall(pattern, section, re.M)]
    require(rows == XREFS, 'unexpected compiler defining-token coordinates')
    for s, c, name, b, d in rows:
        for filename, line, col in ((SPEC, s, c), (BODY, b, d)):
            source = (sources/filename).read_text().splitlines()[line-1]
            require(re.match(r'\b'+name+r'\b', source[col-1:]), 'ALI token is not at its named declaration')
    return dict(compiler=version, defining_tokens=rows,
                source_sha256={n: digest((sources/n).read_bytes()) for n in (SPEC, BODY)})


def pristine(workspace):
    """Create synthetic GNATdoc 26 native input in deliberately reverse order."""
    api = workspace/'pristine/api'; api.mkdir(parents=True)
    (api/'gnatdoc.css').write_text('/* Synthetic native GNATdoc stylesheet. */\n')
    (api/'index.html').write_text('''<!DOCTYPE html><html class=main>
<link rel=stylesheet href=gnatdoc.css><body class=main><div class=side-navigation>
<ul class=tab-bar><li class=tab><a href=#compilation-units>Compilation Units</a>
<li class=tab><a href=#tagged-types>Tagged Types</a></ul><div class=content-column>
<h2 id=compilation-units>Compilation Units</h2><ul><li><a href='''+Path(NATIVE).name+
        ''' target=document-content>Collision_Fixture</a></ul><h2 id=tagged-types>Tagged types</h2><ul></ul>
</div></div><div class=document-content><iframe name=document-content></iframe></div></body></html>\n''')
    sections = []
    for line, raw in enumerate((FIXTURE/SPEC).read_text().splitlines(), 1):
        match = re.fullmatch(r'\s*(function (\w+) .+);', raw)
        if match:
            profile, name = match.groups()
            profile = profile.removesuffix(' with Global => State')
            sections.append(f'<h4 id={digest(str(line).encode())}>{name}</h4>'
                            f'<pre class=ada-code-snippet><code>{escape(profile)}\n</code></pre>')
    require(len(sections) == 11, 'incomplete native control')
    (api/Path(NATIVE).name).write_text('<!DOCTYPE html><html><link rel=stylesheet href=gnatdoc.css>'
        '<body class=content><h1>Collision_Fixture</h1><h2>Description</h2><p>Compatibility control</p>'
        + ''.join(reversed(sections)) + '</body></html>\n')
    return api.parent


def baseline(root, filename, site, options, *, official=None, frozen=None):
    """Enhance and verify ``site`` with exactly one independently checked v0.1.9 engine."""
    code = ('\nfrom pathlib import Path; from dataclasses import replace; '
            'from ada_gnatdoc_enhancer.config import load; '
            'from ada_gnatdoc_enhancer.pipeline import enhance, verify; '
            f'c=replace(load(Path({str(root)!r}), {filename!r}), source_view={options!r}, '
            'search=True, resizable_sidebar=True); '
            f'p=Path({str(site)!r}); enhance(c,p); verify(c,p)')
    render(code, site.parent, official=official, frozen=frozen)


def mutations(old, frozen, candidate, workspace, *, backlinks):
    """Replay resealed forgeries without ever changing the compiler line map."""
    target = workspace/'mutated'
    manifest = candidate/MANIFEST
    data = json.loads(manifest.read_bytes())
    spec = data['source_view']['files'][0]
    body = data['source_view']['bodies'][0]
    entries = {e['line']: e for e in spec['declarations']}
    native = (candidate/NATIVE).read_bytes()
    rejected = {}

    def link(line):
        return (f'<a class="view-source" target="_top" href="source/{body["source"]}.html#L{line}">'
                'View body</a>').encode()

    for case in ('remove_ordinary', 'change_omission', 'fabricate_expression', 'wrong_existing_line',
                 'swap_overloads', 'source_text', 'add_source_page', 'remove_source_page', 'manifest_only',
                 'wrong_candidate_version', 'noncanonical_manifest'):
        shutil.copytree(candidate, target)
        altered = json.loads(manifest.read_bytes())
        calls = {e['line']: e for e in altered['source_view']['files'][0]['declarations']}
        new_native = native
        if case == 'remove_ordinary':
            new_native = native.replace(b' '+link(calls[2].pop('body_line')), b'', 1)
            calls[2].pop('body_source'); calls[2]['body_omission'] = 'implementation-expression'
            altered['counts']['body_operation_links'] -= 1
            altered['counts']['body_operation_omissions'] += 1
        elif case == 'change_omission':
            calls[8]['body_omission'] = 'implementation-expression-boundary'
        elif case == 'fabricate_expression':
            calls[9].pop('body_omission'); calls[9].update(body_source=body['source'], body_line=7)
            marker = rb'(<h4 id="?'+entries[9]['anchor'].encode()+rb'"?>[^<]+</h4>[^<]*<a [^>]+>View specification</a>)'
            new_native, count = re.subn(marker, lambda m: m[0]+b' '+link(7), native)
            require(count == 1, 'missing native control for forgery')
            altered['counts']['body_operation_links'] += 1
            altered['counts']['body_operation_omissions'] -= 1
        elif case in ('wrong_existing_line', 'swap_overloads'):
            lines = (8, 9) if case == 'swap_overloads' else (6, 8)
            changes = {link(calls[s]['body_line']): link(line) for s, line in zip((11, 12), lines)}
            new_native = re.sub(b'|'.join(map(re.escape, changes)), lambda m: changes[m[0]], native)
            for s, line in zip((11, 12), lines):
                calls[s]['body_line'] = line
        elif case == 'source_text':
            page = target/body['page']
            page.write_bytes(page.read_bytes().replace(b'Ordinary_First', b'Forged_First'))
        elif case == 'add_source_page':
            shutil.copyfile(target/body['page'], target/'api/source/unauthorized.adb.html')
        elif case == 'remove_source_page':
            (target/body['page']).unlink()
        elif case == 'manifest_only':
            altered['counts']['body_operation_links'] += 1
        if case in ('remove_ordinary', 'fabricate_expression', 'wrong_existing_line', 'swap_overloads'):
            # Make the forged representations agree, then reseal all hashes.
            paired = [e for e in calls.values() if 'body_line' in e]
            for local, remote, reverse in ((spec, body, False), (body, spec, True)):
                page = target/local['page']
                nav = source_navigation(local['page'], remote['page'], paired, reverse=reverse)
                value, count = re.subn(rb'<nav aria-label="Ada source correspondence">.*?</nav>',
                                       lambda _: nav.encode(), page.read_bytes())
                require(count == 1, 'missing reciprocal navigation for forgery')
                page.write_bytes(value)
        (target/NATIVE).write_bytes(new_native)
        altered['output_sha256'] = {k: v for k, v in hashes(target).items() if k != MANIFEST}
        raw = sorted_json(altered).encode()
        if case == 'wrong_candidate_version':
            raw = raw.replace(NEW, NEW.replace(b'0.1.10', b'0.1.9'))
        elif case == 'noncanonical_manifest':
            raw = raw.replace(NEW, NEW.replace(b': ', b':'))
        (target/MANIFEST).write_bytes(raw)
        message = {'add_source_page': 'publication file inventory changed',
                   'remove_source_page': 'publication file inventory changed',
                   'wrong_candidate_version': 'unexpected baseline/candidate version'}.get(
                       case, 'unclassified v0.1.10 publication delta')
        rejected[case] = {}
        for authority, engine in (('official', old), ('frozen', frozen)):
            try:
                compare(engine, target, authority=authority, schema=2,
                        backlinks=backlinks if authority == 'official' else None)
            except ValueError as error:
                require(str(error).startswith(message), f'{case}: rejected for wrong reason: {error}')
                rejected[case][authority] = str(error)
            else:
                raise ValueError('oracle accepted a resealed mutation: '+case)
        shutil.rmtree(target)
    return rejected


def qualify(workspace, official, frozen_main):
    check_frozen(frozen_main)
    workspace.mkdir(parents=True, exist_ok=False)
    results = {}
    for variant in ('omissions', 'additions'):
        work = workspace/variant; sources = work/'src'; sources.mkdir(parents=True)
        shutil.copyfile(FIXTURE/SPEC, sources/SPEC)
        shutil.copyfile((FIXTURE/'omissions' if variant == 'omissions' else FIXTURE)/BODY, sources/BODY)
        gnat = compile_fixture(sources, work)
        native = pristine(work)
        filename = 'project.toml'
        (work/filename).write_text('''schema_version = 1
project = "Expression compatibility"
[gnatdoc]
version = "26.0.0"
[sources]
directories = ["src"]
packages = ["Collision_Fixture"]
comment_style = "leading"
[navigation]
mode = "packages"
[presentation]
theme = true
syntax_highlighting = true
type_links = true
''')
        config = replace(load(work, filename), search=True, resizable_sidebar=True)
        destinations = {('src/'+SPEC, s): b for s, _, _, b, _ in gnat['defining_tokens']
                        if variant == 'additions' and s in (11, 12)}
        modes = {}
        for schema in (0, 1, 2):
            options = {}
            if schema:
                path = work/f'native-{schema}.json'
                pin(work, filename, native, path, schema)
                options = dict(schema_version=schema, native_manifest=path.name,
                    native_manifest_sha256=digest(path.read_bytes()),
                    mode='public-specifications'+('-and-bodies' if schema == 2 else ''))
            settings = replace(config, source_view=options)
            backlinks = configured_authority(work, native, options)
            old, new = work/f'official-{schema}', work/f'candidate-{schema}'
            frozen = work/f'frozen-{schema}'
            for site in (old, new, frozen):
                shutil.copytree(native, site)
            baseline(work, filename, old, options, official=official)
            baseline(work, filename, frozen, options, frozen=frozen_main)
            enhance(settings, new); verify(settings, new)
            modes[str(schema)] = dict(
                official=compare(old, new, authority='official', schema=schema,
                                 backlinks=backlinks if schema else None),
                frozen=compare(frozen, new, authority='frozen', schema=schema))
        identity = json.loads((new/MANIFEST).read_bytes())['source_view']
        calls = {e['line']: e.get('body_line', e.get('body_omission'))
                 for e in identity['files'][0]['declarations'] if e['kind'] == 'function'}
        expected = dict.fromkeys(range(2, 13), 'implementation-expression')
        expected.update({2: 3, 5: 4, 10: 'specification-expression'})
        expected.update({s: b for (_, s), b in destinations.items()})
        require(calls == expected, 'incomplete or unstable callable publication')
        repeat = work/'repeat'; shutil.copytree(native, repeat)
        first = hashes(new)
        enhance(settings, new); enhance(settings, repeat); verify(settings, repeat)
        require(first == hashes(new) == hashes(repeat), 'synthetic idempotence/rebuild mismatch')
        results[variant] = dict(gnat=gnat, modes=modes, callables=calls, idempotent=True, rebuild_identical=True)
        if destinations:
            results[variant]['rejected_mutations'] = mutations(old, frozen, new, work, backlinks=backlinks)
        print(variant, 'schema 0/1/2 changed files by authority:',
              {a: [len(m[a]['changed_files']) for m in modes.values()] for a in ('official', 'frozen')}, flush=True)
    (workspace/'expression-compatibility.json').write_text(sorted_json(results))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--official-python', type=Path, required=True)
    parser.add_argument('--frozen-main', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    qualify(args.workspace.resolve(), args.official_python.absolute(), args.frozen_main.resolve())