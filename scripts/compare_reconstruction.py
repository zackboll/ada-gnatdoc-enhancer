#!/usr/bin/env python3
"""Compare a fresh reconstruction with previously retained qualification evidence.

Publications must be byte-identical. JSON ledgers may differ only in
``ali_sha256`` and installation ``origin`` values. GNAT ALI files may differ
only in the absolute workspace path and in dependency timestamps. Use this to
demonstrate that a fresh replay reproduces an earlier campaign. It never
substitutes for running the historical gates themselves.

Absent evidence is never equal evidence: at least one comparison must be
requested, every requested publication must be a nonempty directory on both
sides, every requested compiled directory must contain ALI files on both sides,
and every requested ledger must be a nonempty JSON object or array on both
sides. Requested names must stay inside their evidence roots.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

VOLATILE = {'ali_sha256', 'origin'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def located(root, name, label):
    """The requested evidence path under ``root``; a relative name that cannot escape it."""
    parts = PurePosixPath(name).parts
    require(name and not PurePosixPath(name).is_absolute() and '..' not in parts and '\\' not in name,
            f'invalid requested {label} name: {name!r}')
    return root/name


def tree(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def publication(root, name):
    path = located(root, name, 'publication')
    require(path.is_dir(), f'missing publication directory: {path}')
    files = tree(path)
    require(files, f'empty publication directory: {path}')
    return files


def ledger(root, name):
    path = located(root, name, 'ledger')
    require(path.is_file(), f'missing ledger: {path}')
    try:
        value = json.loads(path.read_bytes())
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f'malformed ledger: {path}: {error}') from None
    require(isinstance(value, (dict, list)) and value, f'empty or non-container ledger: {path}')
    return value


def units(root, name):
    path = located(root, name, 'compiled')
    require(path.is_dir(), f'missing compiled directory: {path}')
    names = sorted(p.name for p in path.glob('*.ali') if p.is_file())
    require(names, f'compiled directory without ALI files: {path}')
    return names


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
    require(sites or ledgers or compiled, 'no evidence requested for comparison')
    for label, names in (('publication', sites), ('ledger', ledgers), ('compiled', compiled)):
        require(len(set(names)) == len(names), f'duplicate requested {label}: {sorted(names)}')
    for root in (fresh, retained):
        require(Path(root).is_dir(), f'missing evidence root: {root}')
    result = dict(sites={}, ledgers={}, ali={})
    for name in sites:
        a, b = publication(fresh, name), publication(retained, name)
        if a != b:
            raise ValueError(f'publication differs: {name}: {sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))[:5]}')
        result['sites'][name] = dict(files=len(a), identical=True)
    for name in ledgers:
        a, b = ledger(fresh, name), ledger(retained, name)
        if strip(a) != strip(b):
            raise ValueError('ledger differs beyond ALI digests/installation origins: '+name)
        result['ledgers'][name] = dict(byte_identical=(fresh/name).read_bytes() == (retained/name).read_bytes(),
                                       equal_without_volatile_fields=True)
    for name in compiled:
        names = units(fresh, name)
        if names != units(retained, name):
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