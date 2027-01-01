"""Independent compiled GNATdoc 26 fixtures and publication rejection controls."""
from dataclasses import replace
from html.parser import HTMLParser
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.destinations import source_destinations
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.profiles import reconcile
from ada_gnatdoc_enhancer.qualification import hashes, identities, preserve_native
from ada_gnatdoc_enhancer.util import digest, sorted_json


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/nested-package-fixtures'
PIN_SCRIPT = ROOT / 'scripts/pin_source_view.py'
CONFIG = '''schema_version = 1
project = "Probe"
[gnatdoc]
version = "26.0.0"
[sources]
directories = ["src"]
comment_style = "trailing"
language_mode = "gnat2022"
[search]
schema_version = 1
mode = "documentation"
'''


class Inventory(HTMLParser):
    """Independent native inventory: preserve observed pages, sections and snippets."""
    def __init__(self, path):
        super().__init__()
        self.heading = ''
        self.sections = {}
        self.current = None
        self.tag = None
        self.feed(path.read_text())
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ('h1', 'h4', 'code'):
            self.tag = tag
        if tag == 'h4' and 'id' in dict(attrs):
            self.current = dict(attrs)['id']
            self.sections[self.current] = ['', '']

    def handle_endtag(self, tag):
        if tag == self.tag:
            self.tag = None

    def handle_data(self, data):
        if self.tag == 'h1':
            self.heading += data
        if self.current is not None and self.tag in ('h4', 'code'):
            self.sections[self.current][self.tag == 'code'] += data


def observed(site):
    records = {}
    for path in sorted((site / 'api').glob('*.html')):
        if path.name == 'index.html':
            continue
        native = Inventory(path)
        if native.heading in records:
            raise ValueError('duplicate independently observed heading')
        records[native.heading] = path, native.sections
    return records


class ImportedCProfile(unittest.TestCase):
    def test_exact_ffi_projection_only(self):
        spec = 'function Read (Size : UInt; Data : access constant Item) return Int'
        aspects = ' with Import, Convention => C, External_Name => "clRead";'
        result = reconcile(spec + aspects, spec)
        self.assertIsNotNone(result)
        self.assertEqual(result.rule, 'c-import-aspect-profile')
        self.assertIn('"clRead"', result.omitted_source_tokens)
        for rendered in (spec.replace('constant ', ''), spec.replace('return Int', 'return UInt'),
                         spec.replace('Size : UInt; ', '')):
            with self.subTest(rendered=rendered):
                self.assertIsNone(reconcile(spec + aspects, rendered))
        for suffix in (aspects.replace('=> C', '=> Ada'), aspects.replace('External_Name', 'Link_Name'),
                       aspects.replace('"clRead"', 'Get_Name'), aspects.replace('Import,', 'Export,')):
            with self.subTest(suffix=suffix):
                self.assertIsNone(reconcile(spec + suffix, spec))


