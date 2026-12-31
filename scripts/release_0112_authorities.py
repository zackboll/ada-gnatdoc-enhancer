"""Explicit identities and isolated engines for the GNATDOC-REL-026 (v0.1.12) qualification.

The two authorities are the independently acquired official v0.1.11 wheel and
frozen merged main (PR #66, the consecutive WITH correction). Neither identity
is read from the candidate; both are fixed here and checked before use. The
candidate's runtime tree must equal frozen main apart from the two exact
version lines (check_runtime), and every runtime input on disk is checked with
the PUBLICATION-005-R2 rules (check_inputs).

The v0.1.10 and v0.1.11 release qualifications (release_0110_authorities,
release_0111_authorities) are historical and unchanged.
"""
import os
from pathlib import Path
import subprocess
import sys

from compare_release_016_017 import require
from release_0110_authorities import check_inputs, committed, git


RELEASED = '0.1.11'
CANDIDATE = '0.1.12'
# Official v0.1.11: annotated tag bc043f2ed428f44983b2f39e8b21890abdc289f9.
OFFICIAL_COMMIT = 'fab97ae8fa546f82cdf2fe3b0e4b59b89f1b0c8e'
OFFICIAL_TREE = '5df2841f4abdf8242dfcd07dc9835862c367c69b'
OFFICIAL_TAG = 'bc043f2ed428f44983b2f39e8b21890abdc289f9'
OFFICIAL_WHEEL = 'ebe60b3edc7caa1491f58411847633c28dfe8649cb04e271646239f6241d1f1b'
OFFICIAL_SDIST = '5369c62bb56077a7cabf84c612c14bd3175b8868e948bc7003909bc38232c9ca'
# Frozen merged main: PR #66 merged onto PR #65; the same tree as #66's reviewed head a8e34e8.
FROZEN = '4877922c7844c0b5d39b313f58838bc0aa1b4bbd'
TREE = '72e40b9d2e95a416a7dab3934e2f136381920518'
OFFICIAL_CHECK = f'''
import importlib.metadata as md, json
from pathlib import Path
from ada_gnatdoc_enhancer import __file__ as module, __version__
d = md.distribution('ada-gnatdoc-enhancer')
origin = json.loads(d.read_text('direct_url.json'))
if (__version__ != {RELEASED!r} or d.version != __version__ or 'dir_info' in origin or
    Path(module).resolve() != Path(d.locate_file('ada_gnatdoc_enhancer/__init__.py')).resolve() or
    origin.get('archive_info', {{}}).get('hashes', {{}}).get('sha256') != {OFFICIAL_WHEEL!r}):
    raise ValueError('expected the independently acquired official v0.1.11 wheel')
'''
VERSION_LINES = {'pyproject.toml': b'\nversion = "%s"\n',
                 'src/ada_gnatdoc_enhancer/__init__.py': b'\n__version__ = "%s"\n'}


def check_frozen(path, commit=FROZEN, tree=TREE):
    """A clean checkout of exactly frozen main whose on-disk runtime inputs are its committed ones."""
    require((commit, tree) == (FROZEN, TREE), 'unknown frozen main authority')
    require(git(path, 'rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines() == [commit, tree],
            'wrong frozen feature-complete main commit/tree')
    require(not git(path, 'status', '--porcelain', '--untracked-files=all'), 'dirty frozen feature-complete main')
    check_inputs(path)


def check_runtime(frozen, candidate):
    """The committed runtime tree may differ from frozen main only in the two exact version lines."""
    before, after = committed(frozen), committed(candidate)
    require(sorted(before) == sorted(after), 'runtime package inventory changed')
    for name in sorted(before):
        old = (Path(frozen)/name).read_bytes()
        if name in VERSION_LINES:
            marker = VERSION_LINES[name]
            require(old.count(marker % RELEASED.encode()) == 1, 'missing exact frozen version line: '+name)
            old = old.replace(marker % RELEASED.encode(), marker % CANDIDATE.encode(), 1)
        require(old == (Path(candidate)/name).read_bytes(), 'unclassified runtime package delta: '+name)
    return dict(runtime_files=len(before), version_lines=sorted(VERSION_LINES))


def check_candidate(path):
    """The subject: a clean checkout whose runtime inputs on disk are exactly its committed ones."""
    require(not git(path, 'status', '--porcelain', '--untracked-files=all'), 'dirty v0.1.12 candidate')
    return check_inputs(path)


def check_engine(repository):
    """The engine imported by this process is the qualified repository's own v0.1.12 source tree."""
    import ada_gnatdoc_enhancer
    require(ada_gnatdoc_enhancer.__version__ == CANDIDATE, 'wrong candidate version')
    require(Path(ada_gnatdoc_enhancer.__file__).resolve() ==
            (Path(repository)/'src/ada_gnatdoc_enhancer/__init__.py').resolve(),
            'candidate engine is not imported from the qualified repository')


def frozen_check(path):
    root = str((Path(path)/'src').resolve())
    return f'''
from pathlib import Path
from ada_gnatdoc_enhancer import __version__, __file__
if __version__ != {RELEASED!r} or Path(__file__).resolve() != Path({root!r})/'ada_gnatdoc_enhancer/__init__.py':
    raise ValueError('wrong frozen feature-complete engine')
'''


def render(code, cwd, *, official=None, frozen=None):
    """Run ``code`` with exactly one independently checked v0.1.11 engine, never the candidate's."""
    require((official is None) != (frozen is None), 'select exactly one release authority')
    env = {**os.environ, 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    env.pop('PYTHONPATH', None)
    if frozen is not None:
        env['PYTHONPATH'] = str(Path(frozen)/'src')
    check = OFFICIAL_CHECK if official is not None else frozen_check(frozen)
    flags = ['-O'] if sys.flags.optimize else []
    subprocess.run([str(official or sys.executable), '-s', *flags, '-c', check+code], cwd=cwd, env=env, check=True)
