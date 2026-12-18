#!/usr/bin/env python3
"""Compare complete v0.1.9 publications to either pinned v0.1.8 authority."""
import argparse
import json
from pathlib import Path

from compare_expression_destinations import project
from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, replace_once, sha


OLD = b'  "enhancer_version": "0.1.8",\n'
NEW = b'  "enhancer_version": "0.1.9",\n'


def compare(baseline, candidate, *, authority, schema, destinations=None, backlinks=None):
    """Use separately reconstructed inputs; no candidate bytes authorize a delta."""
    require(authority in ('official', 'frozen') and type(schema) is int and schema in (0, 1, 2),
            'unknown compatibility authority or schema')
    require(not destinations or (authority == 'official' and schema == 2),
            'expression delta requires official authority and schema 2')
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys(), 'publication file inventory changed')
    require(MANIFEST in old, 'missing presentation manifest')
    a, b = manifest(old[MANIFEST], '0.1.8'), manifest(new[MANIFEST], '0.1.9')
    for data in (a, b):
        source = data.get('source_view', {})
        require((schema == 0 and 'source_view' not in data) or
                (schema != 0 and isinstance(source, dict) and
                 type(source.get('schema_version')) is int and source['schema_version'] == schema),
                'unexpected source-view schema')
    require(old[MANIFEST] == (json.dumps(a, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode(),
            'noncanonical baseline presentation manifest')
    wanted = project(old, a, schema=schema, destinations=destinations)
    wanted[MANIFEST] = replace_once(wanted[MANIFEST], OLD, NEW)
    if backlinks is not None:
        from qualify_source_return import project_backlinks
        wanted = project_backlinks(wanted, backlinks)
    differences = sorted(n for n in old if new[n] != wanted[n])
    require(not differences, 'unclassified v0.1.9 publication delta: '+repr(differences))
    return dict(authority=authority, schema=schema, files=len(old),
                expression_destinations=len(destinations or {}),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(v) for n, v in old.items()},
                candidate_sha256={n: sha(v) for n, v in new.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'candidate'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--authority', choices=('official', 'frozen'), required=True)
    parser.add_argument('--schema', type=int, choices=(0, 1, 2), required=True)
    parser.add_argument('--oracle', type=Path, help='independent JSON array of [spec path, spec line, body line]')
    args = vars(parser.parse_args())
    oracle = args.pop('oracle')
    if oracle:
        rows = json.loads(oracle.read_bytes())
        args['destinations'] = {(spec, line): body for spec, line, body in rows}
        require(len(args['destinations']) == len(rows), 'duplicate expression oracle line')
    print(json.dumps(compare(**args), indent=2, sort_keys=True))