def compile_fixture(root, case, generate='public'):
    root.mkdir()
    shutil.copytree(FIXTURES / case / 'src', root / 'src')
    shutil.copyfile(FIXTURES / 'probe.gpr', root / 'probe.gpr')
    (root / 'project.toml').write_text(CONFIG)
    (root / 'obj').mkdir()
    site = root / 'pristine'
    commands = [['gprbuild', '-P', str(root / 'probe.gpr'), '-c'],
                ['gnatdoc', '-P', str(root / 'probe.gpr'), '--generate=' + generate,
                 '--style=trailing', '--backend=html', '--output-dir', str(site / 'api')]]
    for cmd in commands:
        result = subprocess.run(cmd, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode or 'internal error' in result.stdout:
            raise RuntimeError(f'{cmd[0]}: {result.stdout}')
    return site


@unittest.skipUnless(shutil.which('gnatdoc') and shutil.which('gprbuild'), 'requires GNATdoc 26 and gprbuild')
class NestedPackages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        version = subprocess.run(['gnatdoc', '--version'], capture_output=True, text=True)
        if 'GNATdoc 26.0.0' not in version.stdout + version.stderr:
            raise unittest.SkipTest('requires GNATdoc 26.0.0')
        work = tempfile.TemporaryDirectory(prefix='nested-packages-')
        cls.addClassCleanup(work.cleanup)
        cls.root = Path(work.name)
        cls.fixtures = {case: compile_fixture(cls.root / case, case) for case in
                        ('minimal', 'siblings', 'unsupported', 'ordinary', 'flat')}
        cls.fixtures['private'] = compile_fixture(cls.root / 'private', 'private', 'private')

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def setup_case(self, case):
        root = self.work / case
        shutil.copytree(self.fixtures[case].parent, root)
        return root, root / 'pristine', load(root, 'project.toml')

    def reject(self, root, site, config, diagnostic):
        before = hashes(site)
        with self.assertRaisesRegex(EnhancementError, diagnostic):
            snapshot(config, site)
        with self.assertRaisesRegex(EnhancementError, diagnostic):
            enhance(config, site)
        self.assertEqual(hashes(site), before)
        pin = root / 'refused.json'
        result = subprocess.run([sys.executable, '-B', *(['-O'] if sys.flags.optimize else []), str(PIN_SCRIPT),
                                 '--source-root', str(root), '--config', 'project.toml', '--site', str(site),
                                 '--schema-version', '2', '--output', str(pin)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, diagnostic)
        self.assertFalse(pin.exists())
        self.assertEqual(hashes(site), before)

    def test_minimal_and_flat(self):
        for case, names in (('minimal', {'Probe', 'Probe.Nested'}), ('flat', {'Probe'})):
            with self.subTest(case=case):
                root, site, config = self.setup_case(case)
                inventory = observed(site)
                self.assertEqual(set(inventory), names)
                before = hashes(site)
                enhance(config, site, dry_run=True)
                self.assertEqual(hashes(site), before)
                enhance(config, site)
                self.assertEqual(verify(config, site)['mode'], 'verified')
                self.assertEqual({p: s for p, (_, s) in observed(site).items()},
                                 {p: s for p, (_, s) in inventory.items()})

    def test_sibling_anchors_formals_source_order_and_profiles(self):
        root, site, config = self.setup_case('siblings')
        native = snapshot(config, site)
        destinations = source_destinations(config, native)
        self.assertEqual(set(destinations), {'probe', 'probe.left', 'probe.right'})
        left, right = destinations['probe.left'], destinations['probe.right']
        self.assertEqual([d.declaration.name for d in left], ['Element', 'Result', 'Failed', 'Choose', 'Choose'])
        self.assertEqual([d.declaration.name for d in right], ['Element', 'Items', 'Result', 'Values', 'Failed'])
        self.assertEqual([d.declaration.source_line for d in left], [5, 7, 8, 9, 10])
        self.assertEqual([(d.ordinal, d.total) for d in left[-2:]], [(1, 2), (2, 2)])
        self.assertNotEqual(left[2].href, right[4].href)
        self.assertEqual(left[2].section.code, right[4].section.code)

    def test_source_view_both_schemas_search_and_operations(self):
        root, pristine, config = self.setup_case('siblings')
        incoming = observed(pristine)
        before = hashes(pristine)
        (root/'categories.json').write_text(sorted_json({'version': 1, 'packages': [
            {'package': 'Probe', 'categories': [{'id': 'root', 'title': 'Root Types',
                                                'declarations': ['Status', 'After']}]},
            {'package': 'Probe.Left', 'categories': [{'id': 'left', 'title': 'Left Operations',
                                                     'declarations': ['Choose', 'Failed', 'Element', 'Result']}]},
            {'package': 'Probe.Right', 'categories': [{'id': 'right', 'title': 'Right Operations',
                                                      'declarations': ['Failed', 'Element', 'Items', 'Result', 'Values']}]}]}))
        module_spec = importlib.util.spec_from_file_location('pin_source_view', PIN_SCRIPT)
        pinning = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(pinning)
        for schema in (1, 2):
            with self.subTest(schema=schema):
                mode = 'public-specifications' + ('-and-bodies' if schema == 2 else '')
                pin = root / f'pin{schema}.json'
                pinning.pin(root, 'project.toml', pristine, pin, schema)
                self.assertEqual(set(json.loads(pin.read_bytes())['sources']), {'src/probe.ads'})
                opts = dict(schema_version=schema, mode=mode, native_manifest=pin.name,
                            native_manifest_sha256=digest(pin.read_bytes()))
                config = replace(config, source_view=opts, navigation='operations', category_file='categories.json')
                site = root / f'published{schema}'
                shutil.copytree(pristine, site)
                stats = enhance(config, site)
                self.assertEqual((stats['source_pages'], stats['source_links']), (1, 15))
                verify(config, site)
                first = hashes(site)
                enhance(config, site)
                self.assertEqual(hashes(site), first)
                manifest = json.loads((site/'api/presentation.json').read_bytes())['source_view']
                spec, = manifest['files']
                self.assertEqual(spec['package'], 'Probe')
                self.assertEqual([p['package'] for p in spec['nested_packages']], ['Probe.Left', 'Probe.Right'])
                for nested in spec['nested_packages']:
                    page, sections = incoming[nested['package']]
                    enhanced = (site/'api'/page.name).read_text()
                    self.assertIn('data-type="probe.status"', enhanced)
                    self.assertIn('data-type="' + nested['package'].lower() + '.element"', enhanced)
                    for entry in nested['declarations']:
                        self.assertIn(f'source/src/probe.ads.html#L{entry["line"]}', enhanced)
                        if entry['anchor']:
                            self.assertIn(entry['anchor'], sections)
                        self.assertNotIn('body_line', entry)
                self.assertEqual({p: s for p, (_, s) in observed(site).items()},
                                 {p: s for p, (_, s) in incoming.items()})
                # Nested pages carry source links too; removing exactly those restores the native content.
                native = identities(pristine)
                self.assertEqual(preserve_native(native, site, config=config, pristine=pristine)['status'],
                                 'preserved')
                nested_page = site/'api'/incoming['Probe.Left'][0].name
                published = nested_page.read_text()
                self.assertEqual(published.count('<h2>Description</h2>'), 1)
                nested_page.write_text(published.replace('<h2>Description</h2>', '<h2>Description</h2>Forged'))
                with self.assertRaisesRegex(ValueError, 'native visible content changed'):
                    preserve_native(native, site, config=config, pristine=pristine)
                nested_page.write_text(published)
                index = json.loads((site/'api/gnatdoc-search-index.json').read_bytes())['records']
                by_name = {r['name']: r['href'] for r in index}
                for p in ('Probe.Left', 'Probe.Right'):
                    for n in ('Result', 'Failed'):
                        self.assertTrue(by_name[p + '.' + n].startswith(incoming[p][0].name + '#'))
                self.assertFalse(any('Secret' in n or 'Hidden' in n for n in by_name))
                self.assertIn('data-type="probe.right.items"', (site/'api'/incoming['Probe.Right'][0].name).read_text())
        self.assertEqual(hashes(pristine), before)

    def test_unsupported_formal_and_ordinary_scope(self):
        for case, error in [('unsupported', 'unsupported generic formal'),
                            ('ordinary', 'unrecognized or duplicated native package: Probe.Nested')]:
            with self.subTest(case=case):
                self.reject(*self.setup_case(case), error)

    def test_private_scope_cannot_supply_owners(self):
        root, site, config = self.setup_case('private')
        hidden = sorted(p for p in observed(site) if p.endswith('.Hidden'))
        self.assertTrue(hidden)
        self.reject(root, site, config, r'unrecognized or duplicated native package: Probe(?:\.Left)?\.Hidden')

    def test_missing_duplicate_and_substituted_package_page(self):
        root, site, config = self.setup_case('siblings')
        left = observed(site)['Probe.Left'][0]
        original = left.read_bytes()
        left.unlink()
        self.reject(root, site, config, 'source/native package mismatch')
        left.write_bytes(original)
        duplicate = left.with_name('f' * 64 + '.html')
        duplicate.write_bytes(original)
        self.reject(root, site, config, 'unrecognized or duplicated native package: Probe.Left')
        left.unlink()
        self.reject(root, site, config, 'native package destination differs from source owner: Probe.Left')

    def test_swapped_sibling_anchors_with_identical_signatures(self):
        root, site, config = self.setup_case('siblings')
        data = observed(site)
        left, right = [next(a for a, (name, _) in data[owner][1].items() if name == 'Failed')
                       for owner in ('Probe.Left', 'Probe.Right')]
        for owner, old, new in [('Probe.Left', left, right), ('Probe.Right', right, left)]:
            page = data[owner][0]
            page.write_text(page.read_text().replace(old, new))
        self.reject(root, site, config, 'native nested declaration destination mismatch: Probe.')

    def test_wrong_index_ownership(self):
        root, site, config = self.setup_case('siblings')
        data = observed(site)
        left, right = [data[p][0].name for p in ('Probe.Left', 'Probe.Right')]
        index = site/'api/index.html'
        index.write_text(index.read_text().replace(left, 'TEMPORARY').replace(right, left).replace('TEMPORARY', right))
        self.reject(root, site, config, 'native navigation package destinations mismatch')

    def test_forged_scope_and_malformed_boundary(self):
        root, site, config = self.setup_case('minimal')
        spec = root/'src/probe.ads'
        original = spec.read_text()
        spec.write_text(original.replace('   generic', 'private\n   generic'))
        self.reject(root, site, config, 'unrecognized or duplicated native package: Probe.Nested')
        spec.write_text(original.replace('end Nested;', 'end Elsewhere;'))
        self.reject(root, site, config, 'cannot establish public nested declaration boundaries')

    @unittest.skipUnless(os.environ.get('GNATDOC_RELEASE_0110_PYTHON'), 'requires isolated official v0.1.10 wheel')
    def test_released_nested_failure_and_flat_success(self):
        python = os.environ['GNATDOC_RELEASE_0110_PYTHON']
        for case, rc in [('minimal', 2), ('siblings', 2), ('flat', 0)]:
            with self.subTest(case=case):
                root, site, _ = self.setup_case(case)
                env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME')}
                cmd = [python, '-I', '-m', 'ada_gnatdoc_enhancer', 'enhance', '--dry-run', '--source-root',
                       str(root), '--config', 'project.toml', '--site', str(site)]
                before = hashes(site)
                result = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, rc, result.stderr)
                if rc:
                    self.assertRegex(result.stderr, r'unrecognized or duplicated native package: Probe\.')
                self.assertEqual(hashes(site), before)