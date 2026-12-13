#!/usr/bin/env python3
"""Replay pinned retained source provenance and independent GNAT destinations."""
import argparse
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, sorted_json
from body_package_compiler import CrossReferences, profiles
from compare_body_package_resolution import compare
from compare_release_016_017 import require
from pin_source_view import pin
from qualify_body_navigation import BASELINE, MANIFEST, commands_overlay
from qualify_body_package_mel import OMISSIONS, REPOSITORY, T1, T2, check_frozen, render, runtime_sources
from qualify_body_profile_conformance import check_official
from qualify_body_profile_retained import COUNTS, FIXTURE


FROZEN = {'mel': 974, 'commands': 985, 'core': 272}
CORE_SPEC_TREE = '6f571e75cde84cac8217b26ad7cba55ae2523cb4'


def compile_sources(repo, record, work, corpus, *, core_specs=None):
    git = lambda *args: subprocess.check_output(['git', '-C', str(repo), *args])
    commit = record['commit']
    require(git('rev-parse', commit+'^{tree}').decode().strip() == record['tree'], 'retained Git tree mismatch')
    source, obj = work/'compiled-source', work/'ali'
    source.mkdir(); obj.mkdir()
    directory = 'src' if corpus == 'core' else 'ada/src'
    def extract(revision, suffixes):
        raw = git('archive', revision, directory)
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            for entry in archive:
                path = Path(entry.name)
                if entry.isfile() and path.suffix in suffixes:
                    out = source/path
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(archive.extractfile(entry).read())

    extract(commit, {'.ads', '.adb'})
    if corpus == 'core':
        # The retained publication really is a composite: GNATDOC-019 supplies
        # the public specs, BODY-002 supplies the older exact opencv-core.adb.
        # Reproduce that input rather than normalizing comments or line numbers.
        require(core_specs and git('rev-parse', core_specs+'^{tree}').decode().strip() == CORE_SPEC_TREE,
                'Core specification acquisition tree mismatch')
        extract(core_specs, {'.ads'})
    paths = sorted(source.rglob('*.ad?'))
    require(len({p.name for p in paths}) == len(paths), 'duplicate compilation source basename')
    roots = [source/directory]
    if corpus == 'core':
        roots.append(source/directory/'internal')
    env = {k: v for k, v in os.environ.items() if k not in {'ADA_INCLUDE_PATH', 'ADA_OBJECTS_PATH',
                                                            'GCC_EXEC_PREFIX', 'COMPILER_PATH'}}
    subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', *('-I'+str(p) for p in roots),
                    *map(str, sorted(roots[0].glob('*.ad?')))], cwd=obj, env=env, check=True)
    return obj, {p.name: p for p in paths}


def callables(site):
    data = json.loads((site/MANIFEST).read_bytes())['source_view']
    return {(f['source'], e['line']): dict(e, package=f['package'], specification=f['source'])
            for f in data['files'] for e in f['declarations'] if e['kind'] in ('procedure', 'function')}


def oracle(root, obj, project, released, frozen, historical):
    paths = {p.name: p for p in runtime_sources().glob('*.ad?')} | project
    research = json.loads(OMISSIONS.read_bytes())['omissions']
    new = {r['anchor']: r for r in research if any(set(i) <= T2 for i in r['required_extensions']) and
           not any(set(i) <= T1 for i in r['required_extensions'])}
    first = {(s, sl): (sc, b, bl, bc) for s, sl, sc, _, b, bl, bc in historical}
    older, additions = [], []
    require(released.keys() == frozen.keys(), 'prior callable inventory changed')
    cached = {}
    prior_compiler = 0
    for (source, line), e in released.items():
        name = e['name'].rsplit('.', 1)[1]
        fn = Path(source).name
        base = frozen[source, line]
        require(e['anchor'] == base['anchor'] and (root/source).read_bytes() == project[fn].read_bytes(),
                'retained specification differs from compiled Git source')
        ref = new.get(e['anchor'])
        preexisting = 'body_line' in base
        if not preexisting and ref is None:
            continue
        if ref is not None and not preexisting:
            require(ref['name'].lower() == name.lower() and ref['specification'] == source,
                    'retained research anchor changed ownership')
        body = base.get('body_source') or ref['compiler']['body']
        bn = Path(body).name
        require((root/body).read_bytes() == project[bn].read_bytes(), 'retained body differs from compiled Git source')
        path = obj/(Path(body).stem+'.ali')
        if path not in cached:
            cached[path] = CrossReferences(path, paths)
        ali = cached[path]
        choices = [ent for (f, l, _), ent in ali.entities.items()
                   if (f, l, ent.name) == (fn, line, name.lower()) and ent.kind in 'UV']
        require(len(choices) == 1, 'missing or ambiguous specification defining token: '+str((source, line)))
        ent, = choices
        refs = [p for p, role, _ in ent.refs if role == 'b']
        require(len(refs) == 1 and refs[0][0] == bn, 'compiled body identity differs')
        a, b = ent.definition, refs[0]
        ali.check_token(a, name); ali.check_token(b, name)
        if preexisting:
            require(b[1] == base['body_line'], 'compiler does not substantiate frozen body line')
            prior_compiler += 1
            if 'body_line' in e:
                require(e == base, 'frozen BODY-004A displaced released body'); continue
            require(first.get((source, line)) == (a[2], body, b[1], b[2]), 'BODY-004A pinned oracle changed')
        target = dict(anchor=e['anchor'], name=name, specification=(source, *a[1:]),
                      implementation=(body, *b[1:]), omission=e['body_omission'],
                      spec_sha256=digest((root/source).read_bytes()), body_sha256=digest((root/body).read_bytes()))
        if preexisting:
            older.append(target)
        else:
            target['profile'] = profiles(ali, a, b, name)
            require(target['profile']['form'] == ref['compiler']['form'], 'retained compiler form differs from research')
            additions.append(target)
    require(len(older) == len(first), 'incomplete frozen compiler replay')
    return prior_compiler, older, additions


