"""GNATDOC-PUBLICATION-002: lone comma lines in abbreviated enumerations.

GNATdoc 26.0.0 abbreviates an enumeration of more than ten literals. A
deleted literal below a comment or a blank line leaves its comma alone on a
line. The compiled fixture and the authentic Ada Market Framework closure are
immutable evidence; every edit of native text or source below is synthetic.
"""
from __future__ import annotations

import hashlib
import html
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ada_gnatdoc_enhancer import profiles
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.inventory import public_declarations
from ada_gnatdoc_enhancer.native_html import SECTION, snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.profiles import abbreviated_lines, reconcile

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / 'enumeration-fixtures'
MARKET = ROOT / 'real-fixtures/market-validation'
CASES = json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8'))
POSITIVE = (FIXTURES / 'enumerations/source/src/enumerations.ads').read_text(encoding='utf-8')
PRISTINE = FIXTURES / 'enumerations/pristine'
PAGE = '643dc699357b3b1faa95f14f88ac65bad12a507006529237e54000835489c9dd.html'
CONFIG = ('schema_version = 1\nproject = "Enumerations"\n[gnatdoc]\nversion = "26.0.0"\n[sources]\n'
          'directories = ["src"]\npackages = ["Enumerations"]\ncomment_style = "leading"\n'
          '[navigation]\nmode = "packages"\n[search]\nschema_version = 1\nmode = "documentation"\n'
          '[presentation]\ntheme = true\nsyntax_highlighting = true\ntype_links = true\n')
LONE = 'enumeration-first-eight-last-lone-commas'
VALID = 'enumeration-first-eight-last'
# Every abbreviated type of the positive fixture: rule, omitted literals, lone commas.
EXPECTED = {
    'Eleven': (LONE, 2, 1), 'Thirteen': (LONE, 4, 3), 'Twin': (LONE, 4, 3), 'Seventeen': (LONE, 8, 7),
    'Twenty': (LONE, 11, 10), 'Plain': (VALID, 4, 0), 'Trailing': (VALID, 4, 0), 'Rendered_Only': (VALID, 4, 0),
    'Mixed': (LONE, 4, 1), 'Both_Sides': (LONE, 4, 3), 'Blank_Lines': (LONE, 4, 3), 'Paired': (LONE, 7, 3),
    'Symbols': (LONE, 4, 3),
}


def read(path):
    return (FIXTURES / path).read_text(encoding='utf-8')


def sections(page):
    """Native declaration text by name; every name of these fixtures is unique."""
    return {html.unescape(m[3]): html.unescape(m[4]) for m in SECTION.finditer(page)}


def signatures(source):
    return {d.name: d.signature for d in public_declarations(source)}


SOURCE = signatures(POSITIVE)
NATIVE = sections((PRISTINE / 'api' / PAGE).read_text(encoding='utf-8'))


def stage(folder, source=POSITIVE, *, page=None, mutate=None):
    """A project and a copy of the native site; returns its configuration and site."""
    root = Path(folder) / 'root'
    (root / 'src').mkdir(parents=True)
    (root / 'src/enumerations.ads').write_text(source, encoding='utf-8')
    (root / 'enhance.toml').write_text(CONFIG, encoding='utf-8')
    site = Path(folder) / 'site'
    shutil.copytree(PRISTINE, site)
    target = site / 'api' / PAGE
    if page is not None:
        target.write_text(page, encoding='utf-8')
    if mutate is not None:
        before = target.read_text(encoding='utf-8')
        after = mutate(before)
        if before == after:
            raise AssertionError('mutation had no effect')
        target.write_text(after, encoding='utf-8')
    return load(root, 'enhance.toml'), site


def evaluate(source=POSITIVE, **options):
    with tempfile.TemporaryDirectory() as tmp:
        return snapshot(*stage(tmp, source, **options))


