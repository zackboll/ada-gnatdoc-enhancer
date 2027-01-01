"""Formal package parameters: compiled fixture, authentic Core pages and rejections.

`formal-package-fixtures/pristine` is GNATdoc 26.0.0 output for sources that
GNAT 16.1.0 compiles. Every source control is also given to GNAT when present, so
each rejection is recorded as what it is: an illegal generic, a generic that no
instantiation can satisfy, or legal Ada that this enhancer does not support.
"""
from dataclasses import replace
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.formal_packages import accounting, failure, reference, resolve
from ada_gnatdoc_enhancer.generic_instances import CLASS, discover
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.nested_packages import type_identity
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, sorted_json

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nested_packages import CONFIG, observed  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT/'tests/formal-package-fixtures'
REAL = ROOT/'tests/real-fixtures'
CHAINS, PRODUCTS = 'lib-chains.ads', 'lib-products.ads'
LEFT = 'with package Left is new Lib.Vectors (Real_Type, 3);'
WHOLE = 'Lib.Products (Real_Type, Left, Right, Any, others => <>);'
# label: (file, before, after, diagnostic). GNAT rejects every one of these programs.
INVALID = {
    'missing': (CHAINS, LEFT, 'with package Left is new Lib.Vectors (Real_Type);', 'missing generic association'),
    'duplicate': (CHAINS, 'Element_Type => Real_Type, Length => 3',
                  'Element_Type => Real_Type, Element_Type => Real_Type, Length => 3', 'duplicate generic association'),
    'positional duplicate': (CHAINS, LEFT, LEFT.replace('3', 'Element_Type => Real_Type'),
                             'duplicate generic association'),
    'unknown formal': (CHAINS, 'Length => 3', 'Size => 3', 'unknown generic formal'),
    'excess positional': (CHAINS, LEFT, LEFT.replace('3', '3, 4'), 'excess positional association'),
    'positional after named': (CHAINS, 'Element_Type => Real_Type, Length => 3', 'Element_Type => Real_Type, 3',
                               'misplaced or excess positional association'),
    'unknown template': (CHAINS, LEFT, LEFT.replace('Lib.Vectors', 'Lib.Matrices'), 'unknown or unimported'),
    'template is no generic': (CHAINS, LEFT, 'with package Left is new Lib (Real_Type, 3);', 'formal package template'),
    'later package': (CHAINS, WHOLE, WHOLE.replace('Left,', 'Products,'), 'not an earlier formal package'),
    'type for package': (CHAINS, WHOLE, WHOLE.replace('Left,', 'Real_Type,'), 'not an earlier formal package'),
    'wrong actual template': (PRODUCTS, 'with package Inner is new Lib.Vectors (Real_Type, Length => 4);',
                              'with package Inner is new Lib.Vectors (Left, Length => 4);', 'unsupported actual type'),
    'real for an integer': (CHAINS, LEFT, LEFT.replace('3', '3.0'), 'unsupported actual object'),
    'wrong formal object type': (PRODUCTS, 'Any is new Lib.Vectors (<>);\n   Scale : Real_Type := 1.0;',
                                 'Any is new Lib.Vectors (<>);\n   Scale : Real_Type := 1.0;\n'
                                 '   with package Bad is new Lib.Vectors (Real_Type, Scale);', 'unsupported actual object'),
    'formal also declared': (CHAINS, '   type Pair is record', '   type Any is range 1 .. 2;\n   type Pair is record',
                             'generic formal is also declared'),
    'unimported template': (CHAINS, 'with Lib.Vectors;\n', 'private with Lib.Vectors;\n', 'unknown or unimported'),
    'template hidden by a formal': (CHAINS, '   type Real_Type is digits <>;',
                                    '   type Real_Type is digits <>;\n   type Lib is private;', 'hidden by a generic formal'),
    'duplicate formal': (CHAINS, 'with package Right is', 'with package Left is', 'duplicate generic formal'),
}
# GNAT compiles this generic and rejects its instantiation: Products needs a Left of length 3.
UNUSABLE = {
    'incompatible length': (CHAINS, LEFT, LEFT.replace('3', '5'), 'incompatible formal package association'),
}
# Legal Ada, even instantiated with a matching actual. The boxed length is unknown
# in the generic, so the enhancer cannot prove the match and declines it.
UNSUPPORTED = {
    'based literal': (CHAINS, LEFT, LEFT.replace('3', '16#3#'), 'unsupported actual object'),
    'box for a fixed length': (CHAINS, LEFT, LEFT.replace('3', 'others => <>'), 'incompatible formal package association'),
}
INSTANCE = '''with Lib.Chains;
with Lib.Products;
with Lib.Vectors;
package Lib.Check is
   package L is new Lib.Vectors (Real, %d);
   package R is new Lib.Vectors (Real, 3);
   package P is new Lib.Products (Real, L, R, R);
   package C is new Lib.Chains (Real, L, R, R, P);
end Lib.Check;
'''


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='formal-packages-')
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def case(self, label='case', edits=()):
        root = self.work/label.replace(' ', '-')
        shutil.copytree(FIXTURE, root)
        (root/'project.toml').write_text(CONFIG)
        for name, before, after in edits:
            path = root/'src'/name; text = path.read_text()
            self.assertEqual(text.count(before), 1, before)
            path.write_text(text.replace(before, after))
        return root, root/'pristine', load(root, 'project.toml')

    def refused(self, config, site, diagnostic):
        before = hashes(site)
        for action in (lambda: snapshot(config, site), lambda: enhance(config, site)):
            with self.assertRaisesRegex(EnhancementError, diagnostic):
                action()
        self.assertEqual(hashes(site), before)
        self.assertFalse((site/'api/presentation.json').exists())

    def marks(self, source, key):
        """Every Prefix.Name in the package's own declarations, with its resolved template type."""
        pkg = source[key]
        return {(d.name, m[0]): reference(m[0], d.signature, *m.span(), pkg, source)
                for d in pkg.declarations if not d.formal for m in re.finditer(r'\b[A-Z]\w*\.[A-Z]\w*', d.signature)}


