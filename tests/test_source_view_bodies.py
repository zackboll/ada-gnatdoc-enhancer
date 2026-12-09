"""Schema-2 authority, lexical correspondence and publication mutation controls."""
from dataclasses import replace
import importlib
from itertools import product
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from ada_gnatdoc_enhancer.body_destinations import reconcile
from ada_gnatdoc_enhancer.body_inventory import parse_unit
from ada_gnatdoc_enhancer.body_sources import MODE, body_evidence, inventory
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes, identities, preserve_native
from ada_gnatdoc_enhancer.source_view import enhance_page
from ada_gnatdoc_enhancer.util import digest, sorted_json
from _helper import Fixture
from test_source_view import Text


class Correspondence(unittest.TestCase):
    def reconcile(self, specs, implementations, *, prefix='', body_prefix='', reverse_native=False):
        spec = parse_unit(prefix + 'package P is\n' + specs + '\nend P;', body=False)
        body = parse_unit(body_prefix + 'package body P is\n' + implementations + '\nend P;', body=True)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(body)
        native = [SimpleNamespace(declaration=SimpleNamespace(kind=h.kind, name=h.name, source_line=h.line),
                                  section=SimpleNamespace(anchor=str(i)))
                  for i, h in enumerate(spec.headers) if h.public]
        result = reconcile(spec, native[::-1] if reverse_native else native, spec, body, {})
        return [result[d.section.anchor] for d in native]

    def test_overloads_and_multiline_profiles_reverse_order(self):
        specs = '''function Read (Value : Integer) return Integer;
function Read (Value : Float) return Float;
function Read (Value, Other : Integer) return Integer;
procedure Read (Value : out Integer);
function Read (Value : Integer) return Float;
procedure Read (Value : in out Float);'''
        bodies = '''procedure Read (Value : in out Float) is begin null; end Read;
function Read (Value : Integer) return Float is begin return 0.0; end Read;
procedure Read (Value : out Integer) is begin Value := 1; end Read;
function Read
  (Value : in Standard.Integer; -- comment: is separate;
   Other : Integer) return Standard.Integer is begin return Value; end Read;
function Read (Value : Float) return Float is begin return Value; end Read;
function Read (Value : Integer) return Integer is begin return Value; end Read;'''
        self.assertEqual(self.reconcile(specs, bodies), [(n, None) for n in (9, 8, 5, 4, 3, 2)])

    def test_expression_completions_and_ordinary_overload_in_reverse_order(self):
        specs = '''type Pair is record Left, Right : Integer; end record;
function Read return Boolean;
function Read (Value : Integer := 1) return Integer;
function Read (Value : Float) return Float;
function Read (Value : Pair) return Pair;
function Read (Value : String) return String;
function Mark (Value : out Integer) return Character;'''
        bodies = '''function Mark (Value : out Integer) return Character is (')');
function Read (Value : String) return String is (Value & """; end P; function Fake");
function Read (Value : P.Pair) return P.Pair is
  (Left => Integer'Max ((Value.Left), Value.Right), Right => Value.Right);
function Read (Value : Float) return Float is begin return Value; end Read;
function Read
  (Value : in Standard.Integer := 1) return Standard.Integer is
  (if Value > 0 then Value else (1)) -- ); function Read return Boolean is
  with Post => (Read'Result > 0), Global => null;
function Read return Boolean is (True);'''
        self.assertEqual(self.reconcile(specs, bodies), [(n, None) for n in (11, 7, 6, 4, 3, 2)])

    def test_expression_profile_mismatches_have_specific_omissions(self):
        spec = 'function F (Left, Right : Integer := 1) return Boolean;'
        body = 'function F (Left, Right : Integer := 1) return Boolean is (Left = Right);'
        for mutated, reason in (
                (body.replace('Left', 'First'), 'implementation-expression'),
                (body.replace('Left, Right', 'Right, Left'), 'implementation-expression'),
                (body.replace(': Integer', ': out Integer'), 'implementation-expression'),
                (body.replace(': Integer', ': Natural'), 'no-conformant-direct-body'),
                (body.replace('return Boolean', 'return Integer'), 'no-conformant-direct-body'),
                (body.replace(':= 1', ':= 2'), 'implementation-expression'),
                (body.replace(':= 1', ':= Default'), 'implementation-expression'),
                ('subtype Integer is Float;\n' + body, 'implementation-expression'),
                (body + '\n' + body, 'ambiguous-body-candidates'),
                (body + '\n' + body.replace(': Integer', ': Unknown'), 'ambiguous-body-candidates'),
                ('package Hidden is\n' + body + '\nend Hidden;', 'no-conformant-direct-body'),
                ('pragma Convention (C, F);\n' + body, 'foreign-or-unsupported-convention'),
                (body.replace('is (Left = Right)', 'is separate'), 'implementation-separate'),
                (body.replace('is (Left = Right)', 'renames G'), 'implementation-renaming')):
            with self.subTest(mutated=mutated):
                self.assertEqual(self.reconcile(spec, mutated), [(None, reason)])
        self.assertEqual(self.reconcile(spec.replace(':= 1', ':= Default'), body),
                         [(None, 'unsupported-or-unresolved-profile')])
        self.assertEqual(self.reconcile(spec + ' pragma Import (Intrinsic, F);', body),
                         [(None, 'foreign-or-unsupported-convention')])
        self.assertEqual(self.reconcile(body, body), [(None, 'specification-expression')])
        self.assertEqual(self.reconcile(spec + '\nprivate\n' + body, ''),
                         [(None, 'ambiguous-specification-candidates')])

    def test_expression_payload_and_aspect_omissions(self):
        head = 'function F return Integer'
        for tail, form in (
                ('is (declare X : constant Integer := 1; begin X);', 'expression-boundary'),
                ('is (G ((X; Y)));', 'expression-boundary'),
                ('is ();', 'expression-boundary'),
                ('is (1) with Inline;', 'aspects'),
                ('is (1) with Post => True, Convention => C;', 'aspects'),
                ('is (1) with Post => True, Post => False;', 'aspects'),
                ("is (1) with Post'Class => True;", 'aspects'),
                ('is (1) with Post => (declare X : constant Boolean := True; begin X);', 'aspects'),
                ('with Post => True is (1);', 'aspects')):
            with self.subTest(tail=tail):
                source = head+' '+tail
                parsed = parse_unit('package body P is\n'+source+'\nend P;', body=True)
                self.assertEqual(parsed.headers[0].form, form)
                self.assertEqual(self.reconcile(head+';', source), [(None, 'implementation-expression')])
                self.assertEqual(self.reconcile(source, ''), [(None, 'specification-expression')])
        # Leading aspects unsupported by the released walker still have their
        # own reasons. Do not normalize all aspect-related omissions.
        leading = head + ' with Inline is (1);'
        self.assertEqual(self.reconcile(head+';', leading), [(None, 'implementation-aspects')])
        self.assertEqual(self.reconcile(leading, ''), [(None, 'specification-aspects')])

    def test_malformed_expression_termination_does_not_scan_to_next_declaration(self):
        for tail in ('is (1', 'is ((1);', 'is (1] );', 'is ("unterminated);',
                     'is (1)', 'is (1) Other', 'is (1) with Post =>', 'is (1) with Post => ;',
                     'is (1) with Post => True,', 'is (1) with Post => True for X\'Size use 32;'):
            with self.subTest(tail=tail):
                text = 'package body P is\nfunction F return Integer '+tail
                self.assertIsNone(parse_unit(text+'\nfunction G return Integer is (2);\nend P;', body=True))

    def test_reverse_line_collision_matrix(self):
        ordinary = 'ambiguous-reverse-destination'
        expression = 'implementation-expression'
        for layout, forms, omissions in (
                ('separate', 'OE', [None, None]),
                ('same', 'OE', [None, expression]),
                ('same', 'OO', [ordinary, ordinary]),
                ('same', 'EE', [expression, expression]),
                ('same', 'OEOE', [ordinary, expression, ordinary, expression])):
            for reverse_specs, reverse_bodies, reverse_native in product((False, True), repeat=3):
                with self.subTest(layout=layout, forms=forms, spec=reverse_specs,
                                  body=reverse_bodies, native=reverse_native):
                    names = list('FGHI'[:len(forms)])
                    specs = names[::-1] if reverse_specs else names
                    bodies = names[::-1] if reverse_bodies else names
                    heads = {n: f'function {n} return Integer' for n in names}
                    tails = {n: f'is begin return 1; end {n};' if f == 'O' else 'is (2);'
                             for n, f in zip(names, forms)}
                    reasons = dict(zip(names, omissions))
                    actual = self.reconcile('\n'.join(heads[n]+';' for n in specs),
                        (' ' if layout == 'same' else '\n').join(heads[n]+' '+tails[n] for n in bodies),
                        reverse_native=reverse_native)
                    self.assertEqual(actual, [(None, reasons[n]) if reasons[n] else
                                     (2 if layout == 'same' else 2+bodies.index(n), None) for n in specs])

    def test_expression_overload_ambiguity_retains_released_reasons_in_both_orders(self):
        integer = 'function F (Value : Integer) return Integer'
        floating = 'function F (Value : Float) return Float'
        for reverse_specs, reverse_bodies, reverse_native in product((False, True), repeat=3):
            specs = [integer, floating][::(-1 if reverse_specs else 1)]
            for variant, reason in (
                    (integer+' is (Value);', None),
                    (integer+' is (Value);\n'+integer.replace(': Integer', ': Unknown')+
                     ' is (declare X : constant Integer := 1; begin X);', 'ambiguous-body-candidates'),
                    (integer.replace(': Integer', ': Unknown')+' is (1);', 'implementation-expression')):
                bodies = [variant, floating+' is (Value);'][::(-1 if reverse_bodies else 1)]
                lines = [2, 2+len(bodies[0].splitlines())]
                expected = {integer: (None, reason) if reason else (lines[reverse_bodies], None),
                            floating: (lines[not reverse_bodies], None)}
                with self.subTest(spec=reverse_specs, body=reverse_bodies, native=reverse_native, reason=reason):
                    self.assertEqual(self.reconcile(';\n'.join(specs)+';', '\n'.join(bodies),
                        reverse_native=reverse_native), [expected[s] for s in specs])

    def test_full_profile_names_modes_defaults_and_shadowing(self):
        spec = 'type T is new Integer;\nprocedure Poke (Value : in T := 1);'
        accepted = 'procedure Poke (Value : P.T := 1) is begin null; end;'
        self.assertEqual(self.reconcile(spec, accepted), [(2, None)])
        for body in (accepted.replace('Value', 'Other'), accepted.replace(' := 1', ' := 2'),
                     accepted.replace(' := 1', ''), accepted.replace(': P.T', ': in out P.T'),
                     'type T is new Float;\n' + accepted.replace('P.T', 'T'),
                     'package P renames Something;\n' + accepted):
            with self.subTest(body=body):
                self.assertIsNone(self.reconcile(spec, body)[0][0])
        self.assertIsNone(self.reconcile(spec.replace(':= 1', ':= Constant_Name'), accepted)[0][0])
        self.assertIsNone(self.reconcile('procedure Poke (Value : P.T);\ntype T is new Integer;',
                                         accepted)[0][0])

    def test_unsupported_forms_and_nested_helpers_are_not_targets(self):
        specs = '''procedure Ab is abstract;
procedure Do_Nothing is null;
procedure Alias renames Target;
procedure External; pragma Import (C, External);
procedure Local;
function Expression return Integer is (1);
procedure Instantiate is new Other;
procedure Subunit;
procedure Target (X : Integer);
procedure No_Implementation;
procedure Ambiguous (X : Integer);'''
        bodies = '''-- procedure Local is begin null; end Local;
Fake : constant String := "procedure Local is begin null; end Local;";
procedure Helper is
   procedure Local is begin null; end Local;
begin
   declare
      procedure Local is begin null; end Local;
   begin null; end;
end Helper;
procedure Subunit is separate;
procedure Target (X : Float); -- unrelated forward declaration
procedure Target (X : Float) is begin null; end Target;
procedure Target (X : Integer) is begin null; end Target;
procedure Ambiguous (X : Integer) is begin null; end Ambiguous;
procedure Ambiguous (X : Local_Unknown);'''
        result = self.reconcile(specs, bodies)
        self.assertEqual(result[8], (14, None))
        self.assertEqual([reason for _, reason in result], [
            'specification-abstract', 'specification-null', 'specification-renaming',
            'foreign-or-unsupported-convention', 'no-conformant-direct-body',
            'specification-expression', 'specification-instance', 'implementation-separate',
            None, 'no-conformant-direct-body', 'ambiguous-body-candidates'])

    def test_duplicate_bodies_and_same_profile_forward_do_not_win_by_order(self):
        full = 'procedure Run (Value : Integer) is begin null; end Run;'
        for other in (full, 'procedure Run (Value : Integer);'):
            self.assertEqual(self.reconcile('procedure Run (Value : Integer);', full+'\n'+other),
                             [(None, 'ambiguous-body-candidates')])
        self.assertEqual(self.reconcile('procedure Run (Value : Integer);\nprivate\n'
                                        'procedure Run (Value : Unresolved);', full),
                         [(None, 'ambiguous-specification-candidates')])

    def test_contract_aspects_do_not_mask_an_import(self):
        spec = 'procedure Run (Value : Integer) with Pre => Value > 0'
        body = 'procedure Run (Value : Integer) is begin null; end;'
        self.assertEqual(self.reconcile(spec+';', body), [(2, None)])
        self.assertEqual(self.reconcile(spec+', Import;', body), [(None, 'specification-aspects')])

    def test_unknown_or_multiunit_scope_not_recovered(self):
        for raw in ('separate (Parent) package body P is end P;',
                    'package body Other is package body P is end P; end Other; package body P is end;',
                    'package body P is procedure F is end F; end P;',
                    'package body P is begin select delay 1.0; end select; end P;',
                    'package body P is procedure F is begin null; end Wrong; end P;'):
            with self.subTest(raw=raw):
                self.assertIsNone(parse_unit(raw, body=True))


