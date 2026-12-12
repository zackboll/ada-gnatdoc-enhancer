"""Body-only grammatical, conformance and additive compatibility controls."""
from pathlib import Path
from types import SimpleNamespace
import unittest

from ada_gnatdoc_enhancer.body_destinations import reconciliation
from ada_gnatdoc_enhancer.body_inventory import parse_unit
from ada_gnatdoc_enhancer.profiles import callable_profile, expression_profile, tokens


FIXTURE = Path(__file__).resolve().parent/'fixtures/body-profile-conformance'
OMITTED = (None, 'unsupported-or-unresolved-profile')
BODY = ' is begin null; end;'


def run(spec, body, *, extras=(), reverse=False):
    implementation = parse_unit(body, body=True)
    specification = parse_unit(spec, body=False)
    if specification is None or implementation is None:
        raise ValueError('test declarations did not establish an Ada package boundary')
    sources = {specification.name: specification}
    for text in extras:
        unit = parse_unit(text, body=False)
        if unit is None:
            raise ValueError('test context did not establish an Ada package boundary')
        sources[unit.name] = unit
    operations = [SimpleNamespace(declaration=SimpleNamespace(kind=h.kind, name=h.name, source_line=h.line),
                                  section=SimpleNamespace(anchor=f'{h.name}:{h.line}'))
                  for h in specification.headers if h.public]
    if reverse:
        operations.reverse()
        specification.headers.reverse()
        implementation.headers.reverse()
        sources = dict(reversed(list(sources.items())))
    return reconciliation(SimpleNamespace(name=specification.name), operations, specification, implementation, sources)


def single(spec, body=None, *, declarations='', shadow='', context='', extras=()):
    return list(run(context + 'package P is\n' + declarations + '\n' + spec + ';\nend P;',
                    'package body P is\n' + shadow + '\n' + (body if body is not None else spec) + BODY +
                    '\nend P;', extras=extras)[2].values())[-1]


