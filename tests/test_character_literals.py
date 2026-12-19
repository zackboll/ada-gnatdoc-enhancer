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


EMPTY = FIXTURES / 'empty'
FAILURE = 'unsupported or unbalanced Ada declaration scope'


class FailedInventory(unittest.TestCase):
    """GNATDOC-PUBLICATION-005-R2 (P2): a failed inventory is never an empty one.

    Whatever the native page lists, sections or not, entity list or not, a
    package whose declaration boundaries could not be established is
    rejected: nothing is pinned, enhanced or recorded, and the native pages
    are left as they were. A package whose inventory succeeded may be empty.
    """

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def failed(self, label, page_edit):
        """The `incomplete-qualified-expression` sources with the Character_Defaults page edited."""
        case = CASES['incomplete-qualified-expression']
        source = QUALIFIER.case_source(case, self.temp / label / 'source')
        pages = QUALIFIER.case_pages(case, self.temp / label / 'pages')
        page = next(p for p in (pages / 'api').glob('*.html')
                    if '<h1>Character_Defaults</h1>' in p.read_text(encoding='utf-8'))
        text = page.read_text(encoding='utf-8')
        page.write_bytes(page_edit(text, text[:text.index('<h2>Entities</h2>')]).encode('utf-8'))
        return source, pages, page

    def rejected(self, label, page_edit, message):
        source, pages, page = self.failed(label, page_edit)
        self.assertEqual(_one(source / 'character_defaults.ads', 'gnat2022').inventory_error, FAILURE)
        before = QUALIFIER.tree(pages)
        work = self.temp / label / 'work'
        result = QUALIFIER.publish(source, pages, 'gnat2022', work)
        self.assertEqual(result['outcome'], 'reject', result)
        self.assertIn(message, result['reason'])
        # No pin, no enhancement, no completion record; the native publication is unchanged.
        self.assertFalse((work / 'root/native-bodies.json').exists())
        self.assertFalse((work / 'root/enhance.toml').exists())
        self.assertEqual(QUALIFIER.tree(work / 'site'), before)
        self.assertEqual(QUALIFIER.tree(pages), before)
        return page

    def test_failed_inventory_with_native_sections(self):
        page = self.rejected('sections', lambda text, head: text,
                             'public declarations documented by GNATdoc are missing from the source inventory: '
                             'Character_Defaults: Get, Put (declaration boundaries not established: ' + FAILURE)
        self.assertEqual(len(native_page(page).sections), 2)

    def test_failed_inventory_with_an_empty_entity_list(self):
        page = self.rejected('empty-list', lambda text, head: head + '<h2>Entities</h2><h2>Description</h2>',
                             'declaration boundaries not established: Character_Defaults: ' + FAILURE)
        self.assertEqual((native_page(page).sections, native_html.native_declarations(native_page(page))), ([], {}))

    def test_failed_inventory_without_an_entity_list(self):
        page = self.rejected('no-list', lambda text, head: head + '<h2>Description</h2>',
                             'declaration boundaries not established: Character_Defaults: ' + FAILURE)
        self.assertEqual((native_page(page).sections, native_html.native_declarations(native_page(page))), ([], None))

    def test_the_snapshot_itself_rejects_a_failed_inventory(self):
        # Below the qualifier: the engine's own check and its complete diagnostic.
        from ada_gnatdoc_enhancer.config import load
        for label, edit in (('empty-list', lambda text, head: head + '<h2>Entities</h2><h2>Description</h2>'),
                            ('no-list', lambda text, head: head + '<h2>Description</h2>')):
            with self.subTest(label):
                source, pages, _ = self.failed('snapshot-' + label, edit)
                root = self.temp / ('snapshot-' + label) / 'root'
                shutil.copytree(source, root / 'src')
                packages = sorted(INVENTORY)
                (root / 'plain.toml').write_text(QUALIFIER.configuration(packages, 'gnat2022'), encoding='utf-8')
                with self.assertRaisesRegex(EnhancementError, '^declaration boundaries not established: '
                                            'Character_Defaults: ' + FAILURE + '$'):
                    native_html.snapshot(load(root, 'plain.toml'), pages)

    def empty(self, label, page_edit=None):
        """GNATdoc 26.0.0's pages of two packages that declare nothing, beside Character_Defaults."""
        pages = self.temp / label / 'pages'
        shutil.copytree(EMPTY / 'pristine', pages)
        edited = []
        for page in sorted((pages / 'api').glob('*.html')):
            text = page.read_text(encoding='utf-8')
            if page_edit and ('<h1>Empty_Package</h1>' in text or '<h1>Pure_Empty</h1>' in text):
                page.write_bytes(page_edit(text).encode('utf-8'))
                edited.append(page)
        result = QUALIFIER.publish(EMPTY / 'source/src', pages, 'gnat2022', self.temp / label / 'work')
        return result, edited

    def test_successfully_inventoried_empty_packages(self):
        for name in ('empty_package.ads', 'pure_empty.ads'):
            package = _one(EMPTY / 'source/src' / name, 'gnat2022')
            self.assertEqual((package.declarations, package.inventory_error), ([], None))
        for label, edit in (('with an empty entity list', None),
                            ('without an entity list', lambda text: text.replace('<h2>Entities</h2>', '', 1))):
            with self.subTest(label):
                result, edited = self.empty(label.replace(' ', '-'), edit)
                self.assertEqual([native_html.native_declarations(native_page(p)) for p in edited],
                                 [None, None] if edit else [])
                self.assertEqual(result['outcome'], 'accept', result.get('reason'))
                self.assertTrue(result['idempotent'])
                site = self.temp / label.replace(' ', '-') / 'work/site/api'
                search = json.loads((site / 'gnatdoc-search-index.json').read_text(encoding='utf-8'))['records']
                view = json.loads((site / 'presentation.json').read_text(encoding='utf-8'))['source_view']
                found = {d[1]: d for d in result['destinations']}
                self.assertEqual(sorted(found), ['Character_Defaults', 'Character_Defaults.Get',
                                                 'Character_Defaults.Put', 'Empty_Package', 'Pure_Empty'])
                # An empty package keeps its package-level destination and search entry, and nothing else.
                self.assertEqual((found['Empty_Package'][2], found['Pure_Empty'][2]), (1, 3))
                units = {u['package']: u for u in view['files']}
                for package in ('Empty_Package', 'Pure_Empty'):
                    self.assertEqual([d['name'] for d in units[package]['declarations']], [package])
                    self.assertEqual([r['kind'] for r in search if r['name'].split('.')[0] == package], ['package'])
                # The package beside them keeps its declarations, lines, anchors and body destination.
                self.assertEqual(found['Character_Defaults.Put'][2:],
                                 [3, 'fb9a3da30673259bf67ba41c5787d6c1d8f819a6ea0a49f609237a60d777b709', None,
                                  'unsupported-or-unresolved-profile'])
                self.assertEqual(found['Character_Defaults.Get'][2:],
                                 [6, '0d2acac9955d95276fef757cc9be24067ea6df1643617f6e5ca04f2263cc7ffc', 11, None])
                self.assertEqual(sorted(r['name'] for r in search if r['name'].startswith('Character_Defaults.')),
                                 ['Character_Defaults.Get', 'Character_Defaults.Put'])
                self.assertEqual([b['source'] for b in view['bodies']], ['src/character_defaults.adb'])

    def test_the_empty_fixture_is_gnats_and_gnatdocs(self):
        # Character_Defaults is the site's own page: GNATdoc rendered it identically beside the empty packages.
        self.assertEqual((EMPTY / 'pristine/api' / page_of('Character_Defaults').name).read_bytes(),
                         page_of('Character_Defaults').read_bytes())
        self.assertEqual((EMPTY / 'pristine/api/gnatdoc.css').read_bytes(), (PRISTINE / 'api/gnatdoc.css').read_bytes())
        for name in ('character_defaults.ads', 'character_defaults.adb'):
            self.assertEqual((EMPTY / 'source/src' / name).read_bytes(), (SOURCE / name).read_bytes())
        empty = [p for p in (EMPTY / 'pristine/api').glob('*.html') if 'Entities</h2><h2>Description' in p.read_text()]
        self.assertEqual(sorted(native_page(p).package for p in empty), ['Empty_Package', 'Pure_Empty'])
        self.assertTrue(all(native_page(p).sections == [] for p in empty))

    def test_qualified_literals_and_the_declarations_after_them(self):
        result = QUALIFIER.publish(SOURCE, PRISTINE, 'gnat2022', self.temp / 'site')
        self.assertEqual(result['outcome'], 'accept', result.get('reason'))
        self.assertTrue(result['idempotent'])
        report = QUALIFIER.coverage(self.temp / 'site', SOURCE, INVENTORY, PRISTINE)
        self.assertEqual(report['problems'], [])
        found = {d[1]: d for d in result['destinations']}
        # Each literal form, and the ordinary declarations that follow the last of them.
        for name, line in (('Qualified_Literals.Put_Open', 8), ('Qualified_Literals.Put_Close', None),
                           ('Qualified_Literals.Put_Quotation', None), ('Qualified_Literals.Put_Apostrophe', None),
                           ('Qualified_Literals.Last', 64), ('Character_Defaults.Get', 6)):
            with self.subTest(name):
                self.assertIn(name, found)
                if line is not None:
                    self.assertEqual(found[name][2], line)
        self.assertEqual(found['Qualified_Literals.Last'][4], 85)
        search = {r['name'] for r in json.loads((self.temp / 'site/site/api/gnatdoc-search-index.json')
                                                .read_text(encoding='utf-8'))['records']}
        for package in ('Qualified_Literals', 'Character_Defaults', 'Literal_Users', 'Identifier_Controls'):
            counts = report['packages'][package]['counts']
            with self.subTest(package):
                self.assertEqual(counts['published'], counts['expected'])
                self.assertNotIn('unexpected omission', counts)
                # Every GNAT declaration but a constant has its search entry (constants are never indexed);
                # overloads such as the three Mark have one each.
                expected = [f"{package}.{r['name']}" for r in INVENTORY[package]
                            if r['expected'] and r['kind'] != 'constant']
                self.assertLessEqual(set(expected), search)
                self.assertEqual(counts['search entries'], len(expected))


if __name__ == '__main__':
    unittest.main()