def run(official, frozen, mel_repo, core_repo, work, names):
    work.mkdir(parents=True)
    authorities = dict(official=check_official(official, work, REPOSITORY), frozen=check_frozen(frozen, work))
    provenance = json.loads((FIXTURE/'provenance.json').read_bytes())
    historical = json.loads((FIXTURE/'profile-004a-destinations.json').read_bytes())
    report = {}
    for name in names:
        w = work/name; kind = 'core' if name == 'core' else 'mel'
        fixture = FIXTURE.parent/('search-'+kind)
        fixture_provenance = json.loads((fixture/'provenance.json').read_bytes())
        for path, sha in fixture_provenance['files'].items():
            require(digest((fixture/path).read_bytes()) == sha, 'retained fixture hash mismatch')
        root = w/'authority'; shutil.copytree(fixture/'authority', root)
        native = w/'native'; shutil.copytree(fixture/'pristine', native)
        for path, sha in provenance[kind]['source_files'].items():
            raw = (FIXTURE/kind/'authority'/path).read_bytes()
            require(digest(raw) == sha, 'retained body fingerprint mismatch')
            (root/path).write_bytes(raw)
        if name == 'commands':
            commands_overlay(FIXTURE, root, native, provenance[name])
        core_specs = fixture_provenance.get('source_revision') if kind == 'core' else None
        obj, sources = compile_sources(core_repo if kind == 'core' else mel_repo, provenance[name], w, name,
                                       core_specs=core_specs)
        for path in (root/('public' if kind == 'core' else 'ada/src')).glob('*.ad?'):
            require(path.name in sources and sources[path.name].read_bytes() == path.read_bytes(),
                    'compiled source differs from retained publication source: '+path.name)
        filename = BASELINE[kind]
        config = load(root, filename)
        measurements = {}
        for schema in (0, 1, 2):
            options = {}
            if schema:
                path = root/f'native-{schema}.json'
                pin(root, filename, native, path, schema)
                options = dict(schema_version=schema, native_manifest=path.name, native_manifest_sha256=digest(path.read_bytes()),
                               mode='public-specifications'+('-and-bodies' if schema == 2 else ''))
            a, b, c = [w/f'{label}-{schema}' for label in ('released', 'frozen', 'candidate')]
            for target in (a, b, c):
                shutil.copytree(native, target)
            render(official, w, root, filename, options, config, a)
            render(frozen, w, root, filename, options, config, b)
            preserved, old, new = oracle(root, obj, sources, callables(a), callables(b), historical[name]) if schema == 2 else (0, [], [])
            settings = replace(config, source_view=options)
            enhance(settings, c); verify(settings, c)
            measurements[schema] = dict(official=compare(a, c, schema=schema, authorized=old+new),
                                        frozen=compare(b, c, schema=schema, authorized=new))
            if schema == 2:
                require(preserved == FROZEN[name] and preserved-len(old) == COUNTS[name], 'wrong prior retained totals')
                if kind == 'core':
                    require(callables(c)['public/opencv-core.ads', 1011]['body_omission'] ==
                            'unsupported-or-unresolved-profile', 'Core exponent default must stay omitted')
                initial = hashes(c)
                repeat = w/'rebuilt'; shutil.copytree(native, repeat)
                enhance(settings, c); verify(settings, c); enhance(settings, repeat); verify(settings, repeat)
                require(initial == hashes(c) == hashes(repeat), 'retained rebuild or idempotence differs')
        report[name] = dict(compiled_tree=provenance[name]['tree'], specification_overlay=CORE_SPEC_TREE if core_specs else None,
                compiled_source_sha256={p.relative_to(w/'compiled-source').as_posix():
                digest(p.read_bytes()) for p in sources.values()}, preserved=preserved, additional=len(new),
                direct=preserved+len(new), comparisons=measurements, ledger=new)
        print(name, preserved, '+', len(new), '= ', preserved+len(new), flush=True)
    (work/'retained.json').write_text(sorted_json(dict(authorities=authorities, corpora=report)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('official-python', 'frozen-python', 'mel-repository', 'core-repository', 'workspace'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--fixture', choices=tuple(FROZEN), action='append')
    a = parser.parse_args()
    run(a.official_python.absolute(), a.frozen_python.absolute(), a.mel_repository.resolve(), a.core_repository.resolve(),
        a.workspace.resolve(), a.fixture or FROZEN)