def add_source_view(config):
    """Pin schema-2 source browsing for the pristine fixture site."""
    spec = importlib.util.spec_from_file_location('pin_source_view', ROOT.parent / 'scripts/pin_source_view.py')
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    manifest = config.root / 'native.json'
    tool.pin(config.root, 'enhance.toml', config.root.parent / 'site', manifest, 2)
    (config.root / 'enhance.toml').write_text(
        CONFIG + '[source_view]\nschema_version = 2\nmode = "public-specifications-and-bodies"\n'
        f'native_manifest = "native.json"\nnative_manifest_sha256 = "{hashlib.sha256(manifest.read_bytes()).hexdigest()}"\n',
        encoding='utf-8')
    return load(config.root, 'enhance.toml')


class NativeText(unittest.TestCase):
    """One fixture declaration against edited copies of its native text."""

    def setUp(self):
        self.source, self.native = SOURCE['Thirteen'], NATIVE['Thirteen']

    def reject(self, cases, source=None):
        for label, native in cases.items():
            with self.subTest(case=label):
                self.assertNotEqual(native, self.native)
                self.assertIsNone(reconcile(source or self.source, native))

    def test_native_text_is_the_characterized_rendering(self):
        self.assertEqual(self.native, 'type Thirteen is (\n   Alpha,\n   Bravo,\n   Charlie,\n   Dingo,\n   Echo,\n'
                                      '   Foxtrot,\n   Golf,\n   Hotel,\n,\n,\n,\n   …,\n   Mike);\n')

    def test_projection_records_literals_and_commas(self):
        result = reconcile(self.source, self.native)
        self.assertEqual((result.rule, result.hidden_literals, result.omitted_source_tokens, result.lone_commas),
                         (LONE, 4, ('india', 'juliett', 'kilo', 'lima'), 3))

    def test_wrong_visible_tokens(self):
        n = self.native
        self.reject({
            'defining name': n.replace('Thirteen', 'Other'),
            'first literal': n.replace('Alpha', 'Other'),
            'eighth literal': n.replace('Hotel', 'Other'),
            'last literal': n.replace('Mike', 'Other'),
            'reordered': n.replace('Alpha', '@').replace('Bravo', 'Alpha').replace('@', 'Bravo'),
            'missing literal': n.replace('   Golf,\n', ''),
            'ninth literal shown': n.replace('   Hotel,\n', '   Hotel,\n   India,\n'),
            'ninth literal in place of a comma': n.replace(',\n,\n,\n', ',\n   India,\n,\n,\n', 1),
            'hidden literal shown last': n.replace('   …,\n', '   …,\n   Lima,\n'),
        })

    def test_wrong_number_of_comma_lines(self):
        n = self.native
        self.reject({f'{count} comma lines': n.replace('\n,\n,\n,\n', '\n' + ',\n' * count)
                     for count in (1, 2, 4, 5)})
        # No excess comma at all is the valid abbreviation, accepted as before.
        self.assertEqual(reconcile(self.source, n.replace('\n,\n,\n,\n', '\n')).rule, VALID)

    def test_commas_outside_the_qualified_place(self):
        n = self.native.replace('\n,\n,\n,\n', '\n@')
        run = ',\n,\n,\n'
        self.reject({
            'before the first literal': n.replace('@', '').replace('(\n', '(\n' + run),
            'between visible literals': n.replace('@', '').replace('   Golf,\n', '   Golf,\n' + run),
            'one moved up': n.replace('@', ',\n,\n').replace('   Golf,\n', '   Golf,\n,\n'),
            'after the ellipsis': n.replace('@', '').replace('…,\n', '…,\n' + run),
            'one moved down': n.replace('@', ',\n,\n').replace('…,\n', '…,\n,\n'),
            'after the last literal': n.replace('@', '').replace('Mike', 'Mike,\n,\n,\n'),
            'after the declaration': n.replace('@', '') + run,
        })

    def test_inline_excess_commas(self):
        n = self.native.replace('\n,\n,\n,\n', '\n@')
        self.reject({
            'all on the eighth line': n.replace('Hotel,\n@', 'Hotel,,,,\n'),
            'one on the eighth line': n.replace('Hotel,\n@', 'Hotel,,\n,\n,\n'),
            'one spaced on the eighth line': n.replace('Hotel,\n@', 'Hotel, ,\n,\n,\n'),
            'one line of three': n.replace('@', ',,,\n'),
            'two on one line': n.replace('@', ',,\n,\n'),
            'one on the ellipsis line': n.replace('@   …', ',\n,\n, …'),
            'all on one line': ' '.join(self.native.split()),
            'eighth comma moved to the next line': n.replace('Hotel,\n@', 'Hotel\n,\n,\n,\n,\n'),
            'all the commas of a first literal line': n.replace('Alpha,', 'Alpha\n,').replace('@', ',\n,\n,\n'),
        })

    def test_ellipsis(self):
        n = self.native
        self.reject({
            'missing': n.replace('   …,\n', ''),
            'two': n.replace('   …,\n', '   …,\n   …,\n'),
            'two in one token place': n.replace('…', '……'),
            'dots': n.replace('…', '...'),
            'before the commas': n.replace('\n,\n,\n,\n   …,\n', '\n   …,\n,\n,\n,\n'),
            'among the commas': n.replace('\n,\n,\n,\n   …,\n', '\n,\n   …,\n,\n,\n'),
            'in place of a visible literal': n.replace('Golf', '…'),
            'in place of the last literal': n.replace('Mike', '…'),
            'quoted': n.replace('…', "'…'"),
        })

    def test_suffixes_comments_and_structure(self):
        n = self.native
        self.reject({
            'aspect': n.replace(');', ')\n  with Size => 8;'),
            'second declaration': n + 'type Other is (A);\n',
            'missing semicolon': n.replace(');', ')'),
            'missing parenthesis': n.replace(');', ';'),
            'double semicolon': n.replace(');', ');;'),
            'comment': n.replace('Hotel,\n', 'Hotel,  --  India\n'),
            'comment on a comma line': n.replace('\n,\n', '\n,  --  India\n', 1),
            'derived type': n.replace('is (', 'is new ('),
            'spelling of a literal': n.replace('Hotel', 'HOTEL'),
        })

    def test_indentation_and_blank_lines_are_not_compared(self):
        self.assertEqual(reconcile(self.source, self.native.replace('\n,', '\n ,').replace('\n   …', '\n  \n …')).rule, LONE)

    def test_wrong_or_unsupported_source(self):
        s = self.source
        cases = {
            'duplicate omitted literal': s.replace('Juliett,', 'India,'),
            'duplicate of a visible literal': s.replace('Juliett,', 'Bravo,'),
            'duplicate in another case': s.replace('Juliett,', 'BRAVO,'),
            'aspect': s.replace('Mike);', 'Mike) with Size => 8;'),
            'ellipsis in the source': s.replace('Juliett,', '…,'),
            'reserved word': s.replace('Juliett,', 'others,'),
            'empty place': s.replace('Juliett,', ','),
            'derived type': s.replace('is (', 'is new ('),
            'one literal more': s.replace('Kilo,', 'Kilo,\n      --  Added.\n      Added,'),
            'one literal fewer': s.replace('      --  Literal 10.\n      Juliett,\n', ''),
            'no comments': '\n'.join(line for line in s.split('\n') if '--' not in line),
            'one comment fewer': s.replace('      --  Literal 10.\n', ''),
            'trailing space instead of a comment': s.replace('India,\n      --  Literal 10.\n', 'India, \n'),
        }
        for label, source in cases.items():
            with self.subTest(case=label):
                self.assertNotEqual(source, s)
                self.assertIsNone(reconcile(source, self.native))

    def test_trailing_space_changes_the_rendering_although_the_count_agrees(self):
        # One literal below trailing spaces and one below a comment. GNATdoc
        # renders exactly these lines: the last space gives way to the comma.
        clean = SOURCE['Plain'].replace('      Juliett', '      --  Doc.\n      Juliett')
        one_comma = NATIVE['Plain'].replace('   …', ',\n   …')
        self.assertEqual(reconcile(clean, one_comma).lone_commas, 1)
        for spaces, eighth in ((1, 'Hotel,,'), (2, 'Hotel, ,'), (3, 'Hotel,  ,')):
            source = clean.replace('Hotel,\n', 'Hotel,' + ' ' * spaces + '\n')
            rendered = one_comma.replace('Hotel,', eighth)
            with self.subTest(spaces=spaces):
                self.assertEqual(abbreviated_lines(source)[8:11], [eighth, ',', '…,'])
                for native in (rendered, one_comma, one_comma.replace('\n,\n', '\n,\n,\n')):
                    self.assertIsNone(reconcile(source, native))

    def test_conditions_hold_without_the_replay(self):
        # With a replay that agrees with any native text, the name, the first
        # eight and last literals, the length, the number and the place of the
        # commas must each still be checked.
        def lines(native):
            return [line.strip() for line in native.split('\n') if line.strip()]

        def outcome(source, native):
            profiles.reconcile.cache_clear()
            with mock.patch.object(profiles, 'abbreviated_lines', lambda _: lines(native)):
                return reconcile(source, native)
        self.addCleanup(profiles.reconcile.cache_clear)
        n = self.native
        self.assertEqual(outcome(self.source, n).lone_commas, 3)
        run = ',\n,\n,\n'
        cases = {name: n.replace(name, 'Other') for name in
                 ('Thirteen', 'Alpha', 'Bravo', 'Charlie', 'Dingo', 'Echo', 'Foxtrot', 'Golf', 'Hotel', 'Mike')}
        cases |= {
            'other last literal of the source': n.replace('Mike', 'Lima'),
            'missing eighth literal': n.replace('   Hotel,\n', ''),
            'missing last literal': n.replace('…,\n   Mike', '…'),
            'two ellipses': n.replace('   …,\n', '   …,\n   …,\n'),
            'commas above literal 8': n.replace(run, '').replace('   Hotel', run + '   Hotel'),
            'commas below the ellipsis': n.replace(run, '').replace('…,\n', '…,\n' + run),
            'inline commas': n.replace('Hotel,\n' + run, 'Hotel,,,,\n'),
            'one inline comma': n.replace('Hotel,\n,\n', 'Hotel,,\n'),
        }
        for label, native in cases.items():
            with self.subTest(case=label):
                self.assertNotEqual(native, n)
                self.assertIsNone(outcome(self.source, native))
        ten = NATIVE['Ten'].replace('   India,\n', ',\n   …,\n')
        self.assertNotEqual(ten, NATIVE['Ten'])
        self.assertIsNone(outcome(SOURCE['Ten'], ten))

    def test_ten_literals_are_never_abbreviated(self):
        source, native = SOURCE['Ten'], NATIVE['Ten']
        self.assertEqual(reconcile(source, native).rule, 'exact')
        for commas in range(3):
            with self.subTest(commas=commas):
                shortened = native.replace('   India,\n', ',\n' * commas + '   …,\n')
                self.assertNotEqual(shortened, native)
                self.assertIsNone(reconcile(source, shortened))

    def test_unrelated_declarations_with_comma_lines(self):
        for source, native in (
                ('type R is record\n   A, B : Integer;\nend record;', 'type R is record\n   A,\n,\n   B : Integer;\nend record;'),
                ('type T is array (A, B) of Boolean;', 'type T is array (A,\n,\n B) of Boolean;'),
                ('procedure P (A, B : Integer);', 'procedure P (A,\n,\n B : Integer)'),
                ('type D (A, B : Boolean) is null record;', 'type D (A,\n,\n …,\n B : Boolean) is null record;'),
                ('subtype S is Integer range 1 .. 2;', 'subtype S is Integer range 1 ..\n,\n 2;'),
                ('type E is (A, B);', 'type E is (A,\n,\n B);')):
            with self.subTest(source=source):
                self.assertIsNone(reconcile(source, native))


