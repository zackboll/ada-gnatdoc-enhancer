#!/usr/bin/env python3
"""Run both historical v0.1.10 gates, unchanged, on the pinned v0.1.10 successor.

The successor is frozen main (commit and tree fixed in
`release_0111_authorities`), the last v0.1.10-versioned revision. The gates are
its own committed `qualify_release_019_0110.py --release-candidate` and
`qualify_nested_legacy.py` (byte for byte), run with its own engine. The v0.1.11
candidate is never a subject here; `qualify_release_0110_0111.py` qualifies it.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

from release_0111_authorities import check_frozen


def run(successor, release, replay, workspace, frozen, previous, official):
    check_frozen(successor)
    workspace.mkdir(parents=True, exist_ok=False)
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON')}
    env.update(PYTHONPATH=str(successor/'src'), PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
    python = [sys.executable, '-B', *(['-O'] if sys.flags.optimize else [])]
    for script, arguments in (
            ('qualify_release_019_0110.py', {
                'repository': successor, 'release-candidate': release, 'workspace': workspace/'successor',
                'frozen-main': frozen, 'previous-main': previous, 'official-python': official}),
            ('qualify_nested_legacy.py', {
                'repository': successor, 'baseline': replay, 'workspace': workspace/'nested-retained'})):
        options = [str(x) for name, value in arguments.items() for x in ('--'+name, value)]
        subprocess.run([*python, str(successor/'scripts'/script), *options], env=env, cwd=workspace, check=True)
    check_frozen(successor)
    print('HISTORICAL-0110-QUALIFIED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('successor', 'release-candidate', 'replay', 'workspace', 'frozen-main', 'previous-main',
                 'official-python'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    run(args.successor.resolve(), args.release_candidate.resolve(), args.replay.resolve(), args.workspace.resolve(),
        args.frozen_main.resolve(), args.previous_main.resolve(), args.official_python.absolute())
