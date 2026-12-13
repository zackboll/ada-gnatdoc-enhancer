#!/usr/bin/env python3
"""Project BODY-004A publications from official v0.1.9 and an independent map."""
import argparse
import json
from pathlib import Path

from compare_expression_destinations import project_additions
from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, sha


def compare(baseline, candidate, *, schema, destinations=None):
    require(type(schema) is int and schema in (0, 1, 2) and (schema == 2 or not destinations),
            'unexpected BODY-004A schema or destination map')
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys() and MANIFEST in old, 'publication file inventory changed')
    a = manifest(old[MANIFEST], '0.1.9')
    require(a.get('source_view', {}).get('schema_version', 0) == schema and
            (schema != 0 or 'source_view' not in a), 'wrong official body mode')
    require(all(n in old and h == sha(old[n]) for n, h in a['output_sha256'].items()) and
            a['native_css_sha256'] == sha(old['api/gnatdoc.css']), 'incorrect official publication hashes')
    if destinations:
        for spec in a['source_view']['files']:
            occupied = {e['body_line'] for e in spec['declarations'] if e['anchor'] is not None and 'body_line' in e}
            additions = [line for (source, _), line in destinations.items() if source == spec['source']]
            require(not occupied.intersection(additions) and len(set(additions)) == len(additions),
                    'oracle has a destination collision')
    wanted = project_additions(old, a, schema=schema, destinations=destinations,
                               omission='unsupported-or-unresolved-profile', kinds=('procedure', 'function'))
    differences = sorted(n for n in wanted if new[n] != wanted[n])
    require(not differences, 'unclassified BODY-004A publication delta: '+repr(differences))
    return dict(schema=schema, files=len(old), additions=len(destinations or {}),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(raw) for n, raw in old.items()},
                candidate_sha256={n: sha(raw) for n, raw in new.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--schema', type=int, choices=(0, 1, 2), required=True)
    parser.add_argument('--oracle', type=Path, help='Independent JSON rows: [spec, spec line, body line]')
    args = parser.parse_args()
    rows = json.loads(args.oracle.read_bytes()) if args.oracle else []
    oracle = {(spec, line): body for spec, line, body in rows}
    require(len(rows) == len(oracle), 'duplicate oracle declaration')
    print(json.dumps(compare(args.baseline, args.candidate, schema=args.schema, destinations=oracle),
                     indent=2, sort_keys=True))