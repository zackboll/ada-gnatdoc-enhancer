#!/usr/bin/env python3
"""Require exact retained publication bytes against the historical v0.1.10 replay.

A v0.1.10 engine must reproduce every byte. The v0.1.11 engine may differ only
in the serialized `enhancer_version` line of `api/presentation.json`
(`compare_release_0110_0111.compare`, which checks both version identities).
No other engine version has a contract here.
"""
import argparse
from pathlib import Path

from ada_gnatdoc_enhancer import __version__
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import require, sorted_json
from compare_release_0110_0111 import CANDIDATE, MANIFEST, RELEASED, compare
from qualify_release_019_0110 import profiles
from release_0111_authorities import check_engine


def compare_profile(first, second, engine, label):
    """One retained profile of the named engine against the v0.1.10 replay."""
    require(engine in ('0.1.10', '0.1.11'), 'no retained publication contract for engine '+repr(engine))
    if engine == '0.1.11':
        report = compare(first, second, authority='official', schema=0)
        require(report['changed_files'] == [MANIFEST], 'retained delta beyond the version line: '+label)
        return dict(files=report['files'], bytes_identical=False, version_only=[RELEASED, CANDIDATE])
    before, after = hashes(first), hashes(second)
    require(before == after, f'retained legacy publication changed: {label}: ' +
            repr(sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))))
    return dict(files=len(after), bytes_identical=True)


def run(repository, baseline, workspace):
    if __version__ == CANDIDATE:
        check_engine(repository)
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
            result[f'{name}/{profile}'] = compare_profile(first, second, __version__, f'{name}/{profile}')
    require(len(result) == 17, 'incorrect retained profile count')
    (workspace/'qualification.json').write_text(sorted_json(result))
    print(f'{len(result)} retained legacy profiles: ' +
          ('version-only against' if __version__ == CANDIDATE else 'exact') + ' v0.1.10 publication bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repository', 'baseline', 'workspace'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.repository.resolve(), args.baseline.resolve(), args.workspace.resolve())