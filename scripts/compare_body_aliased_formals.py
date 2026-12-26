"""Exact BODY-004C projection from independent destinations and input pin.

``release`` marks a release-engine candidate: True (historical: v0.1.10) or a
release version (see ``compare_body_package_resolution``); baselines are always
v0.1.9 engines.
"""
import json

from compare_body_package_resolution import compare as compare_package
from compare_expression_destinations import project_additions
from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, sha
from compare_release_0110_0111 import release_transition


AMBIGUOUS = 'ambiguous-body-candidates'


def compare(baseline, candidate, *, schema, authorized=(), supplemental=None, release=False, backlinks=None):
    require(schema == 2 or supplemental is None, 'supplemental metadata requires schema 2')
    if schema != 2 or (not authorized and supplemental is None):
        return compare_package(baseline, candidate, schema=schema, authorized=authorized,
                               release=release, backlinks=backlinks)
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys() and MANIFEST in old, 'publication file inventory changed')
    data = manifest(old[MANIFEST], '0.1.9')
    view = data['source_view']
    require(view['schema_version'] == 2 and
            all(n in old and h == sha(old[n]) for n, h in data['output_sha256'].items()) and
            data['native_css_sha256'] == sha(old['api/gnatdoc.css']), 'incorrect BODY-004B authority')
    destinations, omissions = {}, {}
    for row in authorized:
        source, line, _ = row['specification']
        body, dest, _ = row['implementation']
        key = source, line
        specs = [s for s in view['files'] if s['source'] == source]
        require(len(specs) == 1 and key not in destinations, 'wrong E7 declaration identity')
        spec, = specs
        calls = [e for e in spec['declarations'] if e['line'] == line and e['anchor'] == row['anchor']]
        require(len(calls) == 1 and calls[0].get('body_omission') == row['omission'],
                'unauthorized E7 omission transition')
        if row['omission'] == AMBIGUOUS:
            require(row['blocker']['declaration'][1] != dest and any(f['aliased'] for f in row['blocker']['formals']),
                    'missing independently aliased blocker')
        else:
            require(row['omission'] in {'unsupported-or-unresolved-profile', 'unsupported-or-nonconformant-body-profile'}
                    and any(f['aliased'] for f in row['profile']['formals']), 'unauthorized E7 profile transition')
        require(row['profile']['form'] == 'ordinary-body' and
                any(b['source'] == body and b['package'] == spec['package'] for b in view['bodies']),
                'wrong E7 body ownership or blocker evidence')
        destinations[key], omissions[key] = dest, row['omission']
    for spec in view['files']:
        taken = {e['body_line'] for e in spec['declarations'] if 'body_line' in e}
        proposed = [v for (s, _), v in destinations.items() if s == spec['source']]
        require(len(proposed) == len(set(proposed)) and not taken.intersection(proposed),
                'E7 destination is already occupied')
    wanted = project_additions(old, data, schema=schema, destinations=destinations, omission=omissions,
                               kinds=('procedure', 'function'))
    if supplemental is not None:
        require('supplemental_evidence' not in view, 'baseline unexpectedly has supplemental evidence')
        view['supplemental_evidence'] = supplemental
        wanted[MANIFEST] = (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode()
    if release:
        wanted[MANIFEST] = release_transition(wanted[MANIFEST], release)
    if backlinks is not None:
        from qualify_source_return import project_backlinks
        wanted = project_backlinks(wanted, backlinks)
    differences = sorted(n for n in old if wanted[n] != new[n])
    require(not differences, 'unclassified BODY-004C publication delta: '+repr(differences))
    return dict(schema=schema, files=len(old), additions=len(destinations),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(raw) for n, raw in old.items()},
                candidate_sha256={n: sha(raw) for n, raw in new.items()})