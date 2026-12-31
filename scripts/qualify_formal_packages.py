#!/usr/bin/env python3
"""Qualify formal package support against the published v0.1.12 tree and GNAT.

``compatibility``: every input that published v0.1.12 publishes is reproduced
byte for byte, manifest included (this feature changes no version).

``authentic``: pinned OpenCV Core corpora with formal packages. v0.1.12 must
reject each one unchanged; the candidate must publish it reproducibly, keep
every native declaration, and agree with GNAT's own cross-reference.

A corpus directory holds ``core`` (a built checkout), ``pristine`` and an
independently ``regenerated`` GNATdoc site.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from check_formal_packages_with_gnat import check as compiler_check
from check_release_0112_successor import PUBLISHED, PUBLISHED_TREE
from compare_release_016_017 import require
from qualify_release_0110_0111 import ENGINE, PROFILES, character_inputs, nested_inputs, tree
from qualify_release_0111_0112 import instance_settings, matrix_corpus
from release_0110_authorities import git

SCRIPTS = Path(__file__).resolve().parent
REJECTION = re.compile(r'unsupported native nested package OpenCV\.Core\.Generic_[\w.]+: unsupported generic formal\Z')


def run(engine, code, cwd):
    """Run code with exactly one engine's source tree."""
    env = {**os.environ, 'PYTHONPATH': f'{engine}/src{os.pathsep}{SCRIPTS}', 'PYTHONNOUSERSITE': '1',
           'PYTHONDONTWRITEBYTECODE': '1'}
    check = ('import ada_gnatdoc_enhancer as a; from pathlib import Path\n'
             f'if not Path(a.__file__).resolve().is_relative_to(Path({str(engine)!r})): raise ValueError(a.__file__)\n')
    subprocess.run([sys.executable, '-s', *(['-O'] if sys.flags.optimize else []), '-c', check + code],
                   cwd=cwd, env=env, check=True)


def publish(engine, root, config, pristine, site, schema=0):
    report = root/f'{site.name}.outcome.json'
    run(engine, ENGINE + f'publish({str(root)!r}, {config!r}, {str(pristine)!r}, {str(site)!r}, {schema}, '
        f'{str(engine/"scripts/pin_source_view.py")!r}, {str(report)!r})\n', site.parent)
    return json.loads(report.read_text())


def identical(first, second, label):
    before, after = tree(first), tree(second)
    require(before == after, f'publication differs from v0.1.12: {label}: ' +
            repr(sorted(n for n in before.keys() | after.keys() if before.get(n) != after.get(n))[:5]))
    return len(after)


def compatibility(repository, published, workspace, corpora):
    engines = {'published': published, 'candidate': repository}
    result = {}
    for who, engine in engines.items():
        run(engine, 'from qualify_release_0110_0111 import profiles\n'
            f'profiles(Path({str(published)!r}), Path({str(workspace)!r}), {who!r})\n', workspace)
    for folder in sorted((workspace/'published').iterdir()):
        for profile in PROFILES:
            pair = [workspace/who/folder.name/profile for who in engines]
            require(pair[0].is_dir() == pair[1].is_dir(), 'retained profile inventory differs')
            if pair[0].is_dir():
                result[f'retained/{folder.name}/{profile}'] = identical(*pair, f'{folder.name}/{profile}')
    require(len(result) == 17, f'incorrect retained profile count: {len(result)}')

    def both(label, prepare, config, schema=0):
        sites = []
        for who, engine in engines.items():
            work = workspace/'inputs'/label.replace('/', '-')/who
            work.parent.mkdir(parents=True, exist_ok=True)
            root, native = prepare(work)
            site = work/'site'
            shutil.copytree(native, site)
            outcome = publish(engine, root, config, native, site, schema)
            require(outcome['outcome'] == 'accept', f'{label}: {who} rejected: {outcome}')
            sites.append(site)
        result[label] = identical(*sites, label)

    for label, (source, pristine, config, _) in {**character_inputs(published, published),
                                                 **nested_inputs(published)}.items():
        def prepare(work, source=source, config=config, pristine=pristine):
            shutil.copytree(source, work/'src')
            (work/'project.toml').write_text(config)
            return work, pristine
        for schema in (0, 1, 2):
            both(f'{label}/{schema}', prepare, 'project.toml', schema)

    def historical(work):
        shutil.copytree(published/'tests/real-fixtures/generic-core', work)
        shutil.move(work/'pristine', work/'native')
        instance_settings(work)
        return work, work/'native'

    def matrices(work):
        matrix_corpus(published, work, schema=2)
        return work, work/'native'

    both('instances-schema1', historical, 'enhancer.toml')
    both('matrices-schema2', matrices, 'enhancer.toml')
    for name, corpus in sorted(corpora.items()):
        def staged(work, corpus=corpus):
            shutil.copytree(corpus/'input', work)
            return work, corpus/'pristine'
        both(f'authentic/{name}', staged, 'enhancer.toml')
    return result


