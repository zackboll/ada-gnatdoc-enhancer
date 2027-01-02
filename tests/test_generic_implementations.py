"""Generic completion ownership and explicit schema-2 authorization controls."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer import generic_bodies
from ada_gnatdoc_enhancer.generic_bodies import verified
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.body_sources import inventory
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.util import digest, sorted_json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from pin_generic_implementations import draft  # noqa: E402
from pin_source_view import pin  # noqa: E402


SPEC = '''generic
   type T is private;
package Probe is
   function Get (Value : T) return T;
   function Get (Value : Integer) return Integer;
   function "+" (L, R : T) return T;
   generic
      type U is private;
   package Nested is
      function Get (Value : U) return U;
   end Nested;
end Probe;
'''
BODY = '''package body Probe is
   function Get (Value : Integer) return Integer is (Value);
   function Get (Value : T) return T is
   begin
      return Value;
   end Get;
   function "+" (L, R : T) return T is (L);
   function Alias (Value : T) return T renames Get;
   package body Nested is
      function Get (Value : U) return U is (Value);
   end Nested;
end Probe;
'''
SETTINGS = '''schema_version = 1
project = "GENERIC-BODY-001 fixture"
[gnatdoc]
version = "26.0.0"
[sources]
directories = ["src"]
comment_style = "leading"
[navigation]
mode = "packages"
symbol_bookmarks = true
default_package = "Probe"
'''


@unittest.skipUnless(all(shutil.which(t) for t in ('gprbuild', 'gnatdoc')), 'GNAT and GNATdoc are required')
class CompilerImplementations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='generic-bodies-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root/'src').mkdir()
        (self.root/'src/probe.ads').write_text(SPEC)
        (self.root/'src/probe.adb').write_text(BODY)
        (self.root/'probe.gpr').write_text('project Probe is\n for Source_Dirs use ("src");\n'
                                          ' for Object_Dir use "obj";\nend Probe;\n')
        self.run_tool('gprbuild', '-q', '-p', '-c', '-P', 'probe.gpr')
        self.native = self.root/'native'
        (self.native/'api').mkdir(parents=True)
        self.run_tool('gnatdoc', '-P', 'probe.gpr', '--backend=html', '--generate=public', '--style=leading',
                      '-O', str(self.native/'api'))
        self.settings = self.root/'enhancer.toml'
        self.settings.write_text(SETTINGS)
        self.native_pin = self.root/'native.json'
        pin(self.root, self.settings.name, self.native, self.native_pin, 2, generic_bodies=True)
        self.config_text = SETTINGS + ('\n[source_view]\nschema_version = 2\nmode = "public-specifications-and-bodies"\n'
                         f'native_manifest = "native.json"\nnative_manifest_sha256 = "{digest(self.native_pin.read_bytes())}"\n')
        self.settings.write_text(self.config_text)
        self.config = load(self.root, self.settings.name)
        self.data, self.omissions = draft(self.config, self.native, self.root/'obj')

    def run_tool(self, *args):
        proc = subprocess.run(args, cwd=self.root, text=True, capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr)

    def write_pin(self, payload, *, checksum=None):
        (self.root/'generic.json').write_bytes(payload)
        self.settings.write_text(self.config_text + '\n[source_view.generic_implementations]\n'
                                 'manifest = "generic.json"\n'
                                 f'sha256 = "{checksum or digest(payload)}"\n')
        return load(self.root, self.settings.name)

    def test_compiler_completion_and_static_backlinks(self):
        self.assertEqual(len(self.data['operations']), 4)
        self.assertEqual(self.omissions, [])
        conf = self.write_pin(sorted_json(self.data).encode())
        site = self.root/'site'
        shutil.copytree(self.native, site)
        enhance(conf, site)
        verify(conf, site)
        body = (site/'api/source/src/probe.adb.html').read_text()
        for anchor, row in self.data['operations'].items():
            self.assertIn('#'+anchor+'">API declaration</a>', body)
            self.assertIn('href="#L'+str(row['body'][0])+'"', body)

    def test_wrong_overload_owner_body_line_and_duplicate(self):
        config = self.config
        source = packages(config)
        pristine = snapshot(config, self.native)
        _, bodies, units = inventory(config, source, generic_bodies=True)
        rows = self.data['operations']
        a, b = (next((key, row) for key, row in rows.items() if row['spec'][0] == i) for i in (4, 5))
        for label, updates in [('overload', {'body': b[1]['body']}), ('owner', {'owner': 'probe.nested'}),
                               ('line', {'body': [a[1]['body'][0]+1, a[1]['body'][1]]})]:
            with self.subTest(label=label), self.assertRaises(EnhancementError):
                altered = deepcopy(rows)
                altered[a[0]].update(updates)
                verified(source, pristine, units, bodies, altered)
        with self.assertRaisesRegex(EnhancementError, 'unauthorized'):
            verified(source, pristine, units, {}, rows)
        duplicate = deepcopy(self.data)
        duplicate['operations']['0'*64] = a[1]
        with self.assertRaisesRegex(EnhancementError, 'duplicate'):
            self.write_pin(sorted_json(duplicate).encode())

    def test_reconciliation_uses_the_lexical_declaring_package(self):
        source = packages(self.config)
        pristine = snapshot(self.config, self.native)
        _, bodies, units = inventory(self.config, source, generic_bodies=True)
        with mock.patch.object(generic_bodies, 'reconcile', wraps=generic_bodies.reconcile) as calls:
            found = verified(source, pristine, units, bodies, self.data['operations'])
        self.assertEqual(len(found), 4)
        self.assertEqual({(call.args[0], call.kwargs.get('owner')) for call in calls.call_args_list}, {
            ('function Get (Value : T) return T;', 'probe'),
            ('function Get (Value : Integer) return Integer;', 'probe'),
            ('function "+" (L, R : T) return T;', 'probe'),
            ('function Get (Value : U) return U;', 'probe.nested'),
        })

    def test_wrong_scope_or_renaming_cannot_supply_a_body(self):
        source = packages(self.config)
        pristine = snapshot(self.config, self.native)
        _, bodies, units = inventory(self.config, source, generic_bodies=True)
        rows = self.data['operations']
        # An inventory keyed by the display owner is not itself proof of ownership.
        wrong = dict(units, probe=replace(units['probe'], name='not_probe'))
        with self.assertRaisesRegex(EnhancementError, 'unauthorized|ownership'):
            verified(source, pristine, wrong, bodies, rows)
        nested = units['probe'].nested['nested'][0]
        wrong = dict(units, probe=replace(units['probe'], nested={'nested': [replace(nested, name='not_nested')]}))
        with self.assertRaisesRegex(EnhancementError, 'unauthorized|ownership'):
            verified(source, pristine, wrong, bodies, rows)
        # The body-local renaming has the same argument and result types as Get;
        # a reviewed-looking coordinate pointing to it is still not a completion.
        altered = deepcopy(rows)
        row = next(r for r in altered.values() if r['spec'][0] == 4)
        row['body'] = [8, 13]  # Alias's GNAT defining coordinate
        with self.assertRaisesRegex(EnhancementError, 'wrong or ambiguous generic completion'):
            verified(source, pristine, units, bodies, altered)

    def test_wrong_evidence_hash_and_unauthorized_body(self):
        with self.assertRaisesRegex(EnhancementError, 'hash mismatch'):
            self.write_pin(sorted_json(self.data).encode(), checksum='0'*64)
        self.settings.write_text(SETTINGS)
        self.native_pin.unlink()
        pin(self.root, self.settings.name, self.native, self.native_pin, 2)
        self.config_text = self.config_text.split('native_manifest_sha256')[0] + (
            f'native_manifest_sha256 = "{digest(self.native_pin.read_bytes())}"\n')
        altered = deepcopy(self.data)
        altered['native_manifest_sha256'] = digest(self.native_pin.read_bytes())
        conf = self.write_pin(sorted_json(altered).encode())
        site = self.root/'site'
        shutil.copytree(self.native, site)
        with self.assertRaisesRegex(EnhancementError, 'bodies differ'):
            enhance(conf, site)
        self.assertFalse((site/'api/presentation.json').exists())