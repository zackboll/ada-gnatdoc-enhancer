"""Explicit identities and isolated imports for the GNATDOC-REL-022 engines.

The two v0.1.10 authorities are the independently acquired official v0.1.9
wheel and frozen feature-complete main. Neither identity is read from the
candidate; both are fixed here and checked before use.
"""
import os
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