class CompiledFixture(Base):
    def test_actual_type_categories_agree_with_gnat(self):
        cases = (
            # label, association, extra formal part, nested, GNAT, enhancer
            ('predefined integer', 'Integer', '', False, False, False),
            ('predefined float', 'T => Float', '', False, True, True),
            ('concrete float', 'Lib.Real', '', False, True, True),
            ('concrete integer', 'T => Lib.Vector', '', False, False, False),
            ('unknown category', 'T => Provider.Derived', '', False, True, False),
            ('member float', 'Provider.Real', '', False, True, True),
            ('member integer', 'T => Provider.Count', '', False, False, False),
            ('member formal subtype', 'T => Provider.Alias', '', True, True, True),
            ('member subtype of integer', 'Provider.Index', '', True, False, False),
            ('shadowed package with float', 'Provider.Count',
             '      with package Provider is new Lib.Other_Types (<>);\n', True, True, True),
            ('shadowed package with integer', 'T => Provider.Real',
             '      with package Provider is new Lib.Other_Types (<>);\n', True, False, False),
            ('shadowed formal with integer', 'Value',
             '      type Value is range <>;\n', True, False, False),
            ('record with limited component', 'Provider.Rec', '', False, False, False),
        )
        compiler = shutil.which('gcc') if shutil.which('gnatls') else None
        for label, actual, extra, nested, legal, supported in cases:
            with self.subTest(label=label):
                root, _, config = self.case(label)
                src = root/'src'
                wanted = 'private' if label == 'record with limited component' else 'digits <>'
                (src/'lib-floats.ads').write_text(f'generic\n   type T is {wanted};\n'
                                                'package Lib.Floats is\n   subtype Item is T;\nend Lib.Floats;\n')
                (src/'lib-types.ads').write_text('generic\n   type T is digits <>;\npackage Lib.Types is\n'
                                               '   type Real is digits 6;\n   type Count is range 1 .. 10;\n'
                                               '   subtype Alias is T;\n   subtype Index is Count;\n'
                                               '   type Derived is new Float;\n'
                                               '   type L is limited null record;\n'
                                               '   type Rec is record\n      X : L;\n   end record;\nend Lib.Types;\n')
                (src/'lib-other_types.ads').write_text('generic\npackage Lib.Other_Types is\n'
                                                     '   type Real is range 1 .. 10;\n'
                                                     '   type Count is digits 6;\nend Lib.Other_Types;\n')
                declaration = f'with package P is new Lib.Floats ({actual});\n'
                operation = 'function F (X : P.Item) return P.Item;\n'
                probe = ('with Lib.Floats;\nwith Lib.Types;\nwith Lib.Other_Types;\ngeneric\n'
                         '   type Value is digits <>;\n   with package Provider is new Lib.Types (<>);\n')
                if nested:
                    probe += ('package Lib.Probe is\n   generic\n' + extra + '      ' + declaration +
                              '   package Inner is\n      ' + operation + '   end Inner;\n')
                else:
                    probe += '   ' + declaration + 'package Lib.Probe is\n   ' + operation
                (src/'lib-probe.ads').write_text(probe + 'end Lib.Probe;\n')
                if compiler:
                    compiled = subprocess.run([compiler, '-c', '-gnatc', '-gnat2022', '-I'+str(src),
                                               str(src/'lib-probe.ads')], cwd=root, capture_output=True, text=True)
                    self.assertEqual(compiled.returncode == 0, legal, compiled.stderr)
                    if not legal:
                        complaint = 'cannot be a limited type' if wanted == 'private' else 'expect.*float.*type'
                        self.assertRegex(compiled.stderr, complaint)
                source = packages(config)
                key = 'lib.probe.inner' if nested else 'lib.probe'
                reason = failure(source[key], source)
                if supported:
                    self.assertIsNone(reason)
                else:
                    self.assertRegex(reason or '', 'incompatible formal type association')
                self.assertEqual(self.marks(source, key), {('F', 'P.Item'): 'lib.floats.item' if supported else None})

    def test_associations_owners_and_templates(self):
        _, _, config = self.case()
        source = packages(config)
        self.assertEqual(accounting(source), {'Lib.Chains': 4, 'Lib.Chains.Inner': 1, 'Lib.Products': 3,
                                              'Lib.Products.Nested': 1})
        entries = resolve(source['lib.chains'], source)
        real = ('formal', 'lib.chains.real_type')
        fixed = (('element_type', real), ('length', ('value', '3')))
        self.assertEqual({n: (e.package.template, e.package.associations) for n, e in entries.items() if e.package}, {
            'left': ('lib.vectors', fixed), 'right': ('lib.vectors', fixed),
            'any': ('lib.vectors', (('element_type', None), ('length', None))),
            'products': ('lib.products', (
                ('real_type', real), ('left', ('package', 'lib.chains.left')),
                ('right', ('package', 'lib.chains.right')), ('any', ('package', 'lib.chains.any')), ('scale', None)))})
        inner = resolve(source['lib.chains.inner'], source)
        self.assertEqual(inner['left'].identity, 'lib.chains.inner.left')
        self.assertEqual(inner['right'].identity, 'lib.chains.right')
        nested = [(d.kind, d.name, d.formal) for d in source['lib.products.nested'].declarations]
        self.assertEqual(nested[:3], [('formal-package', 'Inner', True), ('formal-object', 'Offset', True),
                                      ('formal-object', 'Step', True)])

    def test_members_scope_and_hidden_prefix(self):
        _, _, config = self.case()
        source = packages(config)
        vector = 'lib.vectors.vector'
        self.assertEqual(self.marks(source, 'lib.chains'), {
            ('Pair', 'Left.Vector'): vector, ('Pair', 'Right.Vector'): vector, ('Pick', 'Any.Vector'): vector,
            ('Pick', 'Left.Vector'): vector,
            # Its parameter Left hides only that formal package.
            ('Hidden', 'Right.Vector'): vector})
        self.assertEqual(self.marks(source, 'lib.chains.inner'),
                         {('Same', 'Left.Vector'): vector, ('Same', 'Right.Vector'): vector})
        # Members of concrete instances and renamings are not formal package members.
        self.assertEqual(set(self.marks(source, 'lib.uses').values()), {None})
        chains = source['lib.chains']
        for text in ('function F (Left : Real_Type; V : Left.Vector) return Real_Type;',
                     'function F (V : Left.Missing) return Real_Type;',
                     'function F (V : Left.Element_Type) return Real_Type;',
                     'function F (V : Real_Type.Vector) return Real_Type;',
                     'function F (V : Lib.Left.Vector) return Real_Type;'):
            with self.subTest(text):
                mark = re.search(r'V : ([\w.]+)', text)
                self.assertIsNone(reference(mark[1], text, *mark.span(1), chains, source))

    def test_formal_objects_and_unsupported_formals_hide_outer_names(self):
        # Offset and Step are formal objects of Nested; a like-named outer type is hidden.
        _, _, config = self.case('hidden', [(PRODUCTS, '   subtype Alias is Left.Vector;',
                                             '   subtype Alias is Left.Vector;\n   type Step is range 0 .. 1;')])
        source = packages(config); nested = source['lib.products.nested']
        position = nested.declarations[-1].token_offset
        self.assertIn('step', source['lib.products'].public_types)
        self.assertIsNone(type_identity('Step', nested, source, position))
        self.assertEqual(type_identity('Real_Type', nested, source, position), 'lib.products.real_type')
        self.assertEqual(type_identity('Inner.Vector', nested, source, position), 'lib.products.nested.inner.vector')
        self.assertIsNone(type_identity('Offset.Vector', nested, source, position))
        _, _, config = self.case('aspect', [(PRODUCTS, 'Lib.Vectors (<>);', 'Lib.Vectors (<>) with Foo => 1;')])
        source = packages(config)
        self.assertEqual(accounting(source)['Lib.Products'], 2)
        self.assertRegex(failure(source['lib.products'], source), 'unsupported generic formal: Lib.Products.any')

    def test_publication_preserves_native_anchors_and_is_idempotent(self):
        _, site, config = self.case()
        before = {name: sections for name, (_, sections) in observed(site).items()}
        result = enhance(config, site)
        self.assertNotIn('formal_package_parameters', result)  # only with a generic record
        first = hashes(site)
        self.assertEqual({name: sections for name, (_, sections) in observed(site).items()}, before)
        self.assertEqual(verify(config, site)['mode'], 'verified')
        enhance(config, site)
        self.assertEqual(hashes(site), first)
        records = json.loads((site/'api/gnatdoc-search-index.json').read_text())['records']
        names = {r['name'] for r in records}
        self.assertLessEqual({'Lib.Products.Nested.Shift', 'Lib.Chains.Inner.Same', 'Lib.Chains.Pair'}, names)
        # A formal package is no search symbol, operation or instance.
        self.assertFalse({'Lib.Chains.Left', 'Lib.Products.Nested.Inner', 'Lib.Products.Nested.Offset'} & names)
        self.assertFalse(any(CLASS in p.read_text() for p in (site/'api').glob('*.html')))

    def test_rejected_associations(self):
        for label, (name, before, after, diagnostic) in {**INVALID, **UNUSABLE, **UNSUPPORTED}.items():
            with self.subTest(label):
                _, _, config = self.case(label, [(name, before, after)])
                source = packages(config)
                found = [failure(p, source) for p in source.values()]
                self.assertRegex(' | '.join(f for f in found if f), diagnostic)

    def test_invalid_nested_formal_part_refuses_publication(self):
        _, site, config = self.case('nested', [(PRODUCTS, 'Lib.Vectors (Real_Type, Length => 4)',
                                                'Lib.Vectors (Real_Type)')])
        self.refused(config, site, 'unsupported formal package in Lib.Products.Nested: missing generic association')

    def test_native_page_mutations(self):
        def edit(path, change):
            text = path.read_text(); changed = change(text)
            self.assertNotEqual(text, changed)
            path.write_text(changed)

        def anchors(site, owner):
            path, sections = observed(site)[owner]
            return path, {name: anchor for anchor, (name, _) in sections.items()}

        nested = 'Lib.Products.Nested'
        fake = 'f' * 64
        cases = {
            'swapped anchors': (lambda t, a: t.replace(a['Inner'], 'X').replace(a['Offset'], a['Inner']).replace(
                'X', a['Offset']), 'native nested'),
            'reassigned anchor': (lambda t, a: t.replace(a['Inner'], fake), 'destination mismatch'),
            'duplicate anchor': (lambda t, a: t.replace('id=' + a['Offset'], 'id=' + a['Inner']), 'duplicate native'),
            'wrong actual': (lambda t, a: t.replace('Length =&gt; 4', 'Length =&gt; 5').replace(
                'Length => 4', 'Length => 5'), 'unmatched or swapped'),
            'formal shown as instance': (lambda t, a: t.replace('with package Inner', 'package Inner'),
                                         'unmatched or swapped'),
        }
        for label, (change, diagnostic) in cases.items():
            with self.subTest(label):
                _, site, config = self.case(label)
                path, found = anchors(site, nested)
                edit(path, lambda t: change(t, found))
                self.refused(config, site, diagnostic)
        with self.subTest('fabricated instance page'):
            _, site, config = self.case('fabricated')
            path, _ = anchors(site, nested)
            (path.parent/(digest(b'lib.chains.left') + '.html')).write_text(
                path.read_text().replace('<h1>' + nested + '</h1>', '<h1>Lib.Chains.Left</h1>'))
            self.refused(config, site, 'unrecognized or duplicated native package: Lib.Chains.Left')

    def test_library_formal_package_outside_the_record(self):
        # The classified delta: v0.1.12 listed Lib.Flat as unsupported and left its members unlinked.
        with mock.patch.object(sys, 'path', [str(ROOT/'scripts'), *sys.path]):
            from qualify_formal_packages import flat_corpus
        root = self.work/'flat'
        page = flat_corpus(ROOT/'tests', root)['Lib.Flat']
        for name, links, count in (('plain.toml', 0, None), ('enhancer.toml', 2, {'Lib.Flat': 1})):
            with self.subTest(name):
                site = self.work/name; shutil.copytree(root/'pristine', site)
                result = enhance(load(root, name), site)
                self.assertEqual((site/'api'/page).read_text().count('data-type="lib.vectors.vector"'), links)
                self.assertEqual(result.get('formal_package_parameters'), count)
                self.assertEqual(result.get('unsupported_instances', []), [])

    def test_wrong_nested_ownership(self):
        _, _, config = self.case()
        source = packages(config)
        source['lib.chains.inner'] = replace(source['lib.chains.inner'], parent='lib.products')
        self.assertRegex(failure(source['lib.chains.inner'], source), 'invalid nested package ownership')

    @unittest.skipUnless(shutil.which('gcc') and shutil.which('gnatls'), 'requires GNAT')
    def test_compiler_classifies_every_control(self):
        def compiled(root, names=(PRODUCTS, CHAINS, 'lib-uses.ads')):
            out = root/'ali'; out.mkdir(exist_ok=True)
            return [subprocess.run(['gcc', '-c', '-gnatc', '-gnat2022', '-I../src', '../src/' + name], cwd=out,
                                   capture_output=True, text=True).returncode
                    for name in names]
        probe = subprocess.run(['gcc', '-c', '-gnatc', '-gnat2022', str(FIXTURE/'src/lib.ads')], cwd=self.work,
                               capture_output=True, text=True)
        if probe.returncode:
            self.skipTest('gcc without a GNAT 2022 front end')
        self.assertEqual(compiled(self.case()[0]), [0, 0, 0])
        for label, (name, before, after, _) in INVALID.items():
            with self.subTest(label):
                self.assertTrue(any(compiled(self.case(label, [(name, before, after)])[0])))
        for controls, length, usable in ((UNUSABLE, 5, False), (UNSUPPORTED, 3, True)):
            for label, (name, before, after, _) in controls.items():
                with self.subTest(label):
                    root = self.case(label, [(name, before, after)])[0]
                    self.assertEqual(compiled(root), [0, 0, 0])
                    (root/'src/lib-check.ads').write_text(INSTANCE % length)
                    self.assertEqual(compiled(root, ('lib-check.ads',)) == [0], usable)


