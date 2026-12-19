"""Explicit identities and isolated imports for the GNATDOC-REL-022 engines.

The two v0.1.10 authorities are the independently acquired official v0.1.9
wheel and frozen feature-complete main. Neither identity is read from the
candidate; both are fixed here and checked before use.

The release candidate itself is pinned too (RELEASE). Historical release
qualification applies only to that exact candidate, whose runtime tree must
equal frozen main apart from the two version lines (check_runtime). A later
revision of main is qualified as its successor instead: its runtime tree must
be the candidate's with exactly the reviewed changes in SUCCESSORS
(check_successor), and its disabled profiles stay version-only against the
same authorities.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

from compare_release_016_017 import require


RELEASED = '0.1.9'
CANDIDATE = '0.1.10'
# The first REL-022 authority remains pinned for the historical replay.
HISTORICAL = '7a4765c7b1e7ce72c07d7055c7d24bc0ff2aa3a7'
HISTORICAL_TREE = '511345ba616a4a814b52d32969b025787ee0c288'
# The REL-022-R1 authority (PUBLICATION-003 #51, SOURCE-RETURN-001 #53) stays an
# independent historical authority: PUBLICATION-004 must not change any retained
# disabled profile, so the candidate is still version-only against it.
PREVIOUS = '36528746b2d27d9e1b901522dbfd0863b5212f27'
PREVIOUS_TREE = '3470bc2329619246b38edc1ec8b2b5e14c115a01'
# Frozen merged main including PUBLICATION-004 (#54).
FROZEN = 'ece4ffc4b4739a7dd8d4d484b56878c8c06690c6'
TREE = 'e032592fdc1fe2c921d3919d418988d80fe52484'
# The v0.1.10 release candidate as merged on main (#52; the same tree as its
# REL-022-R2 head). It is the only subject of the historical release
# qualification. Later main revisions are qualified as its successors.
RELEASE = '9dbc8bc91a0f916d033c62a5f2e106bf44036e2a'
RELEASE_TREE = '75b4918e6a66670fd7ce1181ed208ca6f93043b9'
# Reviewed runtime changes after the release candidate, in merge order: for each
# runtime file, its sha256 before and after the change (None: absent). A
# successor's runtime tree must be the release candidate's with exactly these
# changes applied; anything else is an unclassified delta.
SUCCESSORS = (
    ('GNATDOC-PUBLICATION-005', {
        'src/ada_gnatdoc_enhancer/authored.py': (
            '3eed911ca0e9b7c3f7a6eaea01a9a73f592f1bef12ca4886a3c96a58d4347131',
            '027cbf95cd54b456976fabf80cbd04d26c620a1043a9d5a4def6b49f89711801'),
        'src/ada_gnatdoc_enhancer/destinations.py': (
            '7dbfcd045b78f52ccc09272a9533562d3fb08f20db5875e7c7def2cc04ec1b9b',
            '9d28a095ecdc89c4fcc8f59dd390cddd0d9335aaa62cd0b52fa7db808131051d'),
        'src/ada_gnatdoc_enhancer/examples.py': (
            '4aa2b8d149e67c9a6bd3c2e4403bdec0a37492b0715aec20c39e48d1ee65a5f5',
            'aea1f21c28533f81d91c8d77ea93ec740977e4d80ee8307929a2097fa8b3866b'),
        'src/ada_gnatdoc_enhancer/external_types.py': (
            'd38a3a4defc26edf47ae4637512a0154531ea1eaf246293ef5c14088b749a45d',
            '081ec73baf513bf115ce4b725921cf5f0231b2ff6426827ede21e68c1ce5d72e'),
        'src/ada_gnatdoc_enhancer/generic_instances.py': (
            '07efc9e92201548f7c33939c57ef1f8c3c3aecd92f3199a52f657aff65ff12f8',
            '0ecbf9d785c377b0347d1d54c924e985e284f8c54827ec8a1fb4528d9d45f549'),
        'src/ada_gnatdoc_enhancer/instance_references.py': (
            '6eafcffb7a1a91ca59eae9bfa65f0eca46e5d99125f293fdece018bd5ba36fe6',
            '84d6b832c88ef50a552f467170d1b16bb6917d1de41b065b36763562293d8686'),
        'src/ada_gnatdoc_enhancer/inventory.py': (
            'a999a86f70bace5affd9100e9d776e626a576b6b8e716cc7449fbbf5a035e2b0',
            '9ebd98850f60383b099ab2f82a28edc04916875d008b398d95235caae7c1cd59'),
        'src/ada_gnatdoc_enhancer/native_html.py': (
            'a66b1fd4e4c2c1360d915dfe2644f31b35495264cd13436ca2eb749fef60dfae',
            '32af032419dba5f19dff19f42248dd24dfbd71a30fc782b260fd3201327b1be4'),
        'src/ada_gnatdoc_enhancer/profiles.py': (
            '72d79612c3302d22c119eb36ef086c0277294e8fa37ec7860b0a39c12e4821c4',
            'd566f74cf04cfff9b998685b48b17f18042fa7219cdb083b0d4cd31fce57d7c2'),
        'src/ada_gnatdoc_enhancer/search.py': (
            '53b350a4e00cf12cd08c4ad89d6a28f9bc0d023c5e7b1188e305b6356f068df6',
            '52b2f9d74037a69e0c08ced6be0230abe234d69e4af4c036914616751f94519b'),
        'src/ada_gnatdoc_enhancer/source_lexer.py': (
            '007b7acf38772027b4d569229ed58c98e46d28ddf505d454dd6ad2aa3557807b',
            '60a61801a05ef4299de4199042c580d602bb4ea26688ed8fa2e2c2b92c168f90'),
        'src/ada_gnatdoc_enhancer/source_references.py': (
            '33442e2d8a7773c9bd1b34715da97fe1f64d5cfc53ee8111155554474dddda15',
            'c4583a64c8b0264768f5d9ea9e81a05bf8aafd5b43c01198abd0599d8646f3d3'),
        'src/ada_gnatdoc_enhancer/source_view.py': (
            '0241bc19f462d5baf4692c552d51c2921b3bf5901ae0b99c27f9a88348c0e265',
            '400e877c5e0de446ce355585c06126fb4221b1a471bec24b1f19409c058d2b39'),
        'src/ada_gnatdoc_enhancer/symbols.py': (
            '6d281d25a660c499f97ebd279c343e06ff74576846c4cf1de871157ccc06bc48',
            '1f7e63c2ca3907af26df95b9f8e1ef202b4c5fac8db7c318cfd6f58f298ce71a'),
        'src/ada_gnatdoc_enhancer/syntax.py': (
            '0daca1ea831d3d579b53002a96234a0b8cd8001a6a2e368afd3a74e6e4995c73',
            '66879d1ca3a3e3bf55338efe2e41cd7c06c87c0dbac23f68edded006ae27b4f9'),
        'src/ada_gnatdoc_enhancer/verified_examples.py': (
            '2a33008cf0a1c0e7ae2233d38ea878afb198ab17e462a8ec58ee9100f81152b6',
            '46429790ca4c9d157f965549463b4ba1aefb3f6a9d968628d8355e1018f516a9'),
        'src/ada_gnatdoc_enhancer/warnings.py': (
            '3e3e2090f541c5872b08594e72af4fedb39301cd66c919cf040d63ba9e6e15fc',
            '2bae9200cb2aa5d76717ee83d0162acc5a81361787ead8ba6126572065c05e8a'),
    }),
)
OFFICIAL_COMMIT = '39198ef71aa15b1b237c26742cd2bcf98d1ba008'
OFFICIAL_TREE = '706f983f337fbb53949f264e2bad897f836d0610'
OFFICIAL_WHEEL = '62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811'
OFFICIAL_CHECK = f'''
import importlib.metadata as md, json
from pathlib import Path
from ada_gnatdoc_enhancer import __file__ as module, __version__
d = md.distribution('ada-gnatdoc-enhancer')
origin = json.loads(d.read_text('direct_url.json'))
if (__version__ != {RELEASED!r} or d.version != __version__ or 'dir_info' in origin or
    Path(module).resolve() != Path(d.locate_file('ada_gnatdoc_enhancer/__init__.py')).resolve() or
    origin.get('archive_info', {{}}).get('hashes', {{}}).get('sha256') != {OFFICIAL_WHEEL!r}):
    raise ValueError('expected the independently acquired official v0.1.9 wheel')
'''


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def check_frozen(path, commit=FROZEN, tree=TREE):
    require((commit, tree) in ((FROZEN, TREE), (PREVIOUS, PREVIOUS_TREE)), 'unknown frozen main authority')
    require(git(path, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines() == [commit, tree],
            'wrong frozen feature-complete main commit/tree')
    require(not git(path, 'status', '--porcelain', '--untracked-files=all'), 'dirty frozen feature-complete main')


def check_runtime(frozen, candidate):
    """The tracked runtime tree may differ from frozen main only in the two exact version lines."""
    package = 'src/ada_gnatdoc_enhancer'
    paths = lambda root: git(root, 'ls-files', '-z', '--', package, 'pyproject.toml').split(b'\0')[:-1]
    names = paths(frozen)
    require(names == paths(candidate), 'runtime package inventory changed')
    markers = {'pyproject.toml': b'\nversion = "%s"\n',
               package+'/__init__.py': b'\n__version__ = "%s"\n'}
    for raw in names:
        name = raw.decode()
        before = (frozen/name).read_bytes()
        if name in markers:
            old, new = (markers[name] % v.encode() for v in (RELEASED, CANDIDATE))
            require(before.count(old) == 1, 'missing exact frozen version line: '+name)
            before = before.replace(old, new, 1)
        require(before == (candidate/name).read_bytes(), 'unclassified runtime package delta: '+name)


def check_release(path):
    """The historical subject: a clean checkout of the pinned v0.1.10 release candidate."""
    require(git(path, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines() == [RELEASE, RELEASE_TREE],
            'wrong pinned v0.1.10 release candidate commit/tree')
    require(not git(path, 'status', '--porcelain', '--untracked-files=all'), 'dirty pinned v0.1.10 release candidate')


def runtime_files(root):
    return [raw.decode() for raw in
            git(root, 'ls-files', '-z', '--', 'src/ada_gnatdoc_enhancer', 'pyproject.toml').split(b'\0')[:-1]]


def check_successor(release, candidate, successors=SUCCESSORS):
    """A later revision's runtime tree is the release candidate's with exactly the classified changes."""
    expected = {name: hashlib.sha256((release/name).read_bytes()).hexdigest() for name in runtime_files(release)}
    require(len({change for change, _ in successors}) == len(successors), 'duplicate runtime change classification')
    for change, files in successors:
        for name, states in sorted(files.items()):
            require(name == 'pyproject.toml' or name.startswith('src/ada_gnatdoc_enhancer/'),
                    'classified path outside the runtime tree: '+name)
            require(len(states) == 2 and states[0] != states[1] and
                    all(s is None or len(s) == 64 and s == s.lower() and int(s, 16) >= 0 for s in states),
                    'malformed runtime change classification: '+name)
            before, after = states
            require(expected.get(name) == before, f'runtime change classification {change} does not apply: {name}')
            if after is None:
                del expected[name]
            else:
                expected[name] = after
    names = runtime_files(candidate)
    require(sorted(names) == sorted(expected), 'unclassified runtime package inventory change')
    for name in names:
        require(hashlib.sha256((candidate/name).read_bytes()).hexdigest() == expected[name],
                'unclassified runtime package delta: '+name)


def check_engine(repository):
    """The engine imported by this process is the qualified repository's own source tree."""
    import ada_gnatdoc_enhancer
    require(Path(ada_gnatdoc_enhancer.__file__).resolve() ==
            (Path(repository)/'src/ada_gnatdoc_enhancer/__init__.py').resolve(),
            'candidate engine is not imported from the qualified repository')


def frozen_check(path):
    # Every frozen main authority (current and previous) is a v0.1.9-versioned tree.
    root = str((path/'src').resolve())
    return f'''
from pathlib import Path
from ada_gnatdoc_enhancer import __version__, __file__
if __version__ != {RELEASED!r} or Path(__file__).resolve() != Path({root!r})/'ada_gnatdoc_enhancer/__init__.py':
    raise ValueError('wrong frozen feature-complete engine')
'''


def render(code, cwd, *, official=None, frozen=None):
    require((official is None) != (frozen is None), 'select exactly one release authority')
    env = {**os.environ, 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    env.pop('PYTHONPATH', None)
    if frozen is not None:
        env['PYTHONPATH'] = str(frozen/'src')
    check = OFFICIAL_CHECK if official is not None else frozen_check(frozen)
    flags = ['-O'] if sys.flags.optimize else []
    subprocess.run([str(official or sys.executable), '-s', *flags, '-c', check+code], cwd=cwd, env=env, check=True)