def authentic(repository, published, workspace, corpora):
    from ada_gnatdoc_enhancer.config import load
    from ada_gnatdoc_enhancer.qualification import identities, preserve_native
    from qualify_fixed_matrices import stage

    result = {}
    for name, corpus in sorted(corpora.items()):
        work = workspace/'corpora'/name
        work.mkdir(parents=True)
        root = work/'input'
        stage(corpus/'core', corpus/'pristine', root, 2)
        shutil.copytree(corpus/'pristine', work/'rejected')
        outcome = publish(published, root, 'enhancer.toml', corpus/'pristine', work/'rejected')
        require(outcome['outcome'] == 'reject' and REJECTION.match(outcome['reason']),
                f'{name}: unexpected v0.1.12 outcome: {outcome}')
        require(tree(work/'rejected') == tree(corpus/'pristine'), f'{name}: rejected publication changed its input')
        for site, native in (('site', 'pristine'), ('reconstructed', 'regenerated')):
            shutil.copytree(corpus/native, work/site)
            outcome = publish(repository, root, 'enhancer.toml', corpus/native, work/site)
            require(outcome['outcome'] == 'accept', f'{name}/{site}: rejected: {outcome}')
        shutil.copytree(work/'site', work/'repeated')
        outcome = publish(repository, root, 'enhancer.toml', corpus/'pristine', work/'repeated')
        require(outcome['outcome'] == 'accept' and
                tree(work/'site') == tree(work/'repeated') == tree(work/'reconstructed'),
                f'{name}: publication is not idempotent and reproducible')

        manifest = json.loads((work/'site/api/presentation.json').read_bytes())
        counts = manifest['counts']
        # The inventory again, from the specification text alone.
        declared = {p.name: n for p in sorted((root/'public').glob('*.ads'))
                    if (n := len(re.findall(r'(?m)^\s*with\s+package\b', re.sub(r'--.*', '', p.read_text()))))}
        compiler = compiler_check(work/'site', root, 'enhancer.toml', corpus/'core/lib')
        require(compiler['result'] == 'pass', f"{name}: GNAT disagrees: {compiler['disagreements'][:3]}")
        require(sum(declared.values()) == compiler['formal_package_count'] ==
                sum(counts['formal_package_parameters'].values()), f'{name}: formal package inventory differs')
        omissions, bodies = Counter(), Counter()
        for unit in manifest['source_view']['files']:
            for group in (unit, *unit.get('nested_packages', ())):
                if not group['package'].startswith('OpenCV.Core.Generic_'):
                    continue
                for entry in group['declarations']:
                    if entry['kind'] in ('function', 'procedure'):
                        if 'body_omission' in entry:
                            omissions[entry['body_omission']] += 1
                        else:
                            bodies[group['package']] += 1
        records = json.loads((work/'site/api/gnatdoc-search-index.json').read_bytes())['records']
        formals = {f"{r['package']}.{r['formal']}".lower() for r in compiler['formal_packages']}
        require(not formals & {r['name'].lower() for r in records}, f'{name}: formal package published as a symbol')
        config = load(root, 'enhancer.toml')
        result[name] = dict(
            counts=counts, compiler=compiler, declared_formal_packages=declared, search_records=len(records),
            generic_body_links=dict(sorted(bodies.items())), generic_body_omissions=dict(sorted(omissions.items())),
            native=preserve_native(identities(corpus/'pristine'), work/'site', config=config,
                                   pristine=corpus/'pristine'))
    return result


def corpus_argument(value):
    name, _, path = value.partition('=')
    if not re.fullmatch(r'[a-z0-9-]+', name) or not Path(path).is_dir():
        raise argparse.ArgumentTypeError('expected NAME=DIRECTORY')
    return name, Path(path).resolve()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('mode', choices=('compatibility', 'authentic'))
    for name in ('repository', 'published', 'workspace'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--corpus', type=corpus_argument, action='append', default=[])
    args = parser.parse_args()
    repository, published, workspace = (p.resolve() for p in (args.repository, args.published, args.workspace))
    require(git(published, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines() == [PUBLISHED, PUBLISHED_TREE] and
            not git(published, 'status', '--porcelain', '--untracked-files=all'), 'wrong published v0.1.12 authority')
    workspace.mkdir(parents=True, exist_ok=False)
    report = globals()[args.mode](repository, published, workspace, dict(args.corpus))
    (workspace/'qualification.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n')
    print(f'{args.mode}: {len(report)} publications qualified')


if __name__ == '__main__':
    main()
