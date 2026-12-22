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

Both subjects are judged by what is on disk, not only by what git lists
(check_inputs, GNATDOC-PUBLICATION-005-R2): every file under the import
root `src` must be a committed runtime file with its committed bytes, or
bytecode that is exactly its committed source compiled.
"""
import hashlib
import importlib.util
import marshal
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import types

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
            # R2: a failed inventory is rejected whatever the page lists (reviewed R1: 32af0324…).
            '7cb8d3b22e6d1e8e6b88414f8674fdb290d604063d98419de767d701f07959b5'),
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
    # Public nested generic packages (#57), integrated onto merged #55
    # (b510c98c112b6dc3e8eecf1a65a6277f1134e85f): every "before" is that
    # merged PUBLICATION-005 runtime, never the v0.1.10 candidate's.
    ('GNATDOC-PUBLICATION-006', {
        'src/ada_gnatdoc_enhancer/body_sources.py': (
            'f6142403c73ed2a3fdd95291832d2506968b368972f2dc6bd8827184cfcd29fe',
            'c9fd19a2f0d0de8247c00393bc19ba3f8cf87775ce67ecebe9e69bd430d1bb89'),
        'src/ada_gnatdoc_enhancer/inventory.py': (
            '9ebd98850f60383b099ab2f82a28edc04916875d008b398d95235caae7c1cd59',
            'de9ef88d8c9a63614ec89249bce120c344e2f06d0ce32034ce66160596ac78eb'),
        'src/ada_gnatdoc_enhancer/native_html.py': (
            '7cb8d3b22e6d1e8e6b88414f8674fdb290d604063d98419de767d701f07959b5',
            '5eaf60760690f16282e4748924bb4790599662f7be5ca85c659201ac08cc5b3e'),
        'src/ada_gnatdoc_enhancer/nested_packages.py': (
            None,
            'a9ad9fa689c3139577541221fac52068e73970ffa29c141e84ed3bf81d6f69f8'),
        'src/ada_gnatdoc_enhancer/pipeline.py': (
            '8deea9fb0e18e5e5518925d0d0785c0c91b4408919822b83f35165ec67f0ad3c',
            '219e599aacb803f8f2fd146766f7eef8054d83e415e7b7e322e8216a143495f1'),
        'src/ada_gnatdoc_enhancer/profiles.py': (
            'd566f74cf04cfff9b998685b48b17f18042fa7219cdb083b0d4cd31fce57d7c2',
            '5e8d93e0b13c167dd0d25b53d29121943b7507101935baa16ad5874459ca62d7'),
        'src/ada_gnatdoc_enhancer/search.py': (
            '52b2f9d74037a69e0c08ced6be0230abe234d69e4af4c036914616751f94519b',
            'e474727d573cdca2067fde5fe5c945113cb3468631d897a77af76e8abdcbf100'),
        'src/ada_gnatdoc_enhancer/source_references.py': (
            'c4583a64c8b0264768f5d9ea9e81a05bf8aafd5b43c01198abd0599d8646f3d3',
            '01ce55767ed80c88904ad2ebfd24146c913c7b3799939d486630009e43849cc8'),
        'src/ada_gnatdoc_enhancer/source_view.py': (
            '400e877c5e0de446ce355585c06126fb4221b1a471bec24b1f19409c058d2b39',
            '1b6a521dbe38fc1eb203f0a6b26abaf6d032cde44d5b77eac19159aed5ad6c8d'),
        'src/ada_gnatdoc_enhancer/symbols.py': (
            '1f7e63c2ca3907af26df95b9f8e1ef202b4c5fac8db7c318cfd6f58f298ce71a',
            'ae5473213a3155d7f8b1b30a547fc84ef997afd9eb53b30bf7a40201ab1720dd'),
        'src/ada_gnatdoc_enhancer/syntax.py': (
            '66879d1ca3a3e3bf55338efe2e41cd7c06c87c0dbac23f68edded006ae27b4f9',
            '61db17d338e54b9664a2db12e249faf7add15044765e4a950c5875b534c18481'),
        'src/ada_gnatdoc_enhancer/warnings.py': (
            '2bae9200cb2aa5d76717ee83d0162acc5a81361787ead8ba6126572065c05e8a',
            'b3fb5bbf35803a60619e2db58c7df4aca547a61a4606e9b1da8cd0a95616d857'),
    }),
    ('GNATDOC-GENERIC-MATRIX-001', {
        'src/ada_gnatdoc_enhancer/generic_instances.py': (
            '0ecbf9d785c377b0347d1d54c924e985e284f8c54827ec8a1fb4528d9d45f549',
            '4b0a6e225c1950ca5b182a5d4ffe07c26b9d52e756f0fea2557f875cde9601c2'),
        'src/ada_gnatdoc_enhancer/instance_references.py': (
            '84d6b832c88ef50a552f467170d1b16bb6917d1de41b065b36763562293d8686',
            'c7a93d5bf663797aa3ea321a5ce444cd33b5956c4d3df9488cfde018fd213e21'),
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
    # git status does not list ignored files: an ignored module would still run.
    check_inputs(path)


# Everything on disk below `src` can be imported or read as package data or
# metadata once `src` is on sys.path, whether git tracks it, ignores it or not.
RUNTIME_ROOTS = ('src', 'pyproject.toml')
# Packaging configuration that setuptools would read next to pyproject.toml.
# None is tracked; none may be present.
PACKAGING = ('setup.py', 'setup.cfg')


def committed(root):
    """The committed runtime files (path -> blob id) of HEAD: the whole import root and the project metadata."""
    result = {}
    for entry in git(root, 'ls-tree', '-r', '-z', 'HEAD', '--', *RUNTIME_ROOTS).split(b'\0')[:-1]:
        info, name = entry.decode().split('\t', 1)
        mode, kind, blob = info.split(' ')
        require(kind == 'blob' and mode in ('100644', '100755'), 'unsupported committed runtime entry: '+name)
        result[name] = blob
    return result


def runtime_files(root):
    return sorted(committed(root))


# The only files that may be there without being committed: CPython's bytecode
# cache of a committed module (PEP 3147/488), `<dir>/__pycache__/<module>.<tag>[.opt-N].pyc`.
BYTECODE = re.compile(r'(?P<dir>(?:[^/]+/)*)__pycache__/(?P<module>[^./]+)\.(?P<tag>[a-z][a-z0-9_]*-[0-9]+)'
                      r'(?:\.opt-(?P<opt>[12]))?\.pyc')
# Every field of a code object but co_filename, which the import system
# replaces with the source path when it loads a cache (_imp._fix_co_filename).
CODE_FIELDS = ('co_argcount', 'co_posonlyargcount', 'co_kwonlyargcount', 'co_nlocals', 'co_stacksize', 'co_flags',
               'co_code', 'co_consts', 'co_names', 'co_varnames', 'co_freevars', 'co_cellvars', 'co_name',
               'co_qualname', 'co_firstlineno', 'co_linetable', 'co_exceptiontable')


def canonical(value):
    """A comparable image of compiled code (code == code ignores co_qualname and co_stacksize)."""
    if isinstance(value, types.CodeType):
        return ('code', *(canonical(getattr(value, field)) for field in CODE_FIELDS))
    if isinstance(value, tuple):
        return ('tuple', *(canonical(item) for item in value))
    if isinstance(value, frozenset):
        return ('frozenset', *sorted((canonical(item) for item in value), key=repr))
    return (type(value).__name__, repr(value))


def check_bytecode(path, source, optimize):
    """A cache of this interpreter is loaded instead of its source: it must be exactly its source's code."""
    data = path.read_bytes()
    require(data[:4] == importlib.util.MAGIC_NUMBER and len(data) > 16,
            'runtime bytecode is not of this interpreter: '+str(path))
    try:
        code = marshal.loads(data[16:])
    except (EOFError, ValueError, TypeError) as error:
        raise ValueError('unreadable runtime bytecode: '+str(path)) from error
    expected = compile(source.read_bytes(), str(source), 'exec', dont_inherit=True, optimize=optimize)
    require(isinstance(code, types.CodeType) and canonical(code) == canonical(expected),
            'runtime bytecode does not match its source: '+str(path))


