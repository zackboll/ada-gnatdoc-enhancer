"""BODY-004B byte projection; historical comparisons retain their old contract.

Baselines are always v0.1.9 engines. With ``release=True`` (historical: v0.1.10)
or a release version ('0.1.10', '0.1.11', '0.1.12') the candidate is that release engine
and the projection additionally applies exactly its release-version line
transitions (``compare_release_0111_0112.release_transition``).
"""
from compare_expression_destinations import project_additions
from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, sha
from compare_release_0111_0112 import release_transition


TRANSITIONS = {'unsupported-or-unresolved-profile', 'unsupported-or-nonconformant-body-profile'}


def compare(baseline, candidate, *, schema, authorized=None, release=False, backlinks=None):
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys() and MANIFEST in old, 'publication file inventory changed')
    a = manifest(old[MANIFEST], '0.1.9')
    require(type(schema) is int and schema in (0, 1, 2) and (schema == 2 or not authorized) and
            a.get('source_view', {}).get('schema_version', 0) == schema and
            (schema != 0 or 'source_view' not in a), 'incorrect package profile projection schema')
    require(all(n in old and h == sha(old[n]) for n, h in a['output_sha256'].items()) and
            a['native_css_sha256'] == sha(old['api/gnatdoc.css']), 'incorrect baseline publication hashes')
    destinations, omissions = {}, {}
    for row in authorized or ():
        key = tuple(row['specification'][:2])
        require(key not in destinations and row['omission'] in TRANSITIONS, 'unauthorized omission transition')
        destinations[key] = row['implementation'][1]
        omissions[key] = row['omission']
        specs = [s for s in a['source_view']['files'] if s['source'] == key[0]]
        require(len(specs) == 1, 'oracle specification missing or duplicated')
        spec, = specs
        entries = [e for e in spec['declarations'] if e['line'] == key[1] and e['anchor'] == row['anchor']]
        require(len(entries) == 1 and entries[0]['body_omission'] == row['omission'], 'oracle native identity differs')
        require(any(b['source'] == row['implementation'][0] and b['package'] == spec['package']
                    for b in a['source_view']['bodies']), 'oracle body ownership differs')
    for spec in a.get('source_view', {}).get('files', ()):
        occupied = {e['body_line'] for e in spec['declarations'] if e['anchor'] and 'body_line' in e}
        additions = [line for (source, _), line in destinations.items() if source == spec['source']]
        require(not occupied.intersection(additions) and len(set(additions)) == len(additions),
                'oracle has a destination collision')
    wanted = project_additions(old, a, schema=schema, destinations=destinations, omission=omissions,
                               kinds=('procedure', 'function'))
    if release:
        wanted[MANIFEST] = release_transition(wanted[MANIFEST], release)
    if backlinks is not None:
        from qualify_source_return import project_backlinks
        wanted = project_backlinks(wanted, backlinks)
    differences = sorted(n for n in wanted if new[n] != wanted[n])
    require(not differences, 'unclassified BODY-004B publication delta: '+repr(differences))
    return dict(schema=schema, files=len(old), additions=len(destinations),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(raw) for n, raw in old.items()},
                candidate_sha256={n: sha(raw) for n, raw in new.items()})