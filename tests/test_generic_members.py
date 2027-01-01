"""Compiler-backed and fail-closed generic member selection controls."""
from dataclasses import replace
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from ada_gnatdoc_enhancer.generic_scopes import Scopes
from ada_gnatdoc_enhancer.inventory import _one
from ada_gnatdoc_enhancer.syntax import generic_target
from ada_gnatdoc_enhancer.util import digest


SOURCES = {
    'templates.ads': '''generic
   type Element is private;
package Templates is
   type Value is record Data : Element; end record;
   generic
      type Extra is private;
   package Nested is
      type Value is record Data : Extra; end record;
   end Nested;
end Templates;
''',
    'unrelated.ads': '''package Unrelated is
   type Value is range 1 .. 10;
end Unrelated;
''',
    'example.ads': '''with Templates;
with Unrelated;
package Example is
   package First is new Templates (Integer);
   package Second is new Templates (Element => Float);
   package Earlier renames First;
   package Alias renames Earlier;
   package Child is new Second.Nested (Boolean);
   package Other renames Unrelated;
   subtype One is Alias.Value;
   subtype Two is Second.Value;
   subtype Deep is Child.Value;
   subtype Elsewhere is Other.Value;
   generic
      type First is private;
   package Shadow is
      subtype Copy is First;
   end Shadow;
end Example;
''',
}


class Members(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='generic-members-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name, text in SOURCES.items():
            (self.root/name).write_text(text)

    def source(self):
        pkg = {}
        for file in sorted(self.root.glob('*.ads')):
            nested = []
            owner = _one(file, scopes=nested)
            for item in (owner, *nested):
                pkg[item.name.lower()] = item
        return pkg

    def select(self, mark, declared, owner='example'):
        scopes = Scopes(self.source())
        pkg = scopes.source[owner]
        return scopes.member(mark, pkg, pkg.source.index(declared))

    def test_distinct_instances_alias_chain_and_nested_template(self):
        first = self.select('Alias.Value', 'subtype One')
        second = self.select('Second.Value', 'subtype Two')
        nested = self.select('Child.Value', 'subtype Deep')
        other = self.select('Other.Value', 'subtype Elsewhere')
        self.assertEqual(first.identity, second.identity)
        self.assertEqual(first.identity, 'templates.value')
        self.assertEqual(tuple(h.name for h in first.hops), ('alias', 'earlier', 'first'))
        self.assertEqual(tuple(h.name for h in second.hops), ('second',))
        self.assertEqual(nested.identity, 'templates.nested.value')
        self.assertEqual(tuple(h.name for h in nested.hops), ('child', 'second'))
        self.assertEqual(other.identity, 'unrelated.value')

    def test_shadowed_unresolved_and_nonmember(self):
        self.assertIsNone(self.select('First.Value', 'subtype Copy', 'example.shadow'))
        self.assertIsNone(self.select('Alias.Fabricated', 'subtype One'))
        self.assertIsNone(self.select('Second.Value', 'package First'))
        file = self.root/'example.ads'
        file.write_text(SOURCES[file.name].replace('Earlier renames First', 'Earlier renames Alias'))
        self.assertIsNone(self.select('Alias.Value', 'subtype One'))
        file.write_text(SOURCES[file.name].replace('First is new Templates', 'First is new Unrelated'))
        self.assertIsNone(self.select('Alias.Value', 'subtype One'))

    def test_type_destination_requires_exact_existing_identity(self):
        source = self.source()
        pkg = source['example']
        decl = next(d for d in pkg.declarations if d.name == 'One')
        text = decl.signature
        start = text.index('Alias.Value')
        scopes = Scopes(source)

        def resolve(targets, declaration=decl):
            return generic_target('Alias.Value', text, start, start + len('Alias.Value'), pkg,
                                  declaration, scopes, targets, None)

        page = self.root/'template.html'
        anchor = digest(b'templates.value')
        self.assertEqual(resolve({'templates.value': (page, anchor)}), ('templates.value', page.name+'#'+anchor))
        self.assertIsNone(resolve({'templates.value': (page, digest(b'unrelated.value'))}))
        self.assertIsNone(resolve({'unrelated.value': (page, anchor)}))
        self.assertIsNone(resolve({'templates.value': (page, anchor)}, replace(decl, token_offset=None)))

    @unittest.skipUnless(shutil.which('gnatmake'), 'GNAT compiler not available')
    def test_gnat_confirms_distinct_and_nested_instance_ownership(self):
        run = subprocess.run(['gnatmake', '-q', '-c', '-gnatc', 'example.ads'], cwd=self.root,
                             capture_output=True, text=True, check=True, timeout=30)
        self.assertEqual(run.returncode, 0)
        ali = (self.root/'example.ali').read_text()
        def line(name):
            return next(i for i, text in enumerate(SOURCES['example.ads'].splitlines(), 1) if name in text)
        for occurrence, instance, member in [('subtype One', 'package First', 'Value'),
                                             ('subtype Two', 'package Second', 'Value'),
                                             ('subtype Deep', 'package Child', 'Value')]:
            self.assertRegex(ali, r'(?m)^\d+[A-Za-z]\d+[* ]'+member+
                             rf'[^\n]*\b{line(occurrence)}r\d+\[(?:\d+\|)?{line(instance)}\]')
        self.assertRegex(ali, r'(?m)^\d+K\d+\*Alias=\d+:\d+')
        self.assertTrue(re.search(r'(?m)^X \d+ unrelated\.ads$', ali))


if __name__ == '__main__':
    unittest.main()