def check_inputs(root):
    """Every runtime input on disk is a committed runtime file with its committed bytes, or verified bytecode.

    The files are found by walking the tree, not by asking git, so untracked
    and ignored files count. Bytecode of a committed module is accepted only
    where it cannot change what runs: a cache of this interpreter must be its
    source compiled at its optimization level; a cache of another interpreter
    is never read by this one. Anything else under `src` (a module, an asset,
    a sourceless .pyc, package metadata such as an editable install's
    *.egg-info, a symlink, a directory without committed files) is rejected,
    as are uncommitted changes and packaging configuration next to
    pyproject.toml. Returns what was accepted.
    """
    root = Path(root)
    recorded = committed(root)
    require('pyproject.toml' in recorded, 'uncommitted project metadata: pyproject.toml')
    for name in (*RUNTIME_ROOTS, *PACKAGING):
        require(not (root/name).is_symlink(), 'symlink runtime input: '+name)
    for name in PACKAGING:
        require(not (root/name).exists(), 'unexpected packaging configuration: '+name)
    require((root/'src').is_dir() and (root/'pyproject.toml').is_file(), 'missing runtime root')
    folders = {Path(name).parent.as_posix() for name in recorded}
    folders |= {parent.as_posix() for name in folders for parent in Path(name).parents}
    found = ['pyproject.toml']
    for folder, dirs, files in os.walk(root/'src'):
        here = Path(folder).relative_to(root).as_posix()
        require(here in folders or Path(here).name == '__pycache__' and Path(here).parent.as_posix() in folders
                and not dirs, 'unexpected runtime directory: '+here)
        for name in dirs + files:
            require(not (Path(folder)/name).is_symlink(), f'symlink runtime input: {here}/{name}')
        for name in files:
            require(stat.S_ISREG((Path(folder)/name).lstat().st_mode), f'special runtime input: {here}/{name}')
            found.append(f'{here}/{name}')
    summary = {'committed': 0, 'bytecode_verified': 0, 'bytecode_other_interpreters': {}}
    for name in sorted(found):
        if name in recorded:
            data = (root/name).read_bytes()
            algorithm = hashlib.sha1 if len(recorded[name]) == 40 else hashlib.sha256
            require(algorithm(b'blob %d\0' % len(data) + data).hexdigest() == recorded[name],
                    'uncommitted runtime modification: '+name)
            summary['committed'] += 1
            continue
        cache = BYTECODE.fullmatch(name)
        source = cache and cache['dir'] + cache['module'] + '.py'
        require(cache is not None and source in recorded, 'unexpected runtime input: '+name)
        if cache['tag'] == sys.implementation.cache_tag:
            check_bytecode(root/name, root/source, int(cache['opt'] or 0))
            summary['bytecode_verified'] += 1
        else:
            others = summary['bytecode_other_interpreters']
            others[cache['tag']] = others.get(cache['tag'], 0) + 1
    missing = sorted(set(recorded) - set(found))
    require(not missing, 'committed runtime input missing: '+', '.join(missing))
    return summary


def check_successor(release, candidate, successors=SUCCESSORS):
    """A later revision's runtime tree is the release candidate's with exactly the classified changes."""
    check_inputs(candidate)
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
