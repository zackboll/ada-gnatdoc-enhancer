#!/usr/bin/env python3
"""Rebuild the independent MEL baseline and measure the production BODY-004A delta."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

from ada_gnatdoc_enhancer.body_destinations import reconciliation
from ada_gnatdoc_enhancer.body_sources import inventory
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, sorted_json
from body_profile_compiler import Ali, check_token
from compare_body_profile_conformance import compare
from compare_release_016_017 import require
from pin_source_view import pin
from prepare_body_profile_mel import OVERLAY
from qualify_body_profile_conformance import check_official, official_run

REPOSITORY = Path(__file__).resolve().parents[1]
OMISSIONS = REPOSITORY/'research/gnatdoc-body-003/omissions.json'
MANIFEST = 'api/presentation.json'
EXPECTED_BASELINE = {'callables': 1108, 'direct': 994, 'ordinary': 403, 'expression': 591,
                     'overloaded': 246, 'disagreements': 0}


def baseline(python, work, root, pristine, auditor):
    """Run the unchanged independent consumer outside the source checkout."""
    require(digest((auditor/'body_profiles.py').read_bytes()) == OVERLAY, 'wrong independent auditor overlay')
    site = work/'official-schema2'
    shutil.copytree(pristine, site)
    output = official_run(python, work, f'''
from collections import Counter
from ada_gnatdoc_enhancer.pipeline import enhance, verify
sys.path.insert(0, {str(auditor)!r})
import authored_html
import body_source_inventory as ownership
import body_view_audit as audit
from local_type_audit import Authority
root = Path({str(root)!r}); native = Path({str(pristine)!r}); site = Path({str(site)!r})
report = json.loads((root/'obj/docs/coverage.json').read_bytes())
specs, bodies = ownership.inventory(root)
compiled = ownership.compile_units(root, Path({str(work/'compiled')!r}), specs, bodies)
evidence = audit.evidence(root, native, specs, bodies)
_, _, independent, details = audit.reconstruct(root, native, Authority(root, native, ledger=report['native']),
                                               specs, bodies, compiled, evidence)
config = authored_html.bind(root, native, report, audit.bind(root, native, specs, bodies, evidence))
enhance(config, site); verify(config, site)
published = json.loads((site/'api/presentation.json').read_bytes())['source_view']
def calls(identity):
    return {{e['anchor']: dict(e, source=f['source'], package=f['package']) for f in identity['files']
            for e in f['declarations'] if e['kind'] in ('function', 'procedure')}}
a, b = calls(published), calls(independent)
if a != b:
    raise ValueError('official v0.1.9 and independent MEL callable inventories disagree')
print(json.dumps(dict(calls=a, identity=independent, guide_sha256=config.guide_sha256, source_view=config.source_view)))
''')
    result = json.loads(output)
    require(digest((site/MANIFEST).read_bytes()) == 'a24e56d8c317354b09959df87116a09a9d8d016e7c96a622b9a5c9845ab58820',
            'wrong official MEL baseline presentation bytes')
    (work/'official-identity.json').write_text(sorted_json(result))
    return site, result


def independent_map(work, root, released):
    """Select T1 from frozen BODY-003 evidence, then re-read fresh GNAT xrefs."""
    evidence = json.loads(OMISSIONS.read_bytes())
    for name, sha in evidence['source_sha256'].items():
        require(digest((root/name).read_bytes()) == sha, 'MEL source identity changed: '+name)
    expected = {}
    checked = []
    for r in evidence['omissions']:
        if not any(set(rules) <= {'E3', 'E4', 'E5', 'E6'} for rules in r['required_extensions']):
            continue
        d = r['compiler']
        require(d['form'] == 'ordinary-body' and r['released_omission'] == 'unsupported-or-unresolved-profile',
                'unexpected authorized research transition')
        spec, body = r['specification'], d['body']
        a, b = (spec, r['line'], r['defining_column']), (body, d['line'], d['column'])
        require(released[r['anchor']]['source'] == spec and released[r['anchor']]['line'] == r['line'],
                'research native anchor does not identify official specification')
        for position in (a, b):
            check_token(root, position, r['name'])
        path = work/'compiled'/(Path(body).stem+'.ali')
        Ali(path).completion((Path(spec).name, *a[1:]), (Path(body).name, *b[1:]), r['name'])
        expected[spec, r['line']] = d['line']
        checked.append(dict(anchor=r['anchor'], name=r['name'], specification=a, implementation=b,
                            ali_sha256=digest(path.read_bytes())))
    require(len(expected) == 46, 'incomplete MEL independent T1 oracle')
    (work/'authorized-destinations.json').write_text(sorted_json(checked))
    return expected


def compare_reconciliation(config, released, expected):
    sources = packages(config)
    _, bodies, units = inventory(config, sources)
    groups = defaultdict(list)
    for e in released.values():
        groups[e['package'].lower()].append(e)
    changes = []
    raw_delta = {}
    ordinary = 0; expression = 0
    for key, entries in groups.items():
        operations = [SimpleNamespace(declaration=SimpleNamespace(kind=e['kind'], name=e['name'].rsplit('.', 1)[1],
                                      source_line=e['line']), section=SimpleNamespace(anchor=e['anchor'])) for e in entries]
        body = bodies[key].unit if key in bodies else None
        spec = units[key]
        a, raw, final = reconciliation(sources[key], operations, spec, body, units)
        rev_spec = replace(spec, headers=spec.headers[::-1]) if spec is not None else None
        rev_body = replace(body, headers=body.headers[::-1]) if body is not None else None
        require((a, raw, final) == reconciliation(sources[key], reversed(operations), rev_spec, rev_body, units),
                'native ordering changed reconciliation')
        for e in entries:
            anchor = e['anchor']
            require(a[anchor] == (e.get('body_line'), e.get('body_omission')), 'release mismatch: '+anchor)
            if e.get('body_line') is not None:
                require(final[anchor] == a[anchor], 'released link displaced: '+anchor)
                forms = {h.form for h in body.headers if h.line == e['body_line'] and h.name == e['name'].rsplit('.', 1)[1].lower()}
                require(forms in ({'body'}, {'expression'}), 'released link form unresolved')
                ordinary += forms == {'body'}; expression += forms == {'expression'}
            if raw[anchor] != final[anchor]:
                raw_delta[anchor] = dict(released=a[anchor], raw=raw[anchor], final=final[anchor])
            if final[anchor] != a[anchor]:
                changes.append((e['source'], e['line'], final[anchor][0]))
    require({(s, l): b for s, l, b in changes} == expected, 'production does not equal independently authorized MEL map')
    names = Counter(e['name'] for e in released.values())
    direct = [e for e in released.values() if 'body_line' in e]
    baseline_counts = dict(callables=len(released), direct=len(direct), ordinary=ordinary, expression=expression,
                           overloaded=sum(names[e['name']] > 1 for e in direct), disagreements=0)
    require(baseline_counts == EXPECTED_BASELINE, 'incorrect MEL release counts: '+repr(baseline_counts))
    return dict(baseline=baseline_counts, raw_vs_final=raw_delta, additions=len(changes),
                new_overloads=sum(names[e['name']] > 1 for e in released.values() if (e['source'], e['line']) in expected),
                remaining=Counter(e['body_omission'] for e in released.values() if 'body_omission' in e and
                                  (e['source'], e['line']) not in expected))


def qualify(python, export, pristine, auditor, work):
    work.mkdir(parents=True, exist_ok=False)
    identity = check_official(python, work, REPOSITORY)
    root = work/'source'; shutil.copytree(export, root)
    old, report = baseline(python, work, root, pristine, auditor)
    expected = independent_map(work, root, report['calls'])
    filename = 'docs/gnatdoc-body-effective.toml'
    config = replace(load(root, filename), guide_sha256=report['guide_sha256'])
    stats = compare_reconciliation(config, report['calls'], expected)
    comparisons = {}
    for mode in (0, 1, 2):
        if mode == 2:
            options = report['source_view']
        elif mode == 1:
            path = root/'profile-native-1.json'
            pin(root, filename, pristine, path, 1)
            options = dict(schema_version=1, mode='public-specifications', native_manifest=path.name,
                           native_manifest_sha256=digest(path.read_bytes()))
        else:
            options = {}
        candidate = work/f'candidate-{mode}'; shutil.copytree(pristine, candidate)
        settings = replace(config, source_view=options)
        enhance(settings, candidate); verify(settings, candidate)
        official = old if mode == 2 else work/f'official-{mode}'
        if mode != 2:
            shutil.copytree(pristine, official)
            official_run(python, work, f'''
from dataclasses import replace
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
c = replace(load(Path({str(root)!r}), {filename!r}), source_view={options!r}, guide_sha256={report['guide_sha256']!r})
p = Path({str(official)!r}); enhance(c,p); verify(c,p)
''')
        comparisons[mode] = compare(official, candidate, schema=mode, destinations=expected if mode == 2 else None)
    initial = hashes(candidate)
    rebuilt = work/'rebuilt'; shutil.copytree(pristine, rebuilt)
    enhance(settings, candidate); enhance(settings, rebuilt); verify(settings, rebuilt)
    require(initial == hashes(candidate) == hashes(rebuilt), 'MEL idempotence/rebuild mismatch')
    (work/'qualification.json').write_text(sorted_json(dict(stats, comparisons=comparisons, release=identity,
                                                              idempotent=True, rebuild_identical=True)))
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('official-python', 'export', 'pristine', 'auditor', 'workspace'):
        parser.add_argument('--'+name, type=Path, required=True)
    a = parser.parse_args()
    qualify(a.official_python.absolute(), a.export.resolve(), a.pristine.resolve(), a.auditor.resolve(), a.workspace.resolve())