class CompiledFixture(unittest.TestCase):
    """`tests/enumeration-fixtures`: GNAT-checked sources, GNATdoc 26.0.0 output.

    `scripts/qualify_declaration_markers.py --fixture enumerations` recompiles
    every source and regenerates every page; these tests replay the rest.
    """

    def test_variants_are_exactly_their_recorded_substitutions(self):
        for case in CASES:
            text = POSITIVE
            for item in case['substitutions']:
                self.assertEqual(text.count(item['old']), 1, case['id'])
                text = text.replace(item['old'], item['new'])
            with self.subTest(case=case['id']):
                self.assertEqual(read(case['file']), text)

    def test_positive_projections(self):
        rows = {m['name']: m for m in evaluate().profile_matches}
        self.assertEqual({name: (m['rule'], m['hidden_literals'], m.get('renderer_lone_comma_lines', 0))
                          for name, m in rows.items()}, EXPECTED)
        self.assertEqual(len({m['anchor'] for m in rows.values()}), len(EXPECTED))
        # The lone-comma rule names what is omitted; the older rule is unchanged.
        self.assertEqual(rows['Mixed']['omitted_source_tokens'], ['india', 'juliett', 'kilo', 'lima'])
        self.assertEqual(rows['Symbols']['omitted_source_tokens'], ["'\"'", 'comma', "' '", "'.'"])
        self.assertEqual(rows['Plain']['omitted_source_tokens'], [])
        self.assertNotIn('renderer_lone_comma_lines', rows['Plain'])

    def test_rendered_comma_lines_equal_the_recorded_number(self):
        for name, (_, _, commas) in EXPECTED.items():
            with self.subTest(name=name):
                self.assertEqual(NATIVE[name].split('\n').count(','), commas)

    def test_replay_equals_every_native_rendering(self):
        pages = [(POSITIVE, (PRISTINE / 'api' / PAGE).read_text(encoding='utf-8'))]
        pages += [(read(case['file']), read(case['native'])) for case in CASES if 'native' in case]
        self.assertEqual(len(pages), 18)
        checked = 0
        for source, page in pages:
            native = sections(page)
            for name, signature in signatures(source).items():
                if name in EXPECTED and not signature.endswith('Size => 8;'):
                    with self.subTest(name=name):
                        lines = [line.strip() for line in native[name].split('\n') if line.strip()]
                        self.assertEqual(abbreviated_lines(signature), lines)
                    checked += 1
        self.assertEqual(checked, len(pages) * len(EXPECTED) - 1)

    def test_variant_outcomes_against_original_output(self):
        for case in CASES:
            with self.subTest(case=case['id']):
                if case['against_original'] == 'reject':
                    with self.assertRaises(EnhancementError):
                        evaluate(read(case['file']))
                else:
                    self.assertEqual(len(evaluate(read(case['file'])).profile_matches), len(EXPECTED))

    def test_variant_outcomes_against_own_output(self):
        commas = {'literal-added': ('Thirteen', 4), 'literal-removed': ('Thirteen', 2), 'comment-removed': ('Thirteen', 2),
                  'comment-added': ('Mixed', 2), 'swapped-names': ('Eleven', 10)}
        for case in CASES:
            if 'native' not in case:
                continue
            with self.subTest(case=case['id']):
                if case['kind'] == 'unsupported':
                    with self.assertRaisesRegex(EnhancementError, f"unmatched or swapped: {case['own_rejection']} at "):
                        evaluate(read(case['file']), page=read(case['native']))
                else:
                    rows = {m['name']: m for m in evaluate(read(case['file']), page=read(case['native'])).profile_matches}
                    self.assertEqual(len(rows), len(EXPECTED))
                    name, count = commas.get(case['id'], ('Thirteen', 3))
                    self.assertEqual(rows[name]['renderer_lone_comma_lines'], count)

    def test_omitted_literals_are_recorded_not_inferred(self):
        for case, expected in (('hidden-renamed', ['india', 'other', 'kilo', 'lima']),
                               ('hidden-reordered', ['juliett', 'india', 'kilo', 'lima'])):
            with self.subTest(case=case):
                rows = {m['name']: m for m in evaluate(read(f'variants/{case}.ads')).profile_matches}
                self.assertEqual(rows['Thirteen']['omitted_source_tokens'], expected)

    def test_native_sections_and_anchors_stay_unique(self):
        match = next(m for m in SECTION.finditer((PRISTINE / 'api' / PAGE).read_text(encoding='utf-8')) if m[3] == 'Thirteen')
        anchor = match[1] or match[2]
        twin = next(m for m in SECTION.finditer(match.string) if m[3] == 'Twin')
        other = twin[1] or twin[2]
        cases = {
            'duplicated anchor': (lambda t: t.replace(match[0], match[0] * 2), 'duplicate native declaration anchors'),
            'second matching section': (lambda t: t.replace(match[0], match[0] + match[0].replace(anchor, 'f' * 64)),
                                        'unmatched or swapped: Enumerations.Thirteen'),
            'missing section': (lambda t: t.replace(match[0], ''), 'unmatched or swapped: Enumerations.Thirteen'),
            'swapped headings': (lambda t: t.replace('>Thirteen</h4>', '>@</h4>').replace('>Twin</h4>', '>Thirteen</h4>')
                                 .replace('>@</h4>', '>Twin</h4>'), 'unmatched or swapped: Enumerations.Thirteen'),
            'swapped declarations': (lambda t: t.replace('type Thirteen is (', '@').replace('type Twin is (', 'type Thirteen is (')
                                     .replace('@', 'type Twin is ('), 'unmatched or swapped: Enumerations.Thirteen'),
            'one anchor for two types': (lambda t: t.replace(other, anchor), 'duplicate native declaration anchors'),
        }
        for label, (mutate, reason) in cases.items():
            with self.subTest(case=label):
                with self.assertRaisesRegex(EnhancementError, reason):
                    evaluate(mutate=mutate)


