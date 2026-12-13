"""Compiler-free controls for the narrow E1/E2/E8 resolution and additive stages."""
from dataclasses import replace
from types import SimpleNamespace
import unittest

from ada_gnatdoc_enhancer.body_destinations import PACKAGE_RULES, package_reconciliation
from ada_gnatdoc_enhancer.body_inventory import parse_generic_template, parse_private_library, parse_unit
from ada_gnatdoc_enhancer.body_sources import Units


PARENT = 'package Lib is end Lib;'
TYPES = 'package Lib.Types is type Item is tagged null record; Value : Integer; end Lib.Types;'
OTHER = 'package Lib.Other is type Item is tagged null record; end Lib.Other;'
TEMPLATE = 'generic type E is private; package Gen is type Item is tagged null record; end Gen;'
CTX = 'with Lib.Types;'
UNRESOLVED = (None, 'unsupported-or-unresolved-profile')
NONCONFORMANT = (None, 'unsupported-or-nonconformant-body-profile')


def run(spec, body, *, spec_context=CTX, body_context='', extras=(PARENT, TYPES),
        rules=PACKAGE_RULES, reverse=False, private=()):
    s = parse_unit(spec_context + '\npackage Lib.Client is\n' + spec + '\nend Lib.Client;', body=False)
    b = parse_unit(body_context + '\npackage body Lib.Client is\n' + body + '\nend Lib.Client;', body=True)
    if s is None or b is None:
        raise ValueError('invalid test boundary')
    units = Units(); units[s.name] = s
    for text in extras:
        u = parse_unit(text, body=False) or parse_generic_template(text)
        if u is None:
            raise ValueError('invalid test dependency')
        units[u.name] = u
    for text in private:
        u = parse_private_library(text)
        if u is None:
            raise ValueError('invalid private library fixture')
        units.private_libraries[u.name] = u if u.name not in units.private_libraries else None
    operations = [SimpleNamespace(declaration=SimpleNamespace(kind=h.kind, name=h.name, source_line=h.line),
                                  section=SimpleNamespace(anchor=f'{h.name}:{h.line}'))
                  for h in s.headers if h.public]
    if reverse:
        operations.reverse()
        s = replace(s, headers=s.headers[::-1])
        b = replace(b, headers=b.headers[::-1])
        reversed_units = Units()
        reversed_units.update(reversed(list(units.items())))
        reversed_units.private_libraries.update(reversed(list(units.private_libraries.items())))
        units = reversed_units
        units[s.name] = s
    return package_reconciliation(SimpleNamespace(name=s.name), operations, s, b, units, rules=rules)


def proc(mark):
    return f'procedure Visit (Value : {mark})'


def complete(head):
    return head + ' is begin null; end;'


