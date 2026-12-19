"""GNATDOC-PUBLICATION-005: qualified character literals in specifications.

In `Character'('A')` the apostrophe after a name is a tick: `'('` there is
not a character literal. Every reader of Ada text applies the source lexer's
rule, and a public declaration that GNATdoc documents can no longer vanish
from the source inventory, the source view and search while publication
succeeds.

The sources in `character-literal-fixtures/site` were compiled with GNAT and
rendered with GNATdoc 26.0.0; `gnat-inventory.json` is GNAT's record of their
public declarations. `scripts/qualify_character_literals.py` repeats all of
it. These tests need neither tool.
"""
from __future__ import annotations

import html
import importlib.util
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from ada_gnatdoc_enhancer import native_html, profiles, source_lexer, syntax
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.inventory import _one, mask_ada, normalized, public_declarations
from ada_gnatdoc_enhancer.language import MODES, RESERVED

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / 'character-literal-fixtures'
SOURCE, PRISTINE = FIXTURES / 'site/source/src', FIXTURES / 'site/pristine'
CASES = {case['id']: case for case in json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8'))}
INVENTORY = json.loads((FIXTURES / 'gnat-inventory.json').read_text(encoding='utf-8'))
# The literals that broke the boundaries, and ordinary ones.
LITERALS = ("'('", "')'", "';'", "','", "' '", "'''", "'\"'", "'A'", "'-'")


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT.parent / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


QUALIFIER = script('qualify_character_literals')


def package(body):
    return f'package P is\n{body}\nend P;\n'


def names(source, reserved=None):
    found = public_declarations(source) if reserved is None else public_declarations(source, reserved)
    return [d.name for d in found]


def native_page(path, text=None):
    text = path.read_text(encoding='utf-8') if text is None else text
    sections = [native_html.Section(m[1] or m[2], html.unescape(m[3]), html.unescape(m[4]))
                for m in native_html.SECTION.finditer(text)]
    return native_html.NativePage(path, html.unescape(native_html.HEADING.findall(text)[0]), sections, text)


def page_of(name):
    return next(p for p in (PRISTINE / 'api').glob('*.html') if f'<h1>{name}</h1>' in p.read_text(encoding='utf-8'))


class Lexer(unittest.TestCase):
    """One rule: an apostrophe after a name, literal or closing bracket is a tick."""

    def test_the_tick_of_a_qualified_expression(self):
        found = [(t.kind, t.text) for t in source_lexer.tokenize("X := Character'('A')'Image & Character'Pos (')');")
                 if t.kind != 'space']
        self.assertEqual(found[2:8], [('identifier', 'Character'), ('operator', "'"), ('operator', '('),
                                      ('character', "'A'"), ('operator', ')'), ('attribute', "'Image")])
        self.assertEqual(found[9:13], [('identifier', 'Character'), ('attribute', "'Pos"), ('operator', '('),
                                       ('character', "')'")])

    def test_masking_keeps_every_delimiter_and_offset(self):
        for literal in LITERALS:
            with self.subTest(literal=literal):
                text = f"(Value : Character := Character'({literal}));"
                masked = mask_ada(text)
                self.assertEqual(len(masked), len(text))
                self.assertEqual((masked.count('('), masked.count(')')), (2, 2))
                start = text.index(literal, text.index("'(") + 2)
                self.assertEqual(masked[start:start + 3], '   ')
                self.assertEqual(masked[:start], text[:start])

    def test_a_character_literal_where_no_tick_can_be(self):
        for text in ("X := '(';", "F ('(', ')')", "X := A & ';';", "when ',' | ';' =>"):
            with self.subTest(text=text):
                literals = [t.text for t in source_lexer.tokenize(text) if t.kind == 'character']
                self.assertEqual(literals, re.findall(r"'.'", text))
                self.assertEqual(mask_ada(text).count("'"), 0)

    def test_identity_keeps_the_literal(self):
        upper, lower = normalized("Character'('A')"), normalized("Character'('a')")
        self.assertNotEqual(upper, lower)
        self.assertEqual(normalized("CHARACTER'('A')"), upper)
        self.assertNotEqual(normalized("Character'('(')"), normalized("Character'(')')"))
        self.assertEqual(normalized("Character  '  ('(')"), normalized("Character'('(')"))

    def test_profile_tokens_are_balanced(self):
        self.assertEqual(profiles.tokens("(Value : Character := Character'('('))"),
                         ('(', 'value', ':', 'character', ':=', 'character', "'", '(', "'('", ')', ')'))
        for literal in LITERALS:
            with self.subTest(literal=literal):
                found = profiles.tokens(f"(Value : Character := Standard.Character'({literal}))")
                self.assertEqual(found.count('('), found.count(')'))
                self.assertIn(literal, found)

    def test_highlighting_marks_the_literal_not_the_tick(self):
        for text, literals in (("procedure Put (Value : Character := Character'('A'));", ["'A'"]),
                               ("X : Character := Character'('(');", ["'('"]),
                               ("X : String := Character'(')') & ';';", ["')'", "';'"]),
                               ("X : Character := '(';", ["'('"])):
            with self.subTest(text=text):
                result = syntax.highlighted(html.escape(text, quote=False))
                self.assertEqual(re.findall(r'<span class="ada-character">([^<]*)</span>', result), literals)
                self.assertEqual(syntax.plain(result), text)

    def test_a_tick_after_all_delta_or_digits(self):
        # GNAT's scanner reads a tick after these reserved words (A.all'Access);
        # every reader agrees, even where only the lexical reading is legal.
        for word in ('all', 'delta', 'digits'):
            with self.subTest(word=word):
                text = f"X := Item.{word}'('A');"
                found = [(t.kind, t.text) for t in source_lexer.tokenize(text) if t.kind != 'space']
                self.assertEqual(found[4:7], [('keyword', word), ('operator', "'"), ('operator', '(')])
                self.assertEqual(mask_ada(text).count('('), 1)
                self.assertIn(f"{word} ' ( 'A' )", normalized(text))
                self.assertEqual(profiles.tokens(f"(V : C := Item.{word}'('A'))").count("'A'"), 1)
                result = syntax.highlighted(html.escape(text, quote=False))
                self.assertEqual(re.findall(r'<span class="ada-character">([^<]*)</span>', result), ["'A'"])


class Declarations(unittest.TestCase):
    """The declarations after a qualified literal stay where they are."""

    def test_the_reported_package(self):
        found = _one(SOURCE / 'character_defaults.ads', 'gnat2022').declarations
        self.assertEqual([(d.kind, d.name, d.source_line) for d in found], [('procedure', 'Put', 3), ('function', 'Get', 6)])
        self.assertEqual(found[0].signature, "procedure Put\n     (Value : Character := Character'('A'));")

    def test_every_literal_in_every_position(self):
        shapes = ("procedure A (V : Character := Character'({}));",
                  "procedure A (V : Character := Standard.Character'({}));",
                  "function A return Natural is (Character'Pos (Character'({})));",
                  "subtype A is Character range Character'({}) .. Character'({});",
                  "procedure A (V : Character := Character -- type\n     '({}));")
        for shape in shapes:
            for literal in LITERALS:
                with self.subTest(shape=shape, literal=literal):
                    source = package(f'   {shape.format(literal, literal)}\n   procedure B;\nprivate\n   procedure C;')
                    self.assertEqual(names(source), ['A', 'B'])

    def test_the_fixture_inventory_is_gnats(self):
        for path in sorted(SOURCE.glob('*.ads')):
            package = _one(path, 'gnat2022')
            expected = sorted((r['name'].lower(), r['line']) for r in INVENTORY[package.name]
                              if r['expected'] and r['category'] != 'constant')
            with self.subTest(unit=package.name):
                self.assertEqual(sorted((d.name.lower(), d.source_line) for d in package.declarations), expected)

    def test_a_failure_is_reported_not_swallowed(self):
        from ada_gnatdoc_enhancer.inventory import declaration_inventory
        self.assertEqual(declaration_inventory(package("   procedure A (V : Character := Character'(')'));"),
                                               RESERVED), ([d for d in public_declarations(package(
                                                   "   procedure A (V : Character := Character'(')'));"))], None))
        found, reason = declaration_inventory(package("   procedure A (V : Character := Character'('A');"), RESERVED)
        self.assertEqual(found, [])
        self.assertIn('unbalanced', reason)


class Modes(unittest.TestCase):
    """Whether `Some'(` is a tick depends on whether `some` is reserved."""

    SOME = package("   type Some is ('(', ')');\n   procedure Put (V : Some := Some'('('));\n   procedure Next;")
    PARALLEL = package("   type Parallel is ('(', ')');\n   procedure Put (V : Parallel := Parallel'(')'));\n"
                       "   procedure Next;")

    def test_a_name_in_its_mode(self):
        self.assertEqual(names(self.SOME, MODES['gnat2005']), ['Some', 'Put', 'Next'])
        for mode in ('gnat2005', 'gnat2012', 'gnat2022'):
            with self.subTest(mode=mode):
                self.assertEqual(names(self.PARALLEL, MODES[mode]), ['Parallel', 'Put', 'Next'])
                self.assertIsNone(source_lexer.malformed(self.PARALLEL, MODES[mode]))

    def test_a_reserved_word_is_reported_with_its_mode(self):
        for text, reserved in ((self.SOME, MODES['gnat2012']), (self.SOME, MODES['gnat2022']), (self.PARALLEL, RESERVED)):
            with self.subTest(text=text[:40], reserved=len(reserved)):
                found = source_lexer.malformed(text, reserved)
                self.assertIsNotNone(found)
                self.assertIn('a reserved word in this language mode', found[1])

    def test_the_file_pragma_decides(self):
        source = (SOURCE / 'some_literals.ads').read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'some_literals.ads'
            path.write_text(source, encoding='utf-8')
            for mode in ('gnat2012', 'gnat2022'):
                self.assertEqual([d.name for d in _one(path, mode).declarations], ['Some', 'Put', 'Get'])
            path.write_text(source.replace('pragma Ada_2005;\n', ''), encoding='utf-8')
            with self.assertRaisesRegex(EnhancementError, 'reserved word'):
                _one(path, 'gnat2022')


class Malformed(unittest.TestCase):
    """An apostrophe or quotation mark that no lexical element explains is rejected."""

    def test_reasons(self):
        for text, reason in (("X : C := Character'('AB');", 'neither a character literal nor a tick'),
                             ('X : String := "ab;', 'unterminated string literal'),
                             ("X : C := Character';", 'not followed by a parenthesis or an attribute'),
                             ("X : C := 'A;", 'neither a character literal nor a tick'),
                             ("X : C := Character'(''');", None),
                             ("X : C := Character' -- c\n ('A');", None),
                             ("X : C := Character' ('A');", None),
                             ("X : T := T'Access; Y : T := T'Range; Z : T := T'Mod (3);", None),
                             ("X : C := F (1)'Image;", None),
                             ("X : N := Item.all'Size; Y : A := Item.all'Unchecked_Access;", None),
                             ("W : N := Fixed'Digits'Img'Length;", None)):
            with self.subTest(text=text):
                found = source_lexer.malformed(text)
                if reason is None:
                    self.assertIsNone(found)
                else:
                    self.assertIsNotNone(found)
                    self.assertIn(reason, found[1])

    def test_a_malformed_specification_is_rejected_with_its_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'p.ads'
            path.write_text(package("   procedure A;\n   procedure B (V : Character := Character'('AB'));"))
            with self.assertRaisesRegex(EnhancementError, r'malformed Ada lexical element: p\.ads:3:'):
                _one(path, 'gnat2022')


class NativeEvidence(unittest.TestCase):
    """GNATdoc's entity list, read strictly, against the page's own declarations."""

    def test_the_documented_declarations(self):
        page = native_page(page_of('Entity_Kinds'))
        found = {page.sections[[s.anchor for s in page.sections].index(a)].name: c
                 for a, c in native_html.native_declarations(page).items()}
        # Exceptions, objects, the operator, the generic and the instance are not inventoried.
        self.assertEqual(sorted(found), ['Cell', 'Cell_Access', 'Codes', 'Count', 'Draw', 'Drawable', 'Last',
                                         'Paint', 'Reset', 'Shape', 'Small', 'Twice'])
        self.assertEqual(found['Small'], 'Subtypes')
        self.assertEqual(found['Drawable'], 'Interface Types')

    def test_a_page_without_an_entity_list_has_no_evidence(self):
        path = page_of('Character_Defaults')
        text = path.read_text(encoding='utf-8')
        start, end = text.index('<h2>Entities</h2>'), text.index('<h2>Description</h2>')
        self.assertIsNone(native_html.native_declarations(native_page(path, text[:start] + text[end:])))

    def test_a_changed_entity_list_is_rejected(self):
        path = page_of('Qualified_Literals')
        text = path.read_text(encoding='utf-8')
        first = re.search(r'<li><a href=#([a-f0-9]{64})>([^<]+)</a>', text)
        for label, changed, reason in (
                ('unknown category', text.replace('<h3>Subprograms</h3>', '<h3>Routines</h3>'), 'unknown native entity'),
                ('duplicate', text.replace(first[0], first[0] * 2), 'entity list differs'),
                ('renamed', text.replace(first[0], first[0].replace(first[2] + '<', 'Other<')), 'entity list differs'),
                ('missing', text.replace(first[0], ''), 'missing from the entity list'),
                ('elsewhere', text.replace('<h2>Entities</h2>', '').replace('<h2>Description</h2>',
                                                                            '<h2>Description</h2><h2>Entities</h2>'),
                 'unsupported native entity list'),
                ('foreign page', text.replace(f'href=#{first[1]}', 'href=other.html'), 'entity list differs')):
            with self.subTest(label=label):
                self.assertNotEqual(changed, text)
                with self.assertRaisesRegex(EnhancementError, reason):
                    native_html.native_declarations(native_page(path, changed))


class Publication(unittest.TestCase):
    """The committed site, published as the qualification publishes it."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def publish(self, mode='gnat2022', name='site', source=SOURCE, pages=PRISTINE):
        return QUALIFIER.publish(source, pages, mode, self.temp / name)

    def test_every_gnat_declaration_is_published_or_omitted_for_a_reason(self):
        result = self.publish()
        self.assertEqual(result['outcome'], 'accept', result.get('reason'))
        self.assertTrue(result['idempotent'])
        report = QUALIFIER.coverage(self.temp / 'site', SOURCE, INVENTORY, PRISTINE)
        self.assertEqual(report['problems'], [])
        totals = report['totals']
        self.assertEqual((totals['public'], totals['expected'], totals['published'], totals['specification links'],
                          totals['search entries'], totals['unresolved']), (85, 66, 65, 65, 60, 0))
        self.assertEqual(totals['explicit omission: constant outside a flat package'], 1)
        self.assertNotIn('unexpected omission', totals)
        last = next(r for r in report['packages']['Qualified_Literals']['declarations'] if r['name'] == 'Last')
        self.assertEqual((last['published']['line'], last['published']['body_line']), (64, 85))

    def test_the_language_modes_give_the_same_destinations(self):
        first = self.publish()
        self.assertEqual(self.publish('gnat2012', 'ada2012')['destinations'], first['destinations'])
        default = self.publish(None, 'default')
        self.assertEqual(default['outcome'], 'reject')
        self.assertIn('a reserved word in this language mode', default['reason'])
        subset = QUALIFIER.units(QUALIFIER.SITES['ada2005']['units'], self.temp / 'ada2005-source')
        found = [self.publish(mode, 'ada2005-' + mode, subset, FIXTURES / 'ada2005/pristine')
                 for mode in ('gnat2005', 'gnat2012', 'gnat2022')]
        self.assertEqual([r['outcome'] for r in found], ['accept'] * 3)
        self.assertTrue(all(r['destinations'] == found[0]['destinations'] for r in found))
        report = QUALIFIER.coverage(self.temp / 'ada2005-gnat2005', subset,
                                    QUALIFIER.committed(['Character_Defaults', 'Parallel_Literals', 'Some_Literals']),
                                    FIXTURES / 'ada2005/pristine')
        self.assertEqual((report['problems'], report['totals']['published']), ([], 8))

    def test_published_changes_are_rejected(self):
        self.assertEqual(self.publish()['outcome'], 'accept')
        report = QUALIFIER.tampering(self.temp / 'site')
        self.assertEqual(sorted(report['changes']), ['body line changed', 'declaration removed from the source view',
                                                     'search entry removed', 'specification line changed',
                                                     'specification link removed'])
        self.assertEqual(report['result'], 'pass', report)

    def test_coverage_reports_a_missing_declaration(self):
        self.assertEqual(self.publish()['outcome'], 'accept')
        inventory = json.loads(json.dumps(INVENTORY))
        extra = dict(inventory['Qualified_Literals'][0], name='Put_Missing', line=7)
        inventory['Qualified_Literals'].append(extra)
        report = QUALIFIER.coverage(self.temp / 'site', SOURCE, inventory, PRISTINE)
        self.assertIn('Qualified_Literals.Put_Missing line 7: not published', report['problems'])
        self.assertEqual(report['totals']['unexpected omission'], 1)

    def test_coverage_reports_a_wrong_line(self):
        self.assertEqual(self.publish()['outcome'], 'accept')
        page = next(p for p in (self.temp / 'site/site/api').glob('*.html')
                    if '<h1>Qualified_Literals</h1>' in p.read_text(encoding='utf-8'))
        text, link = page.read_text(encoding='utf-8'), 'qualified_literals.ads.html#L8"'
        self.assertEqual(text.count(link), 1)
        page.write_text(text.replace(link, 'qualified_literals.ads.html#L9"'), encoding='utf-8')
        report = QUALIFIER.coverage(self.temp / 'site', SOURCE, INVENTORY, PRISTINE)
        self.assertEqual(report['problems'], ['Qualified_Literals.Put_Open line 8: specification link'])

    def test_coverage_reports_a_missing_search_entry(self):
        self.assertEqual(self.publish()['outcome'], 'accept')
        index = self.temp / 'site/site/api/gnatdoc-search-index.json'
        data = json.loads(index.read_text(encoding='utf-8'))
        kept = [r for r in data['records'] if r['name'] != 'Qualified_Literals.Put_Open']
        self.assertEqual(len(kept), len(data['records']) - 1)
        index.write_text(json.dumps(dict(data, records=kept)), encoding='utf-8')
        report = QUALIFIER.coverage(self.temp / 'site', SOURCE, INVENTORY, PRISTINE)
        self.assertEqual(report['problems'], ['Qualified_Literals.Put_Open line 8: one search entry'])

    def test_recorded_cases(self):
        for name, case in CASES.items():
            with self.subTest(case=name):
                source = QUALIFIER.case_source(case, self.temp / name / 'source')
                pages = QUALIFIER.case_pages(case, self.temp / name / 'pages')
                result = QUALIFIER.publish(source, pages, case.get('mode', 'gnat2022'), self.temp / name / 'work')
                self.assertEqual(result['outcome'], case['enhancer'], result.get('reason'))
                if case['enhancer'] == 'reject':
                    self.assertIn(case['reason'], result['reason'])

    def test_the_comment_case_keeps_every_following_line(self):
        case = CASES['comment-between-tick-and-parenthesis']
        source = QUALIFIER.case_source(case, self.temp / 'source')
        result = QUALIFIER.publish(source, QUALIFIER.case_pages(case, self.temp / 'pages'), 'gnat2022', self.temp / 'w')
        self.assertEqual(result['outcome'], 'accept', result.get('reason'))
        moved = {d[1]: d[2] for d in result['destinations']}
        original = {d[1]: d[2] for d in self.publish()['destinations']}
        self.assertLessEqual({'Qualified_Literals.Put_Semicolon', 'Qualified_Literals.Last'}, moved.keys() & original.keys())
        self.assertEqual(moved['Qualified_Literals.Put_Semicolon'], original['Qualified_Literals.Put_Semicolon'])
        self.assertEqual(moved['Qualified_Literals.Last'], original['Qualified_Literals.Last'] + 1)

    def test_a_lost_declaration_is_never_published_silently(self):
        """The defect itself: masking `'('` as a literal again loses the package's declarations."""
        from unittest import mock
        from ada_gnatdoc_enhancer import inventory

        def old_mask(text, comments=True, reserved=RESERVED):
            out = list(text)
            for i in range(len(text) - 2):
                if text[i] == "'" and text[i + 2] == "'":
                    out[i:i + 3] = '   '
            return ''.join(out)

        with mock.patch.object(inventory, 'mask_ada', old_mask):
            result = self.publish()
        self.assertEqual(result['outcome'], 'reject')
        self.assertIn('missing from the source inventory', result['reason'])

    def test_a_failed_inventory_is_not_published_without_an_entity_list(self):
        """Without GNATdoc's entity list, the failure itself still stops publication."""
        case = CASES['incomplete-qualified-expression']
        source = QUALIFIER.case_source(case, self.temp / 'source')
        pages = QUALIFIER.case_pages(case, self.temp / 'pages')
        page = next(p for p in (pages / 'api').glob('*.html') if '<h1>Character_Defaults</h1>' in p.read_text(encoding='utf-8'))
        text = page.read_text(encoding='utf-8')
        start, end = text.index('<h2>Entities</h2>'), text.index('<h2>Description</h2>')
        page.write_text(text[:start] + text[end:], encoding='utf-8')
        self.assertIsNone(native_html.native_declarations(native_page(page)))
        result = QUALIFIER.publish(source, pages, 'gnat2022', self.temp / 'work')
        self.assertEqual(result['outcome'], 'reject')
        self.assertIn('declaration boundaries not established: Character_Defaults', result['reason'])


if __name__ == '__main__':
    unittest.main()
