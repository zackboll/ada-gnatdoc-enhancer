"""Fail-closed v0.1.9 comparison contracts, without compilers or release downloads."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    audit = importlib.import_module('compare_release_018_019')
    authorities = importlib.import_module('release_019_authorities')


class ReleaseParity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.old, self.new = (Path(tmp.name)/name for name in ('old', 'new'))

    def fixture(self, schema):
        for root, version in ((self.old, '0.1.8'), (self.new, '0.1.9')):
            (root/'api').mkdir(parents=True, exist_ok=True)
            (root/'api/native.html').write_bytes(b'<h1>Version 0.1.8</h1>')
            value = dict(enhancer_version=version, output_sha256={
                'api/native.html': audit.sha((root/'api/native.html').read_bytes())})
            if schema:
                value['source_view'] = dict(schema_version=schema)
            (root/audit.MANIFEST).write_text(json.dumps(value, sort_keys=True, indent=2)+'\n')

    def compare(self, authority, schema, **kwargs):
        return audit.compare(self.old, self.new, authority=authority, schema=schema, **kwargs)

    def test_version_only_in_each_mode_for_both_authorities(self):
        for schema in (0, 1, 2):
            self.fixture(schema)
            for authority in ('official', 'frozen'):
                with self.subTest(schema=schema, authority=authority):
                    self.assertEqual(self.compare(authority, schema)['changed_files'], [audit.MANIFEST])

    def test_bad_versions_and_noncanonical_presentation_rejected(self):
        for marker in (audit.OLD, audit.NEW.replace(b': ', b':'), audit.NEW*2):
            with self.subTest(marker=marker):
                self.fixture(0)
                path = self.new/audit.MANIFEST
                path.write_bytes(path.read_bytes().replace(audit.NEW, marker))
                with self.assertRaises(ValueError):
                    self.compare('official', 0)

    def test_resealed_unrelated_bytes_rejected_in_all_modes(self):
        for schema in (0, 1, 2):
            self.fixture(schema)
            native = self.new/'api/native.html'
            native.write_bytes(native.read_bytes().replace(b'0.1.8', b'0.1.9'))
            path = self.new/audit.MANIFEST
            data = json.loads(path.read_bytes())
            data['output_sha256']['api/native.html'] = audit.sha(native.read_bytes())
            path.write_text(json.dumps(data, sort_keys=True, indent=2)+'\n')
            for authority in ('official', 'frozen'):
                with self.subTest(schema=schema, authority=authority), self.assertRaisesRegex(ValueError, 'unclassified'):
                    self.compare(authority, schema)

    def test_expression_map_forbidden_against_frozen_or_outside_schema2(self):
        for authority, schema in (('official', 0), ('official', 1), ('frozen', 2)):
            with self.subTest(authority=authority, schema=schema), self.assertRaisesRegex(ValueError, 'expression delta'):
                self.compare(authority, schema, destinations={('x.ads', 2): 3})

    def test_frozen_import_check_rejects_wrong_source_even_at_same_version(self):
        code = authorities.frozen_check(self.old)
        with patch.dict(sys.modules, {'ada_gnatdoc_enhancer': type(sys)('ada_gnatdoc_enhancer')}):
            module = sys.modules['ada_gnatdoc_enhancer']
            module.__version__ = '0.1.8'
            module.__file__ = str(self.new/'src/ada_gnatdoc_enhancer/__init__.py')
            with self.assertRaisesRegex(ValueError, 'wrong frozen'):
                exec(code, {})
            module.__file__ = str(self.old/'src/ada_gnatdoc_enhancer/__init__.py')
            exec(code, {})