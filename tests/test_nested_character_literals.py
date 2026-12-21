"""GNATDOC-PUBLICATION-006-R1: nested generic packages with qualified character literals.

PUBLICATION-005 (qualified literals, fail-closed inventory) and PUBLICATION-006
(public nested generic package ownership) exercised together on one compiled
fixture. `nested-package-fixtures/combined/pristine` is GNATdoc 26.0.0 output
for `combined/src`, committed unchanged; GNAT 14.2.0 accepts every unit with
-gnat2022 and -gnat2012. Only the live regeneration check needs the tools.

Successful cases keep exact source identities, anchors, search entries and
navigation. Rejected cases keep the native input bytes and leave neither a
pin nor a publication record.
"""
from __future__ import annotations

from dataclasses import replace
import importlib.util
import json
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
from ada_gnatdoc_enhancer.inventory import _one, packages
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nested_packages import CONFIG, compile_fixture, observed  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/nested-package-fixtures/combined'
PIN_SCRIPT = ROOT / 'scripts/pin_source_view.py'
FAILURE = 'unsupported or unbalanced Ada declaration scope'
# Source identity of every published declaration: owner -> (name, defining line).
EXPECTED = {
    'defaults': [('Put', 3), ('Get', 6)],
    'probe': [('Status', 2), ('Last', 25)],
    'probe.left': [('Element', 5), ('Open', 7), ('Close', 8), ('Result', 9), ('Failed', 10)],
    'probe.right': [('Element', 14), ('Quote', 16), ('Result', 17), ('Failed', 18)],
    'probe.empty': [],
    'shell': [],
    'shell.inner': [],
}
# The defining `package <Name> is` line of each nested generic (not its `generic` line).
PACKAGE_LINES = {'Probe.Left': 6, 'Probe.Right': 15, 'Probe.Empty': 22, 'Shell.Inner': 3}
BROKEN = {'defaults.ads': ("(Value : Character := Character'('A'));", "(Value : Character := Character'('A');")}