class ProfileControls(unittest.TestCase):
    def test_fixture_full_correspondence_and_order(self):
        spec, body, extra = ((FIXTURE/name).read_text() for name in (
            'profile_conformance.ads', 'profile_conformance.adb', 'profile_shadow.ads'))
        released, raw, final = result = run(spec, body, extras=[extra])
        self.assertEqual(result, run(spec, body, extras=[extra], reverse=True))
        self.assertEqual(released['ordinary:18'], (7, None))
        self.assertEqual(released['expression_body:19'], (6, None))
        self.assertEqual({k: v for k, v in final.items() if v != released[k]}, {
            'literals:8': (49, None), 'named:9': (43, None), 'class_wide:10': (39, None),
            'visit:11': (35, None), 'visit:12': (31, None),
        })
        self.assertEqual({k: (v, final[k]) for k, v in raw.items() if v != final[k]}, {
            'respelling:14': ((None, 'unsupported-or-nonconformant-body-profile'), OMITTED),
        })

    def test_literals(self):
        for default in ('0', '1_024', '0.01', '1_000.0_1', '""', '"a""b"'):
            with self.subTest(default=default):
                self.assertEqual(single(f'procedure F (Value : T := {default})', declarations='type T is private;'),
                                 (3, None))
        for first, second in [('1.0', '1.00'), ('"Ada"', '"ada"'), ('"a"', '"a "'),
                              ('1_024', '1024')]:
            with self.subTest(first=first, second=second):
                self.assertEqual(single(f'procedure F (Value : Float := {first})',
                                        f'procedure F (Value : Float := {second})'), OMITTED if '.' in first or
                                 first.startswith('"') else (None, 'unsupported-or-nonconformant-body-profile'))
        for default in ('1.0E0', '2#1.0#', '-1.0', '1.0 + 0.0', '"a" & "b"',
                        'Float\'(1.0)', 'Make (1.0)', '(others => 0.0)'):
            with self.subTest(default=default):
                self.assertEqual(single(f'procedure F (Value : Float := {default})'), OMITTED)
        self.assertEqual(single('procedure F (Value : Float := 1.0)', shadow='type Float is digits 6;'), OMITTED)

    def test_named_defaults(self):
        for declaration, prelude in (
                ('B : Standard.Boolean := TRUE', ''), ('B : Boolean := False', ''),
                ('N : Integer := Count', 'Count : constant Standard.Integer := 4;'),
                ('N : Mode := Auto', "type Mode is (Auto, Manual, 'x');")):
            with self.subTest(declaration=declaration):
                self.assertEqual(single(f'procedure F ({declaration})', declarations=prelude), (3, None))
        for declaration, prelude, shadow in (
                ('B : Boolean := False', '', 'function False return Boolean is (True);'),
                ('B : Boolean := False', 'type Boolean is (False, True);', 'False : constant P.Boolean := True;'),
                ('N : Integer := Count', 'Count : constant Integer := 4;', 'Count : constant Integer := 5;'),
                ('N : Integer := Count', 'Count : constant Integer;', 'Count : constant Integer := 5;'),
                ('N : Integer := Count', 'Count : constant := 5;', ''),
                ('N : Integer := Count', 'Count : Integer := 5;', ''),
                ('N : Integer := P.Count', 'Count : constant Integer := 4;', ''),
                ('N : Integer := Count (1)', 'function Count (X : Integer) return Integer;', ''),
                ('N : Integer := Count', 'function Count return Integer;', ''),
                ('Count : Integer; N : Integer := Count', 'Count : constant Integer := 4;', ''),
                ('N : Mode := Auto', 'type Mode is (Auto, Manual); type Other is (Auto, Slow);', ''),
                ('N : Mode := Auto', 'type Mode is (Auto, Manual);', 'function Auto return Mode is (Manual);')):
            with self.subTest(declaration=declaration, prelude=prelude, shadow=shadow):
                self.assertEqual(single(f'procedure F ({declaration})', declarations=prelude, shadow=shadow), OMITTED)
        external = 'package Extra is Count : constant Integer := 4; end Extra;'
        self.assertEqual(single('procedure F (N : Integer := Count)', context='with Extra; use Extra;\n',
                                extras=(external,)), OMITTED)

    def test_class_wide(self):
        types = 'type Item is tagged null record;'
        header = "procedure F (Data : Item'Class)"
        self.assertEqual(single(header, "procedure F (Data : P.Item'CLASS)", declarations=types), (3, None))
        for bad in ('Item', "Item'Base", "Other'Class", "Q.Item'Class", "P.Item'Class (1)"):
            with self.subTest(mark=bad):
                self.assertEqual(single(header, f'procedure F (Data : {bad})', declarations=types), OMITTED)
        for shadow in ('type Item is tagged null record;', 'Item : Integer;', 'type Mode is (Item, Other);',
                       'type Mode is (Item, Other) with Size => 8;'):
            self.assertEqual(single(header, declarations=types, shadow=shadow), OMITTED)
        self.assertEqual(single(header, declarations=types + ' type Item is tagged null record;'), OMITTED)
        self.assertEqual(single("procedure F (Item : Integer; Data : Item'Class)", declarations=types), OMITTED)

    def test_anonymous_access_profiles(self):
        header = 'procedure F (Callback : not null access protected function (V : in out Integer; N : Float) return Boolean)'
        self.assertEqual(single(header, header.replace('in out Integer', 'in out Standard.Integer')), (3, None))
        self.assertEqual(single('procedure F (Callback : access procedure)'), (3, None))
        for bad in (header.replace('not null ', ''), header.replace('protected ', ''), header.replace('V :', 'W :'),
                    header.replace('in out ', 'in '), header.replace('Integer', 'Float'),
                    header.replace('Boolean', 'Integer'), header.replace('V : in out Integer; N : Float',
                                                                       'N : Float; V : in out Integer'),
                    'procedure F (Callback : access Integer)',
                    'procedure F (Callback : access procedure (Another : access procedure))',
                    'procedure F (Callback : access procedure (V : Integer := 0))',
                    'procedure F (Callback : access function (V : Integer) return Unknown)',
                    'procedure F (Callback : access procedure (V, V : Integer))',
                    'procedure F (Callback : access procedure (Integer : Float; V : Integer))',
                    'procedure F (Callback : access function (Integer : Float) return Integer)',
                    'procedure F (Integer : Float; Callback : access function return Integer)'):
            with self.subTest(bad=bad):
                self.assertEqual(single(header, bad), OMITTED)
                if 'Callback : access' in bad and ('protected' not in bad or 'unknown' in bad.lower()):
                    self.assertEqual(single(bad), OMITTED)

    def test_raw_collision_is_not_published(self):
        ordinary = 'procedure Ordinary (N : Integer)'
        expression = 'function Expression return Integer'
        extended = 'procedure Extended (N : Float := 1.0)'
        spec = 'package P is\n' + ';\n'.join((ordinary, expression, extended)) + ';\nend P;'
        for old, prior in ((ordinary+BODY, 'ordinary:2'), (expression+' is (1);', 'expression:3')):
            body = 'package body P is\n' + old + ' ' + extended + BODY + '\nend P;'
            released, raw, final = run(spec, body)
            self.assertEqual(released[prior], (2, None))
            self.assertNotEqual(raw, final)
            self.assertEqual(final, released)
        another = 'procedure Another (N : Integer)'
        spec = spec.replace('end P;', another + ';\nend P;')
        body = ('package body P is\n' + ordinary + BODY + ' ' + another + BODY + ' ' + extended + BODY +
                '\nend P;')
        released, _, final = run(spec, body)
        self.assertEqual(released['ordinary:2'], (None, 'ambiguous-reverse-destination'))
        self.assertEqual(released, final)

    def test_unsupported_body_reasons_unchanged_and_no_e10(self):
        self.assertEqual(single('procedure F (N : Float := 1.0)', shadow='procedure F (Other : aliased Float)' + BODY),
                         OMITTED)
        released, raw, final = run('package P is\nfunction F (N : Float := 1.0) return Float;\nend P;',
            'package body P is\nfunction F (N : Float := 1.0) return Float is (declare M : Float := N; begin M);\nend P;')
        self.assertEqual(raw['f:2'], (None, 'implementation-expression'))
        self.assertEqual(final, released)

    def test_native_grammar_did_not_change(self):
        for formal in ("V : T'Class", 'V : access procedure (X : Integer)'):
            self.assertIsNone(callable_profile(tokens(f'procedure F ({formal});')))
            self.assertIsNone(expression_profile(tokens(f'function F ({formal}) return Integer is (0);')))