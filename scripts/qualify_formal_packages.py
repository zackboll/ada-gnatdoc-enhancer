#!/usr/bin/env python3
"""Qualify formal package support against the published v0.1.12 tree and GNAT.

``compatibility``: the retained inputs that published v0.1.12 publishes are
reproduced byte for byte, manifest included (this feature changes no version).
The one classified delta is checked exactly: with a generic record, a library
generic whose formal package has another template gains its member links.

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
from compare_release_0111_0112 import unlinked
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
    # The shared runner compares a variant named 'candidate' with a v0.1.4 baseline.
    variants = {'published': published, 'feature': repository}
    for variant, engine in variants.items():
        run(engine, 'from qualify_release_0110_0111 import profiles\n'
            f'profiles(Path({str(published)!r}), Path({str(workspace)!r}), {variant!r})\n', workspace)
    for folder in sorted((workspace/'published').iterdir()):
        for profile in PROFILES:
            pair = [workspace/variant/folder.name/profile for variant in variants]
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
    result['classified/library-formal-package'] = classified_delta(repository, published, workspace)
    return result


def flat_corpus(fixtures, root):
    """The reduced Core record plus Lib.Flat, whose formal package uses Lib.Vectors."""
    from ada_gnatdoc_enhancer.qualification import hashes
    from ada_gnatdoc_enhancer.util import digest, sorted_json

    shutil.copytree(fixtures/'real-fixtures/generic-core', root)
    flat = fixtures/'formal-package-fixtures/flat'
    for path in sorted((flat/'src').iterdir()):
        shutil.copyfile(path, root/'source'/path.name)
    api = root/'pristine/api'; items = ''; pages = {}
    for path in sorted((flat/'pristine/api').glob('*.html')):
        if path.name != 'index.html':
            shutil.copyfile(path, api/path.name)
            pages[re.search(r'<h1>([^<]+)</h1>', path.read_text())[1]] = path.name
    for name, page in sorted(pages.items()):
        items += f'<li><a href={page} target=document-content>{name}</a>'
    marker = '>OpenCV.Core.Fixed_Matrices</a>'; index = (api/'index.html').read_text()
    require(index.count(marker) == 1, 'unexpected reduced index')
    (api/'index.html').write_text(index.replace(marker, marker + items))
    record = json.loads((root/'qualification.json').read_text())
    record['native_sha256'] = hashes(root/'pristine')
    record['source_sha256'] = {'source/' + p.name: digest(p.read_bytes()) for p in sorted((root/'source').iterdir())}
    payload = sorted_json(record).encode(); (root/'qualification.json').write_bytes(payload)
    settings = (root/'enhancer.toml').read_text()
    (root/'enhancer.toml').write_text(re.sub(r'sha256 = "[0-9a-f]{64}"', f'sha256 = "{digest(payload)}"', settings))
    (root/'plain.toml').write_text(settings.partition('[generic_instances]')[0])
    return pages


def classified_delta(repository, published, workspace):
    root = workspace/'classified/root'; root.parent.mkdir(parents=True)
    pages = flat_corpus(repository/'tests', root)
    sites = {}
    for config in ('plain', 'enhancer'):
        for who, engine in (('published', published), ('candidate', repository)):
            site = sites[config, who] = root.parent/f'{config}-{who}'
            shutil.copytree(root/'pristine', site)
            outcome = publish(engine, root, config + '.toml', root/'pristine', site)
            require(outcome['outcome'] == 'accept', f'classified/{config}: {who} rejected: {outcome}')
    identical(sites['plain', 'published'], sites['plain', 'candidate'], 'formal package without a generic record')
    old, new = sites['enhancer', 'published'], sites['enhancer', 'candidate']
    before, after = tree(old), tree(new)
    page, manifest = 'api/' + pages['Lib.Flat'], 'api/presentation.json'
    require(before.keys() == after.keys() and {n for n in before if before[n] != after[n]} == {page, manifest},
            'unclassified formal package delta')
    # Without the added links the page is the published one.
    require(unlinked((new/page).read_text()) == (old/page).read_text() and
            (new/page).read_text().count('data-type="lib.vectors.vector"') == 2, 'unclassified declaration delta')
    was, now = (json.loads((site/manifest).read_bytes()) for site in (old, new))
    require(was['output_sha256'] | {page: after[page]} == now['output_sha256'], 'unclassified output hash delta')
    counts = was['counts'] | dict(formal_package_parameters={'Lib.Flat': 1}, unsupported_instances=[],
                                  linked_types=was['counts']['linked_types'] + 2,
                                  linked_local_types=was['counts']['linked_local_types'] + 2)
    require(was['counts']['unsupported_instances'] == ['Lib.Flat'] and
            was | dict(counts=counts, output_sha256=now['output_sha256']) == now, 'unclassified manifest delta')
    return dict(changed_files=['Lib.Flat', manifest], added_links=2)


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
