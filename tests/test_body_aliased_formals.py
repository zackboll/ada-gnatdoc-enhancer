"""E7 profile identity and conservative blocker resolution, without GNAT."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

from ada_gnatdoc_enhancer.body_destinations import AMBIGUOUS, BODY_RULES, PACKAGE_RULES
from ada_gnatdoc_enhancer.body_profiles import Binder, ClassWide, Formal
from ada_gnatdoc_enhancer.profiles import tokens
from test_body_package_resolution import PARENT, TYPES, complete, run


class AliasedFormals(unittest.TestCase):
    def bind(self, profile):
        return Binder(lambda mark: '.'.join(t for t in mark if t != '.'),
                      lambda *_: None, allow_aliased=True).profile(tokens(profile))

    def test_modes_groups_and_omitted_input(self):
        for prefix, mode in (('', 'in'), ('in ', 'in'), ('out ', 'out'), ('in out ', 'in out')):
            with self.subTest(prefix=prefix):
                h = f'procedure P (A, B : aliased {prefix}Integer)'
                self.assertEqual(self.bind(h).formals, (Formal('a', mode, 'integer', aliased=True),
                                                       Formal('b', mode, 'integer', aliased=True)))
                expanded = f'procedure P (A : aliased {mode} Integer; B : aliased {mode} Integer)'
                self.assertEqual(run(h+';', complete(expanded), rules=BODY_RULES).final, {'p:3': (3, None)})
                self.assertEqual(run(h+';', complete(expanded.replace('aliased ', '', 1)),
                                     rules=BODY_RULES).final['p:3'][0], None)
        self.assertEqual(self.bind("procedure P (A : aliased Item'Class)").formals[0].subtype, ClassWide('item'))

    def test_other_syntax_stays_unsupported(self):
        for tail in ('in aliased Integer', 'aliased aliased Integer', 'aliased out in Integer',
                     'aliased out Integer := 1', 'aliased not null Item', 'aliased access Integer',
                     'aliased access procedure', 'access procedure (B : aliased Integer)',
                     'aliased Item (1 .. 10)'):
            with self.subTest(tail=tail):
                self.assertIsNone(self.bind(f'procedure P (A : {tail})'))
        self.assertFalse(self.bind('procedure P (A : aliased Float := 1.0E+2)').resolved)
        self.assertTrue(self.bind('procedure P (A : aliased Float := 1.0)').resolved)

    def test_e2_and_e7_are_both_necessary(self):
        frame = 'procedure Close (Frame : in out Integer)'
        request = 'procedure Close (Request : in out Float)'
        spec = frame+';\n'+request+';'
        prefix = 'package C renames Lib.Types;\n'
        helper = 'procedure Close (Handle : aliased in out C.Item)'
        body = '\n'.join(map(complete, (helper, request, frame)))
        r = run(spec, prefix+body, rules=BODY_RULES)
        self.assertEqual(r, run(spec, prefix+body, rules=BODY_RULES, reverse=True))
        self.assertEqual(r.package_final, {'close:3': AMBIGUOUS, 'close:4': AMBIGUOUS})
        self.assertEqual(r.raw, r.final)
        self.assertEqual(r.final, {'close:3': (6, None), 'close:4': (5, None)})
        for anchor, subtype in [('close:3', 'integer'), ('close:4', 'float')]:
            witness, = r.blockers[anchor]
            self.assertEqual(witness.rules, ('E2', 'E7'))
            self.assertEqual(witness.header.line, 4)
            self.assertEqual(witness.profile.formals, (Formal('handle', 'in out', 'lib.types.item', aliased=True),))
            diff, = witness.differences
            self.assertEqual((diff.formal_index, diff.specification, diff.blocker),
                             (0, 'standard.'+subtype, 'lib.types.item'))
        for rules in (PACKAGE_RULES, BODY_RULES - {'E2'}):
            r = run(spec, prefix+body, rules=rules)
            self.assertEqual(r.raw, r.final)
            self.assertEqual(set(r.final.values()), {AMBIGUOUS})
            self.assertEqual(r.blockers, {})

    def test_unparsed_unknown_and_same_subtype_stay_plausible(self):
        public = 'procedure P (Value : in out Integer)'
        for before, helpers in (
                ('', ('Hidden : aliased Unknown',)),
                ('', ('Hidden : aliased in Integer',)),  # same subtype, different name/mode/aliasing
                ('', ('Value : aliased in out Integer',)),
                ('', ('Other : out Integer',)),
                ('', ('Hidden : access Float',)),  # legal Ada; deliberately unsupported
                ('', ('A : aliased Float; B : Unknown',)),
                ('', ('Hidden : aliased Float', 'Another : in Integer')),
                ('package C renames Lib.Types;\nC : Float;\n', ('Hidden : aliased C.Item',)),
                ('package Inner is package C renames Lib.Types; end Inner;\n', ('Hidden : aliased C.Item',)),
        ):
            with self.subTest(before=before, helpers=helpers):
                b = '\n'.join([complete(public), *(complete(f'procedure P ({h})') for h in helpers)])
                r = run(public+';', before+b, rules=BODY_RULES)
                self.assertEqual(r.raw, {'p:3': AMBIGUOUS})
                self.assertEqual(r.raw, r.final)
                self.assertEqual(r.blockers, {})


    def test_private_child_is_only_evidence_for_an_aliased_body_mark(self):
        public = 'procedure P (Value : Integer)'
        helper = complete('procedure P (Other : aliased A.Item)')
        body = 'package A renames Lib.Types;\n'+complete(public)+'\n'+helper
        private = 'private '+TYPES
        args = dict(extras=(PARENT,), private=(private,), spec_context='private with Lib.Types;', rules=BODY_RULES)
        r = run(public+';', body, **args)
        self.assertEqual(r, run(public+';', body, **args, reverse=True))
        self.assertEqual(r.final, {'p:3': (4, None)})
        self.assertEqual(r.blockers['p:3'][0].rules, ('E2', 'E7'))
        for change in (dict(spec_context='limited private with Lib.Types;'), dict(spec_context=''),
                       dict(private=(private, private)), dict(private=(private.replace('Item', 'Other_Item'),)),
                       dict(private=(private.replace('type Item is tagged null record', 'subtype Item is Integer'),)),
                       dict(rules=BODY_RULES - {'E2'})):
            with self.subTest(change=change):
                r = run(public+';', body, **(args | change))
                self.assertEqual(r.final, {'p:3': AMBIGUOUS})
        r = run(public+';', body.replace('aliased ', ''), **args)
        self.assertEqual(r.final, {'p:3': AMBIGUOUS})

    def test_distinct_owned_subtype_and_reservations(self):
        s = 'procedure P (Value : Integer)'
        helper = complete('procedure P (Value : aliased Float)')
        r = run(s+';', complete(s)+'\n'+helper, rules=BODY_RULES)
        self.assertEqual(r.final, {'p:3': (3, None)})
        self.assertEqual(r.blockers['p:3'][0].rules, ('E7',))
        for declarations, implementation in (
                ('procedure Old;', complete('procedure Old')),
                ('procedure Old;\nprocedure Also_Old;', complete('procedure Old')+' '+complete('procedure Also_Old')),
                ('function Old return Integer;', 'function Old return Integer is (1);'),
        ):
            with self.subTest(declarations=declarations):
                r = run(declarations+'\n'+s+';', implementation+' '+complete(s)+'\n'+helper, rules=BODY_RULES)
                p = next(k for k in r.final if k.startswith('p:'))
                self.assertEqual(r.final, r.package_final)
                self.assertEqual(r.final[p], AMBIGUOUS)
                self.assertNotEqual(r.raw[p], r.final[p])
                self.assertEqual(r.blockers, {})


@unittest.skipUnless(shutil.which('gnatmake'), 'optional GNAT compiler not installed')
class CompilerAliasedFormals(unittest.TestCase):
    def test_independent_gnat_profiles_and_rejections(self):
        scripts = Path(__file__).resolve().parents[1]/'scripts'
        sys.path.insert(0, str(scripts))
        try:
            from qualify_body_aliased_formals import compile_fixture
            with TemporaryDirectory() as work:
                report = compile_fixture(Path(work)/'compiler')
                self.assertEqual(len(report['profiles']), 6)
                self.assertEqual(len(report['rejected']), 7)
        finally:
            sys.path.pop(0)