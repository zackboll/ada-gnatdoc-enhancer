#!/usr/bin/env python3
"""Require exact retained publication bytes against the historical v0.1.10 replay."""
import argparse
from pathlib import Path

from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import require, sorted_json
from qualify_release_019_0110 import profiles


def run(repository, baseline, workspace):
    workspace.mkdir(parents=True, exist_ok=False)
    reports = profiles(repository, workspace, 'current')
    result = {}
    for name in reports:
        for profile in ('site', 'enabled', 'none', 'symbol'):
            first = baseline/name/profile
            second = workspace/'current'/name/profile
            require(first.is_dir() == second.is_dir(), 'retained legacy profile inventory differs')
            if not first.is_dir():
                continue
            before, after = hashes(first), hashes(second)
            require(before == after, f'retained legacy publication changed: {name}/{profile}: ' +
                    repr(sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))))
            result[f'{name}/{profile}'] = dict(files=len(after), bytes_identical=True)
    require(len(result) == 17, 'incorrect retained profile count')
    (workspace/'qualification.json').write_text(sorted_json(result))
    print(f'{len(result)} retained legacy profiles: exact v0.1.10 publication bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repository', 'baseline', 'workspace'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.repository.resolve(), args.baseline.resolve(), args.workspace.resolve())