class AuthenticCore(unittest.TestCase):
    """Pinned PR #111 generics on the retained reduced Core fixture.

    Only the compilation-unit list of the already reduced index is extended.
    """
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(); cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)/'root'
        shutil.copytree(REAL/'generic-core', cls.root)
        cls.provenance = json.loads((REAL/'formal-packages/provenance.json').read_text())
        for path in (REAL/'formal-packages/source').iterdir():
            shutil.copyfile(path, cls.root/'source'/path.name)
        api = cls.root/'pristine/api'; items = ''
        for name, page in sorted(cls.provenance['pages'].items()):
            shutil.copyfile(REAL/'formal-packages/pristine'/page, api/page)
            items += f'<li><a href={page} target=document-content>{name}</a>'
        index = (api/'index.html').read_text(); marker = '>OpenCV.Core.Fixed_Matrices</a>'
        assert index.count(marker) == 1
        (api/'index.html').write_text(index.replace(marker, marker + items))
        cls.base = load(cls.root, 'enhancer.toml')
        cls.source = packages(cls.base)
        cls.record = json.loads((cls.root/'qualification.json').read_text())
        cls.record['native_sha256'] = hashes(cls.root/'pristine')
        cls.record['source_sha256'] = {p.path.relative_to(cls.root).as_posix(): digest(p.path.read_bytes())
                                       for p in cls.source.values()}
        cls.config = cls.pinned(cls.record)
        cls.site = cls.root/'site'; shutil.copytree(cls.root/'pristine', cls.site)
        cls.result = enhance(cls.config, cls.site)

    @classmethod
    def pinned(cls, record, name='formal.json'):
        payload = sorted_json(record).encode(); (cls.root/name).write_bytes(payload)
        return replace(cls.base, generic_instances=dict(cls.base.generic_instances, qualification=name,
                                                        sha256=digest(payload)))

    def test_provenance(self):
        self.assertEqual(self.provenance['revision'], '67ec31675e43848840dd622f7da0671fbda1ec5c')
        for name, expected in self.provenance['files'].items():
            self.assertEqual(digest((REAL/'formal-packages'/name).read_bytes()), expected, name)

    def test_inventory_is_23_parameters_and_no_instance(self):
        counts = accounting(self.source)
        self.assertEqual(sum(counts.values()), 23)
        self.assertEqual(self.result['formal_package_parameters'], counts)
        self.assertEqual({n.removeprefix('OpenCV.Core.Generic_'): c for n, c in counts.items()}, {
            'Affine_Transforms': 5, 'Affine_Transforms.Free_Vectors': 2, 'Affine_Transforms.Homogeneous': 1,
            'Dual_Quaternions': 7, 'Dual_Quaternions.Free_Vectors': 1, 'Dual_Quaternions.Homogeneous': 1,
            'Matrix_Vector_Products': 2, 'Quaternions': 2, 'Quaternions.Angles': 1, 'Quaternions.Rotations': 1})
        found, unsupported = discover(self.source, self.record['instances'])
        self.assertEqual((found, unsupported), (self.record['instances'], []))
        self.assertEqual(self.result['qualified_generic_instances'], 5)
        for name, page in self.provenance['pages'].items():
            self.assertNotIn(CLASS, (self.site/'api'/page).read_text(), name)

    def test_member_links_reach_the_template_declarations(self):
        pages = {n: observed(self.site)[n] for n in ('OpenCV.Core.Vectors', 'OpenCV.Core.Fixed_Matrices',
                                                     'OpenCV.Core.Generic_Quaternions')}
        seen = {}
        for page in self.provenance['pages'].values():
            for href, identity, label in re.findall(
                    r'<a class="type-reference" href="([^"]+)" data-type="([^"]+)">([^<]+)</a>',
                    (self.site/'api'/page).read_text()):
                seen.setdefault(html.unescape(label), set()).add((href, identity))
        for label, owner, name in (('Positions.Vector', 'OpenCV.Core.Vectors', 'Vector'),
                                   ('Matrices.Matrix', 'OpenCV.Core.Fixed_Matrices', 'Matrix'),
                                   ('Matrix4.Matrix', 'OpenCV.Core.Fixed_Matrices', 'Matrix'),
                                   ('Quaternions.Fraction', 'OpenCV.Core.Generic_Quaternions', 'Fraction')):
            path, sections = pages[owner]
            anchor, = [a for a, (n, _) in sections.items() if n == name]
            self.assertEqual(seen[label], {(path.name + '#' + anchor, (owner + '.' + name).lower())})
        self.assertFalse(any('float32' in i or 'float64' in i for found in seen.values() for _, i in found))

    def test_verified_and_tampered_member_destination(self):
        self.assertEqual(verify(self.config, self.site)['mode'], 'verified')
        site = self.root/'tampered'; shutil.copytree(self.site, site)
        self.addCleanup(shutil.rmtree, site)
        path = site/'api'/self.provenance['pages']['OpenCV.Core.Generic_Quaternions']
        text = path.read_text()
        link = re.search(r'href="([^"]+)" data-type="opencv.core.vectors.vector"', text)[1]
        other = re.search(r'href="([^"]+)" data-type="opencv.core.fixed_matrices.matrix"', text)[1]
        path.write_text(text.replace(link, other, 1))
        with self.assertRaises(EnhancementError):
            verify(self.config, site)

    def test_stale_and_forged_evidence(self):
        spec = 'source/opencv-core-generic_quaternions.ads'
        def forged(change):
            record = json.loads(json.dumps(self.record)); change(record)
            return self.pinned(record, 'forged.json')
        cases = {
            'source hash': (lambda r: r['source_sha256'].update({spec: '0' * 64}), 'source hashes'),
            'missing source': (lambda r: r['source_sha256'].pop(spec), 'source hashes'),
            'native hash': (lambda r: r['native_sha256'].update({'api/index.html': '0' * 64}), 'native hashes'),
            'formal as instance': (lambda r: r['instances'].update({'opencv.core.generic_quaternions.vectors': dict(
                r['instances']['opencv.core.float32_vec4'], package='OpenCV.Core.Generic_Quaternions.Vectors')}),
                'inventory mismatch'),
            'generic as instance': (lambda r: r['instances'].update({'opencv.core.generic_quaternions': dict(
                r['instances']['opencv.core.float32_vec4'], package='OpenCV.Core.Generic_Quaternions')}),
                'unsupported complete generic instantiation/context')}
        for label, (change, diagnostic) in cases.items():
            with self.subTest(label):
                site = self.root/'refused'; shutil.copytree(self.root/'pristine', site)
                before = hashes(site)
                with self.assertRaisesRegex(EnhancementError, diagnostic):
                    enhance(forged(change), site)
                self.assertEqual(hashes(site), before)
                shutil.rmtree(site)

    def test_unsupported_library_formal_part_is_rejected(self):
        key = 'opencv.core.generic_affine_transforms'
        pkg = self.source[key]
        text = pkg.source.replace('Vectors   => Positions);', 'Vectors   => Matrices);', 1)
        self.assertNotEqual(text, pkg.source)
        with self.assertRaisesRegex(EnhancementError, 'unsupported formal package in .*another template'):
            discover(dict(self.source, **{key: replace(pkg, source=text)}), self.record['instances'])


if __name__ == '__main__':
    unittest.main()
