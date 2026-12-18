#!/usr/bin/env python3
"""Compare complete v0.1.10 publications to either pinned v0.1.9 authority.

Against frozen feature-complete main, only the exact serialized release-version
line may differ. Against official v0.1.9, independently reconstructed native
evidence may also authorize one exact backlink per source page. Schema-2
implementation destinations added by BODY-004A to BODY-005
are not authorized here: they are classified only by the compiler-backed
BODY projections, which apply the same exact transition through ``advance``.
"""
import argparse
import json
from pathlib import Path

from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, replace_once, sha


RELEASED, CANDIDATE = '0.1.9', '0.1.10'
OLD = b'  "enhancer_version": "0.1.9",\n'
NEW = b'  "enhancer_version": "0.1.10",\n'


def advance(raw):
    """The exact v0.1.9 -> v0.1.10 transition of one canonical serialized manifest."""
    return replace_once(raw, OLD, NEW)


def compare(baseline, candidate, *, authority, schema, backlinks=None):
    """Use separately reconstructed inputs; no candidate bytes authorize a delta."""
    require(authority in ('official', 'frozen') and type(schema) is int and schema in (0, 1, 2),
            'unknown compatibility authority or schema')
    require(backlinks is None or (authority == 'official' and schema != 0),
            'backlink projection requires official authority and enabled source browsing')
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys(), 'publication file inventory changed')
    require(MANIFEST in old, 'missing presentation manifest')
    a, b = manifest(old[MANIFEST], RELEASED), manifest(new[MANIFEST], CANDIDATE)
    for data in (a, b):
        source = data.get('source_view', {})
        require((schema == 0 and 'source_view' not in data) or
                (schema != 0 and isinstance(source, dict) and
                 type(source.get('schema_version')) is int and source['schema_version'] == schema),
                'unexpected source-view schema')
    require(old[MANIFEST] == (json.dumps(a, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode(),
            'noncanonical baseline presentation manifest')
    wanted = dict(old)
    if backlinks is not None:
        from qualify_source_return import project_backlinks
        wanted = project_backlinks(wanted, backlinks)
    wanted[MANIFEST] = advance(wanted[MANIFEST])
    differences = sorted(n for n in old if new[n] != wanted[n])
    require(not differences, 'unclassified v0.1.10 publication delta: '+repr(differences))
    return dict(authority=authority, schema=schema, files=len(old),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(v) for n, v in old.items()},
                candidate_sha256={n: sha(v) for n, v in new.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'candidate'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--authority', choices=('official', 'frozen'), required=True)
    parser.add_argument('--schema', type=int, choices=(0, 1, 2), required=True)
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2, sort_keys=True))
