#!/usr/bin/env python3
"""Check development runtime deltas against the clean, published v0.1.11 tree."""
import argparse
from pathlib import Path

from compare_release_016_017 import require
from release_0110_authorities import check_successor, git
from release_0111_authorities import check_candidate


PUBLISHED = 'fab97ae8fa546f82cdf2fe3b0e4b59b89f1b0c8e'
PUBLISHED_TREE = '5df2841f4abdf8242dfcd07dc9835862c367c69b'
SUCCESSORS = (
    ('GNATDOC-GENERIC-MATRIX-001', {
        'src/ada_gnatdoc_enhancer/generic_instances.py': (
            '0ecbf9d785c377b0347d1d54c924e985e284f8c54827ec8a1fb4528d9d45f549',
            '853c9dbad9c10e61945a6f0876954504ccff12a3bc4f1d816c9b771451f0bf50'),
        'src/ada_gnatdoc_enhancer/instance_references.py': (
            '84d6b832c88ef50a552f467170d1b16bb6917d1de41b065b36763562293d8686',
            'c7a93d5bf663797aa3ea321a5ce444cd33b5956c4d3df9488cfde018fd213e21'),
    }),
    # The consecutive WITH correction omitted from PR #58 (ddd3d48, 2feb350).
    ('GNATDOC-GENERIC-MATRIX-001-R2', {
        'src/ada_gnatdoc_enhancer/instance_references.py': (
            'c7a93d5bf663797aa3ea321a5ce444cd33b5956c4d3df9488cfde018fd213e21',
            'b4ff7db1bd7ae117f4c0510d45263eed89a95718f5580e8ac3663a3b26387b56'),
    }),
)


def check_development(published, repository):
    require(git(published, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines() ==
            [PUBLISHED, PUBLISHED_TREE], 'wrong published v0.1.11 commit/tree')
    check_candidate(published)
    check_successor(published, repository, SUCCESSORS)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--published', type=Path, required=True)
    parser.add_argument('--repository', type=Path, required=True)
    args = parser.parse_args()
    check_development(args.published.resolve(), args.repository.resolve())
    print('development runtime matches the exact classifications from published v0.1.11')