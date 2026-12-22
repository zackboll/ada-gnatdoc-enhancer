"""GNATDOC-PUBLICATION-003: words that only some Ada versions reserve.

The sources in `language-fixtures` were compiled with GNAT and rendered with
GNATdoc 26.0.0; `scripts/qualify_language_modes.py` repeats both and confirms
every body line below with the compiler's cross-reference. The page edits of
the cases are proven there to equal GNATdoc's own output. These tests need
neither tool.
"""
from __future__ import annotations

import ast
import html
import importlib.util
import json
import math
import os
import re
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from ada_gnatdoc_enhancer import (authored, body_inventory as walker, external_types, instance_references, profiles, source_lexer,
                                  source_references, source_view, syntax)
from ada_gnatdoc_enhancer.body_inventory import Walker, parse_unit
from ada_gnatdoc_enhancer.body_sources import inventory as body_inventory
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.examples import code
from ada_gnatdoc_enhancer.inventory import _one, packages
from ada_gnatdoc_enhancer.language import MODES, RESERVED, Unreserved, check_names, lexeme, reserved_words
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.profiles import identifier, reconcile, tokens
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.source_blocks import Blocks
from ada_gnatdoc_enhancer.util import digest, sorted_json

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / 'language-fixtures'
CASES = {case['id']: case for case in json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8'))}
ACCEPTED = json.loads((FIXTURES / 'words.json').read_text(encoding='utf-8'))['accepted_as_names']
NONE, NO_BODY = None, 'no-qualified-package-body'
# Every public subprogram of the fixture, with {} for the word: specification
# line, body line and the reason for a missing link. GNAT confirms the lines.
LINKS = [
    ('Aliases.{}', 8, 4, NONE), ('Aliases.Alias', 13, NONE, 'specification-renaming'),
    ('Boxes.Keep', 11, NONE, NO_BODY),
    ('Forms.{}', 11, NONE, 'specification-abstract'), ('Forms.{}', 18, 4, NONE), ('Forms.{}', 25, NONE, 'specification-null'),
    ('Instances.Keep', 14, 4, NONE), ('Instances.Open', 22, 9, NONE), ('Kinds.Next', 14, 4, NONE),
    ('Lanes.{}.Count', 11, 4, NONE), ('Lanes.Users.Widen', 10, 6, NONE), ('Modes.Choose', 10, 6, NONE),
    ('Planner.{}', 19, 19, NONE), ('Planner.{}', 25, 10, NONE), ('Planner.{upper}', 29, 5, NONE),
    ('Planner.Start', 34, 24, NONE), ('Planner.Is_{}', 39, 32, NONE), ('Planner.Finish', 42, 38, NONE),
    ('Quotes.First', 13, 31, NONE), ('Quotes.Next', 18, 23, NONE), ('Quotes.Next', 24, 14, NONE),
    ('Quotes.Is_Delimiter', 29, 5, NONE), ('Quotes.Image', 34, 47, NONE), ('Quotes.Both', 38, 41, NONE),
    ('Quotes.Reset', 42, 36, NONE),
]
EXPRESSIONS = [('Expressions.{}', 8, 4, NONE), ('Expressions.Any_{}', 13, NONE, 'specification-expression'),
               ('Expressions.Checked', 19, 6, NONE), ('Letters.Get', 10, 4, NONE)]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT.parent / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


QUALIFIER = script('qualify_language_modes')


def failure(call, *args, **options):
    """The error of a call as text, or None: a wrong outcome is then a failed assertion."""
    try:
        call(*args, **options)
    except Exception as error:
        return f'{type(error).__name__}: {error}'


def expected_links(word):
    rows = LINKS + (EXPRESSIONS if word == 'Parallel' else [])
    return sorted(([name.format(word, upper=word.upper()), line, body, reason] for name, line, body, reason in rows), key=str)


def links(result):
    return sorted((d[1:] for d in result['destinations'] if d[0] in ('function', 'procedure')), key=str)


class Publication(unittest.TestCase):
    """Schema-2 publication of the compiled fixture sites."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def publish(self, site, mode, name='site'):
        return QUALIFIER.publish(FIXTURES / site / 'source/src', FIXTURES / site / 'pristine', mode, self.temp / name)

    def test_every_mode_that_frees_the_word_publishes_every_body_link(self):
        for site, modes in QUALIFIER.SITES.items():
            for mode in modes:
                with self.subTest(site=site, mode=mode):
                    result = self.publish(site, mode, site + mode)
                    self.assertEqual(result['outcome'], 'accept', result.get('reason'))
                    self.assertTrue(result['idempotent'])
                    self.assertEqual(links(result), expected_links(site.capitalize()))
                    data = json.loads((self.temp / (site + mode) / 'site/api/presentation.json').read_text(encoding='utf-8'))
                    self.assertEqual((data['language_mode'], data['source_view']['schema_version']), (mode, 2))

    def test_default_keeps_the_complete_ada_2022_list(self):
        for site in QUALIFIER.SITES:
            with self.subTest(site=site):
                result = self.publish(site, None, site)
                self.assertEqual(result['outcome'], 'reject')
                self.assertRegex(result['reason'], 'native declaration profile unmatched or swapped: Aliases.Alias')

    def test_modes_that_reserve_the_word_reject_it(self):
        for mode in ('gnat2012', 'gnat2022'):
            with self.subTest(mode=mode):
                result = self.publish('some', mode, mode)
                self.assertEqual((result['outcome'], result.get('reason')),
                                 ('reject', 'reserved word used as a name: aliases.ads:8: Some'))

    def test_recorded_cases(self):
        for name, case in CASES.items():
            with self.subTest(case=name):
                source = QUALIFIER.case_source(case, self.temp / name / 'source')
                pages = QUALIFIER.case_pages(case, self.temp / name / 'pages', source)
                result = QUALIFIER.publish(source, pages, case['mode'], self.temp / name / 'work')
                self.assertTrue(QUALIFIER.judged(case, result), {k: v for k, v in result.items() if k != 'destinations'})

    def test_verify_rejects_a_changed_mode(self):
        self.assertEqual(self.publish('parallel', 'gnat2022')['outcome'], 'accept')
        root, site = self.temp / 'site/root', self.temp / 'site/site'
        config = load(root, 'enhance.toml')
        verify(config, site)
        for mode, message in (('gnat2012', 'source language mode changed'), (None, 'unexpected presentation manifest fields')):
            with self.subTest(mode=mode), self.assertRaisesRegex(EnhancementError, message):
                verify(replace(config, language_mode=mode), site)
        manifest = site / 'api/presentation.json'
        data = json.loads(manifest.read_text(encoding='utf-8'))
        data['language_mode'] = 'gnat2012'
        manifest.write_text(sorted_json(data), encoding='utf-8')
        with self.assertRaisesRegex(EnhancementError, 'source language mode changed'):
            verify(config, site)

    def test_highlighting_follows_the_mode_of_each_file(self):
        self.assertEqual(self.publish('parallel', 'gnat2022')['outcome'], 'accept')
        keyword = re.compile('<span class="ada-keyword">parallel</span>', re.I)
        for page in sorted((self.temp / 'site/site/api').rglob('*.html')):
            self.assertIsNone(keyword.search(page.read_text(encoding='utf-8')), page.name)
        source = (self.temp / 'site/site/api/source/src/planner.ads.html').read_text(encoding='utf-8')
        self.assertIn('<span class="ada-keyword">function</span> Parallel <span class="ada-operator">(</span>', source)

    def test_types_named_with_the_word_are_linked(self):
        self.assertEqual(self.publish('parallel', 'gnat2022')['outcome'], 'accept')
        pages = ''.join(p.read_text(encoding='utf-8') for p in (self.temp / 'site/site/api').glob('*.html'))
        links = re.findall(r'<a class="type-reference" href="[^"]+" data-type="kinds\.parallel">([^<]+)</a>', pages)
        self.assertEqual(links, ['Parallel'] * 3)

    def reduced(self, package, site='parallel'):
        """The sources and native pages of one fixture package on its own."""
        source, pages = self.temp / site / package / 'source', self.temp / site / package / 'pages'
        source.mkdir(parents=True)
        (pages / 'api').mkdir(parents=True)
        for path in (FIXTURES / site / 'source/src').glob(package.lower() + '.ad?'):
            shutil.copy(path, source)
        index = (FIXTURES / site / 'pristine/api/index.html').read_text(encoding='utf-8')
        for path in (FIXTURES / site / 'pristine/api').iterdir():
            if path.suffix != '.html' or f'<h1>{package}</h1>' in path.read_text(encoding='utf-8'):
                shutil.copy(path, pages / 'api')
            elif path.name != 'index.html':
                index = re.sub('<li><a href=' + path.name + '[^>]*>[^<]*</a>', '', index)
        (pages / 'api/index.html').write_text(index, encoding='utf-8')
        return source, pages

    def test_s1_a_body_that_declares_a_function_named_parallel(self):
        # The reported defect alone: the native page needs no projection.
        source, pages = self.reduced('Planner')
        result = QUALIFIER.publish(source, pages, None, self.temp / 'default')
        self.assertEqual((result['outcome'], result.get('reason')), ('reject', 'unsupported package body boundary: src/planner.adb'))
        for mode in ('gnat2005', 'gnat2012', 'gnat2022'):
            with self.subTest(mode=mode):
                result = QUALIFIER.publish(source, pages, mode, self.temp / mode)
                self.assertEqual(result['outcome'], 'accept', result.get('reason'))
                self.assertEqual(links(result), [row for row in expected_links('Parallel') if row[0].startswith('Planner.')])

    def test_qualified_character_literals(self):
        # R1: the tick after PARALLEL or SOME was read as the start of a character literal.
        boundary, name = 'unsupported package body boundary: src/{}.adb', 'reserved word used as a name: quotes.ads:6: Some'
        for site, package, accepted, rejected in (
                ('parallel', 'Letters', ('gnat2012', 'gnat2022'), {None: boundary.format('letters')}),
                ('parallel', 'Quotes', ('gnat2005', 'gnat2012', 'gnat2022'), {None: boundary.format('quotes')}),
                ('some', 'Quotes', ('gnat2005',), {None: boundary.format('quotes'), 'gnat2012': name, 'gnat2022': name})):
            source, pages = self.reduced(package, site)
            expected = [row for row in expected_links(site.capitalize()) if row[0].startswith(package + '.')]
            for mode in accepted:
                with self.subTest(site=site, package=package, mode=mode):
                    result = QUALIFIER.publish(source, pages, mode, self.temp / f'{site}-{package}-{mode}')
                    self.assertEqual(result['outcome'], 'accept', result.get('reason'))
                    self.assertEqual(links(result), expected)
                    self.assertTrue(all(row[2] for row in expected))
            for mode, reason in rejected.items():
                with self.subTest(site=site, package=package, mode=mode):
                    result = QUALIFIER.publish(source, pages, mode, self.temp / f'{site}-{package}-{mode}')
                    self.assertEqual((result['outcome'], result.get('reason')), ('reject', reason))

    def test_mutation_control_the_walker_passes_its_words_to_the_lexer(self):
        # Without the argument the reported rejection returns, so the test above detects its loss.
        source, pages = self.reduced('Letters')
        with mock.patch.object(walker, 'tokenize', lambda text, *_: source_lexer.tokenize(text)):
            result = QUALIFIER.publish(source, pages, 'gnat2022', self.temp / 'mutant')
        self.assertEqual((result['outcome'], result.get('reason')), ('reject', 'unsupported package body boundary: src/letters.adb'))
        self.assertEqual(QUALIFIER.publish(source, pages, 'gnat2022', self.temp / 'control')['outcome'], 'accept')


class WordLists(unittest.TestCase):
    def test_modes_are_what_gnat_accepts(self):
        self.assertEqual(set(MODES), {'gnat2005', 'gnat2012', 'gnat2022'})
        for mode, reserved in MODES.items():
            self.assertEqual(reserved, RESERVED - set(ACCEPTED[mode]), mode)

    def test_the_default_is_the_complete_list(self):
        # RM 2.9 of Ada 2022 has 74 reserved words.
        self.assertEqual(len(RESERVED), 74)
        self.assertLessEqual({'parallel', 'some', 'interface', 'overriding', 'synchronized', 'until'}, RESERVED)
        self.assertEqual(ACCEPTED['gnat83'], sorted(['abstract', 'aliased', 'interface', 'overriding', 'parallel', 'protected',
                                                     'requeue', 'some', 'synchronized', 'tagged', 'until']))

    def test_every_component_uses_the_same_list(self):
        self.assertEqual([t.kind for t in source_lexer.tokenize('Parallel')], ['keyword'])
        for module in (source_lexer.KEYWORDS, profiles.RESERVED, syntax.RESERVED):
            self.assertIs(module, RESERVED)

    def test_a_word_is_marked_once_and_a_lost_mark_rejects(self):
        free, mode = tokens('function Parallel return Integer;', MODES['gnat2022']), MODES['gnat2022']
        self.assertIsInstance(free[1], Unreserved)
        self.assertTrue(identifier(free[1]))
        self.assertEqual(free, tokens('function Parallel return Integer;'))
        self.assertFalse(identifier(free[1].lower()))
        for word in ('parallel', 'some', 'is'):
            self.assertFalse(identifier(word))
        self.assertIs(type(lexeme('some', mode)), str)
        self.assertIs(type(lexeme('ordinary', mode)), str)

    def test_reconciliation_does_not_leak_between_modes(self):
        source, native = 'overriding procedure Parallel (X : T);', 'procedure Parallel (X : T)\n'
        for _ in range(2):
            self.assertIsNone(reconcile(source, native))
            self.assertIsNotNone(reconcile(source, native, reserved=MODES['gnat2022']))
        some = source.replace('Parallel', 'Some'), native.replace('Parallel', 'Some')
        self.assertIsNone(reconcile(*some, reserved=MODES['gnat2022']))
        self.assertIsNotNone(reconcile(*some, reserved=MODES['gnat2005']))


class Ticks(unittest.TestCase):
    """A tick after a name is never the start of a character literal."""

    REPORTED = {'function Get return {} is ({}\'(\'A\'));', 'function Get return {} is begin return {}\'(\'A\'); end Get;'}
    NAMES = (('Parallel', 'Parallax', tuple(MODES)), ('Some', 'Sort', ('gnat2005',)))

    @staticmethod
    def readers(text, reserved):
        unit, body = f'package P is\n{text}\nend P;\n', f'package body P is\n{text}\nend P;\n'
        state = Walker(body, reserved)
        return {
            'lexer': [(t.kind, t.text) for t in source_lexer.tokenize(unit, reserved)],
            'walker': (state.words, state.lines, state.pairs, state.balanced),
            'body': str(parse_unit(body, body=True, reserved=reserved)),
            'specification': str(parse_unit(unit, body=False, reserved=reserved)),
            'names': failure(check_names, body, reserved, 'p.adb'),
            'listing': source_lexer.annotate(unit, (), reserved),
            'snippet': syntax.highlighted(html.escape(text, quote=False), reserved),
            'source page': source_view.highlighted_lines(unit, reserved),
            'type links': syntax.type_positions(text, reserved),
        }

    def test_a_freed_word_is_read_like_an_ordinary_name(self):
        for word, ordinary, modes in self.NAMES:
            for mode in modes:
                for use in (*QUALIFIER.USES.values(), *self.REPORTED):
                    for case in (str, str.upper, str.lower):
                        with self.subTest(word=case(word), mode=mode, use=use):
                            found = self.readers(use.replace('{}', case(word)), MODES[mode])
                            control = self.readers(use.replace('{}', case(ordinary)), MODES[mode])
                            self.assertTrue(control['walker'][3])
                            self.assertNotEqual(control['body'], 'None')
                            for reader, value in control.items():
                                self.assertEqual(str(found[reader]).lower(),
                                                 str(value).lower().replace(ordinary.lower(), word.lower()), reader)

    def test_a_reserved_word_is_still_not_a_name(self):
        for word, reserved in (('Parallel', RESERVED), ('Some', RESERVED), ('Some', MODES['gnat2012']), ('Some', MODES['gnat2022'])):
            for use in self.REPORTED:
                with self.subTest(word=word, use=use):
                    body = f'package body P is\n{use}\nend P;\n'
                    self.assertIsNone(parse_unit(body.replace('{}', word), body=True, reserved=reserved))
                    self.assertIsNotNone(parse_unit(body.replace('{}', 'Sort'), body=True, reserved=reserved))

    def test_a_character_literal_still_follows_a_reserved_word(self):
        unit = "package body P is\nfunction F return Character is begin return '('; end F;\nend P;\n"
        for mode, reserved in MODES.items():
            with self.subTest(mode=mode):
                self.assertIn("'('", Walker(unit, reserved).words)
                self.assertIsNotNone(parse_unit(unit, body=True, reserved=reserved))

    def test_source_references_see_a_nested_scope_behind_a_literal(self):
        # A misread quotation mark would hide the header of Inner and admit Hidden.
        text = ("package P is\n   type {} is ('\"', 'A');\n   procedure Shown;\nend P;\n",
                "package P is\n   X : {} := {}'('\"'); package Inner is -- \"\n   procedure Hidden;\n   end Inner;\n"
                '   procedure Shown;\nend P;\n')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'p.ads'
            for word, mode in (('Parallax', None), ('Parallel', 'gnat2022'), ('Some', 'gnat2005')):
                path.write_text(text[0].replace('{}', word), encoding='utf-8')
                package = replace(_one(path, mode), source=text[1].replace('{}', word))
                with self.subTest(word=word):
                    self.assertEqual(source_references.direct_lines(package), {5})

    def test_every_engine_call_passes_the_reserved_words(self):
        # A forgotten argument silently means the default list. This was the cause of R1.
        trees = {p.name: ast.parse(p.read_text(encoding='utf-8')) for p in sorted(Path(walker.__file__).parent.glob('*.py'))}
        takes = {}  # callable name -> position of its parameter `reserved`, if it has one
        for node in (node for tree in trees.values() for node in ast.walk(tree)):
            if isinstance(node, ast.FunctionDef) and node.name != '__init__':
                name, names = node.name, [a.arg for a in node.args.args]
                if 'reserved' in [a.arg for a in node.args.kwonlyargs]:
                    takes[name] = math.inf
            elif isinstance(node, ast.ClassDef):
                init = next((f for f in node.body if isinstance(f, ast.FunctionDef) and f.name == '__init__'), None)
                name, names = node.name, [a.arg for a in init.args.args[1:]] if init else []
            else:
                continue
            if 'reserved' in names:
                takes[name] = names.index('reserved')
        self.assertLessEqual({'tokenize', 'annotate', 'tokens', 'reconcile', 'highlighted', 'highlighted_lines', 'type_positions',
                              'Walker', 'parse_unit', 'package_header', 'code', 'landing'}, set(takes))
        missing, seen = [], 0
        for file, tree in trees.items():
            for node in ast.walk(tree):
                name = getattr(node.func, 'id', getattr(node.func, 'attr', None)) if isinstance(node, ast.Call) else None
                if name in takes:
                    seen += 1
                    if len(node.args) <= takes[name] and all(k.arg != 'reserved' for k in node.keywords):
                        missing.append(f'{file}:{node.lineno}: {name}')
                # map(f, texts) calls f without the list just as silently.
                if name in ('map', 'filter') and node.args:
                    mapped = getattr(node.args[0], 'id', getattr(node.args[0], 'attr', None))
                    if mapped in takes and len(node.args) - 1 <= takes[mapped]:
                        missing.append(f'{file}:{node.lineno}: {name}({mapped})')
        self.assertGreater(seen, 25)
        self.assertEqual(missing, [])


class VersionPragmas(unittest.TestCase):
    def assertMode(self, text, expected, start='gnat2022'):
        # A mode is its word list; Ada 2012 and 2022 have the same one in GNAT.
        self.assertIs(reserved_words(text, start, 'unit.ads'), MODES[expected])

    def test_leading_pragma_overrides_the_mode(self):
        for pragma, mode in {'Ada_05': 'gnat2005', 'ADA_2005': 'gnat2005', 'Ada_12': 'gnat2012', 'Ada_2012': 'gnat2012',
                             'ada_2022': 'gnat2022'}.items():
            for layout in ('pragma {};\npackage P is', '--  Note; pragma Ada_95;\n\npragma\n  {}  --  x; y\n ;\npackage P is',
                           'PRAGMA {};package P is', 'pragma SPARK_Mode (On);\npragma {};\nwith Q;',
                           'pragma License ("a;b");\npragma {};', '--  no final line break\r\npragma {} ;'):
                for start in MODES:
                    with self.subTest(pragma=pragma, layout=layout, start=start):
                        self.assertMode(layout.replace('{}', pragma), mode, start)

    def test_the_last_leading_pragma_wins(self):
        self.assertMode('pragma Ada_2005;\npragma Ada_2012;\npackage P is', 'gnat2012')
        self.assertMode('pragma Ada_2012;\npragma Ada_2005;\npackage P is', 'gnat2005')

    def test_what_is_not_a_version_pragma_of_the_file(self):
        for text in ('package P is\n   pragma Ada_2005;\nend P;', 'with Q;\npragma Ada_2005;\npackage P is',
                     '--  pragma Ada_2005;\npackage P is', 'pragma Ada_2005 (Entity);\npackage P is',
                     'pragma Ada_2005', 'pragma Ada_22;\n', 'pragma Ada_2020;\n', 'pragma Ada_202x;\n', 'pragmatic Ada_2005;', ''):
            with self.subTest(text=text):
                self.assertMode(text, 'gnat2022')

    def test_unsupported_versions_are_rejected(self):
        for pragma in ('Ada_83', 'Ada_95', 'ADA_95'):
            with self.subTest(pragma=pragma), self.assertRaisesRegex(
                    EnhancementError, f'unsupported Ada language version pragma {pragma}: unit.ads'):
                reserved_words(f'pragma {pragma};\npackage P is', 'gnat2022', 'unit.ads')

    def test_the_default_ignores_pragmas(self):
        for pragma in ('Ada_95', 'Ada_2005', 'Ada_2022'):
            self.assertIs(reserved_words(f'pragma {pragma};\n', None), RESERVED)

    def test_hostile_text_is_read_in_linear_time(self):
        for text in ('pragma ' + '-' * 50_000, 'pragma A ' + '--\n' * 50_000, 'pragma A "' * 20_000, ' \n' * 50_000,
                     'pragma A' + ' -' * 50_000, 'pragma A;' * 20_000):
            self.assertMode(text, 'gnat2022')


class DefiningNames(unittest.TestCase):
    def check(self, text, mode='gnat2022'):
        check_names(text, MODES[mode], 'unit.ads')

    def test_reserved_words_are_rejected_as_names(self):
        for text in ('X, Y, {} : Integer;', '{}, X : Integer;', 'X, {}, Y : Integer;', '{}, X, Y : Integer;', 'procedure P ({} : T);',
                     'type {} is new T;',
                     'type {};', 'type {} (D : T) is null record;', 'subtype {} is T;', 'package {} is', 'package A.{} is',
                     'package {}.A is', 'package body A.B.{} is', 'function {} return T;', 'procedure A.{};', 'type T is ({}, A);',
                     "type T is (A, '{}', {});", 'generic type {} is private;', '{} : loop', 'package {} renames P;'):
            with self.subTest(text=text):
                with self.assertRaisesRegex(EnhancementError, r'reserved word used as a name: unit\.ads:2: Some$'):
                    self.check('\n' + text.replace('{}', 'Some'))
                self.check(text.replace('{}', 'Parallel'))
                self.check(text.replace('{}', 'Some'), 'gnat2005')

    def test_real_syntax_is_not_taken_for_a_name(self):
        for text in ('type A is access function return T;', 'type A is access protected procedure (X : T);',
                     'type A is not null access procedure;', 'type A is access protected function return T;',
                     'for all X of Y => Z', 'for some X in T => Z',
                     'type T is (A, B) with Size => 8;', 'overriding function F return T;', 'not overriding procedure P;',
                     'type T is synchronized interface;', 'function "and" (L, R : T) return T;', '--  type Some is\nX : T;',
                     'S : String := "type Some is";', 'when X : others => null;', 'package body P is separate;', 'type'):
            with self.subTest(text=text):
                self.assertIsNone(failure(self.check, text))

    def test_parallel_syntax_stays_unsupported(self):
        unit = 'package body P is\n   procedure Q is\n   begin\n      {}\n   end Q;\nend P;\n'
        for mode, reserved in MODES.items():
            self.assertIsNotNone(parse_unit(unit.format('Parallel := 1;'), body=True, reserved=reserved))
            for text in ('parallel for I in 1 .. 2 loop null; end loop;', 'parallel do null; and null; end do;',
                         'parallel (2) for I in 1 .. 2 loop null; end loop;'):
                with self.subTest(mode=mode, text=text):
                    self.assertIsNone(parse_unit(unit.format(text), body=True, reserved=reserved))
        self.assertIsNone(parse_unit(unit.format('Parallel := 1;').replace('Q', 'Parallel'), body=True))


class Configuration(unittest.TestCase):
    def test_only_supported_modes_are_accepted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'src').mkdir()
            text = QUALIFIER.configuration(['P'], None)
            (root / 'x.toml').write_text(text, encoding='utf-8')
            self.assertIsNone(load(root, 'x.toml').language_mode)
            for value in ('"gnat2005"', '"gnat2012"', '"gnat2022"'):
                (root / 'x.toml').write_text(text.replace('[navigation]', f'language_mode = {value}\n[navigation]'), encoding='utf-8')
                self.assertEqual(load(root, 'x.toml').language_mode, value.strip('"'))
            for value in ('"gnat83"', '"gnat95"', '"gnatX"', '"gnat2020"', '"GNAT2022"', '"-gnat2022"', '"Ada 2022"', '"2022"',
                          '""', '2022', 'true', 'false', '["gnat2022"]', '{}'):
                (root / 'x.toml').write_text(text.replace('[navigation]', f'language_mode = {value}\n[navigation]'), encoding='utf-8')
                with self.subTest(value=value), self.assertRaisesRegex(EnhancementError, 'unsupported sources.language_mode'):
                    load(root, 'x.toml')


class Examples(unittest.TestCase):
    """Guide listings use the same words as the sources."""

    def keyword(self, text):
        return '<span class="ada-keyword">Parallel</span>' in text

    def test_code_and_annotation(self):
        text = 'Parallel : Integer := 1;\n'
        for render in (lambda reserved: code(text, reserved=reserved), lambda reserved: source_lexer.annotate(text, (), reserved)):
            self.assertIn('Parallel', render(MODES['gnat2022']))
            self.assertNotRegex(render(MODES['gnat2022']), r'keyword">Parallel')
            self.assertRegex(render(RESERVED), r'keyword">Parallel')

    def test_authored_guide_and_landing_example(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'project'
            shutil.copytree(ROOT / 'authored-fixtures/imgproc', root)
            data = json.loads((root / 'authored.json').read_text(encoding='utf-8'))
            # A guide listing must equal one of the example files.
            guide = root / data['guides'][0]['source']
            text = guide.read_text(encoding='utf-8')
            example = next(root / name for name in data['examples'] if (root / name).read_text(encoding='utf-8') in text)
            old = example.read_text(encoding='utf-8')
            new = old.replace('\nbegin\n', '\n   Parallel : Integer := 1;\nbegin\n', 1)
            self.assertNotEqual(old, new)
            example.write_text(new, encoding='utf-8')
            guide.write_text(text.replace(old, new), encoding='utf-8')
            landing, home = root / data['landing_example'], root / data['home']['source']
            listing = landing.read_text(encoding='utf-8')
            marked = listing.replace('\nbegin\n', '\n   Parallel : Integer := 1;\nbegin\n', 1)
            landing.write_text(marked, encoding='utf-8')
            before = home.read_text(encoding='utf-8')
            home.write_text(before.replace(html.escape(listing.rstrip('\n'), quote=False), html.escape(marked.rstrip('\n'), quote=False)),
                            encoding='utf-8')
            self.assertNotEqual(before, home.read_text(encoding='utf-8'))
            data['inputs'] = {name: digest((root / name).read_bytes()) for name in data['inputs']}
            payload = sorted_json(data).encode()
            (root / 'authored.json').write_bytes(payload)
            config = replace(load(root, 'project.toml'), guide_sha256=digest(payload), ada_example_highlighting=True,
                             ada_landing_example_highlighting=True)
            native = snapshot(config, root / 'native')
            for mode, keyword in ((None, True), ('gnat2022', False)):
                with self.subTest(mode=mode):
                    output = authored.render(replace(config, language_mode=mode), native)
                    for page in (data['guides'][0]['path'], 'index.html'):
                        self.assertIn('Parallel', output[page].decode())
                        self.assertEqual(self.keyword(output[page].decode()), keyword, page)


class OtherReaders(unittest.TestCase):
    """Every other component that reads a specification uses its file's words."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def test_private_child_evidence(self):
        result = QUALIFIER.publish(FIXTURES / 'parallel/source/src', FIXTURES / 'parallel/pristine', 'gnat2022', self.temp / 'site')
        self.assertEqual(result['outcome'], 'accept', result.get('reason'))
        root = self.temp / 'site/root'
        # The first file of the scan: nothing can be left over from an earlier one.
        child = root / 'src/a-child.ads'
        child.write_text('private package Lanes.Users.Parallel is\n   type Depth is range 0 .. 9;\nend Lanes.Users.Parallel;\n',
                         encoding='utf-8')
        sha = digest((root / 'native-bodies.json').read_bytes())
        pin = QUALIFIER.PIN.pin_supplemental(root, 'plain.toml', 'native-bodies.json', sha, root / 'private.json',
                                             ['src/a-child.ads'])
        config = load(root, 'enhance.toml')
        config = replace(config, source_view=config.source_view | {'supplemental_evidence': pin})
        self.assertIsNone(failure(body_inventory, config, packages(config)))
        self.assertEqual(set(body_inventory(config, packages(config))[2].private_libraries), {'lanes.users.parallel'})
        with self.assertRaisesRegex(EnhancementError, 'incorrect supplemental private library ownership'):
            body_inventory(replace(config, language_mode=None), {})
        rival = root / 'src/rival.ads'
        rival.write_text(child.read_text(encoding='utf-8'), encoding='utf-8')
        with self.assertRaisesRegex(EnhancementError, 'duplicate supplemental private library claim: src/'):
            body_inventory(config, packages(config))
        rival.unlink()
        # Not a private unit at all: a clean rejection, with and without a mode.
        child.write_text('package Lanes.Users.Parallel is\nend Lanes.Users.Parallel;\n', encoding='utf-8')
        evidence = json.loads((root / 'private.json').read_text(encoding='utf-8'))
        evidence['private_children']['src/a-child.ads']['sha256'] = digest(child.read_bytes())
        (root / 'private.json').write_text(sorted_json(evidence), encoding='utf-8')
        pin['sha256'] = digest((root / 'private.json').read_bytes())
        for mode in (None, 'gnat2022'):
            with self.subTest(mode=mode):
                self.assertRegex(failure(body_inventory, replace(config, language_mode=mode), {}) or '',
                                 '^EnhancementError: incorrect supplemental private library ownership')

    def test_external_dependency_inventory(self):
        source, site = self.temp / 'source', self.temp / 'native'
        shutil.copytree(FIXTURES / 'parallel/source/src', source / 'src')
        shutil.copytree(FIXTURES / 'parallel/pristine', site)
        result = QUALIFIER.publish(source / 'src', site, 'gnat2022', self.temp / 'site')
        self.assertEqual(result['outcome'], 'accept', result.get('reason'))
        names = [entry[1] for entry in result['destinations'] if entry[0] == 'package']
        text = QUALIFIER.configuration(names, 'gnat2022').replace('["src"]', '["qualification-public"]')
        spec = {'schema_version': 1, 'revision': '0' * 40, 'repository': 'https://github.com/example/fixture',
                'gnatdoc': QUALIFIER.GNATDOC_VERSION, 'source_sha256': hashes(source), 'pristine_sha256': hashes(site),
                'public_sources': sorted('src/' + p.name for p in (source / 'src').glob('*.ads')), 'configuration': text}
        self.assertIsNone(failure(external_types.inventory, spec, source, site))
        types = external_types.inventory(spec, source, site)['types']
        # Order is abbreviated by GNATdoc; its hidden literals include the word.
        self.assertLessEqual({'orders.order', 'kinds.parallel', 'lanes.parallel.width'}, set(types))
        spec['configuration'] = text.replace('language_mode = "gnat2022"\n', '')
        with self.assertRaisesRegex(EnhancementError, 'native declaration profile unmatched'):
            external_types.inventory(spec, source, site)

    def test_instance_references(self):
        path = self.temp / 'p.ads'
        path.write_text('with Lib.Vectors;\npackage P is\n   overriding procedure Parallel (Item : Lib.Vectors.Vector) is null;\nend P;\n',
                        encoding='utf-8')
        native = 'procedure Parallel (Item : Lib.Vectors.Vector)\n'
        start = native.index('Lib.Vectors.Vector')
        for mode, expected in ((None, None), ('gnat2022', 'approved')):
            with self.subTest(mode=mode):
                package = _one(path, mode)
                self.assertEqual(instance_references.resolve('Lib.Vectors.Vector', native, start, len(native) - 2, package,
                                                             {'p': package}, {'lib.vectors.vector': 'approved'}), expected)

    def test_source_listings_and_their_references(self):
        root = self.temp / 'mel'
        shutil.copytree(ROOT / 'source-block-fixtures/mel', root)
        config = load(root, 'docs/gnatdoc-authored-pilot.toml')
        native = snapshot(config, root / 'native')
        data = json.loads((root / 'docs/gnatdoc-authored.json').read_text(encoding='utf-8'))
        for mode, named in ((None, False), ('gnat2022', True)):
            with self.subTest(mode=mode):
                blocks = Blocks(replace(config, language_mode=mode), data, native)
                key = next(k for k, found in blocks.references.declarations.items()
                           if len(found) == 1 and found[0].declaration.kind == 'function')
                owner, _, name = key.rpartition('.')
                text = (f'with {owner};\nprocedure Demo is\n   package Parallel renames {owner};\nbegin\n'
                        f'   Parallel.{name} (X);\nend Demo;\n')
                (root / blocks.base / 'demo.adb').write_text(text, encoding='utf-8')
                self.assertEqual('unique-operation' in {r['context'] for r in blocks.references.occurrences(text, 'demo.adb')}, named)
                self.assertEqual('keyword">Parallel' in blocks.listing('demo.adb'), not named)


@unittest.skipUnless(os.environ.get('GNATDOC_CAPTURE_BROWSER_TESTS') == '1', 'opt-in live Chromium tests')
class LiveBrowser(unittest.TestCase):
    """Chromium follows every source link in both directions; tampered sites must fail."""

    @classmethod
    def setUpClass(cls):
        cls.check = script('check_source_navigation_browser')
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        for site, modes in QUALIFIER.SITES.items():
            result = QUALIFIER.publish(FIXTURES / site / 'source/src', FIXTURES / site / 'pristine', modes[-1], Path(cls.temp.name) / site)
            if result['outcome'] != 'accept':
                raise AssertionError(result['reason'])

    def test_every_link_and_search_result(self):
        for site in QUALIFIER.SITES:
            with self.subTest(site=site):
                work = Path(self.temp.name) / site
                report = self.check.run(work / 'root', work / 'site')
                self.assertEqual(report['status'], 'pass', report['failures'][:5])
                linked = sum(row[2] is not None for row in expected_links(site.capitalize()))
                self.assertEqual((report['body_links'], report['reciprocal_links']), (2 * linked, 4 * linked))
                self.assertGreater(report['searches'], linked)

    def test_tampered_sites_fail(self):
        work = Path(self.temp.name) / 'parallel'
        page = next(p.name for p in (work / 'site/api').glob('*.html') if '<h1>Planner</h1>' in p.read_text(encoding='utf-8'))

        def swap(text, one, two):
            return text.replace(one, '@@').replace(two, one).replace('@@', two)

        cases = {
            'swapped-overload-bodies': (page, lambda t: swap(t, 'planner.adb.html#L19"', 'planner.adb.html#L10"'),
                                        'native heading and its links'),
            'moved-body-line': ('source/src/planner.adb.html', lambda t: swap(t, 'id="L10"', 'id="L11"'), 'body link'),
            'removed-body-link': (page, lambda t: t.replace('planner.adb.html#L5">View body', 'planner.adb.html#L5">Body'),
                                  'native heading and its links'),
            'wrong-return-line': ('source/src/planner.adb.html', lambda t: t.replace('planner.ads.html#L29"', 'planner.ads.html#L25"'),
                                  'body page to specification'),
        }
        for name, (path, change, failing) in cases.items():
            with self.subTest(tamper=name):
                copy = Path(self.temp.name) / name
                shutil.copytree(work / 'site', copy)
                before = (copy / 'api' / path).read_text(encoding='utf-8')
                self.assertNotEqual(before, change(before))
                (copy / 'api' / path).write_text(change(before), encoding='utf-8')
                report = self.check.run(work / 'root', copy)
                self.assertEqual(report['status'], 'fail')
                self.assertIn(failing, {failure['check'] for failure in report['failures']})


if __name__ == '__main__':
    unittest.main()