class PackageResolution(unittest.TestCase):
    def test_e1_shortened_sibling_and_implicit_ancestor(self):
        for a, b in (('Types.Item', 'Lib.Types.Item'), ('Lib.Types.Item', 'Types.Item')):
            with self.subTest(a=a):
                self.assertEqual(run(proc(a)+';', complete(proc(b))).final, {'visit:3': (3, None)})
        self.assertEqual(run(proc('Types.Item')+';', complete(proc('Lib.Types.Item')),
                             spec_context='', extras=(PARENT.replace('package Lib is', 'with Lib.Types; package Lib is'),
                                                      TYPES)).final, {'visit:3': (3, None)})
        # A nonlimited child WITH also makes its parents visible.
        self.assertEqual(run(proc('Types.Item')+';', complete(proc('Lib.Types.Item')),
                             spec_context='with Lib.Types.Child;', extras=(PARENT, TYPES)).final,
                         {'visit:3': (3, None)})

    def test_e1_rejections(self):
        scenarios = [
            dict(extras=(TYPES,)), dict(extras=(PARENT,)),
            dict(spec_context='private with Lib.Types;'), dict(spec_context='limited with Lib.Types;'),
            dict(spec_context='limited private with Lib.Types;'),
            dict(body_context='with Lib.Client.Types;'),
            dict(body_context='with Lib.Types.Item;'),
            dict(extras=(PARENT.replace('is', 'is type Types is new Integer;'), TYPES)),
        ]
        for kwargs in scenarios:
            with self.subTest(kwargs=kwargs):
                self.assertEqual(run(proc('Types.Item')+';', complete(proc('Types.Item')), **kwargs).final,
                                 {'visit:3': UNRESOLVED})
        for member in ('Value', 'Unknown'):
            self.assertEqual(run(proc('Types.'+member)+';', complete(proc('Types.'+member))).final,
                             {'visit:3': UNRESOLVED})
        self.assertEqual(run('Types : Integer;\n'+proc('Types.Item')+';', complete(proc('Types.Item'))).final,
                         {'visit:4': UNRESOLVED})
        for competitor in ('Types', 'Lib.Client.Types'):
            extra = TYPES.replace('Lib.Types', competitor)
            result = run(proc('Types.Item')+';', complete(proc('Lib.Types.Item')),
                         spec_context=f'with {competitor}, Lib.Types;', extras=(PARENT, TYPES, extra))
            self.assertEqual(result.raw, {'visit:3': UNRESOLVED})
            self.assertEqual(result.final, result.frozen)

    def test_e2_renamings_and_intermediate_raw_reason(self):
        before = 'package View renames Types;\n'
        body = before + complete(proc('View.Item'))
        spec = proc('Types.Item') + ';'
        intermediate = run(spec, body, rules={'E1'})
        self.assertEqual(intermediate.raw, {'visit:3': NONCONFORMANT})
        self.assertEqual(intermediate.final, intermediate.frozen)
        self.assertEqual(intermediate.frozen, {'visit:3': UNRESOLVED})
        expression = run('function Visit return Types.Item;', before+'function Visit return View.Item is (raise Program_Error);',
                         rules={'E1'})
        self.assertEqual(expression.raw, {'visit:3': (None, 'implementation-expression')})
        self.assertEqual(expression.final, expression.frozen)
        for first in ('Types', 'Lib.Types'):
            for second in ('Types', 'Lib.Types'):
                aliased = run(f'package A renames {first};\n'+proc('A.Item')+';',
                              f'package B renames {second};\n'+complete(proc('B.Item')))
                self.assertEqual(aliased.final, {'visit:4': (4, None)})
        self.assertEqual(run(spec, body).final, {'visit:3': (4, None)})
        self.assertEqual(run(proc('Lib.Types.Item')+';', body).frozen, {'visit:3': NONCONFORMANT})
        self.assertEqual(run(proc('Lib.Types.Item')+';', body).final, {'visit:3': (4, None)})

    def test_e2_declaration_time(self):
        spec = 'package A renames Lib.Types;\n'+proc('A.Item')+';'
        # A body binding of LIB does not change the earlier specification alias target.
        self.assertEqual(run(spec, 'Lib : Integer;\n'+complete(proc('A.Item'))).final, {'visit:4': (4, None)})
        # A body WITH is not visible when a specification alias is declared.
        self.assertEqual(run(spec, complete(proc('A.Item')), spec_context='', body_context=CTX).final,
                         {'visit:4': UNRESOLVED})
        # A later lexical declaration does not retroactively change the target.
        self.assertEqual(run('package A renames Types;\nTypes : Integer;\n'+proc('A.Item')+';',
                             complete(proc('A.Item'))).final, {'visit:5': (3, None)})
        self.assertEqual(run(proc('Lib.Types.Item')+';', 'package A renames Lib.Types;\n'+complete(proc('A.Item')),
                             body_context=CTX).final, {'visit:3': (4, None)})

    def test_e2_rejections(self):
        spec = proc('Types.Item') + ';'
        body = complete(proc('A.Item'))
        for text in (
                body+'\npackage A renames Lib.Types;',
                'package X renames Lib.Types;\npackage A renames X;\n'+body,
                'package A renames B;\npackage B renames A;\n'+body,
                'package Nested is type Item is new Integer; end Nested;\npackage A renames Nested;\n'+body,
                'package Nested is package A renames Lib.Types; end Nested;\n'+body,
                'package A renames Missing;\n'+body,
                'package A renames Lib.Types;\nA : Integer;\n'+body,
                'package A renames Lib.Types;\npackage A renames Lib.Types;\n'+body):
            with self.subTest(body=text):
                result = run(spec, text)
                self.assertEqual(result.raw, {'visit:3': NONCONFORMANT})
                self.assertEqual(result.final, result.frozen)
        self.assertEqual(run(spec+'\nprivate\npackage A renames Lib.Types;', body).final,
                         {'visit:3': UNRESOLVED})
        self.assertEqual(run(spec, 'package A renames Lib.Other;\n'+body, spec_context='with Lib.Types, Lib.Other;',
                             extras=(PARENT, TYPES, OTHER)).raw, {'visit:3': (None, 'no-conformant-direct-body')})

    def test_e8_instance_ownership(self):
        ctx = 'with Gen;'
        extras = (PARENT, TEMPLATE)
        one = 'package A is new Gen (Integer);\n'
        two = 'package B is new Gen (Integer);\n'
        spec = one + proc('A.Item') + ';'
        self.assertEqual(run(spec, complete(proc('A.Item')), spec_context=ctx, extras=extras).final,
                         {'visit:4': (3, None)})
        self.assertEqual(run(one+two+proc('A.Item')+';', complete(proc('B.Item')),
                             spec_context=ctx, extras=extras).raw,
                         {'visit:5': (None, 'no-conformant-direct-body')})
        for bad_spec, mark in ((one, 'A.Unknown'), ('', 'A.Item'),
                               (one+'package A is end A;\n', 'A.Item'), (one+'A : Integer;\n', 'A.Item'),
                               (one+'package B renames A;\n', 'B.Item')):
            with self.subTest(spec=bad_spec, mark=mark):
                result = run(bad_spec+proc(mark)+';', one+complete(proc(mark)), spec_context=ctx, extras=extras)
                self.assertEqual(set(result.final.values()), {UNRESOLVED})
        for tail in ('\n'+one, '\nprivate\n'+one):
            self.assertEqual(run(proc('A.Item')+';'+tail, complete(proc('A.Item')), spec_context=ctx,
                                 extras=extras).final, {'visit:3': UNRESOLVED})
        self.assertEqual(run(spec, complete(proc('A.Item')), spec_context=ctx, extras=(PARENT,)).final,
                         {'visit:4': UNRESOLVED})
        parent = 'with Gen; package Lib is package A is new Gen (Integer); end Lib;'
        self.assertEqual(run(proc('A.Item')+';', complete(proc('A.Item')), spec_context=ctx,
                             extras=(parent, TEMPLATE)).final, {'visit:3': UNRESOLVED})

    def test_combined_nested_and_swapped_overloads(self):
        s = ('package A renames Types;\npackage I is new Gen (Integer);\n'
             'procedure Visit (Value : Types.Item\'Class; Callback : not null access function '
             '(Value : A.Item) return I.Item);\n'+proc('A.Item')+';\n'+proc('Other.Item')+';')
        b = ('package T renames Other;\npackage O renames Types;\n'+complete(proc('T.Item'))+'\n'+
             complete(proc('O.Item'))+'\n'+complete('procedure Visit (Value : O.Item\'Class; Callback : '
                                                    'not null access function (Value : Lib.Types.Item) return I.Item)'))
        kwargs = dict(spec_context='with Gen, Lib.Types, Lib.Other;', extras=(PARENT, TYPES, OTHER, TEMPLATE))
        result = run(s, b, **kwargs)
        self.assertEqual(result, run(s, b, **kwargs, reverse=True))
        self.assertEqual(result.final, {'visit:5': (7, None), 'visit:6': (6, None), 'visit:7': (5, None)})

    def test_preserve_prior_lines_and_unparsed_blockers(self):
        new = 'function Extra (Value : Types.Item) return Integer'
        ordinary = 'procedure Old (Value : Integer)'
        frozen = 'procedure Old (Value : Float := 1.0)'
        for earlier in (ordinary, frozen):
            r = run(earlier+';\n'+new+';', complete(earlier)+' '+new+' is (1);')
            self.assertEqual(r.final, r.frozen)
            self.assertEqual(r.final['old:3'], (3, None))
        r = run(proc('Types.Item')+';', complete(proc('Types.Item'))+'\n'+
                complete('procedure Visit (Value : aliased Integer)'))
        self.assertEqual(r.raw, {'visit:3': (None, 'ambiguous-body-candidates')})
        self.assertEqual(r.final, r.frozen)
        other = 'function Same_Line (Value : Types.Item) return Integer'
        r = run(new+';\n'+other+';', new+' is (1); '+other+' is (2);')
        self.assertEqual(set(r.raw.values()), {(None, 'implementation-expression')})
        self.assertEqual(r.final, r.frozen)