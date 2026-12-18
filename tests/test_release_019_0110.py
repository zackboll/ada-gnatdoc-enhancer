"""Fail-closed v0.1.10 comparison contracts, without compilers or release downloads."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    audit = importlib.import_module('compare_release_019_0110')
    authorities = importlib.import_module('release_0110_authorities')
    package = importlib.import_module('compare_body_package_resolution')
    aliases = importlib.import_module('compare_body_aliased_formals')
    importlib.import_module('qualify_source_return')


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


if __name__ == '__main__':
    unittest.main()

