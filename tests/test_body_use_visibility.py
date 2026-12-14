"""Compiler-independent expectations plus a separate mandatory GNAT replay."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest

from ada_gnatdoc_enhancer.body_destinations import BODY_RULES, package_reconciliation
from ada_gnatdoc_enhancer.body_inventory import parse_unit


SUPPLIERS = {
    'e9.ads': 'package E9 is end E9;\n',
    'e9-kinds.ads': 'package E9.Kinds is\n   type Outcome is (Good, Bad);\nend E9.Kinds;\n',
    'e9-other.ads': 'package E9.Other is\n   type Outcome is (Yes, No);\nend E9.Other;\n',
    'e9-empty.ads': 'package E9.Empty is end E9.Empty;\n',
}
SPEC = 'with E9.Kinds;\npackage E9.Client is\n   function Pick return E9.Kinds.Outcome;\nend E9.Client;\n'
BODY = ('package body E9.Client is\n   use E9.Kinds;\n'
        '   function Pick return Outcome is (Good);\nend E9.Client;\n')
STANDARD_KIND = 'Long_Long_Long_Integer'
STANDARD_SUPPLIER = {'e9-kinds.ads': 'package E9.Kinds is\n'
                     f'   type {STANDARD_KIND} is range 0 .. 10;\nend E9.Kinds;\n'}

# These pins describe GNAT's completions independently of E9 authorization.
# None means a Standard descriptor (rather than a source defining token).
STANDARD_PROFILES = {
    'standard-hidden': [(5, 2, None)],
    'standard-qualified': [(5, 2, 'e9-kinds.ads')],
    'standard-overloaded': [(5, 4, None), (6, 2, 'e9-kinds.ads')],
}


def cases():
    # Each row specifies independently chosen positions. Positive rows also
    # pin the type's compiler defining token, not a production proof string.
    yield 'expression', SPEC, BODY, {}, (), [(3, 3, 'e9-kinds.ads')], True
    yield 'ordinary', SPEC, BODY.replace('is (Good);', 'is\n   begin\n      return Good;\n   end Pick;'), {}, (), [(3, 3, 'e9-kinds.ads')], True
    yield 'context', SPEC, 'with E9.Kinds; use E9.Kinds;\n'+BODY.replace('   use E9.Kinds;\n', ''), {}, (), [(3, 3, 'e9-kinds.ads')], True
    yield 'spec-context', SPEC.replace('with E9.Kinds;', 'with E9.Kinds; use E9.Kinds;').replace('return E9.Kinds.Outcome', 'return Outcome'), BODY.replace('   use E9.Kinds;\n', '').replace('return Outcome', 'return E9.Kinds.Outcome').replace('(Good)', '(E9.Kinds.Good)'), {}, (), [(3, 2, 'e9-kinds.ads')], True
    parent = 'with E9.Kinds;\npackage E9.Parent is\n   use Kinds;\nend E9.Parent;\n'
    inherited_spec = SPEC.replace('E9.Client', 'E9.Parent.Client').replace('E9.Kinds.Outcome', 'Outcome')
    inherited_body = BODY.replace('E9.Client', 'E9.Parent.Client').replace('   use E9.Kinds;\n', '').replace('return Outcome', 'return E9.Kinds.Outcome')
    yield 'inherited-use', inherited_spec, inherited_body, {'e9-parent.ads': parent}, (), [(3, 2, 'e9-kinds.ads')], True
    # A child WITH must not retroactively rebind a parent's USE Kinds.
    yield 'declaration-time', inherited_spec.replace('with E9.Kinds;', 'with E9.Parent.Kinds;'), inherited_body, {
        'e9-parent.ads': parent,
        'e9-parent-kinds.ads': 'package E9.Parent.Kinds is type Outcome is (Different); end E9.Parent.Kinds;\n',
    }, (), [(3, 2, 'e9-kinds.ads')], True
    yield 'later-shadow', SPEC, BODY.replace('end E9.Client;', '   package Kinds renames E9.Kinds;\nend E9.Client;').replace('use E9.Kinds', 'use Kinds'), {}, (), [(3, 3, 'e9-kinds.ads')], True
    overloaded_spec = 'with E9.Other;\n'+SPEC.replace('end E9.Client;', '   function Pick return E9.Other.Outcome;\nend E9.Client;')
    overloaded_body = BODY.replace('   function Pick', '   function Pick return E9.Other.Outcome is (E9.Other.Yes);\n   function Pick')
    yield 'overloaded', overloaded_spec, overloaded_body, {}, (), [(4, 4, 'e9-kinds.ads')], True
    yield 'ambiguous-use', 'with E9.Other;\n'+SPEC, BODY.replace('use E9.Kinds;', 'use E9.Kinds, E9.Other;'), {}, (), [], False
    yield 'opaque', 'with E9.Empty;\n'+SPEC, BODY.replace('use E9.Kinds;', 'use E9.Kinds, E9.Empty;'), {}, ('e9.empty',), [], True
    yield 'missing', 'with E9.Empty;\n'+SPEC, BODY.replace('use E9.Kinds;', 'use E9.Kinds, E9.Empty;'), {}, ('e9.empty',), [], True
    yield 'late-use', 'with E9.Empty;\n'+SPEC, BODY.replace('end E9.Client;', '   use E9.Empty;\nend E9.Client;'), {}, (), [], True
    yield 'use-all-type', SPEC, BODY.replace('use E9.Kinds;', 'use E9.Kinds;\n   use all type E9.Kinds.Outcome;'), {}, (), [], True
    yield 'plain-use-type', SPEC, BODY.replace('use E9.Kinds;', 'use E9.Kinds; use type E9.Kinds.Outcome;'), {}, (), [(3, 3, 'e9-kinds.ads')], True
    yield 'hidden', SPEC, BODY.replace('   function', '   subtype Outcome is E9.Kinds.Outcome;\n   function'), {}, (), [], True
    yield 'nested-only', SPEC, BODY.replace('   use E9.Kinds;\n   function Pick return Outcome is (Good);', '   package Inner is\n      use E9.Kinds;\n      function Pick return Outcome is (Good);\n   end Inner;\n   function Pick return E9.Kinds.Outcome is (E9.Kinds.Good);'), {}, (), [], True
    yield 'child-collision', SPEC, 'with E9.Kinds.Outcome;\n'+BODY, {'e9-kinds-outcome.ads': 'package E9.Kinds.Outcome is end E9.Kinds.Outcome;\n'}, (), [], False
    yield 'private-child', SPEC, 'with E9.Secret;\n'+BODY.replace('use E9.Kinds;', 'use E9.Kinds, E9.Secret;'), {'e9-secret.ads': 'private package E9.Secret is end E9.Secret;\n'}, ('e9.secret',), [], True
    yield 'limited-only', 'limited with E9.Kinds;\n'+SPEC.split('\n', 1)[1], BODY, {}, (), [], False
    yield 'private-part-in-child', inherited_spec.replace('return Outcome', 'return E9.Kinds.Outcome'), inherited_body.replace('return E9.Kinds.Outcome', 'return Outcome'), {'e9-parent.ads': parent.replace('   use', 'private\n   use')}, (), [(3, 2, 'e9-kinds.ads')], True
    yield 'private-view-type', SPEC, BODY, {
        'e9-kinds.ads': ('package E9.Kinds is\n   type Outcome is private;\n   Good : constant Outcome;\n'
                         'private\n   type Outcome is (Internal_Good);\n'
                         '   Good : constant Outcome := Internal_Good;\nend E9.Kinds;\n')}, (), [], True
    yield 'body-context-shadows-root', SPEC, 'with E9.Client.E9;\n'+BODY, {
        'e9-client-e9.ads': 'package E9.Client.E9 is end E9.Client.E9;\n'}, (), [], False
    yield 'renamed-use', SPEC, BODY.replace('use E9.Kinds;', 'package K renames E9.Kinds;\n   use K;'), {}, (), [], True
    yield 'instance-use', 'with E9.Template;\n'+SPEC, BODY.replace('use E9.Kinds;', 'package Kinds is new E9.Template;\n   use Kinds;\n   use E9.Kinds;'), {'e9-template.ads': 'generic\npackage E9.Template is end E9.Template;\n'}, (), [], True
    yield 'different-result', overloaded_spec, BODY.replace('   function Pick return Outcome is (Good);', '   function Pick return Outcome is (Good);\n   function Pick return E9.Other.Outcome is (E9.Other.Yes);'), {}, (), [(4, 3, 'e9-kinds.ads')], True
    yield 'unresolved-overload', SPEC, BODY.replace('   function Pick', '   function Pick (A : access Integer) return Outcome is (Good);\n   function Pick'), {}, (), [], True
    selected = 'E9.Kinds.'+STANDARD_KIND
    bare_spec = SPEC.replace('with E9.Kinds;\n', 'with E9.Kinds;\nuse E9.Kinds;\n\n').replace('E9.Kinds.Outcome', STANDARD_KIND)
    bare_body = ('package body E9.Client is\n'
                 f'   function Pick return {STANDARD_KIND}\n'
                 f"     is (Standard.{STANDARD_KIND}'(0));\nend E9.Client;\n")
    yield 'standard-hidden', bare_spec, bare_body, STANDARD_SUPPLIER, (), [], True
    yield 'standard-hidden-mismatch', bare_spec, bare_body.replace('Standard.', 'E9.Kinds.'), STANDARD_SUPPLIER, (), [], False
    qualified_spec = bare_spec.replace('return '+STANDARD_KIND, 'return '+selected)
    qualified_body = bare_body.replace('return '+STANDARD_KIND, 'return '+selected).replace('Standard.', 'E9.Kinds.')
    yield 'standard-qualified', qualified_spec, qualified_body, STANDARD_SUPPLIER, (), [], True
    # Reverse the overload order at the completion. Neither name nor order can
    # establish which body belongs to which declaration.
    yield 'standard-overloaded', bare_spec.replace('end E9.Client;', f'   function Pick return {selected};\nend E9.Client;'), (
        qualified_body.replace('end E9.Client;\n', '')+bare_body.split('\n', 1)[1]), STANDARD_SUPPLIER, (), [], True


def inputs(spec, body, extras):
    package = 'e9.parent.client' if 'E9.Parent.Client' in spec else 'e9.client'
    spec_name = package.replace('.', '-')+'.ads'
    return package, spec_name, {**SUPPLIERS, **extras, spec_name: spec, spec_name[:-1]+'b': body}


class UseVisibilityTests(unittest.TestCase):
    def test_reconciliation(self):
        for label, spec, body, extras, unavailable, rows, _ in cases():
            with self.subTest(label=label):
                key, path, sources = inputs(spec, body, extras)
                units = {name[:-4].replace('-', '.'): parse_unit(text, body=False)
                         for name, text in sources.items() if name.endswith('.ads')}
                for name in unavailable:
                    if label == 'missing':
                        del units[name]
                    else:
                        units[name] = None
                a, b = units[key], parse_unit(body, body=True)
                self.assertIsNotNone(a)
                self.assertIsNotNone(b)
                ops = [NS(declaration=NS(kind=h.kind, name=h.name, source_line=h.line), section=NS(anchor=str(h.line)))
                       for h in a.headers]
                args = NS(name=key), ops, a, b, units
                prior = package_reconciliation(*args, rules=BODY_RULES-{'E9'}).final
                result = package_reconciliation(*args)
                expected = dict(prior)
                for sl, bl, _ in rows:
                    self.assertIsNone(prior[str(sl)][0])
                    expected[str(sl)] = bl, None
                self.assertEqual(result.final, expected)
                self.assertEqual(set(result.use_witnesses), {str(sl) for sl, _, _ in rows})
                if label == 'standard-hidden':
                    self.assertEqual(prior, {'5': (None, 'unsupported-or-unresolved-profile')})
                elif label == 'standard-qualified':
                    self.assertEqual(prior, {'5': (2, None)})
                elif label == 'standard-overloaded':
                    self.assertTrue(all(line is None for line, _ in prior.values()))


class CompilerUseVisibilityTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('gnatmake'), 'GNAT not installed; mandatory CI gate runs separately')
    def test_gnat_controls(self):
        script = Path(__file__).resolve().parents[1]/'scripts/qualify_body_use_visibility.py'
        with TemporaryDirectory() as directory:
            cmd = [sys.executable, *(['-O'] if sys.flags.optimize else []), str(script), 'compiler',
                   '--workspace', str(Path(directory)/'compiler')]
            subprocess.run(cmd, check=True)