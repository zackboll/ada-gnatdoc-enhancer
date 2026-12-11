"""BODY-003 research controls. Uses the released modules read-only."""
from pathlib import Path
import json
import shutil
import sys
import unittest
from types import SimpleNamespace

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import fixtures  # noqa: E402
import prototype as P  # noqa: E402
from ada_gnatdoc_enhancer import body_destinations as released  # noqa: E402
from ada_gnatdoc_enhancer.body_inventory import parse_unit  # noqa: E402

PARENT = ('package Lib is\nend Lib;', False)
SHARED = ('package Lib.Shared is\n   type Outcome is (Ok, Failed);\n   Limit : constant Integer := 1;\n'
          'end Lib.Shared;', False)
OTHER = ('package Lib.Other is\n   type Outcome is (Yes, No);\nend Lib.Other;', False)


def run(spec, body, *, flags=P.EXTENSIONS, extra=(SHARED, OTHER)):
    """Reconcile package Lib.P; return (released, additive) results in spec order."""
    units, facts, bunits, bfacts = {}, {}, {}, {}
    for text, is_body in (PARENT, (spec, False), (body, True), *extra):
        unit, fact = P.parse(text, body=is_body)
        fixtures.require(unit is not None and unit == parse_unit(text, body=is_body), 'unparsed', text)
        (bunits if is_body else units)[unit.name] = unit
        (bfacts if is_body else facts)[unit.name] = fact
    key = 'lib.p'
    decls = [(h.kind, h.name, h.line, str(h.line)) for h in units[key].headers if h.public]
    native = [SimpleNamespace(declaration=SimpleNamespace(kind=k, name=n, source_line=l),
                              section=SimpleNamespace(anchor=a)) for k, n, l, a in decls]
    base = released.reconcile(SimpleNamespace(name=key), native, units[key], bunits[key], units)
    plain, reserved0 = P.reconcile(key, decls, P.Scope(key, units, facts, bunits[key], bfacts[key]))
    fixtures.require(plain == base, 'prototype without flags differs from release')
    result, reserved = P.reconcile(key, decls, P.Scope(key, units, facts, bunits[key], bfacts[key], flags))
    merged, _ = P.additive(base, reserved0, result, reserved)
    return [base[a] for *_, a in decls], [merged[a] for *_, a in decls]


def head(decl):
    return 'with Lib.Shared;\nwith Lib.Other;\npackage Lib.P is\n' + decl + '\nend Lib.P;'


def body(decl, prefix=''):
    return 'package body Lib.P is\n' + prefix + decl + '\nend Lib.P;'


def linked(spec, implementation, prefix='', **kw):
    """Additive destination line of the first public callable (None = omitted)."""
    return run(head(spec), body(implementation, prefix), **kw)[1][0][0]


class Fixtures(unittest.TestCase):
    def test_lexical_oracle(self):
        fixtures.check()

    @unittest.skipUnless(shutil.which('gnatmake'), 'optional GNAT compiler not installed')
    def test_compiler_oracle(self):
        expected = json.loads(fixtures.EXPECTED.read_bytes())
        self.assertEqual({a: r['gnat'] for a, r in expected['callables'].items()}, fixtures.compiler())