def pin_module():
    spec = importlib.util.spec_from_file_location('pin_source_view', PIN_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='nested-literals-')
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def case(self, label='case', edit_source=None):
        root = self.work / label
        shutil.copytree(FIXTURE / 'src', root / 'src')
        shutil.copytree(FIXTURE / 'pristine', root / 'pristine')
        (root / 'project.toml').write_text(CONFIG)
        for name, (old, new) in (edit_source or {}).items():
            path = root / 'src' / name
            text = path.read_text()
            self.assertEqual(text.count(old), 1, old)
            path.write_text(text.replace(old, new))
        return root, root / 'pristine', load(root, 'project.toml')

    def page(self, site, heading):
        return observed(site)[heading][0]

    def reject(self, root, site, config, diagnostic):
        """No snapshot, enhancement or pin; the native input stays byte-identical."""
        before = hashes(site)
        with self.assertRaisesRegex(EnhancementError, diagnostic):
            snapshot(config, site)
        with self.assertRaisesRegex(EnhancementError, diagnostic):
            enhance(config, site)
        self.assertEqual(hashes(site), before)
        self.assertFalse((site / 'api/presentation.json').exists())
        pin = root / 'refused.json'
        result = subprocess.run([sys.executable, '-B', *(['-O'] if sys.flags.optimize else []), str(PIN_SCRIPT),
                                 '--source-root', str(root), '--config', 'project.toml', '--site', str(site),
                                 '--schema-version', '2', '--output', str(pin)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertRegex(result.stderr, diagnostic)
        self.assertFalse(pin.exists())
        self.assertEqual(hashes(site), before)

    def pinned(self, label, schema=2):
        root, pristine, config = self.case(label)
        pin = root / f'pin{schema}.json'
        pin_module().pin(root, 'project.toml', pristine, pin, schema)
        mode = 'public-specifications' + ('-and-bodies' if schema == 2 else '')
        opts = dict(schema_version=schema, mode=mode, native_manifest=pin.name,
                    native_manifest_sha256=digest(pin.read_bytes()))
        return root, pristine, pin, replace(config, source_view=opts)

    def refused(self, site, config, diagnostic):
        before = hashes(site)
        with self.assertRaisesRegex(EnhancementError, diagnostic):
            enhance(config, site)
        self.assertEqual(hashes(site), before)
        self.assertFalse((site / 'api/presentation.json').exists())


class Accepted(Base):
    def test_inventory_owners_and_qualified_literals(self):
        root, site, config = self.case()
        source = packages(config)
        self.assertEqual(set(source), set(EXPECTED))
        for key, expected in EXPECTED.items():
            with self.subTest(key):
                self.assertIsNone(source[key].inventory_error)
                self.assertEqual([(d.name, d.source_line) for d in source[key].declarations], expected)
        for name, line in PACKAGE_LINES.items():
            key = name.lower()
            self.assertEqual(source[key].package_line, line)
            self.assertEqual(source[key].path, source[key.rpartition('.')[0]].path)
        left = {d.name: d.signature for d in source['probe.left'].declarations}
        right = {d.name: d.signature for d in source['probe.right'].declarations}
        self.assertIn("Character'('(')", left['Open'])
        self.assertIn("Character'(')')", left['Close'])
        self.assertIn("Character'(''')", right['Quote'])

    def test_destinations_anchors_and_distinct_siblings(self):
        root, site, config = self.case()
        native = snapshot(config, site)
        destinations = source_destinations(config, native)
        incoming = observed(site)
        self.assertEqual(set(destinations), set(EXPECTED))
        for key, expected in EXPECTED.items():
            with self.subTest(key):
                found = destinations[key]
                self.assertEqual([(d.declaration.name, d.declaration.source_line) for d in found], expected)
                page, sections = incoming[native.pages[key].package]
                for d in found:
                    self.assertEqual(d.href.split('#')[0], page.name)
                    self.assertEqual(sections[d.section.anchor][0], d.declaration.name)
        left = {d.declaration.name: d for d in destinations['probe.left']}
        right = {d.declaration.name: d for d in destinations['probe.right']}
        for name in ('Failed', 'Result', 'Element'):
            self.assertNotEqual(left[name].href, right[name].href)
        self.assertEqual(left['Failed'].section.code, right['Failed'].section.code)
        for key in ('probe.left', 'probe.right', 'probe.empty', 'shell.inner'):
            self.assertEqual(native.pages[key].path.name, digest(key.encode()) + '.html')

    def test_correctly_inventoried_empty_enclosing_and_nested_packages(self):
        root, site, config = self.case()
        shell = _one(root / 'src/shell.ads', 'gnat2022', scopes=[])
        self.assertEqual((shell.declarations, shell.inventory_error), ([], None))
        native = snapshot(config, site)
        for key in ('shell', 'shell.inner', 'probe.empty'):
            self.assertEqual(native.pages[key].sections, [])
        published = root / 'published'
        shutil.copytree(site, published)
        enhance(config, published)
        self.assertEqual(verify(config, published)['mode'], 'verified')


    def test_publication_both_schemas_search_and_navigation(self):
        pristine_hashes = hashes(FIXTURE / 'pristine')
        for schema in (1, 2):
            with self.subTest(schema=schema):
                root, pristine, pin, config = self.pinned(f'schema{schema}', schema)
                incoming = observed(pristine)
                self.assertEqual(set(json.loads(pin.read_bytes())['sources']),
                                 {'src/defaults.ads', 'src/probe.ads', 'src/shell.ads'})
                site = root / 'published'
                shutil.copytree(pristine, site)
                stats = enhance(config, site)
                # One shared specification per library unit; no fabricated nested specification pages.
                self.assertEqual(stats['source_pages'], 3)
                verify(config, site)
                first = hashes(site)
                enhance(config, site)
                self.assertEqual(hashes(site), first)
                self.assertEqual({p: s for p, (_, s) in observed(site).items()},
                                 {p: s for p, (_, s) in incoming.items()})
                self.assertEqual(sorted(p.name for p in (site / 'api/source/src').iterdir()
                                        if p.name.endswith('.ads.html')),
                                 ['defaults.ads.html', 'probe.ads.html', 'shell.ads.html'])
                manifest = json.loads((site / 'api/presentation.json').read_bytes())['source_view']
                units = {f['package']: f for f in manifest['files']}
                self.assertEqual(set(units), {'Defaults', 'Probe', 'Shell'})
                self.assertEqual([p['package'] for p in units['Probe']['nested_packages']],
                                 ['Probe.Left', 'Probe.Right', 'Probe.Empty'])
                self.assertEqual([p['package'] for p in units['Shell']['nested_packages']], ['Shell.Inner'])
                for unit in units.values():
                    for nested in unit.get('nested_packages', []):
                        page, sections = incoming[nested['package']]
                        package_entry, *declarations = nested['declarations']
                        self.assertEqual((package_entry['kind'], package_entry['line']),
                                         ('package', PACKAGE_LINES[nested['package']]))
                        self.assertEqual([(e['name'].rpartition('.')[2], e['line']) for e in declarations],
                                         EXPECTED[nested['package'].lower()])
                        enhanced = (site / 'api' / page.name).read_text()
                        for entry in declarations:
                            self.assertIn(entry['anchor'], sections)
                            self.assertIn(f'source/src/probe.ads.html#L{entry["line"]}' if unit['package'] == 'Probe'
                                          else f'source/src/shell.ads.html#L{entry["line"]}', enhanced)
                            self.assertNotIn('body_line', entry)
                            if schema == 2 and entry['kind'] in ('function', 'procedure'):
                                self.assertEqual(entry['body_omission'],
                                                 'nested-generic-implementation-not-supported')
                probe_source = (site / 'api/source/src/probe.ads.html').read_text()
                for name in ('Probe.Left', 'Probe.Right', 'Probe.Empty'):
                    self.assertIn(incoming[name][0].name, probe_source)
                    self.assertIn(f'#L{PACKAGE_LINES[name]}', probe_source)
                records = json.loads((site / 'api/gnatdoc-search-index.json').read_bytes())['records']
                expected = ['Defaults', 'Probe', 'Shell', *PACKAGE_LINES]
                for owner in ('Defaults', 'Probe', 'Probe.Left', 'Probe.Right'):
                    expected += [f'{owner}.{name}' for name, _ in EXPECTED[owner.lower()]]
                self.assertEqual(sorted(r['name'] for r in records), sorted(expected))
                by_name = {r['name']: r['href'] for r in records}
                for owner in ('Probe.Left', 'Probe.Right'):
                    for name in ('Failed', 'Result'):
                        self.assertTrue(by_name[f'{owner}.{name}'].startswith(incoming[owner][0].name + '#'))
                if schema == 2:
                    self.assertEqual({b['source'] for b in manifest['bodies']}, {'src/defaults.adb'})
                self.assertEqual(hashes(pristine), pristine_hashes)



class FailedInventory(Base):
    """PUBLICATION-005 fail-closed inventory, beside source-owned nested owners."""

    def edit_defaults(self, site, edit):
        page = self.page(site, 'Defaults')
        text = page.read_text()
        page.write_bytes(edit(text, text[:text.index('<h2>Entities</h2>')]).encode())

    def test_with_nonempty_native_sections(self):
        root, site, config = self.case('sections', BROKEN)
        self.assertEqual(_one(root / 'src/defaults.ads', 'gnat2022', scopes=[]).inventory_error, FAILURE)
        self.reject(root, site, config, 'public declarations documented by GNATdoc are missing from the source '
                    r'inventory: Defaults: Get, Put \(declaration boundaries not established: ' + re.escape(FAILURE))

    def test_with_empty_entity_list(self):
        root, site, config = self.case('empty-list', BROKEN)
        self.edit_defaults(site, lambda text, head: head + '<h2>Entities</h2><h2>Description</h2>')
        self.reject(root, site, config, 'declaration boundaries not established: Defaults: ' + re.escape(FAILURE))

    def test_without_entity_list(self):
        root, site, config = self.case('no-list', BROKEN)
        self.edit_defaults(site, lambda text, head: head + '<h2>Description</h2>')
        self.reject(root, site, config, 'declaration boundaries not established: Defaults: ' + re.escape(FAILURE))

    def test_inside_a_nested_owner(self):
        # Once nested ownership is claimed, a broken literal profile is never a silently empty owner.
        root, site, config = self.case('nested-broken', {'probe.ads': (
            "procedure Close (Value : Character := Character'(')')) is null;",
            "procedure Close (Value : Character := Character'(')') is null;")})
        self.reject(root, site, config, 'cannot establish public nested declaration boundaries in Probe')


class Ownership(Base):
    """PUBLICATION-006 ownership controls on the combined fixture."""

    def test_unsupported_nested_ownership(self):
        root, site, config = self.case('unsupported', {'probe.ads': (
            "      type Element is private;\n   package Right is",
            "      Seed : Integer;\n   package Right is")})
        self.reject(root, site, config, 'unsupported native nested package Probe.Right: unsupported generic formal')

    def test_swapped_sibling_anchors(self):
        root, site, config = self.case('swapped')
        data = observed(site)
        left, right = [next(a for a, (name, _) in data[owner][1].items() if name == 'Failed')
                       for owner in ('Probe.Left', 'Probe.Right')]
        for owner, old, new in (('Probe.Left', left, right), ('Probe.Right', right, left)):
            page = data[owner][0]
            page.write_text(page.read_text().replace(old, new))
        self.reject(root, site, config, r'native nested declaration destination mismatch: Probe\.')

    def test_missing_duplicated_and_misassigned_nested_pages(self):
        root, site, config = self.case('pages')
        left = self.page(site, 'Probe.Left')
        right = self.page(site, 'Probe.Right')
        original = left.read_bytes()
        left.unlink()
        self.reject(root, site, config, 'source/native package mismatch')
        left.write_bytes(original)
        duplicate = left.with_name('f' * 64 + '.html')
        duplicate.write_bytes(original)
        self.reject(root, site, config, 'unrecognized or duplicated native package: Probe.Left')
        left.unlink()
        self.reject(root, site, config, 'native package destination differs from source owner: Probe.Left')
        duplicate.rename(left)
        left_bytes, right_bytes = left.read_bytes(), right.read_bytes()
        left.write_bytes(right_bytes)
        right.write_bytes(left_bytes)
        self.reject(root, site, config, r'native package destination differs from source owner: Probe\.')

    def test_wrong_index_ownership(self):
        root, site, config = self.case('index')
        data = observed(site)
        left, right = data['Probe.Left'][0].name, data['Probe.Right'][0].name
        index = site / 'api/index.html'
        index.write_text(index.read_text().replace(left, 'TEMPORARY').replace(right, left).replace('TEMPORARY', right))
        self.reject(root, site, config, 'native navigation package destinations mismatch')



class SharedSpecification(Base):
    """The one shared specification is pinned and linked exactly."""

    def test_incorrect_specification_pin(self):
        root, site, pin, config = self.pinned('pin')
        data = json.loads(pin.read_bytes())
        data['sources']['src/probe.ads']['sha256'] = '0' * 64
        forged = (json.dumps(data, indent=2, sort_keys=True) + '\n').encode()
        pin.write_bytes(forged)
        # The stale configured digest, then a digest re-pinned to the forged evidence.
        self.refused(site, config, 'hash|mismatch')
        self.refused(site, replace(config, source_view={**config.source_view,
                                                        'native_manifest_sha256': digest(forged)}),
                     'differ|mismatch|hash')

    def test_specification_changed_after_pin(self):
        root, site, pin, config = self.pinned('changed')
        spec = root / 'src/probe.ads'
        spec.write_text(spec.read_text().replace('   end Left;', '   end Left;\n', 1))
        self.refused(site, config, 'differ|changed|mismatch|unmatched')

    def test_incorrect_source_destination(self):
        root, pristine, pin, config = self.pinned('destination')
        site = root / 'published'
        shutil.copytree(pristine, site)
        enhance(config, site)
        verify(config, site)
        page = self.page(site, 'Probe.Right')
        text = page.read_text()
        good = 'source/src/probe.ads.html#L18'
        self.assertIn(good, text)
        page.write_text(text.replace(good, 'source/src/probe.ads.html#L10', 1))
        with self.assertRaises(EnhancementError):
            verify(config, site)


@unittest.skipUnless(shutil.which('gnatdoc') and shutil.which('gprbuild'), 'requires GNATdoc 26 and gprbuild')
class Regeneration(unittest.TestCase):
    """The committed pages are exactly what GNATdoc 26.0.0 renders for the committed sources."""

    def test_committed_pages_are_gnatdocs(self):
        version = subprocess.run(['gnatdoc', '--version'], capture_output=True, text=True)
        if 'GNATdoc 26.0.0' not in version.stdout + version.stderr:
            self.skipTest('requires GNATdoc 26.0.0')
        with tempfile.TemporaryDirectory() as temp:
            site = compile_fixture(Path(temp) / 'combined', 'combined')
            self.assertEqual(hashes(site), hashes(FIXTURE / 'pristine'))


if __name__ == '__main__':
    unittest.main()