class Publication(unittest.TestCase):
    """Enhance and verify the fixture with search, type links and schema-2 source browsing."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        config, self.site = stage(temp.name)
        self.config = add_source_view(config)
        self.anchors = {m['name']: m['anchor'] for m in snapshot(self.config, self.site).profile_matches}

    def files(self):
        return {p.relative_to(self.site).as_posix(): p.read_bytes() for p in self.site.rglob('*') if p.is_file()}

    def test_publication_is_source_owned_and_idempotent(self):
        enhance(self.config, self.site)
        verify(self.config, self.site)
        first = self.files()
        enhance(self.config, self.site)
        self.assertEqual(first, self.files())
        # GNATdoc's text stays as it is, comma lines included.
        from ada_gnatdoc_enhancer.syntax import CODE, plain
        page = first['api/' + PAGE].decode()
        self.assertIn(NATIVE['Twenty'], [plain(m[2]) for m in CODE.finditer(page)])
        # Type links reach the abbreviated declarations.
        for name in ('Thirteen', 'Seventeen'):
            self.assertIn(f'href="{PAGE}#{self.anchors[name]}" data-type="enumerations.{name.lower()}"', page)
        # Search and source pages hold the literals the snippet omits.
        records = {r['name']: r for r in json.loads(first['api/gnatdoc-search-index.json'])['records']}
        source = first['api/source/src/enumerations.ads.html'].decode()
        entries = {e['name']: e for f in json.loads(first['api/presentation.json'])['source_view']['files']
                   for e in f['declarations']}
        lines = POSITIVE.split('\n')
        for name, anchor in self.anchors.items():
            with self.subTest(name=name):
                record, entry = records['Enumerations.' + name], entries['Enumerations.' + name]
                self.assertEqual(record['href'], f'{PAGE}#{anchor}')
                self.assertIn("'.'" if name == 'Symbols' else 'Kilo', record['text'])
                self.assertEqual(entry['anchor'], anchor)
                self.assertEqual(lines[entry['line'] - 1], f'   type {name} is (')
                self.assertIn(f'id="L{entry["line"]}"', source)
                self.assertIn(f'href="source/src/enumerations.ads.html#L{entry["line"]}"', page)

    def test_hidden_literal_change_after_enhancement_is_rejected(self):
        enhance(self.config, self.site)
        spec = self.config.root / 'src/enumerations.ads'
        for case in ('hidden-renamed', 'hidden-reordered', 'hidden-comma-below'):
            with self.subTest(case=case):
                # The rendering is identical, so only source identity can detect it.
                spec.write_text(read(f'variants/{case}.ads'), encoding='utf-8')
                with self.assertRaisesRegex(EnhancementError, 'source'):
                    verify(self.config, self.site)
        spec.write_text(POSITIVE, encoding='utf-8')
        verify(self.config, self.site)

    def test_swapped_anchors_are_rejected(self):
        one, two = self.anchors['Thirteen'], self.anchors['Twin']
        page = self.site / 'api' / PAGE

        def swap():
            page.write_text(page.read_text(encoding='utf-8').replace(one, '@').replace(two, one).replace('@', two),
                            encoding='utf-8')
        swap()
        with self.assertRaisesRegex(EnhancementError, 'independently pinned'):
            enhance(self.config, self.site)
        swap()
        enhance(self.config, self.site)
        swap()
        with self.assertRaisesRegex(EnhancementError, 'published file differs'):
            verify(self.config, self.site)

    def test_removed_comma_lines_are_rejected_after_enhancement(self):
        enhance(self.config, self.site)
        page = self.site / 'api' / PAGE
        text = page.read_text(encoding='utf-8')
        comma = '\n<span class="ada-operator">,</span>\n'
        self.assertIn(comma, text)
        page.write_text(text.replace(comma, '\n', 1), encoding='utf-8')
        with self.assertRaisesRegex(EnhancementError, 'published file differs'):
            verify(self.config, self.site)


class AuthenticMarketFramework(unittest.TestCase):
    """Unmodified Ada Market Framework e73e82c sources and GNATdoc output.

    Hosted CI runs the complete `qualify` command on this closure.
    """

    AFFECTED = {
        ('Market.Backtest.Allocation', 'Reason'): (13, 'backtest/src/market-backtest-allocation.ads'),
        ('Market.Optimization.Analysis', 'Metric_Name'): (17, 'optimization/src/market-optimization-analysis.ads'),
        ('Market.Validation.Statistics.Bootstrap', 'Statistic'): (
            20, 'validation/src/market-validation-statistics-bootstrap.ads'),
    }

    def test_pinned_inputs_are_unchanged(self):
        spec = json.loads((MARKET / 'input.json').read_text(encoding='utf-8'))
        for folder, key in (('source', 'source_sha256'), ('pristine', 'pristine_sha256')):
            found = {p.relative_to(MARKET / folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in (MARKET / folder).rglob('*') if p.is_file()}
            self.assertEqual(found, spec[key])
        self.assertEqual((len(spec['source_sha256']), len(spec['public_packages'])), (38, 38))

    def test_closure_reconciles(self):
        spec = json.loads((MARKET / 'input.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(MARKET / 'source', root / 'qualification-public')
            (root / 'qualification.toml').write_text(spec['configuration'], encoding='utf-8')
            rows = snapshot(load(root, 'qualification.toml'), MARKET / 'pristine').profile_matches
        self.assertEqual(len(rows), 21)
        found = {(m['package'], m['name']): m for m in rows if m['rule'] == LONE}
        self.assertEqual(found.keys(), self.AFFECTED.keys())
        for key, (size, _) in self.AFFECTED.items():
            with self.subTest(declaration='.'.join(key)):
                self.assertEqual(found[key]['renderer_lone_comma_lines'], size - 10)
                self.assertEqual(found[key]['hidden_literals'], size - 9)
                self.assertEqual(len(found[key]['omitted_source_tokens']), size - 9)

    def test_affected_declarations(self):
        pages = [p.read_text(encoding='utf-8') for p in sorted((MARKET / 'pristine/api').glob('*.html'))]
        for (package, name), (size, path) in self.AFFECTED.items():
            signature = signatures((MARKET / 'source' / path).read_text(encoding='utf-8'))[name]
            page = next(text for text in pages if f'<h1>{package}</h1>' in text)
            native = sections(page)[name]
            commas = ',\n' * (size - 10)
            with self.subTest(declaration=f'{package}.{name}'):
                self.assertEqual(native.count('\n' + commas + '   …,\n'), 1)
                self.assertEqual(reconcile(signature, native).lone_commas, size - 10)
                last = native.rstrip().rsplit('\n', 1)[-1].strip(' );')
                for label, edited in {
                        'one comma fewer': native.replace('\n,\n', '\n', 1), 'one comma more': native.replace('\n,\n', '\n,\n,\n', 1),
                        'last literal': native.replace(last + ')', 'Other)'), 'name': native.replace(name, 'Other', 1),
                        'ellipsis': native.replace('   …,\n', '')}.items():
                    with self.subTest(edit=label):
                        self.assertNotEqual(edited, native)
                        self.assertIsNone(reconcile(signature, edited))


@unittest.skipUnless(os.environ.get('GNATDOC_CAPTURE_BROWSER_TESTS') == '1', 'opt-in live Chromium tests')
class LiveBrowser(unittest.TestCase):
    """Chromium navigation, source links and search for every projection; tampered sites must fail."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            'check_declaration_markers_browser', ROOT.parent / 'scripts/check_declaration_markers_browser.py')
        cls.check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.check)
        cls.tmp = tempfile.TemporaryDirectory()
        config, cls.site = stage(cls.tmp.name)
        cls.config = add_source_view(config)
        enhance(cls.config, cls.site)
        verify(cls.config, cls.site)
        cls.anchors = {m['name']: m['anchor'] for m in evaluate().profile_matches}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_projection_navigates_to_its_native_and_source_text(self):
        report = self.check.run(self.config.root, 'enhance.toml', self.site)
        self.assertEqual(report['status'], 'pass', report['failures'])
        self.assertEqual(report['projections'], len(EXPECTED))
        lone = [name for name, (rule, _, _) in EXPECTED.items() if rule == LONE]
        # Symbols omits one identifier; the other types omit identifiers only.
        searches = sum(EXPECTED[name][1] for name in lone if name != 'Symbols') + 1
        self.assertEqual(len(report['checks']), 2 * (3 * len(EXPECTED) + 1) + 2 * 2 * len(lone) + 2 * searches)

    def test_tampered_sites_fail(self):
        one, two = self.anchors['Thirteen'], self.anchors['Twin']
        comma = '\n<span class="ada-operator">,</span>\n'
        line = POSITIVE[:POSITIVE.index('type Thirteen is')].count('\n') + 1
        link = f'enumerations.ads.html#L{line}"'
        cases = {
            'comma-removed': (PAGE, lambda t: t.replace(comma, '\n', 1), 'rendered declaration equals native text'),
            'swapped-anchors': (PAGE, lambda t: t.replace(one, '@').replace(two, one).replace('@', two),
                                'fragment target is the projected heading'),
            'source-line': (PAGE, lambda t: t.replace(link, f'enumerations.ads.html#L{line + 1}"'),
                            'specification link reaches the complete declaration'),
            'source-literal': ('source/src/enumerations.ads.html', lambda t: t.replace('Juliett,', 'Other,').replace('Juliett<', 'Other<'),
                               'specification link reaches the complete declaration'),
        }
        for name, (path, edit, failing) in cases.items():
            with self.subTest(tamper=name):
                copy = Path(self.tmp.name) / name
                shutil.copytree(self.site, copy)
                target = copy / 'api' / path
                before = target.read_text(encoding='utf-8')
                after = edit(before)
                self.assertNotEqual(before, after)
                target.write_text(after, encoding='utf-8')
                report = self.check.run(self.config.root, 'enhance.toml', copy)
                self.assertEqual(report['status'], 'fail')
                self.assertIn(failing, {f['check'] for f in report['failures']})


if __name__ == '__main__':
    unittest.main()