class BodyPublication(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture(); self.addCleanup(self.fx.cleanup)
        self.root, self.site = self.fx.root, self.fx.site
        self.path = self.root/'src/implementation.adb'  # intentionally not named like the spec
        self.payload = ('\t-- <script onload="evil"> &amp; {{ /tmp/secret\r\n'
                        'package body OpenCV.Core is\r\n'
                        '   function Convert\r\n'
                        '     (Source : in Mat) return Mat is\r\n'
                        '   begin\r\n'
                        '      return Source;\r\n'
                        '   end Convert;\r\n'
                        'end OpenCV.Core;').encode()
        self.path.write_bytes(self.payload)
        source = packages(self.fx.config)
        specs, bodies, _ = inventory(self.fx.config, source)
        self.data = dict(schema_version=2, mode=MODE, files=hashes(self.site), sources=specs,
                         bodies=body_evidence(source, bodies))
        self.config = self.pin(self.data)

    def pin(self, data):
        raw = sorted_json(data).encode()
        (self.root/'native.json').write_bytes(raw)
        return replace(self.fx.config, source_view=dict(schema_version=2, mode=MODE,
                       native_manifest='native.json', native_manifest_sha256=digest(raw)))

    def test_expression_overloads_reciprocate_and_resealed_destinations_are_rejected(self):
        spec_path = self.root/'src/opencv-core.ads'
        spec_path.write_text(spec_path.read_text().replace('end OpenCV.Core;',
            '   function Convert (Source : Float32_Value) return Float32_Value;\nend OpenCV.Core;'))
        api = next(p for p in (self.site/'api').glob('*.html') if '<h1>OpenCV.Core</h1>' in p.read_text())
        extra = ('<h4 id=' + 'd'*64 + '>Convert</h4><pre class=ada-code-snippet><code>'
                 'function Convert (Source : Float32_Value) return Float32_Value\n</code></pre>')
        api.write_text(api.read_text().replace('</body>', extra+'</body>'))
        self.path.write_text('''package body OpenCV.Core is
   function Convert (Source : Float32_Value) return Float32_Value is
     (Source + 1.0);
   function Convert (Source : Mat) return Mat is
     (Source);
end OpenCV.Core;''')
        src = packages(self.config); specs, bodies, _ = inventory(self.config, src)
        cfg = self.pin(self.data | dict(files=hashes(self.site), sources=specs, bodies=body_evidence(src, bodies)))
        enhance(cfg, self.site); verify(cfg, self.site)
        mp = self.site/'api/presentation.json'; pristine = mp.read_bytes()
        data = json.loads(pristine); identity = data['source_view']
        spec = next(f for f in identity['files'] if f['package'] == 'OpenCV.Core')
        calls = [d for d in spec['declarations'] if d['kind'] == 'function']
        self.assertEqual([(e['line'], e['body_line']) for e in calls], [(4, 4), (5, 2)])
        body = identity['bodies'][0]['page']; api_name = api.relative_to(self.site).as_posix()
        self.assertIn('href="opencv-core.ads.html#L5">View specification at line 5', (self.site/body).read_text())
        self.assertIn('href="implementation.adb.html#L2">View body at line 2', (self.site/spec['page']).read_text())
        for lines in ((5, 2), (2, 4)):
            with self.subTest(lines=lines):
                baseline = api.read_bytes()
                replacements = dict(zip((b'4', b'2'), (str(n).encode() for n in lines)))
                forged = re.sub(rb'(?<=implementation\.adb\.html#L)[24]',
                                lambda m: replacements[m[0]], baseline)
                api.write_bytes(forged)
                for entry, n in zip(calls, lines):
                    entry['body_line'] = n
                data['output_sha256'][api_name] = digest(forged)
                mp.write_text(sorted_json(data))
                with self.assertRaisesRegex(EnhancementError, 'source-view ownership/link inventory mismatch'):
                    verify(cfg, self.site)
                api.write_bytes(baseline)
        mp.write_bytes(pristine); verify(cfg, self.site)


    def test_complete_pages_exact_links_restoration_and_idempotence(self):
        pristine = hashes(self.site)
        second = self.root/'second'; shutil.copytree(self.site, second)
        source = packages(self.config)
        self.assertEqual(inventory(self.config, source),
                         inventory(self.config, dict(reversed(list(source.items())))))
        result = enhance(self.config, self.site)
        self.assertEqual(result['body_pages'], 1)
        self.assertEqual(result['body_operation_links'], 1)
        identity = json.loads((self.site/'api/presentation.json').read_bytes())['source_view']
        body = identity['bodies'][0]
        parsed = Text((self.site/body['page']).read_text())
        self.assertEqual(parsed.text.encode(), self.payload)
        self.assertEqual(parsed.lines, ['L'+str(i) for i in range(1, 9)])
        self.assertEqual(body['sha256'], digest(self.payload))
        self.assertNotIn(b'<script', (self.site/body['page']).read_bytes())
        spec = next(f for f in identity['files'] if f['package'] == 'OpenCV.Core')
        link = next(e for e in spec['declarations'] if e['name'].endswith('.Convert'))
        self.assertEqual(link['body_line'], 3)
        self.assertIn('href="implementation.adb.html#L3"', (self.site/spec['page']).read_text())
        self.assertIn(f'href="opencv-core.ads.html#L{link["line"]}"', (self.site/body['page']).read_text())
        native = next(p for p in (second/'api').glob('*.html') if '<h1>OpenCV.Core</h1>' in p.read_text())
        pkg = source['opencv.core']; raw = native.read_bytes().decode()
        linked = enhance_page(raw, pkg, spec['declarations'], spec['source'], schema=2)
        self.assertEqual(enhance_page(linked, pkg, spec['declarations'], spec['source'], schema=2,
                                      restore=True).encode(), native.read_bytes())
        self.assertEqual(hashes(second), pristine)
        self.assertEqual(preserve_native(identities(second), self.site,
                                         config=self.config, pristine=second)['status'], 'preserved')
        enhanced = self.site/'api'/native.name
        valid = enhanced.read_bytes()
        enhanced.write_bytes(valid.replace(b'implementation.adb.html#L3', b'implementation.adb.html#L4'))
        with self.assertRaises(EnhancementError):
            preserve_native(identities(second), self.site, config=self.config, pristine=second)
        enhanced.write_bytes(valid)
        enhance(self.config, second)
        self.assertEqual(hashes(self.site), hashes(second))
        verify(self.config, self.site); enhance(self.config, self.site)
        self.assertEqual(hashes(self.site), hashes(second))
        self.assertEqual(self.path.read_bytes(), self.payload)

    def test_unrelated_private_and_subunit_files_not_published(self):
        (self.root/'src/private.ads').write_text('private package Hidden is end Hidden;')
        (self.root/'src/private.adb').write_text('package body Hidden is end Hidden;')
        (self.root/'src/unselected.adb').write_text('package body Dependency is end Dependency;')
        (self.root/'src/subunit.adb').write_text('separate (OpenCV.Core) procedure Inner is begin null; end;')
        self.assertEqual(enhance(self.config, self.site)['body_pages'], 1)

    def test_replaced_wrong_missing_duplicate_case_colliding_and_symlink_bodies(self):
        for other in (b'package body Wrong is end Wrong;', self.payload + b'\r\n-- change',
                      self.payload + b'\r\nprocedure Second is begin null; end;'):
            self.path.write_bytes(other)
            with self.assertRaises(EnhancementError): enhance(self.config, self.site)
        self.path.unlink()
        with self.assertRaises(EnhancementError): enhance(self.config, self.site)
        self.path.write_bytes(self.payload)
        for name, raw in (('duplicate.adb', self.payload), ('Implementation.adb', self.payload),
                          ('broken.adb', b'package body OpenCV.Core is (')):
            extra = self.path.with_name(name); extra.write_bytes(raw)
            with self.assertRaises(EnhancementError): enhance(self.config, self.site)
            extra.unlink()
        extra = self.path.with_name('link.adb'); extra.symlink_to(self.path)
        with self.assertRaises(EnhancementError): enhance(self.config, self.site)
        extra.unlink()
        folder = self.root/'foreign'; folder.mkdir(); self.path.rename(folder/self.path.name)
        with self.assertRaisesRegex(EnhancementError, 'directory ownership conflict'):
            inventory(replace(self.config, sources=('src', 'foreign')), packages(self.config))

    def test_evidence_contract_and_forged_ownership(self):
        config_file = self.root/'project.toml'; text = config_file.read_text()
        def loaded(options):
            config_file.write_text(text + '\n[source_view]\n' + '\n'.join(
                f'{k} = {json.dumps(v)}' for k, v in options.items()))
            return load(self.root, config_file.name)
        self.assertEqual(loaded(self.config.source_view).source_view, self.config.source_view)
        for change in ({'schema_version': 1}, {'mode': 'public-specifications'}, {'unknown': 1}):
            with self.assertRaises(EnhancementError): loaded(self.config.source_view | change)
        for field, forged in (('bodies', {}), ('unknown', {}), ('mode', 'public-specifications'),
                              ('bodies', {'src/implementation.adb': dict(package='OpenCV.Core.Sparse',
                                                                       sha256=digest(self.payload))}),
                              *[('bodies', {p: next(iter(self.data['bodies'].values()))}) for p in (
                                  'src/../src/implementation.adb', 'src/implementation%2eadb',
                                  'src/implementation&#46;adb', 'src//implementation.adb')]):
            with self.subTest(field=field, forged=forged):
                config = self.pin(self.data | {field: forged})
                with self.assertRaises(EnhancementError): enhance(config, self.site)

    def test_native_bytes_are_not_normalized_before_pinning(self):
        target = self.site/'api/index.html'
        raw = target.read_bytes().replace(b'<iframe', b'\r\n<iframe', 1)
        target.write_bytes(raw)
        with self.assertRaisesRegex(EnhancementError, 'independently pinned'):
            enhance(self.config, self.site)
        self.config = self.pin(self.data | {'files': self.data['files'] | {'api/index.html': digest(raw)}})
        enhance(self.config, self.site); verify(self.config, self.site)
        original = json.loads((self.site/'api/presentation.json').read_bytes())['original_api_html']
        self.assertEqual(original['api/index.html'].encode(), raw)

    def test_resealed_pages_wrong_existing_lines_source_script_and_resources(self):
        enhance(self.config, self.site)
        mp = self.site/'api/presentation.json'; original = mp.read_bytes(); data = json.loads(original)
        body = data['source_view']['bodies'][0]['page']
        api = next(n for n in data['original_api_html'] if '<h1>OpenCV.Core</h1>' in data['original_api_html'][n])
        raw = (self.site/body).read_bytes(); native = (self.site/api).read_bytes()
        for name, baseline, payload in (
                (api, native, native.replace(b'implementation.adb.html#L3', b'implementation.adb.html#L4')),
                (body, raw, raw.replace(b'id="L3"', b'id="L4"', 1)),
                (body, raw, raw.replace(b'id="L3"', b'id="TEMP"').replace(
                    b'id="L4"', b'id="L3"').replace(b'id="TEMP"', b'id="L4"')),
                (body, raw, raw.replace(b'return</span>', b'raise</span>', 1)),
                (body, raw, raw.replace(b'</nav>', b'<a href="https://evil.invalid/">x</a></nav>')),
                (body, raw, raw.replace(b'</head>', b'<script src="extra.js"></script></head>')),
                (body, raw, raw.replace(b'</head>', b'<link rel="stylesheet" href="extra.css"></head>')),
                (body, raw, raw.replace(b'<pre ', b'<pre onclick="alert(1)" ')),
                (body, raw, re.sub(rb'(\.ads\.html#L)\d+', rb'\g<1>999', raw, count=1))):
            self.assertNotEqual(payload, baseline)
            (self.site/name).write_bytes(payload)
            resealed = data | {'output_sha256': data['output_sha256'] | {name: digest(payload)}}
            mp.write_text(sorted_json(resealed))
            with self.assertRaises(EnhancementError): verify(self.config, self.site)
            (self.site/name).write_bytes(baseline)
        data['source_view']['bodies'][0]['package'] = 'OpenCV.Core.Sparse'
        mp.write_text(sorted_json(data))
        with self.assertRaises(EnhancementError): verify(self.config, self.site)
        mp.write_bytes(original)
        extra = (self.site/body).with_name('extra.adb.html'); extra.write_bytes(raw)
        with self.assertRaises(EnhancementError): verify(self.config, self.site)
        forged = json.loads(original)
        forged['original_api_html'][extra.relative_to(self.site).as_posix()] = raw.decode()
        mp.write_text(sorted_json(forged))
        with self.assertRaisesRegex(EnhancementError, 'original HTML inventory'):
            verify(self.config, self.site)
        mp.write_bytes(original)
        extra.unlink(); (self.site/body).unlink()
        with self.assertRaises(EnhancementError): verify(self.config, self.site)


class CompilerExpressionControls(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gnatmake'), 'optional GNAT compiler not installed')
    def test_collision_fixture_defining_tokens(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
            control = importlib.import_module('qualify_expression_compatibility')
        for variant in ('additions', 'omissions'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as temp:
                work = Path(temp); sources = work/'src'; sources.mkdir()
                shutil.copyfile(control.FIXTURE/control.SPEC, sources/control.SPEC)
                folder = control.FIXTURE if variant == 'additions' else control.FIXTURE/'omissions'
                shutil.copyfile(folder/control.BODY, sources/control.BODY)
                control.compile_fixture(sources, work)

    @unittest.skipUnless(shutil.which('gnatmake'), 'optional GNAT compiler not installed')
    def test_expression_overload_defining_tokens(self):
        fixture = Path(__file__).resolve().parent/'fixtures/expression-completions'
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c',
                            str(fixture/'expression_fixture.adb')], cwd=temp, check=True)
            ali = (Path(temp)/'expression_fixture.ali').read_text()
        spec_name, body_name = 'expression_fixture.ads', 'expression_fixture.adb'
        deps = re.findall(r'^D (\S+)', ali, re.M)
        self.assertEqual(deps.count(spec_name), 1)
        self.assertEqual(deps.count(body_name), 1)
        spec_index, body_index = deps.index(spec_name)+1, deps.index(body_name)+1
        part = ali.split(f'\nX {spec_index} {spec_name}\n')[1].split('\nX ')[0]
        matches = re.findall(r'^(\d+)V13\*(\w+)[^\n]*?\b'+str(body_index)+r'\|(\d+)b13\b', part, re.M)
        self.assertEqual([(int(s), name, int(b)) for s, name, b in matches], [
            (6, 'Read', 19), (7, 'Read', 15), (8, 'Read', 10), (9, 'Read', 7),
            (10, 'Read', 4), (11, 'Mark', 2), (12, 'Local_Declaration', 21), (13, 'Inline_Completion', 24)])
        spec = parse_unit((fixture/spec_name).read_text(), body=False)
        body = parse_unit((fixture/body_name).read_text(), body=True)
        native = [SimpleNamespace(declaration=SimpleNamespace(kind=h.kind, name=h.name, source_line=h.line),
                                  section=SimpleNamespace(anchor=str(h.line))) for h in spec.headers]
        self.assertEqual(list(reconcile(spec, native, spec, body, {}).values()), [
            (19, None), (15, None), (10, None), (7, None), (4, None), (2, None),
            (None, 'implementation-expression'), (None, 'specification-aspects'),
            (None, 'specification-expression')])