class Rules(unittest.TestCase):
    def test_no_flags_is_released_behaviour(self):
        spec = 'procedure Open (Path : String := "");'
        ok = 'procedure Open (Path : String := "") is begin null; end;'
        self.assertIsNone(linked(spec, ok, flags=()))
        self.assertEqual(linked(spec, ok), 2)

    def test_literal_defaults_require_identical_spelling(self):
        spec = 'procedure Scale (Ratio : Float := 1.0; Name : String := "a");'
        ok = 'procedure Scale (Ratio : Float := 1.0; Name : String := "a") is begin null; end;'
        self.assertEqual(linked(spec, ok), 2)
        for other in (ok.replace('1.0', '1.00'), ok.replace('1.0', '1.0E0'),
                      ok.replace('"a"', '"A"'), ok.replace('"a"', '"a" & ""')):
            with self.subTest(body=other):
                self.assertIsNone(linked(spec, other))

    def test_name_defaults_denote_one_declaration(self):
        spec = 'type Mode is (Fast, Slow);\nprocedure Run (M : Mode := Fast; B : Boolean := False);'
        ok = 'procedure Run (M : Mode := Fast; B : Boolean := False) is begin null; end;'
        self.assertEqual(linked(spec, ok), 2)
        # A body declaration of the same name could hide the literal: reject.
        self.assertIsNone(linked(spec, ok, 'Fast : constant Mode := Slow;\n'))
        self.assertIsNone(linked(spec, ok.replace(':= Fast', ':= Slow')))
        self.assertIsNone(linked(spec, ok.replace(':= False', ':= Standard.False')))
        # A use-visible constant from another package is not a supported default.
        use = 'use Lib.Shared;\nprocedure Run (N : Integer := Limit);'
        self.assertIsNone(linked(use, 'procedure Run (N : Integer := Limit) is begin null; end;'))

    def test_class_wide_and_access_subprogram_identity(self):
        spec = ('type T is tagged null record;\ntype A is array (Positive range <>) of Integer;\n'
                "procedure Each (X : T'Class; P : not null access procedure (V : A));")
        ok = "procedure Each (X : T'Class; P : not null access procedure (V : A)) is begin null; end;"
        self.assertEqual(linked(spec, ok), 2)
        for other in (ok.replace("T'Class", 'T'), ok.replace('not null ', ''),
                      ok.replace('(V : A)', '(W : A)'), ok.replace('access procedure', 'access protected procedure')):
            with self.subTest(body=other):
                self.assertIsNone(linked(spec, other))

    def test_access_to_object_unsupported_and_aliased_needs_its_own_rule(self):
        hold = 'procedure Hold (Ref : access Integer)'
        self.assertEqual(run(head(hold + ';'), body(hold + ' is begin null; end;'))[1][0],
                         (None, 'unsupported-or-unresolved-profile'))
        alias = 'procedure Hold (Ref : aliased in out Integer)'
        others = set(P.EXTENSIONS) - {'aliased'}
        self.assertEqual(run(head(alias + ';'), body(alias + ' is begin null; end;'), flags=others)[1][0],
                         (None, 'unsupported-or-unresolved-profile'))
        self.assertEqual(linked(alias + ';', alias + ' is begin null; end;', flags={'aliased'}), 2)
        # Both or neither explicitly aliased (RM 6.3.1(16.2)).
        self.assertIsNone(linked(alias + ';', 'procedure Hold (Ref : in out Integer) is begin null; end;'))

    def test_abbreviation_requires_unique_visible_library_unit(self):
        spec = 'function F return Shared.Outcome;'
        ok = 'function F return Shared.Outcome is (Shared.Ok);'
        self.assertEqual(linked(spec, ok), 2)
        self.assertIsNone(linked(spec, ok, 'package Shared renames Lib.Other;\n'))
        child = ('package Lib.P.Shared is\n   type Outcome is (Maybe);\nend Lib.P.Shared;', False)
        hidden = run(head(spec), 'with Lib.P.Shared;\n' + body(ok), extra=(SHARED, OTHER, child))
        self.assertIsNone(hidden[1][0][0])

    def test_package_renaming_requires_single_direct_library_target(self):
        spec = 'function F return Lib.Shared.Outcome;'
        ok = 'function F return R.Outcome is (R.Ok);'
        self.assertEqual(linked(spec, ok, 'package R renames Lib.Shared;\n'), 3)
        self.assertIsNone(linked(spec, ok, 'package R renames Lib.Other;\n'))
        self.assertIsNone(linked(spec, ok, 'package Q renames Lib.Shared;\npackage R renames Q;\n'))

    def test_use_visibility_requires_single_enumerable_supplier(self):
        spec = 'function F return Lib.Shared.Outcome;'
        ok = 'function F return Outcome is (Ok);'
        self.assertEqual(linked(spec, ok, 'use Lib.Shared;\n'), 3)
        self.assertIsNone(linked(spec, ok, 'use Lib.Shared;\nuse Lib.Other;\n'))
        self.assertIsNone(linked(spec, ok, 'use Lib.Shared;\nsubtype Outcome is Lib.Shared.Outcome;\n'))
        opaque = run(head(spec), 'with Interfaces;\n' + body(ok, 'use Lib.Shared;\nuse Interfaces;\n'))
        self.assertIsNone(opaque[1][0][0])
        self.assertIsNone(run(head(spec), body(ok + '\nuse Lib.Shared;'))[1][0][0])
        # USE ALL TYPE can make same-named enumeration literals use-visible.
        self.assertIsNone(linked(spec, ok, 'use Lib.Shared;\nuse all type Lib.Other.Outcome;\n'))

    def test_suffix_matching_is_not_type_identity(self):
        spec = 'function F return Shared.Outcome;\nfunction F return Other.Outcome;'
        swapped = ('function F return Shared.Outcome is (Shared.Yes);\n'
                   'function F return Other.Outcome is (Other.Ok);')
        prefix = 'package Shared renames Lib.Other;\npackage Other renames Lib.Shared;\n'
        _, merged = run(head(spec), body(swapped, prefix))
        self.assertEqual([line for line, _ in merged], [5, 4])

    def test_conformance_exclusion_uses_names_and_modes_only(self):
        spec = 'type T is null record;\nprocedure Close (Value : in out T);'
        helper = 'type Local is new Integer;\nprocedure Close (Raw : aliased in out Local) is begin null; end;\n'
        ok = 'procedure Close (Value : in out T) is begin null; end;'
        self.assertEqual(linked(spec, ok, helper), 4)
        # Same name and mode but an unresolved subtype must still block.
        same = 'type Local is new Integer;\nprocedure Close (Value : in out Local) is begin null; end;\n'
        self.assertIsNone(linked(spec, ok, same))

    def test_additive_merge_never_alters_released_links_or_reservations(self):
        merged, added = P.additive({'a': (3, None), 'b': (None, 'x'), 'c': (None, 'y')}, {3, 9},
                                   {'a': (4, None), 'b': (9, None), 'c': (5, None)}, {3})
        self.assertEqual(merged, {'a': (3, None), 'b': (None, 'x'), 'c': (5, None)})
        self.assertEqual(added, {'c': 5})
        _, added = P.additive({'a': (None, 'x'), 'b': (None, 'y')}, set(),
                              {'a': (5, None), 'b': (5, None)}, set())
        self.assertEqual(added, {})

    def test_unknown_extension_rejected(self):
        with self.assertRaises(ValueError):
            P.Scope('lib', {'lib': parse_unit(PARENT[0], body=False)}, {'lib': P.Facts()}, flags={'suffix'})


if __name__ == '__main__':
    unittest.main()
