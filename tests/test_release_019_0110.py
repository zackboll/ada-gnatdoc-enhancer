"""Fail-closed v0.1.10 comparison contracts, without compilers or release downloads."""
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    audit = importlib.import_module('compare_release_019_0110')
    authorities = importlib.import_module('release_0110_authorities')
    development = importlib.import_module('check_release_0111_successor')
    next_development = importlib.import_module('check_release_0112_successor')
    package = importlib.import_module('compare_body_package_resolution')
    aliases = importlib.import_module('compare_body_aliased_formals')
    importlib.import_module('qualify_source_return')
    release_qualifier = importlib.import_module('qualify_release_019_0110')


class ReleaseParity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.old, self.new = (Path(tmp.name)/name for name in ('old', 'new'))

    def fixture(self, schema):
        for root, version in ((self.old, '0.1.9'), (self.new, '0.1.10')):
            (root/'api').mkdir(parents=True, exist_ok=True)
            (root/'api/native.html').write_bytes(b'<h1>Version 0.1.9</h1>')
            (root/'api/gnatdoc.css').write_bytes(b'/* native */')
            value = dict(enhancer_version=version, native_css_sha256=audit.sha(b'/* native */'), output_sha256={
                'api/native.html': audit.sha((root/'api/native.html').read_bytes())})
            if schema:
                value['source_view'] = dict(schema_version=schema, files=[], bodies=[])
            (root/audit.MANIFEST).write_text(json.dumps(value, sort_keys=True, indent=2)+'\n')

    def compare(self, authority, schema):
        return audit.compare(self.old, self.new, authority=authority, schema=schema)

    def test_version_only_in_each_mode_for_both_authorities(self):
        for schema in (0, 1, 2):
            self.fixture(schema)
            for authority in ('official', 'frozen'):
                with self.subTest(schema=schema, authority=authority):
                    self.assertEqual(self.compare(authority, schema)['changed_files'], [audit.MANIFEST])

    def test_previous_wrong_and_noncanonical_versions_rejected(self):
        for marker in (audit.OLD, b'  "enhancer_version": "0.1.1",\n', b'  "enhancer_version": "0.1.8",\n',
                       audit.NEW.replace(b': ', b':'), audit.NEW*2):
            with self.subTest(marker=marker):
                self.fixture(0)
                path = self.new/audit.MANIFEST
                path.write_bytes(path.read_bytes().replace(audit.NEW, marker))
                with self.assertRaises(ValueError):
                    self.compare('official', 0)

    def test_baseline_must_be_exactly_v019(self):
        for version in ('0.1.8', '0.1.10', '0.1.1'):
            with self.subTest(version=version):
                self.fixture(0)
                path = self.old/audit.MANIFEST
                path.write_bytes(path.read_bytes().replace(b'"0.1.9"', f'"{version}"'.encode()))
                with self.assertRaisesRegex(ValueError, 'unexpected baseline/candidate version'):
                    self.compare('frozen', 0)

    def test_resealed_unrelated_bytes_rejected_in_all_modes(self):
        for schema in (0, 1, 2):
            self.fixture(schema)
            native = self.new/'api/native.html'
            native.write_bytes(native.read_bytes().replace(b'0.1.9', b'0.1.10'))
            path = self.new/audit.MANIFEST
            data = json.loads(path.read_bytes())
            data['output_sha256']['api/native.html'] = audit.sha(native.read_bytes())
            path.write_text(json.dumps(data, sort_keys=True, indent=2)+'\n')
            for authority in ('official', 'frozen'):
                with self.subTest(schema=schema, authority=authority), self.assertRaisesRegex(ValueError, 'unclassified'):
                    self.compare(authority, schema)

    def test_inventory_and_schema_changes_rejected(self):
        self.fixture(1)
        with self.assertRaisesRegex(ValueError, 'unexpected source-view schema'):
            self.compare('official', 2)
        (self.new/'api/extra.html').write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'publication file inventory changed'):
            self.compare('official', 1)

    def test_exact_backlinks_do_not_authorize_other_source_or_manifest_bytes(self):
        name = 'api/source/src/demo.ads.html'
        source = b'<p><samp>demo.ads</samp></p><pre id="L1">package Demo;</pre>'
        href = '../../native.html'
        block = f'<p><a href="{href}">Back to API documentation</a></p>'.encode()
        complete = source.replace(b'</samp></p>', b'</samp></p>'+block)
        backlinks = {name: {'href': href}}

        def write(root, raw, *, forged=False):
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            manifest = root/audit.MANIFEST
            data = json.loads(manifest.read_bytes())
            data['output_sha256'][name] = audit.sha(raw)
            if forged:
                data['source_view']['files'] = [{'source': 'unreviewed.ads'}]
            manifest.write_text(json.dumps(data, sort_keys=True, indent=2)+'\n')

        for schema in (1, 2):
            self.fixture(schema)
            write(self.old, source)
            write(self.new, complete)
            with self.assertRaisesRegex(ValueError, 'requires official authority'):
                audit.compare(self.old, self.new, authority='frozen', schema=schema, backlinks=backlinks)
            with self.assertRaisesRegex(ValueError, 'unclassified'):
                self.compare('frozen', schema)
            report = audit.compare(self.old, self.new, authority='official', schema=schema, backlinks=backlinks)
            self.assertEqual(report['changed_files'], [audit.MANIFEST, name])
            for label, raw, forged in (
                    ('missing', source, False), ('duplicate', complete+block, False),
                    ('wrong destination', complete.replace(href.encode(), b'../../other.html'), False),
                    ('line anchor', complete.replace(b'L1', b'L2'), False),
                    ('source bytes', complete.replace(b'Demo;', b'Other;'), False),
                    ('manifest only', complete, True)):
                with self.subTest(schema=schema, label=label):
                    write(self.new, raw, forged=forged)
                    with self.assertRaisesRegex(ValueError, 'unclassified'):
                        audit.compare(self.old, self.new, authority='official', schema=schema, backlinks=backlinks)

    def test_body_projections_require_exactly_the_release_transition(self):
        # BODY-004B/C projections keep a v0.1.9 baseline; release=True adds only the version line.
        for schema in (0, 1, 2):
            with self.subTest(schema=schema):
                self.fixture(schema)
                for comparator in (package.compare, aliases.compare):
                    self.assertEqual(comparator(self.old, self.new, schema=schema, release=True)['changed_files'],
                                     [audit.MANIFEST])
                    with self.assertRaisesRegex(ValueError, 'unclassified BODY-004B publication delta'):
                        comparator(self.old, self.new, schema=schema)
                # A v0.1.9-engine output cannot pass as a release-engine candidate.
                with self.assertRaisesRegex(ValueError, 'unclassified BODY-004B publication delta'):
                    package.compare(self.old, self.old, schema=schema, release=True)

    def test_frozen_import_check_rejects_wrong_source_even_at_same_version(self):
        code = authorities.frozen_check(self.old)
        with patch.dict(sys.modules, {'ada_gnatdoc_enhancer': type(sys)('ada_gnatdoc_enhancer')}):
            module = sys.modules['ada_gnatdoc_enhancer']
            module.__version__ = '0.1.9'
            module.__file__ = str(self.new/'src/ada_gnatdoc_enhancer/__init__.py')
            with self.assertRaisesRegex(ValueError, 'wrong frozen'):
                exec(code, {})
            module.__file__ = str(self.old/'src/ada_gnatdoc_enhancer/__init__.py')
            exec(code, {})
            module.__version__ = '0.1.10'
            with self.assertRaisesRegex(ValueError, 'wrong frozen'):
                exec(code, {})

    def test_authority_identities_are_pinned_independently_of_the_candidate(self):
        self.assertEqual((authorities.RELEASED, authorities.CANDIDATE), ('0.1.9', '0.1.10'))
        self.assertEqual(authorities.OFFICIAL_WHEEL,
                         '62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811')
        self.assertEqual((authorities.FROZEN, authorities.TREE),
                         ('ece4ffc4b4739a7dd8d4d484b56878c8c06690c6', 'e032592fdc1fe2c921d3919d418988d80fe52484'))
        self.assertEqual((authorities.PREVIOUS, authorities.PREVIOUS_TREE),
                         ('36528746b2d27d9e1b901522dbfd0863b5212f27', '3470bc2329619246b38edc1ec8b2b5e14c115a01'))
        self.assertEqual((authorities.HISTORICAL, authorities.HISTORICAL_TREE),
                         ('7a4765c7b1e7ce72c07d7055c7d24bc0ff2aa3a7', '511345ba616a4a814b52d32969b025787ee0c288'))
        self.assertIn(repr(authorities.OFFICIAL_WHEEL), authorities.OFFICIAL_CHECK)
        self.assertEqual((authorities.RELEASE, authorities.RELEASE_TREE),
                         ('9dbc8bc91a0f916d033c62a5f2e106bf44036e2a', '75b4918e6a66670fd7ce1181ed208ca6f93043b9'))

    def test_frozen_check_accepts_only_pinned_authorities(self):
        identities = {}

        def git(root, *args):
            return '\n'.join(identities[str(root)]).encode() + b'\n' if args[0] == 'rev-parse' else b''

        with patch.object(authorities, 'git', git):
            identities[str(self.old)] = (authorities.FROZEN, authorities.TREE)
            authorities.check_frozen(self.old)
            with self.assertRaisesRegex(ValueError, 'wrong frozen'):
                authorities.check_frozen(self.old, authorities.PREVIOUS, authorities.PREVIOUS_TREE)
            identities[str(self.old)] = (authorities.PREVIOUS, authorities.PREVIOUS_TREE)
            authorities.check_frozen(self.old, authorities.PREVIOUS, authorities.PREVIOUS_TREE)
            with self.assertRaisesRegex(ValueError, 'wrong frozen'):
                authorities.check_frozen(self.old)
            # The first REL-022 authority and arbitrary identities are not frozen-main authorities.
            for commit, tree in ((authorities.HISTORICAL, authorities.HISTORICAL_TREE),
                                 (authorities.FROZEN, authorities.PREVIOUS_TREE)):
                identities[str(self.old)] = (commit, tree)
                with self.subTest(commit=commit), self.assertRaisesRegex(ValueError, 'unknown frozen main'):
                    authorities.check_frozen(self.old, commit, tree)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


