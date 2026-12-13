#!/usr/bin/env python3
"""Replay pinned MEL compiler evidence and compare both complete BODY-004B publications."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

from ada_gnatdoc_enhancer.body_destinations import package_reconciliation
from ada_gnatdoc_enhancer.body_sources import inventory
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, sorted_json
from body_package_compiler import CrossReferences, profiles
from compare_body_package_resolution import compare
from compare_release_016_017 import require
from pin_source_view import pin
from qualify_body_profile_conformance import check_official
from qualify_body_profile_mel import MANIFEST, OMISSIONS, REPOSITORY, baseline, independent_map


FROZEN = '662a5787944408d2f447213f1128cb26ee38c448'
TREE = '6161a0794e05f7b4d48cc7b4a3ecda61447774d3'
T1 = {'E3', 'E4', 'E5', 'E6'}
T2 = T1 | {'E1', 'E2', 'E8'}


def frozen_run(python, cwd, code):
    env = {k: v for k, v in os.environ.items() if k not in {'PYTHONPATH', 'PYTHONHOME'}}
    return subprocess.check_output([str(python), '-I', *(['-O'] if sys.flags.optimize else []), '-c', code],
                                   cwd=cwd, env=env, text=True)


def check_frozen(python, work, *, commit=FROZEN, tree=TREE):
    actual = json.loads(frozen_run(python, work, '''
import hashlib, importlib.metadata, json, sys
from pathlib import Path
import ada_gnatdoc_enhancer as package
dist = importlib.metadata.distribution('ada-gnatdoc-enhancer')
root = Path(package.__file__).resolve().parent
if (package.__version__ != '0.1.9' or dist.version != '0.1.9' or
    not root.is_relative_to(Path(sys.prefix).resolve()) or
    root != Path(dist.locate_file('ada_gnatdoc_enhancer')).resolve() or
    json.loads(dist.read_text('direct_url.json')).get('dir_info', {}).get('editable')):
    raise ValueError('expected independent, non-editable frozen installation')
print(json.dumps(dict(origin=str(root), files={p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts})))
'''))
    git = lambda *args: subprocess.check_output(['git', '-C', str(REPOSITORY), *args])
    require(git('rev-parse', commit+'^{tree}').decode().strip() == tree, 'frozen body authority tree mismatch')
    prefix = 'src/ada_gnatdoc_enhancer/'
    paths = git('ls-tree', '-r', '--name-only', commit, prefix).decode().splitlines()
    require(actual['files'] == {p.removeprefix(prefix): digest(git('show', commit+':'+p)) for p in paths},
            'installed body authority differs from the frozen Git tree')
    return dict(actual, commit=commit, tree=tree)


def runtime_sources():
    listing = subprocess.check_output(['gnatls', '-v'], text=True)
    roots = [Path(s.strip()) for s in listing.splitlines() if s.strip().endswith('/adainclude')]
    require(len(roots) == 1 and roots[0].is_dir(), 'missing exact GNAT runtime source environment')
    return roots[0]


def compiler_map(work, root, released):
    """BODY-003 chooses candidates; fresh GNAT and source tokens authorize them."""
    evidence = json.loads(OMISSIONS.read_bytes())
    for name, sha in evidence['source_sha256'].items():
        require(digest((root/name).read_bytes()) == sha, 'pinned MEL source changed: '+name)
    paths = {p.name: p for base in (runtime_sources(), root/'ada/src') for p in base.glob('*.ad?')}
    checked = []
    used_files = set()
    for row in evidence['omissions']:
        rule_sets = [set(rules) for rules in row['required_extensions']]
        if not any(r <= T2 for r in rule_sets) or any(r <= T1 for r in rule_sets):
            continue
        dest = row['compiler']
        spec, body = row['specification'], dest['body']
        a, b = (spec, row['line'], row['defining_column']), (body, dest['line'], dest['column'])
        old = released[row['anchor']]
        require((old['source'], old['line'], old['body_omission']) == (spec, a[1], row['released_omission']),
                'frozen research callable differs from independent baseline')
        path = work/'compiled'/(Path(body).stem+'.ali')
        ali = CrossReferences(path, paths)
        profile = profiles(ali, (Path(spec).name, *a[1:]), (Path(body).name, *b[1:]), row['name'])
        require(profile['form'] == dest['form'], 'wrong compiler implementation form')
        # Inventory only sources used by the ledger, including runtime evidence.
        def names(value):
            if isinstance(value, str) and value in paths:
                used_files.add(value)
            elif isinstance(value, dict):
                for v in value.values():
                    names(v)
            elif isinstance(value, (tuple, list)):
                for v in value:
                    names(v)
        names(profile); used_files.update((Path(spec).name, Path(body).name))
        checked.append(dict(anchor=row['anchor'], name=row['name'], package=row['package'], rules=row['required_extensions'],
                            omission=row['released_omission'], specification=a, implementation=b,
                            ali_sha256=digest(path.read_bytes()), profile=profile))
    require(len({r['anchor'] for r in checked}) == len(checked) == 51, 'incomplete MEL T2 replay')
    inventory = {name: dict(path=paths[name].relative_to(root).as_posix() if paths[name].is_relative_to(root)
                            else 'gnat-adainclude/'+name, sha256=digest(paths[name].read_bytes()))
                 for name in sorted(used_files)}
    (work/'compiler-ledger.json').write_text(sorted_json(dict(sources=inventory, destinations=checked)))
    return checked


def stages(config, released, frozen_map, additions):
    units_by_package = packages(config)
    _, bodies, units = inventory(config, units_by_package)
    groups = defaultdict(list)
    for e in released.values():
        groups[e['package'].lower()].append(e)
    new = {row['anchor']: row['implementation'][1] for row in additions}
    stages = {}
    for key, entries in groups.items():
        ops = [SimpleNamespace(declaration=SimpleNamespace(kind=e['kind'], name=e['name'].rsplit('.', 1)[1],
                               source_line=e['line']), section=SimpleNamespace(anchor=e['anchor'])) for e in entries]
        spec = units[key]
        body = bodies[key].unit if key in bodies else None
        args = units_by_package[key], ops, spec, body, units
        result = package_reconciliation(*args)
        intermediate = package_reconciliation(*args, rules={'E1', 'E8'})
        require(result == package_reconciliation(args[0], reversed(ops),
                replace(spec, headers=spec.headers[::-1]) if spec else None,
                replace(body, headers=body.headers[::-1]) if body else None, dict(reversed(list(units.items())))),
                'package resolution depends on inventory/declaration traversal order')
        for e in entries:
            anchor = e['anchor']
            prior = e.get('body_line'), e.get('body_omission')
            a = result.released[anchor]
            frozen = result.frozen[anchor]
            raw, final = result.raw[anchor], result.final[anchor]
            f = frozen_map.get((e['source'], e['line']))
            wanted = (f, None) if f is not None else prior
            require(a == prior and frozen == wanted, f'historical reconciliation differs: {anchor}')
            require(final == ((new[anchor], None) if anchor in new else wanted),
                    f'candidate differs from authorized reconciliation: {anchor}: {final}')
            if anchor in new:
                require(raw == final, 'additive policy concealed incorrect raw correspondence: '+anchor)
            stages[anchor] = dict(released=a, frozen=frozen, raw=raw, final=final,
                                  without_E2=intermediate.raw[anchor])
    return stages


def render(python, workspace, root, filename, options, config, site):
    code = f'''
from pathlib import Path
from dataclasses import replace
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
c = replace(load(Path({str(root)!r}), {filename!r}), source_view={options!r}, guide_sha256={config.guide_sha256!r})
p = Path({str(site)!r}); enhance(c,p); verify(c,p)
'''
    frozen_run(python, workspace, code)


def qualify(official, frozen, export, pristine, auditor, workspace):
    workspace.mkdir(parents=True)
    authorities = dict(official=check_official(official, workspace, REPOSITORY), frozen=check_frozen(frozen, workspace))
    root = workspace/'source'; shutil.copytree(export, root, ignore=shutil.ignore_patterns('_site'))
    require(not (root/'docs/gnatdoc-authored.json').exists(), 'provide a fresh native-only MEL export')
    old, report = baseline(official, workspace, root, pristine, auditor)
    first = independent_map(workspace, root, report['calls'])
    first_rows = [dict(row, omission=report['calls'][row['anchor']]['body_omission']) for row in
                  json.loads((workspace/'authorized-destinations.json').read_bytes())]
    second = compiler_map(workspace, root, report['calls'])
    filename = 'docs/gnatdoc-body-effective.toml'
    config = replace(load(root, filename), guide_sha256=report['guide_sha256'])
    reconciliation = stages(config, report['calls'], first, second)
    (workspace/'reconciliation.json').write_text(sorted_json(reconciliation))
    raw_transitions = Counter((s['frozen'][1], s['without_E2'][1]) for s in reconciliation.values()
                              if not s['frozen'][0] and not s['without_E2'][0] and s['frozen'] != s['without_E2'])
    require(raw_transitions[('unsupported-or-unresolved-profile', 'unsupported-or-nonconformant-body-profile')] >= 8 and
            raw_transitions[('unsupported-or-unresolved-profile', 'implementation-expression')] >= 1,
            'missed E1-only intermediate reconciliation')
    comparisons = {}
    for mode in (0, 1, 2):
        options = report['source_view'] if mode == 2 else {}
        if mode == 1:
            pinned = root/'profile-native-1.json'
            pin(root, filename, pristine, pinned, 1)
            options = dict(schema_version=1, mode='public-specifications', native_manifest=pinned.name,
                           native_manifest_sha256=digest(pinned.read_bytes()))
        released, frozen_site, site = [workspace/f'{name}-{mode}' for name in ('release', 'frozen', 'candidate')]
        if mode == 2:
            released = old
        else:
            shutil.copytree(pristine, released)
            render(official, workspace, root, filename, options, config, released)
        shutil.copytree(pristine, frozen_site); shutil.copytree(pristine, site)
        render(frozen, workspace, root, filename, options, config, frozen_site)
        settings = replace(config, source_view=options)
        enhance(settings, site); verify(settings, site)
        comparisons[mode] = dict(official=compare(released, site, schema=mode,
                                                  authorized=first_rows+second if mode == 2 else None),
                                 frozen=compare(frozen_site, site, schema=mode, authorized=second if mode == 2 else None),
                                 frozen_authority=compare(released, frozen_site, schema=mode,
                                                          authorized=first_rows if mode == 2 else None))
        initial = hashes(site)
        rebuilt = workspace/f'rebuilt-{mode}'; shutil.copytree(pristine, rebuilt)
        enhance(settings, site); verify(settings, site); enhance(settings, rebuilt); verify(settings, rebuilt)
        require(initial == hashes(site) == hashes(rebuilt), 'idempotence/rebuild mismatch')
    named = Counter(e['name'] for e in report['calls'].values())
    stats = dict(additions=Counter(e['profile']['form'] for e in second),
                 remaining=Counter(row['final'][1] for row in reconciliation.values() if row['final'][1]),
                 direct=sum(row['final'][0] is not None for row in reconciliation.values()),
                 overloaded=sum(reconciliation[k]['final'][0] is not None and named[e['name']] > 1
                                for k, e in report['calls'].items()),
                 intermediate=[(*pair, count) for pair, count in sorted(raw_transitions.items())])
    (workspace/'body-package-mel.json').write_text(sorted_json(dict(stats=stats, authorities=authorities,
           comparisons=comparisons, idempotent=True, rebuild_identical=True)))
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('official-python', 'frozen-python', 'export', 'pristine', 'auditor', 'workspace'):
        parser.add_argument('--'+name, type=Path, required=True)
    a = parser.parse_args()
    qualify(a.official_python.absolute(), a.frozen_python.absolute(), a.export.resolve(), a.pristine.resolve(),
            a.auditor.resolve(), a.workspace.resolve())