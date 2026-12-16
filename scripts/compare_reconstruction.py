#!/usr/bin/env python3
"""Compare a fresh reconstruction with previously retained qualification evidence.

Publications must be byte-identical. JSON ledgers may differ only in
``ali_sha256`` and installation ``origin`` values. GNAT ALI files may differ
only in the absolute workspace path and in dependency timestamps. Use this to
demonstrate that a fresh replay reproduces an earlier campaign. It never
substitutes for running the historical gates themselves.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

VOLATILE = {'ali_sha256', 'origin'}


def tree(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def strip(value):
    if isinstance(value, dict):
        return {k: strip(v) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [strip(v) for v in value]
    return value


def ali(path, workspace):
    text = path.read_text().replace(str(workspace), '<workspace>')
    return re.sub(r'^(D \S+\s+)\d{14}', r'\1<timestamp>', text, flags=re.M)


def compare(fresh, retained, fresh_workspace, retained_workspace, sites, ledgers, compiled):
    result = dict(sites={}, ledgers={}, ali={})
    for name in sites:
        a, b = tree(fresh/name), tree(retained/name)
        if a != b:
            raise ValueError(f'publication differs: {name}: {sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))[:5]}')
        result['sites'][name] = dict(files=len(a), identical=True)
    for name in ledgers:
        a, b = (json.loads((root/name).read_bytes()) for root in (fresh, retained))
        if strip(a) != strip(b):
            raise ValueError('ledger differs beyond ALI digests/installation origins: '+name)
        result['ledgers'][name] = dict(byte_identical=(fresh/name).read_bytes() == (retained/name).read_bytes(),
                                       equal_without_volatile_fields=True)
    for name in compiled:
        names = sorted(p.name for p in (fresh/name).glob('*.ali'))
        if names != sorted(p.name for p in (retained/name).glob('*.ali')):
            raise ValueError('compiled unit inventory differs: '+name)
        for unit in names:
            if ali(fresh/name/unit, fresh_workspace) != ali(retained/name/unit, retained_workspace):
                raise ValueError(f'ALI differs beyond workspace path and timestamps: {name}/{unit}')
        result['ali'][name] = dict(files=len(names), equal_after_path_and_timestamp_normalization=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fresh', type=Path, required=True)
    parser.add_argument('--retained', type=Path, required=True)
    parser.add_argument('--retained-workspace', required=True,
                        help='absolute workspace path recorded inside the retained ALI files')
    parser.add_argument('--site', action='append', default=[])
    parser.add_argument('--ledger', action='append', default=[])
    parser.add_argument('--compiled', action='append', default=[])
    args = parser.parse_args()
    report = compare(args.fresh.resolve(), args.retained.resolve(), args.fresh.resolve(), args.retained_workspace,
                     args.site, args.ledger, args.compiled)
    print(json.dumps(report, indent=1, sort_keys=True))