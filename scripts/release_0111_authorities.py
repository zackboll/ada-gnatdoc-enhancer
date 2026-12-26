"""Explicit identities and isolated engines for the GNATDOC-REL-024 (v0.1.11) qualification.

The two authorities are the independently acquired official v0.1.10 wheel and
frozen feature-complete merged main (PUBLICATION-005 #55 and PUBLICATION-006
#57). Neither identity is read from the candidate; both are fixed here and
checked before use. The candidate's runtime tree must equal frozen main apart
from the two exact version lines (check_runtime), and every runtime input on
disk is checked with the PUBLICATION-005-R2 rules (check_inputs).

The v0.1.10 release qualification (release_0110_authorities) is historical and
unchanged: it applies only to its pinned candidate and successors.
"""
import os
from pathlib import Path
import subprocess
import sys

from compare_release_016_017 import require
from release_0110_authorities import check_inputs, committed, git


RELEASED = '0.1.10'
CANDIDATE = '0.1.11'
# Official v0.1.10: annotated tag e4f686ba80b6514e62de655d40756258643b2dcd.
OFFICIAL_COMMIT = '9dbc8bc91a0f916d033c62a5f2e106bf44036e2a'
OFFICIAL_TREE = '75b4918e6a66670fd7ce1181ed208ca6f93043b9'
OFFICIAL_TAG = 'e4f686ba80b6514e62de655d40756258643b2dcd'
OFFICIAL_WHEEL = 'a330ad5f13ebef89032af80ea6ce170caf4ce78ea0e845e32d4659807ec1c553'
OFFICIAL_SDIST = '136addc931f5124abe8d1ff1bb3fa8647f745bb31b3130c01cbad8e215e0dc42'
# Frozen merged main: PR #57 merged onto PR #55; the same tree as #57's reviewed head 9e013a8.
FROZEN = 'f203d5d62efe9a7e1b52b68b605676a3bd9f4953'
TREE = '441f02e0c688b5d18aa682dccdec21d909342914'
OFFICIAL_CHECK = f'''
import importlib.metadata as md, json
from pathlib import Path
from ada_gnatdoc_enhancer import __file__ as module, __version__
d = md.distribution('ada-gnatdoc-enhancer')
origin = json.loads(d.read_text('direct_url.json'))
if (__version__ != {RELEASED!r} or d.version != __version__ or 'dir_info' in origin or
    Path(module).resolve() != Path(d.locate_file('ada_gnatdoc_enhancer/__init__.py')).resolve() or
    origin.get('archive_info', {{}}).get('hashes', {{}}).get('sha256') != {OFFICIAL_WHEEL!r}):
    raise ValueError('expected the independently acquired official v0.1.10 wheel')
'''
# GNAT's committed inventory of the character-literal fixtures (PUBLICATION-005).
GNAT_INVENTORY = '0660f2003a7ec66fe695845aa5bfc428f2db33247447bfee9b884e9f3564e434'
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
    require(not git(path, 'status', '--porcelain', '--untracked-files=all'), 'dirty v0.1.11 candidate')
    return check_inputs(path)


def check_engine(repository):
    """The engine imported by this process is the qualified repository's own v0.1.11 source tree."""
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
    """Run ``code`` with exactly one independently checked v0.1.10 engine, never the candidate's."""
    require((official is None) != (frozen is None), 'select exactly one release authority')
    env = {**os.environ, 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    env.pop('PYTHONPATH', None)
    if frozen is not None:
        env['PYTHONPATH'] = str(Path(frozen)/'src')
    check = OFFICIAL_CHECK if official is not None else frozen_check(frozen)
    flags = ['-O'] if sys.flags.optimize else []
    subprocess.run([str(official or sys.executable), '-s', *flags, '-c', check+code], cwd=cwd, env=env, check=True)
