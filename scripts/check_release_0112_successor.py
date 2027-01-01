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
            'f5778d4df48ad0c8185ed1dc304092b608727b1957f71c09b1d58f9938a64184'),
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
    ('GNATDOC-GENERIC-MEMBER-001', {
        'src/ada_gnatdoc_enhancer/body_inventory.py': (
            '00bd61bc38d46ec476ae378e09f654f2ef4658f81faca6708384777a5520ac2e',
            '32ad2b9e1c2731529fc2b1a6ba0443defe5b0b29a7ef7fc1836262204933397f'),
        'src/ada_gnatdoc_enhancer/generic_scopes.py': (
            None, '2e9e0d2759c0f909d576016758e2491d7a7ddbfd62e3958e2f6224d6880a09f9'),
        'src/ada_gnatdoc_enhancer/inventory.py': (
            'bb698800088efa1bbf4a393c12773cfc89c5e252bd62cda962ad3f958a5869e5',
            'da7be3e0a4b6d7c32ddbf7648d44cfdca1c955ee88f782f5818a8efc7f2a3a6a'),
        'src/ada_gnatdoc_enhancer/native_html.py': (
            '3cf20b2c2820622f08433bf3b3ee6cdcd4e331b014a7360f00928293fdb1dc83',
            '58832b39ef349ce7c285e28c5f9f99a9c148c1010c43c828c49736c95124261f'),
        'src/ada_gnatdoc_enhancer/pipeline.py': (
            'cee1332f0cbfef8776a8de179a4bac4f9aaf4198c265168ed9643651038283c3',
            'fd3c20150c0ad90f517ec40f3ade4b222f9b5fffa59177943a8284bbb8290c75'),
        'src/ada_gnatdoc_enhancer/syntax.py': (
            'c6bebaa195ec1da9c91b4fe928533c3ff51c467dbcb0de11b76c62bf2847d5a4',
            '1e2b32b41e76e44303d38dea6f05a017b44ea7ad152e5a643efff8e5ca33a6e2'),
    }),
    ('GNATDOC-GENERIC-BODY-001', {
        'src/ada_gnatdoc_enhancer/body_inventory.py': (
            '32ad2b9e1c2731529fc2b1a6ba0443defe5b0b29a7ef7fc1836262204933397f',
            'bd12cbc5396bea6d967c8e214b589adbc7e7db8223671657d8dd1dd71b205c54'),
        'src/ada_gnatdoc_enhancer/body_sources.py': (
            'c9fd19a2f0d0de8247c00393bc19ba3f8cf87775ce67ecebe9e69bd430d1bb89',
            '26cf9f2366f681e8ef5280bf8069bc745f96a047e988575c36cce89e78267f4d'),
        'src/ada_gnatdoc_enhancer/config.py': (
            'da27ef482ad7b9fe6ccc9087563654cd611432900d072588be4cc7d59697b5fd',
            '8dc07605933dc10a8a99ca8057cd97cb2b566d23bb51bd42b906600aa96afa99'),
        'src/ada_gnatdoc_enhancer/generic_bodies.py': (
            None, '2b007eb5c891d1b3bbd8e5bb0c21e40b5abb427fe2f3c291576441a64b6acced'),
        'src/ada_gnatdoc_enhancer/source_view.py': (
            '1b6a521dbe38fc1eb203f0a6b26abaf6d032cde44d5b77eac19159aed5ad6c8d',
            '70aba780955fd9739fff6d79679acb600a4a793aaa1c2fdea389126d3429afce'),
    }),
    ('GNATDOC-GENERIC-MEMBER-001-RETAINED-MAT-COPY-PARITY', {
        'src/ada_gnatdoc_enhancer/generic_scopes.py': (
            '2e9e0d2759c0f909d576016758e2491d7a7ddbfd62e3958e2f6224d6880a09f9',
            '644f54a721e87baf344cbc754b2851747ab9604542af4c04b05aae225d2fff2c'),
        'src/ada_gnatdoc_enhancer/syntax.py': (
            '1e2b32b41e76e44303d38dea6f05a017b44ea7ad152e5a643efff8e5ca33a6e2',
            'f144d7adbf915c26bf777dabf414d0b3424b531bd2d83940d98c20248e336728'),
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
