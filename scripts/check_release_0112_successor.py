#!/usr/bin/env python3
"""Check development runtime deltas against the clean, published v0.1.12 tree.

The v0.1.11 classification (check_release_0111_successor) is historical and ends
at the published v0.1.12 runtime. Later changes are classified only here.
"""
import argparse
from pathlib import Path

from compare_release_016_017 import require
from release_0110_authorities import check_successor, git
from release_0112_authorities import check_candidate


PUBLISHED = '61e9714f9ccd45c387488db8dc9c66e91e2f060f'
PUBLISHED_TREE = 'c31fd513bd9483e2aa98ed1f2aa6e68885d8419e'
SUCCESSORS = (
    # Formal package parameters; no version transition.
    ('GNATDOC-GENERIC-FORMAL-001', {
        'src/ada_gnatdoc_enhancer/formal_packages.py': (
            None,
            'f5282e19fb97bafd2b92fb7b888fa4d9dd4df6f43fa6864270809607bbd7edc8'),
        'src/ada_gnatdoc_enhancer/generic_instances.py': (
            '853c9dbad9c10e61945a6f0876954504ccff12a3bc4f1d816c9b771451f0bf50',
            '15221fdaceba4f71f3247583aff93ab9482862584750ef0ab468063db36dabd6'),
        'src/ada_gnatdoc_enhancer/inventory.py': (
            'de9ef88d8c9a63614ec89249bce120c344e2f06d0ce32034ce66160596ac78eb',
            'bb698800088efa1bbf4a393c12773cfc89c5e252bd62cda962ad3f958a5869e5'),
        'src/ada_gnatdoc_enhancer/native_html.py': (
            '5eaf60760690f16282e4748924bb4790599662f7be5ca85c659201ac08cc5b3e',
            '3cf20b2c2820622f08433bf3b3ee6cdcd4e331b014a7360f00928293fdb1dc83'),
        'src/ada_gnatdoc_enhancer/nested_packages.py': (
            'a9ad9fa689c3139577541221fac52068e73970ffa29c141e84ed3bf81d6f69f8',
            'afd3466766b735582ecbd9df24ee904d4fe2cc504ae67fcd64ae83ec395362a4'),
        'src/ada_gnatdoc_enhancer/pipeline.py': (
            '219e599aacb803f8f2fd146766f7eef8054d83e415e7b7e322e8216a143495f1',
            'cee1332f0cbfef8776a8de179a4bac4f9aaf4198c265168ed9643651038283c3'),
        # Qualification only: native preservation of source-linked nested packages.
        'src/ada_gnatdoc_enhancer/qualification.py': (
            '1580b85bf0d71d5296b95d897dfe5d8b92e57fbfae40e3ea591587eb0dea9a34',
            'ca03c55f0959b73df155cb88e532dcdb36f4d031d04a16b37d777faa1d5f9d5a'),
        'src/ada_gnatdoc_enhancer/syntax.py': (
            '61db17d338e54b9664a2db12e249faf7add15044765e4a950c5875b534c18481',
            'c6bebaa195ec1da9c91b4fe928533c3ff51c467dbcb0de11b76c62bf2847d5a4'),
    }),
)


def check_development(published, repository):
    require(git(published, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines() ==
            [PUBLISHED, PUBLISHED_TREE], 'wrong published v0.1.12 commit/tree')
    check_candidate(published)
    check_successor(published, repository, SUCCESSORS)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--published', type=Path, required=True)
    parser.add_argument('--repository', type=Path, required=True)
    args = parser.parse_args()
    check_development(args.published.resolve(), args.repository.resolve())
    print('development runtime matches the exact classifications from published v0.1.12')