@unittest.skipIf(shutil.which('git') is None, 'git is required')
class RuntimeSubjects(unittest.TestCase):
    """Historical v0.1.10 qualification stays version-only; a successor needs an exact classification."""

    AUTHORED = 'src/ada_gnatdoc_enhancer/authored.py'
    INIT = 'src/ada_gnatdoc_enhancer/__init__.py'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.frozen = self.tree('frozen', '0.1.9')
        self.release = self.tree('release', '0.1.10')
        self.identities = {self.frozen: (authorities.FROZEN, authorities.TREE),
                           self.release: (authorities.RELEASE, authorities.RELEASE_TREE)}
        self.dirty = set()

    def tree(self, name, version, changes=None):
        root = self.root/name
        files = {'pyproject.toml': f'[project]\nname = "ada-gnatdoc-enhancer"\nversion = "{version}"\n',
                 self.INIT: f'"""Enhancer."""\n__version__ = "{version}"\n',
                 self.AUTHORED: 'AUTHORED = 1\n', 'src/ada_gnatdoc_enhancer/inventory.py': 'INVENTORY = 1\n',
                 'README.md': 'not runtime\n', **(changes or {})}
        for name, text in files.items():
            if text is not None:
                (root/name).parent.mkdir(parents=True, exist_ok=True)
                (root/name).write_text(text)
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        # The runtime inventory is the committed tree; the commit identity itself is simulated.
        subprocess.run(['git', '-C', str(root), '-c', 'user.name=test', '-c', 'user.email=test@example.com',
                        '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', name], check=True)
        return root

    def git(self, root, *args):
        # Commit identities are simulated; the runtime inventory comes from real git indexes.
        if args[0] == 'rev-parse':
            return '\n'.join(self.identities.get(Path(root), ('0'*40, '1'*40))).encode() + b'\n'
        if args[0] == 'status':
            return b'?? stray\n' if Path(root) in self.dirty else b''
        return subprocess.check_output(['git', '-C', str(root), *args])

    def rejects(self, message, check, *args, **kwargs):
        with patch.object(authorities, 'git', self.git), self.assertRaisesRegex(ValueError, message):
            check(*args, **kwargs)

    def accepts(self, check, *args, **kwargs):
        with patch.object(authorities, 'git', self.git):
            return check(*args, **kwargs)

    def classified(self, *changes):
        return tuple((f'CHANGE-{n}', files) for n, files in enumerate(changes))

    def test_release_candidate_is_version_only_and_any_other_runtime_delta_fails(self):
        self.accepts(authorities.check_runtime, self.frozen, self.release)
        # The hosted failure: a reviewed later change is still a delta for the release candidate.
        later = self.tree('later', '0.1.10', {self.AUTHORED: 'AUTHORED = 2\n'})
        self.rejects('unclassified runtime package delta: '+self.AUTHORED, authorities.check_runtime, self.frozen, later)
        for name, changes, message in (
                ('byte', {self.AUTHORED: 'AUTHORED = 1 \n'}, 'delta: '+self.AUTHORED),
                ('version', {self.INIT: '"""Enhancer."""\n__version__ = "0.1.11"\n'}, 'delta: '+self.INIT),
                ('added', {'src/ada_gnatdoc_enhancer/extra.py': ''}, 'inventory changed'),
                ('removed', {'src/ada_gnatdoc_enhancer/inventory.py': None}, 'inventory changed')):
            with self.subTest(name):
                self.rejects(message, authorities.check_runtime, self.frozen, self.tree(name, '0.1.10', changes))
        # A non-runtime file is outside the comparison.
        self.accepts(authorities.check_runtime, self.frozen, self.tree('docs', '0.1.10', {'README.md': 'other\n'}))

    def test_historical_qualification_accepts_only_the_pinned_clean_candidate(self):
        self.assertEqual(self.accepts(release_qualifier.subject, self.release, self.frozen)['mode'], 'release-candidate')
        later = self.tree('later', '0.1.10', {self.AUTHORED: 'AUTHORED = 2\n'})
        self.rejects('wrong pinned v0.1.10 release candidate', release_qualifier.subject, later, self.frozen)
        # Even under the pinned identity, the runtime tree must be version-only.
        self.identities[later] = (authorities.RELEASE, authorities.RELEASE_TREE)
        self.rejects('unclassified runtime package delta: '+self.AUTHORED, release_qualifier.subject, later, self.frozen)
        self.dirty.add(self.release)
        self.rejects('dirty pinned v0.1.10 release candidate', release_qualifier.subject, self.release, self.frozen)
        self.dirty.clear()
        self.identities[self.frozen] = (authorities.PREVIOUS, authorities.PREVIOUS_TREE)
        self.rejects('wrong frozen', release_qualifier.subject, self.release, self.frozen)

    def test_successor_must_be_exactly_the_classified_delta(self):
        change = {self.AUTHORED: (sha('AUTHORED = 1\n'), sha('AUTHORED = 2\n'))}
        successors = self.classified(change)
        good = self.tree('good', '0.1.10', {self.AUTHORED: 'AUTHORED = 2\n'})
        self.accepts(authorities.check_successor, self.release, good, successors)
        for name, changes, message in (
                ('unclassified file', {self.AUTHORED: 'AUTHORED = 2\n',
                                       'src/ada_gnatdoc_enhancer/inventory.py': 'INVENTORY = 2\n'},
                 'delta: src/ada_gnatdoc_enhancer/inventory.py'),
                ('other content', {self.AUTHORED: 'AUTHORED = 3\n'}, 'delta: '+self.AUTHORED),
                ('change missing', {}, 'delta: '+self.AUTHORED),
                ('version line', {self.AUTHORED: 'AUTHORED = 2\n',
                                  self.INIT: '"""Enhancer."""\n__version__ = "0.1.11"\n'}, 'delta: '+self.INIT),
                ('added file', {self.AUTHORED: 'AUTHORED = 2\n', 'src/ada_gnatdoc_enhancer/extra.py': ''},
                 'inventory change'),
                ('removed file', {self.AUTHORED: 'AUTHORED = 2\n', 'src/ada_gnatdoc_enhancer/inventory.py': None},
                 'inventory change')):
            with self.subTest(name):
                self.rejects(message, authorities.check_successor, self.release,
                             self.tree(name.replace(' ', '-'), '0.1.10', changes), successors)
        # No classification: the successor check is as strict as the release candidate check.
        self.rejects('delta: '+self.AUTHORED, authorities.check_successor, self.release, good, ())

    def test_classifications_apply_in_order_to_the_release_candidate(self):
        first = {self.AUTHORED: (sha('AUTHORED = 1\n'), sha('AUTHORED = 2\n'))}
        second = {self.AUTHORED: (sha('AUTHORED = 2\n'), sha('AUTHORED = 3\n')),
                  'src/ada_gnatdoc_enhancer/extra.py': (None, sha('EXTRA = 1\n')),
                  'src/ada_gnatdoc_enhancer/inventory.py': (sha('INVENTORY = 1\n'), None)}
        later = self.tree('later', '0.1.10', {self.AUTHORED: 'AUTHORED = 3\n',
                                             'src/ada_gnatdoc_enhancer/extra.py': 'EXTRA = 1\n',
                                             'src/ada_gnatdoc_enhancer/inventory.py': None})
        self.accepts(authorities.check_successor, self.release, later, self.classified(first, second))
        self.rejects('classification CHANGE-0 does not apply', authorities.check_successor, self.release, later,
                     self.classified(second, first))
        for name, files, message in (
                ('outside runtime', {'README.md': (sha('not runtime\n'), sha('x'))}, 'outside the runtime tree'),
                ('no change', {self.AUTHORED: (sha('AUTHORED = 1\n'),) * 2}, 'malformed'),
                ('not a digest', {self.AUTHORED: (sha('AUTHORED = 1\n'), 'AUTHORED = 2')}, 'malformed')):
            with self.subTest(name):
                self.rejects(message, authorities.check_successor, self.release, later, self.classified(files))
        self.rejects('duplicate', authorities.check_successor, self.release, later,
                     (('SAME', first), ('SAME', second)))

    def test_successor_subject_binds_the_pinned_candidate_and_its_parity(self):
        successors = self.classified({self.AUTHORED: (sha('AUTHORED = 1\n'), sha('AUTHORED = 2\n'))})
        later = self.tree('later', '0.1.10', {self.AUTHORED: 'AUTHORED = 2\n'})
        with patch.object(authorities, 'SUCCESSORS', successors), \
                patch.object(release_qualifier, 'check_successor',
                             lambda r, c: authorities.check_successor(r, c, successors)):
            self.assertEqual(self.accepts(release_qualifier.subject, later, self.frozen, self.release)['mode'],
                             'successor')
            rogue = self.tree('rogue', '0.1.10', {self.AUTHORED: 'AUTHORED = 2\n',
                                                  'src/ada_gnatdoc_enhancer/inventory.py': 'INVENTORY = 2\n'})
            self.rejects('unclassified runtime package delta: src/ada_gnatdoc_enhancer/inventory.py',
                         release_qualifier.subject, rogue, self.frozen, self.release)
            # The release candidate given to a successor must itself be the pinned one, version-only.
            self.rejects('wrong pinned v0.1.10 release candidate', release_qualifier.subject, later, self.frozen, later)
            self.identities[later] = (authorities.RELEASE, authorities.RELEASE_TREE)
            self.rejects('unclassified runtime package delta', release_qualifier.subject, later, self.frozen, later)

    def test_engine_must_be_imported_from_the_qualified_repository(self):
        module = type(sys)('ada_gnatdoc_enhancer')
        with patch.dict(sys.modules, {'ada_gnatdoc_enhancer': module}):
            module.__file__ = str(self.release/'src/ada_gnatdoc_enhancer/__init__.py')
            authorities.check_engine(self.release)
            with self.assertRaisesRegex(ValueError, 'not imported from the qualified repository'):
                authorities.check_engine(self.frozen)

    def test_qualification_binds_engine_and_subject_before_rendering(self):
        workspace = self.root/'sites'

        def refuse(*args, **kwargs):
            raise ValueError('refused')

        def unreachable(*args, **kwargs):
            raise AssertionError('rendered before the subject was bound')

        for name in ('check_engine', 'subject'):
            # The gate asserts its own v0.1.10 version first; this tree's engine may be a later release.
            with self.subTest(name), patch.object(release_qualifier, name, refuse), \
                    patch('ada_gnatdoc_enhancer.__version__', authorities.CANDIDATE), \
                    patch.object(release_qualifier, 'check_engine' if name == 'subject' else 'subject',
                                 lambda *a, **k: {'mode': 'test'}), \
                    patch.object(release_qualifier, 'render', unreachable), \
                    patch.object(release_qualifier, 'profiles', unreachable), \
                    self.assertRaisesRegex(ValueError, 'refused'):
                release_qualifier.qualify(self.release, workspace, self.frozen, Path(sys.executable),
                                          release=self.release if name == 'subject' else None)
            self.assertFalse(workspace.exists())

    def test_historical_gate_refuses_any_other_engine_version_before_rendering(self):
        def unreachable(*args, **kwargs):
            raise AssertionError('reached past the version contract')

        for version in ('0.1.9', '0.1.11'):
            with self.subTest(version), patch('ada_gnatdoc_enhancer.__version__', version), \
                    patch.object(release_qualifier, 'check_engine', unreachable), \
                    patch.object(release_qualifier, 'render', unreachable), \
                    self.assertRaisesRegex(ValueError, 'wrong candidate version'):
                release_qualifier.qualify(self.release, self.root/'sites', self.frozen, Path(sys.executable))

    # GNATDOC-PUBLICATION-005-R2 (P3): runtime inputs that git does not list.

    def successor(self, name='candidate', changes=None):
        """A correctly classified successor and its classification."""
        successors = self.classified({self.AUTHORED: (sha('AUTHORED = 1\n'), sha('AUTHORED = 2\n'))})
        return self.tree(name, '0.1.10', {self.AUTHORED: 'AUTHORED = 2\n', **(changes or {})}), successors

    def test_untracked_or_ignored_runtime_inputs_are_rejected(self):
        tag = sys.implementation.cache_tag
        for label, files, message in (
                ('untracked python module', {'src/ada_gnatdoc_enhancer/extra.py': 'X = 1\n'},
                 'unexpected runtime input: src/ada_gnatdoc_enhancer/extra.py'),
                ('untracked runtime asset', {'src/ada_gnatdoc_enhancer/assets/extra.js': 'x\n'},
                 'unexpected runtime directory: src/ada_gnatdoc_enhancer/assets'),
                ('untracked asset beside a module', {'src/ada_gnatdoc_enhancer/gnatdoc-extra.css': 'x\n'},
                 'unexpected runtime input: src/ada_gnatdoc_enhancer/gnatdoc-extra.css'),
                ('untracked module outside the package', {'src/sitecustomize.py': 'X = 1\n'},
                 'unexpected runtime input: src/sitecustomize.py'),
                ('ignored module', {'src/ada_gnatdoc_enhancer/build/hidden.py': 'X = 1\n'},
                 'unexpected runtime directory: src/ada_gnatdoc_enhancer/build'),
                ('ignored package metadata', {'src/ada_gnatdoc_enhancer.egg-info/PKG-INFO': 'Name: x\n'},
                 'unexpected runtime directory: src/ada_gnatdoc_enhancer.egg-info'),
                ('ignored sourceless bytecode', {'src/ada_gnatdoc_enhancer/extra.pyc': ''},
                 'unexpected runtime input: src/ada_gnatdoc_enhancer/extra.pyc'),
                ('ignored cache of an untracked module', {f'src/ada_gnatdoc_enhancer/__pycache__/extra.{tag}.pyc': ''},
                 'unexpected runtime input'),
                ('ignored packaging configuration', {'setup.py': 'import setuptools\n'},
                 'unexpected packaging configuration: setup.py')):
            with self.subTest(label):
                candidate, successors = self.successor(label.replace(' ', '-'),
                                                       {'.gitignore': 'build/\n*.egg-info/\n*.pyc\nsetup.py\n'})
                self.accepts(authorities.check_successor, self.release, candidate, successors)
                for name, text in files.items():
                    (candidate/name).parent.mkdir(parents=True, exist_ok=True)
                    (candidate/name).write_text(text)
                if label.startswith('ignored'):
                    # Hidden from git status and git ls-files by an ignore rule.
                    self.assertEqual(subprocess.check_output(['git', '-C', str(candidate), 'status', '--porcelain',
                                                              '--untracked-files=all']), b'')
                self.assertEqual(subprocess.check_output(['git', '-C', str(candidate), 'ls-files', 'src']),
                                 subprocess.check_output(['git', '-C', str(self.release), 'ls-files', 'src']))
                self.rejects(message, authorities.check_successor, self.release, candidate, successors)

    def test_tracked_runtime_changes_are_rejected_committed_or_not(self):
        candidate, successors = self.successor()
        for label, change, message in (
                ('uncommitted modification', lambda: (candidate/self.AUTHORED).write_text('AUTHORED = 9\n'),
                 'uncommitted runtime modification: '+self.AUTHORED),
                ('uncommitted removal', lambda: (candidate/'src/ada_gnatdoc_enhancer/inventory.py').unlink(),
                 'committed runtime input missing: src/ada_gnatdoc_enhancer/inventory.py'),
                ('uncommitted project metadata', lambda: (candidate/'pyproject.toml').write_text('[project]\n'),
                 'uncommitted runtime modification: pyproject.toml')):
            with self.subTest(label):
                subprocess.run(['git', '-C', str(candidate), 'checkout', '-q', '--', '.'], check=True)
                self.accepts(authorities.check_successor, self.release, candidate, successors)
                change()
                self.rejects(message, authorities.check_successor, self.release, candidate, successors)
        # Committed additions, modifications and removals need their classification.
        for label, changes, message in (
                ('addition', {'src/ada_gnatdoc_enhancer/extra.py': 'X = 1\n'}, 'inventory change'),
                ('modification', {'src/ada_gnatdoc_enhancer/inventory.py': 'INVENTORY = 2\n'},
                 'delta: src/ada_gnatdoc_enhancer/inventory.py'),
                ('removal', {'src/ada_gnatdoc_enhancer/inventory.py': None}, 'inventory change'),
                ('addition outside the package', {'src/other/__init__.py': ''}, 'inventory change')):
            with self.subTest('committed ' + label):
                self.rejects(message, authorities.check_successor, self.release,
                             self.successor('committed-' + label.replace(' ', '-'), changes)[0], successors)

    def test_classification_hashes_must_be_exact(self):
        candidate, _ = self.successor()
        good = (sha('AUTHORED = 1\n'), sha('AUTHORED = 2\n'))
        self.accepts(authorities.check_successor, self.release, candidate, self.classified({self.AUTHORED: good}))
        for label, states, message in (
                ('wrong before', (sha('AUTHORED = 0\n'), good[1]), 'classification CHANGE-0 does not apply'),
                ('wrong after', (good[0], sha('AUTHORED = 3\n')), 'delta: '+self.AUTHORED),
                ('upper-case digest', (good[0], good[1].upper()), 'malformed'),
                ('short digest', (good[0], good[1][:63]), 'malformed'),
                ('added instead of changed', (None, good[1]), 'does not apply'),
                ('removed instead of changed', (good[0], None), 'inventory change')):
            with self.subTest(label):
                self.rejects(message, authorities.check_successor, self.release, candidate,
                             self.classified({self.AUTHORED: states}))

    def cache(self, root, module, optimize, text=None):
        """Write the cache the import system would write for `module` (compiled from `text` if given)."""
        source = root/module
        target = Path(importlib.util.cache_from_source(str(source), optimization=optimize or ''))
        compiled = source
        if text is not None:
            compiled = self.root/'other'/source.name
            compiled.parent.mkdir(parents=True, exist_ok=True)
            compiled.write_text(text)
        py_compile.compile(str(compiled), cfile=str(target), optimize=optimize, doraise=True)
        return target

    def test_generated_bytecode_is_accepted_only_when_it_is_its_source(self):
        module = 'src/ada_gnatdoc_enhancer/inventory.py'
        source = 'class Inventory:\n    def count(self):\n        assert self\n        return 1\n'
        candidate = self.tree('bytecode', '0.1.10', {self.AUTHORED: 'AUTHORED = 2\n', module: source})
        successors = self.classified({self.AUTHORED: (sha('AUTHORED = 1\n'), sha('AUTHORED = 2\n')),
                                      module: (sha('INVENTORY = 1\n'), sha(source))})
        for optimize in (0, 1, 2):
            self.cache(candidate, module, optimize)
        # A cache of another interpreter is never read by this one.
        (candidate/'src/ada_gnatdoc_enhancer/__pycache__/inventory.cpython-30.pyc').write_bytes(b'not read')
        summary = self.accepts(authorities.check_inputs, candidate)
        self.assertEqual((summary['bytecode_verified'], summary['bytecode_other_interpreters']), (3, {'cpython-30': 1}))
        self.accepts(authorities.check_successor, self.release, candidate, successors)
        for label, text in (('other code', source.replace('return 1', 'return 2')),
                            ('other qualified name', source.replace('class Inventory', 'class Other')),
                            ('other optimization level', None)):
            for optimize in (0, 1):
                with self.subTest(label, optimize=optimize):
                    target = self.cache(candidate, module, optimize, text)
                    if text is None:
                        # The -O cache holds the unoptimized code, or the reverse.
                        target.write_bytes(self.cache(candidate, module, 1 - optimize).read_bytes())
                    self.rejects('does not match its source', authorities.check_successor, self.release, candidate,
                                 successors)
                    self.cache(candidate, module, optimize)
                    self.accepts(authorities.check_successor, self.release, candidate, successors)
        target = Path(importlib.util.cache_from_source(str(candidate/module), optimization=''))
        for label, data, message in (('truncated', target.read_bytes()[:20], 'unreadable runtime bytecode'),
                                     ('wrong magic', b'\0\0\0\0' + target.read_bytes()[4:], 'not of this interpreter')):
            with self.subTest(label):
                target.write_bytes(data)
                self.rejects(message, authorities.check_successor, self.release, candidate, successors)
        self.cache(candidate, module, 0)
        (target.parent/'nested').mkdir()
        self.rejects('unexpected runtime directory', authorities.check_successor, self.release, candidate, successors)
        (target.parent/'nested').rmdir()
        self.accepts(authorities.check_successor, self.release, candidate, successors)

    def test_imported_bytecode_of_the_real_engine_is_accepted(self):
        # The caches that importing this repository's engine writes, as qualification does.
        root = Path(__file__).resolve().parents[1]
        copy = self.root/'engine'
        # The source archive and sdist ship the package but no checkout metadata.
        # Copy only the engine, not caches or an editable install's sibling egg-info.
        package = Path('src/ada_gnatdoc_enhancer')
        shutil.copytree(root/package, copy/package, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        shutil.copyfile(root/'pyproject.toml', copy/'pyproject.toml')
        names = [p for p in copy.rglob('*') if p.is_file()]
        subprocess.run(['git', 'init', '-q', str(copy)], check=True)
        subprocess.run(['git', '-C', str(copy), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(copy), '-c', 'user.name=test', '-c', 'user.email=test@example.com',
                        '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', 'engine'], check=True)
        modules = sum(p.suffix == '.py' for p in names)
        for flags in ([], ['-O'], ['-OO']):
            subprocess.run([sys.executable, *flags, '-c', 'import pkgutil, importlib, importlib.util, '
                            'ada_gnatdoc_enhancer as a\n'
                            'for m in pkgutil.walk_packages(a.__path__, a.__name__ + "."):\n'
                            '    if m.name.endswith("__main__"): importlib.util.find_spec(m.name).loader.get_code(m.name)\n'
                            '    else: importlib.import_module(m.name)'],
                           cwd=self.root, check=True, stdout=subprocess.DEVNULL,
                           env={**{k: v for k, v in os.environ.items() if not k.startswith('PYTHON')},
                                'PYTHONPATH': str(copy/'src'), 'PYTHONNOUSERSITE': '1'})
        summary = authorities.check_inputs(copy)
        self.assertEqual(summary, {'committed': len(names), 'bytecode_verified': 3 * modules,
                                   'bytecode_other_interpreters': {}})

    def test_symlinked_runtime_inputs_are_rejected(self):
        candidate, successors = self.successor()
        (candidate/'src/ada_gnatdoc_enhancer/linked.py').symlink_to(candidate/self.AUTHORED)
        self.rejects('symlink runtime input', authorities.check_successor, self.release, candidate, successors)

    def test_the_historical_subject_has_no_hidden_runtime_input(self):
        self.assertEqual(self.accepts(release_qualifier.subject, self.release, self.frozen)['mode'],
                         'release-candidate')
        hidden = self.release/'src/ada_gnatdoc_enhancer.egg-info/top_level.txt'
        hidden.parent.mkdir()
        hidden.write_text('ada_gnatdoc_enhancer\n')
        # The simulated git status reports the release clean, as an ignore rule would.
        self.rejects('unexpected runtime directory', release_qualifier.subject, self.release, self.frozen)
        candidate, successors = self.successor()
        with patch.object(release_qualifier, 'check_successor',
                          lambda r, c: authorities.check_successor(r, c, successors)):
            self.rejects('unexpected runtime directory', release_qualifier.subject, candidate, self.frozen,
                         self.release)

    def test_classification_ends_at_the_next_release_epoch(self):
        # A post-v0.1.11 edit may supersede a historical digest, but must start with it.
        # Check unchanged paths against the shipped tree, without requiring Git history in the sdist.
        root = Path(__file__).resolve().parents[1]
        final = {}
        next_epoch = {}
        for _, files in development.SUCCESSORS + next_development.SUCCESSORS:
            for name, (before, _) in files.items():
                next_epoch.setdefault(name, before)
        for _, files in authorities.SUCCESSORS:
            final.update({name: after for name, (_, after) in files.items()})
        self.assertTrue(final)
        for name, after in sorted(final.items()):
            with self.subTest(name):
                path = root/name
                actual = next_epoch[name] if name in next_epoch else (
                    hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None)
                self.assertEqual(actual, after)
        self.assertNotIn(self.INIT, final)
        self.assertNotIn('pyproject.toml', final)


if __name__ == '__main__':
    unittest.main()

