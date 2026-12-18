"""GNATDOC-PUBLICATION-001: overriding indicators, abstract and null subprograms.

GNATdoc 26.0.0 renders a subprogram declaration as its specification only,
so `overriding`/`not overriding`, `is abstract` and `is null` are
source-owned and never rendered. The authentic Ada Market Framework inputs
and the compiler-checked synthetic fixture are immutable evidence; the
string mutations and HTML tampering below are synthetic.
"""
from __future__ import annotations

import hashlib
import html
import importlib.util
import json
import os
import re
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.inventory import public_declarations
from ada_gnatdoc_enhancer.native_html import SECTION, snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.profiles import marker_profile, reconcile, tokens
from ada_gnatdoc_enhancer.qualification import check_snapshot, run as qualify

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / 'marker-fixtures'
MARKET = ROOT / 'real-fixtures' / 'market-storage'
STRATEGIES = json.loads((ROOT / 'real-fixtures' / 'market-strategies-excerpts.json').read_text(encoding='utf-8'))
CASES = json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8'))
POSITIVE = (FIXTURES / 'markers/source/src/markers.ads').read_text(encoding='utf-8')
PRISTINE = FIXTURES / 'markers/pristine'
CONFIG = ('schema_version = 1\nproject = "Markers"\n[gnatdoc]\nversion = "26.0.0"\n[sources]\n'
          'directories = ["src"]\npackages = ["Markers"]\ncomment_style = "leading"\n'
          '[navigation]\nmode = "packages"\n[search]\nschema_version = 1\nmode = "documentation"\n'
          '[presentation]\ntheme = true\nsyntax_highlighting = true\ntype_links = true\n')
PAGE = '0c72058cb79c9abed9c859cba6e54f8260baeda9dea1cd48620cc3aebee98a97.html'

# Expected projection of every non-exact declaration of the positive fixture:
# (name, line of the leading comment) -> (rule, omitted source tokens).
EXPECTED = {
    ('Open', 8): ('abstract-subprogram-profile', ['is', 'abstract']),
    ('Count', 11): ('abstract-subprogram-profile', ['is', 'abstract']),
    ('Reset', 14): ('null-procedure-profile', ['is', 'null']),
    ('Size', 17): ('abstract-subprogram-profile', ['is', 'abstract']),
    ('Visit', 20): ('abstract-subprogram-profile', ['is', 'abstract']),
    ('Open', 28): ('overriding-indicator-profile', ['overriding']),
    ('Count', 31): ('overriding-indicator-profile', ['overriding']),
    ('Close', 35): ('overriding-indicator-profile', ['not', 'overriding']),
    ('Reset', 38): ('null-procedure-profile', ['overriding', 'is', 'null']),
    ('Size', 41): ('expression-function-profile', ['overriding']),
    ('Visit', 44): ('overriding-indicator-profile', ['overriding']),
    ('Flush', 49): ('overriding-indicator-profile', ['not', 'overriding']),
    ('Empty', 57): ('abstract-subprogram-profile', ['not', 'overriding', 'is', 'abstract']),
    ('Clear', 61): ('null-procedure-profile', ['is', 'null']),
    ('Note', 64): ('null-procedure-profile', ['is', 'null']),
    ('Note', 67): ('null-procedure-profile', ['is', 'null']),
}


def section_code(excerpt):
    return html.unescape(SECTION.fullmatch(excerpt)[4])


def evaluate(source, site_root=PRISTINE, *, mutate=None):
    """Snapshot one Markers source against a copy of a native site."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'root'
        (root / 'src').mkdir(parents=True)
        (root / 'src/markers.ads').write_text(source, encoding='utf-8')
        (root / 'enhance.toml').write_text(CONFIG, encoding='utf-8')
        site = Path(tmp) / 'site'
        shutil.copytree(site_root, site)
        if mutate is not None:
            page = site / 'api' / PAGE
            page.write_text(mutate(page.read_text(encoding='utf-8')), encoding='utf-8')
        return snapshot(load(root, 'enhance.toml'), site)


class MarkerGrammar(unittest.TestCase):
    """Synthetic lexical boundaries of the three new projections."""

    def rule(self, source, native):
        result = reconcile(source, native)
        return None if result is None else (result.rule, result.omitted_source_tokens)

    def test_abstract_null_and_indicators(self):
        native = 'procedure P (X : in out T)'
        self.assertEqual(self.rule('procedure P (X : in out T) is abstract;', native),
                         ('abstract-subprogram-profile', ('is', 'abstract')))
        self.assertEqual(self.rule('procedure P (X : in out T) is null;', native),
                         ('null-procedure-profile', ('is', 'null')))
        self.assertEqual(self.rule('overriding procedure P (X : in out T);', native),
                         ('overriding-indicator-profile', ('overriding',)))
        self.assertEqual(self.rule('not overriding\n procedure P (X : in out T) is null;', native),
                         ('null-procedure-profile', ('not', 'overriding', 'is', 'null')))
        self.assertEqual(self.rule('overriding function F return T.U is abstract;', 'function F return T.U'),
                         ('abstract-subprogram-profile', ('overriding', 'is', 'abstract')))
        self.assertEqual(self.rule('procedure P is null;', 'procedure P'), ('null-procedure-profile', ('is', 'null')))

    def test_comments_and_case_are_not_identity(self):
        source = ('--  overriding is abstract\n   OVERRIDING -- note\n   Procedure P (X : T) -- is null\n'
                  '   IS Null;')
        self.assertEqual(self.rule(source, 'procedure P (X : T)'),
                         ('null-procedure-profile', ('overriding', 'is', 'null')))

    def test_access_formals_and_defaults_compare_token_for_token(self):
        source = ('overriding procedure Q (DB : C; After : access constant Series; '
                  'Visit : not null access procedure (Item : Series); Limit : Positive := 10);')
        native = ('procedure Q (DB : C; After : access constant Series; '
                  'Visit : not null access procedure (Item : Series); Limit : Positive := 10)')
        self.assertEqual(self.rule(source, native)[0], 'overriding-indicator-profile')
        for old, new in (('access constant', 'access'), ('(Item : Series)', '(Other : Series)'),
                         (':= 10', ':= 11'), ('not null access', 'access'), ('Visit', 'Visitor'),
                         ('Positive', 'Natural')):
            with self.subTest(change=old):
                self.assertIsNone(reconcile(source, native.replace(old, new, 1)))

    def test_native_must_omit_exactly_the_markers(self):
        source = 'overriding procedure P (X : T) is null;'
        for native in ('procedure P (X : T) is', 'procedure P (X : T) is null;', 'overriding procedure P (X : T) is',
                       'procedure P (X : T);', 'null procedure P (X : T)', 'procedure P', 'procedure P (X : T) null',
                       'is null procedure P (X : T)', 'procedure Q (X : T)', 'function P (X : T) return T'):
            with self.subTest(native=native):
                self.assertIsNone(reconcile(source, native))

    def test_unsupported_suffixes_and_forms(self):
        native = 'procedure P (X : T)'
        for source in ('procedure P (X : T) is abstract with Inline;', 'procedure P (X : T) is null with Inline;',
                       'overriding procedure P (X : T) with Inline;', 'overriding procedure P (X : T) renames Q;',
                       'procedure P (X : T) is abstract is null;', 'procedure P (X : T) is abstract X;',
                       'procedure P (X : T) is separate;', 'overriding procedure P (X : T) is new G;',
                       'procedure P (X : T) is abstract', 'overriding overriding procedure P (X : T);',
                       'not procedure P (X : T) is null;', 'procedure overriding P (X : T);',
                       'not abstract procedure P (X : T) is null;', 'overriding procedure P (X : T) renames;',
                       'overriding procedure P (X : T) is null; procedure R;', 'abstract procedure P (X : T);'):
            with self.subTest(source=source):
                self.assertIsNone(reconcile(source, native))

    def test_null_completion_is_procedure_only(self):
        self.assertIsNone(reconcile('function F return T is null;', 'function F return T'))
        self.assertIsNone(marker_profile(tokens('function F return T is null;')))

    def test_formal_part_and_result_structure(self):
        for source, native in (('procedure P () is null;', 'procedure P ()'),
                               ('procedure P (X) is null;', 'procedure P (X)'),
                               ('procedure P (X : ) is null;', 'procedure P (X : )'),
                               ('procedure P (: T) is null;', 'procedure P (: T)'),
                               ('procedure P (X, : T) is null;', 'procedure P (X, : T)'),
                               ('function F return access T is abstract;', 'function F return access T'),
                               ('function F return is abstract;', 'function F return'),
                               ('function F return T. is abstract;', 'function F return T.'),
                               ('function F return T range 1 .. 2 is abstract;', 'function F return T range 1 .. 2'),
                               ('function "=" (L, R : T) return Boolean is abstract;', 'function "=" (L, R : T) return Boolean'),
                               ('procedure P is abstract;', 'procedure P is')):
            with self.subTest(source=source):
                self.assertIsNone(reconcile(source, native))

    def test_strings_cannot_supply_markers(self):
        source = 'procedure P (S : String := "is abstract;") is null;'
        self.assertEqual(self.rule(source, 'procedure P (S : String := "is abstract;")')[0], 'null-procedure-profile')
        self.assertIsNone(reconcile(source, 'procedure P (S : String := "is null;")'))
        # A commented marker is not a marker: only the existing exact identity applies.
        result = reconcile('procedure P (S : String := "x"); -- is null;', 'procedure P (S : String := "x")')
        self.assertEqual((result.rule, result.omitted_source_tokens), ('exact', ()))

    def test_markers_without_omission_stay_exact(self):
        self.assertIsNone(marker_profile(tokens('procedure P (X : T);')))
        self.assertEqual(reconcile('procedure P (X : T);', 'procedure P (X : T)').rule, 'exact')

    def test_expression_function_indicator(self):
        source = 'overriding function F (X : T) return U is (X.Y);'
        self.assertEqual(self.rule(source, 'function F (X : T) return U'),
                         ('expression-function-profile', ('overriding',)))
        # The form including the indicator, accepted before, is unchanged.
        self.assertEqual(self.rule(source, 'overriding function F (X : T) return U'),
                         ('expression-function-profile', ()))
        self.assertIsNone(reconcile(source, 'not overriding function F (X : T) return U'))
        self.assertIsNone(reconcile('function F (X : T) return U is (X.Y);', 'overriding function F (X : T) return U'))


class RenamingTargets(unittest.TestCase):
    """A marked overload counts as an overload and is never itself a target."""

    SOURCE = 'procedure Finish (Value : Integer) renames Close;'
    NATIVE = 'procedure Finish (Value : Integer)'
    ORDINARY = 'procedure Close (Value : Integer);'
    MARKED = ('overriding procedure Close (Item : in out Child);',
              'not overriding procedure Close (Item : in out Child);',
              '--  Comment.\n   OVERRIDING  -- note\n   Procedure CLOSE (Item : in out Child);',
              'overriding procedure Close (Item : in out Child) is null;',
              'not overriding procedure Close (Item : Child) is abstract;',
              'overriding procedure Close (Item : in out Child) with Inline;',
              'overriding procedure Close (Item : in out Child) renames Shut;',
              'overriding function Close (Item : Child) return Integer;',
              'not overriding function Close (Item : Child) return Integer is (1);')

    def rule(self, *targets):
        result = reconcile(self.SOURCE, self.NATIVE, targets)
        return None if result is None else (result.rule, result.target_name, result.omitted_source_tokens)

    def test_unique_ordinary_target(self):
        accepted = ('subprogram-renaming-profile', 'close', ('renames', 'close', ';'))
        self.assertEqual(self.rule(self.ORDINARY), accepted)
        # Marked declarations with another defining name do not compete, even
        # when the target name occurs elsewhere in them.
        for other in ('overriding procedure Open (Item : in out Child);',
                      'not overriding procedure Open (Close : Integer);',
                      'overriding procedure Open (Item : Child) renames Close;'):
            with self.subTest(other=other):
                self.assertEqual(self.rule(self.ORDINARY, other), accepted)
                self.assertEqual(self.rule(other, self.ORDINARY), accepted)

    def test_marked_overload_is_ambiguous_in_both_orders(self):
        for marked in self.MARKED:
            with self.subTest(marked=marked):
                self.assertIsNone(self.rule(self.ORDINARY, marked))
                self.assertIsNone(self.rule(marked, self.ORDINARY))

    def test_marked_overloads_without_an_ordinary_one(self):
        for first in self.MARKED:
            for second in self.MARKED:
                with self.subTest(first=first, second=second):
                    self.assertIsNone(self.rule(first, second))

    def test_sole_marked_target_is_unsupported(self):
        for target in ('overriding procedure Close (Value : Integer);', 'not overriding procedure Close (Value : Integer);',
                       'procedure Close (Value : Integer) is abstract;', 'procedure Close (Value : Integer) is null;',
                       'overriding procedure Close (Value : Integer) is null;'):
            with self.subTest(target=target):
                self.assertIsNone(self.rule(target))

    def test_ordinary_overloads_stay_ambiguous(self):
        self.assertIsNone(self.rule(self.ORDINARY, 'procedure Close (Item : in out Child);'))
        self.assertIsNone(self.rule(self.ORDINARY, self.ORDINARY))


class CompiledFixture(unittest.TestCase):
    """`tests/marker-fixtures`: GNAT-checked sources, GNATdoc 26.0.0 output.

    `scripts/qualify_declaration_markers.py` recompiles every source and
    regenerates the native output; these tests replay the enhancer half.
    """

    def test_variants_are_exactly_their_recorded_substitutions(self):
        for case in CASES:
            text = POSITIVE
            for item in case['substitutions']:
                self.assertEqual(text.count(item['old']), 1, case['id'])
                text = text.replace(item['old'], item['new'])
            with self.subTest(case=case['id']):
                self.assertEqual((FIXTURES / case['file']).read_text(encoding='utf-8'), text)

    def test_positive_projections(self):
        native = evaluate(POSITIVE)
        found = {(m['name'], m['line']): (m['rule'], m['omitted_source_tokens']) for m in native.profile_matches}
        self.assertEqual(found, EXPECTED)
        anchors = [m['anchor'] for m in native.profile_matches]
        self.assertEqual(len(anchors), len(set(anchors)))
        self.assertTrue(all(m['omitted_text_ownership'].startswith('source only') for m in native.profile_matches))

    def test_overloads_keep_their_own_anchor(self):
        page = (PRISTINE / 'api' / PAGE).read_text(encoding='utf-8')
        sections = {html.unescape(m[4]).strip(): m[1] or m[2] for m in SECTION.finditer(page)}
        native = evaluate(POSITIVE)
        by_line = {(m['name'], m['line']): m['anchor'] for m in native.profile_matches}
        self.assertEqual(by_line[('Open', 8)], sections['procedure Open (Item : in out Store)'])
        self.assertEqual(by_line[('Open', 28)], sections['procedure Open (Item : in out Child)'])
        self.assertEqual(by_line[('Note', 64)], sections['procedure Note (Value : Integer)'])
        self.assertEqual(by_line[('Note', 67)], sections['procedure Note (Amount : Float)'])

    def test_variant_outcomes_against_original_output(self):
        for case in CASES:
            with self.subTest(case=case['id']):
                source = (FIXTURES / case['file']).read_text(encoding='utf-8')
                if case['against_original'] == 'reject':
                    with self.assertRaises(EnhancementError):
                        evaluate(source)
                else:
                    self.assertTrue(evaluate(source).profile_matches)

    def test_variant_outcomes_against_own_output(self):
        # GNATdoc's own page for each renaming variant: only the recorded
        # declaration is rejected, so the snapshot failure is the renaming's.
        cases = [case for case in CASES if 'native' in case]
        self.assertEqual(len(cases), 4)
        for case in cases:
            with self.subTest(case=case['id']):
                source = (FIXTURES / case['file']).read_text(encoding='utf-8')
                page = (FIXTURES / case['native']).read_text(encoding='utf-8')
                if 'own_rejection' in case:
                    with self.assertRaisesRegex(EnhancementError, f"unmatched or swapped: {case['own_rejection']} at "):
                        evaluate(source, mutate=lambda _: page)
                else:
                    matches = {m['name']: m for m in evaluate(source, mutate=lambda _: page).profile_matches}
                    self.assertEqual((matches['Finish']['rule'], matches['Finish']['source_target']),
                                     ('subprogram-renaming-profile', 'Markers.plain'))

    def test_overloads_of_a_rejected_renaming_are_accepted(self):
        for case, name, formal, indicator in (
                ('renaming-overriding-overload', 'Finalize', 'Object : in out Guard', ['overriding']),
                ('renaming-not-overriding-overload', 'Close', 'Item : in out Child', ['not', 'overriding'])):
            with self.subTest(case=case):
                source = (FIXTURES / f'variants/{case}.ads').read_text(encoding='utf-8')
                page = (FIXTURES / f'native/{case}.html').read_text(encoding='utf-8')
                sections = {html.unescape(m[4]).strip(): m for m in SECTION.finditer(page)}
                # Every overload reconciles with exactly its own section.
                for decl in public_declarations(source):
                    if decl.name == name:
                        found = [code for code, m in sections.items() if m[3] == name and reconcile(decl.signature, code)]
                        self.assertEqual(len(found), 1, decl.signature)
                # Without the renaming (source and section) the snapshot is accepted.
                clause = f'   procedure Finish (Value : Integer) renames {name};\n'
                found = sections['procedure Finish (Value : Integer)']
                section, entry = found[0], f'<li><a href=#{found[1] or found[2]}>Finish</a>'
                # GNATdoc lists every section in its entity list: both go.
                self.assertEqual((source.count(clause), page.count(section), page.count(entry)), (1, 1, 1))
                native = evaluate(source.replace(clause, ''),
                                  mutate=lambda _: page.replace(section, '').replace(entry, ''))
                marked = [m for m in native.profile_matches if m['name'] == name]
                self.assertEqual([(m['rule'], m['omitted_source_tokens'], m['anchor']) for m in marked],
                                 [('overriding-indicator-profile', indicator,
                                   sections[f'procedure {name} ({formal})'][1] or sections[f'procedure {name} ({formal})'][2])])

    def test_hidden_marker_changes_fail_source_integrity(self):
        # The rendering is identical, so only the source fingerprint and the
        # acquisition pin can detect these changes.
        for case in ('hidden-null-to-abstract', 'hidden-indicator-removed'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / 'root'
                (root / 'src').mkdir(parents=True)
                spec = root / 'src/markers.ads'
                spec.write_text(POSITIVE, encoding='utf-8')
                (root / 'enhance.toml').write_text(CONFIG, encoding='utf-8')
                pin = {'src/markers.ads': hashlib.sha256(spec.read_bytes()).hexdigest()}
                site = Path(tmp) / 'site'
                shutil.copytree(PRISTINE, site)
                config = load(root, 'enhance.toml')
                enhance(config, site)
                verify(config, site)
                check_snapshot(root, pin)
                spec.write_text((FIXTURES / f'variants/{case}.ads').read_text(encoding='utf-8'), encoding='utf-8')
                with self.assertRaisesRegex(EnhancementError, 'source'):
                    verify(config, site)
                with self.assertRaisesRegex(EnhancementError, 'pinned source mismatch'):
                    check_snapshot(root, pin)

    def test_hidden_markers_are_recorded_not_inferred(self):
        original = {(m['name'], m['line']): m for m in evaluate(POSITIVE).profile_matches}
        changed = (FIXTURES / 'variants/hidden-null-to-abstract.ads').read_text(encoding='utf-8')
        matches = {(m['name'], m['line']): m for m in evaluate(changed).profile_matches}
        self.assertEqual(original[('Reset', 14)]['anchor'], matches[('Reset', 14)]['anchor'])
        self.assertEqual(original[('Reset', 14)]['omitted_source_tokens'], ['is', 'null'])
        self.assertEqual(matches[('Reset', 14)]['omitted_source_tokens'], ['is', 'abstract'])

    def test_native_tampering_is_rejected(self):
        def duplicate(text):
            match = next(m for m in SECTION.finditer(text) if 'Note (Value' in m[4])
            copy = match[0].replace(match[1] or match[2], 'f' * 64)
            return text.replace(match[0], match[0] + copy, 1)

        def swap_headings(text):
            return (text.replace('>Close</h4>', '>@@</h4>', 1).replace('>Flush</h4>', '>Close</h4>', 1)
                    .replace('>@@</h4>', '>Flush</h4>', 1))

        def swap_overload_code(text):
            return (text.replace('procedure Note (Value : Integer)', '@@', 1)
                    .replace('procedure Note (Amount : Float)', 'procedure Note (Value : Float)', 1)
                    .replace('@@', 'procedure Note (Amount : Integer)', 1))

        def remove(text):
            match = next(m for m in SECTION.finditer(text) if m[3] == 'Empty')
            return text.replace(match[0], '', 1)

        for name, mutate in (('duplicate', duplicate), ('swapped headings', swap_headings),
                             ('swapped overload formals', swap_overload_code), ('removed', remove),
                             ('mode', lambda t: t.replace('procedure Reset (Item : in out Store)',
                                                          'procedure Reset (Item : Store)', 1)),
                             ('marker rendered', lambda t: t.replace('procedure Clear (Item : in out Shape)',
                                                                     'procedure Clear (Item : in out Shape) is', 1)),
                             ('indicator rendered wrongly', lambda t: t.replace(
                                 'procedure Close (Item : in out Child)',
                                 'overriding procedure Close (Item : in out Child)', 1))):
            with self.subTest(tamper=name):
                with self.assertRaises(EnhancementError):
                    evaluate(POSITIVE, mutate=mutate)

    def test_positive_publication_verifies_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'root'
            (root / 'src').mkdir(parents=True)
            (root / 'src/markers.ads').write_text(POSITIVE, encoding='utf-8')
            (root / 'enhance.toml').write_text(CONFIG, encoding='utf-8')
            site = Path(tmp) / 'site'
            shutil.copytree(PRISTINE, site)
            config = load(root, 'enhance.toml')
            enhance(config, site)
            verify(config, site)
            first = {p.relative_to(site).as_posix(): p.read_bytes() for p in site.rglob('*') if p.is_file()}
            enhance(config, site)
            self.assertEqual(first, {p.relative_to(site).as_posix(): p.read_bytes()
                                     for p in site.rglob('*') if p.is_file()})
            page = (site / 'api' / PAGE).read_text(encoding='utf-8')
            # Original native text stays intact; no marker is invented.
            for code in ('procedure Open (Item : in out Store)', 'procedure Reset (Item : in out Child)'):
                self.assertIn(code, html.unescape(re.sub(r'<[^>]+>', '', page)))
            self.assertNotIn('is abstract', html.unescape(re.sub(r'<[^>]+>', '', page)))


class AuthenticMarketFramework(unittest.TestCase):
    """Unmodified Ada Market Framework e73e82c sources and GNATdoc output."""

    def test_storage_closure_qualifies(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = qualify(MARKET / 'input.json', MARKET / 'source', MARKET / 'pristine', Path(tmp) / 'work')
        self.assertEqual(report.get('structural_result'), 'pass', report.get('failure'))
        rows = report['checks']['declaration_profiles']
        storage = [m for m in rows if m['package'] == 'Market.Storage']
        sqlite = [m for m in rows if m['package'] == 'Market.Storage.SQLite']
        self.assertEqual(len(rows), 26)
        self.assertEqual({(m['rule'], tuple(m['omitted_source_tokens'])) for m in storage},
                         {('abstract-subprogram-profile', ('is', 'abstract'))})
        self.assertEqual({(m['rule'], tuple(m['omitted_source_tokens'])) for m in sqlite},
                         {('overriding-indicator-profile', ('overriding',))})
        self.assertEqual((len(storage), len(sqlite)), (13, 13))
        self.assertEqual(len({m['anchor'] for m in rows}), 26)
        self.assertEqual(set(report['checks']['negative_integrity']), {'anchor', 'asset', 'link', 'source'})

    def test_storage_overloads_map_to_distinct_sections(self):
        source = (MARKET / 'source/storage/sqlite/src/market-storage-sqlite.ads').read_text(encoding='utf-8')
        page = (MARKET / 'pristine/api/a40b8b3c5c15928c2eeda53e3d814c27a8f5f87912590c6f24e4cf073ab06468.html'
                ).read_text(encoding='utf-8')
        sections = [(m[3], html.unescape(m[4])) for m in SECTION.finditer(page)]
        for decl in public_declarations(source):
            if decl.name not in ('List_Series', 'List_Symbols', 'Query'):
                continue
            found = [code for name, code in sections if name == decl.name and reconcile(decl.signature, code)]
            with self.subTest(name=decl.name, line=decl.line):
                self.assertEqual(len(found), 1)
                # A one-token change in a sibling overload must not be accepted.
                self.assertIsNone(reconcile(decl.signature, found[0].replace('Positive', 'Natural', 1))
                                  if 'Positive' in found[0] else
                                  reconcile(decl.signature, found[0].replace('Visit', 'Process', 1)))

    def test_strategies_abstract_excerpts(self):
        self.assertEqual([(i['name'], i['line']) for i in STRATEGIES], [('Start', 54), ('On_Release', 59), ('Finish', 79)])
        for item in STRATEGIES:
            with self.subTest(name=item['name']):
                self.assertEqual(hashlib.sha256(item['native_excerpt'].encode()).hexdigest(), item['native_excerpt_sha256'])
                native = section_code(item['native_excerpt'])
                result = reconcile(item['source_signature'], native)
                self.assertEqual((result.rule, result.omitted_source_tokens), ('abstract-subprogram-profile', ('is', 'abstract')))
                self.assertIsNone(reconcile(item['source_signature'], native.replace('in out', 'in', 1)))
                self.assertIsNone(reconcile(item['source_signature'].replace('is abstract', 'is null'),
                                            native.replace('Self', 'Item', 1)))

    def test_pinned_inputs_are_unchanged(self):
        spec = json.loads((MARKET / 'input.json').read_text(encoding='utf-8'))
        for name, digest in spec['source_sha256'].items():
            self.assertEqual(hashlib.sha256((MARKET / 'source' / name).read_bytes()).hexdigest(), digest)
        for name, digest in spec['pristine_sha256'].items():
            self.assertEqual(hashlib.sha256((MARKET / 'pristine' / name).read_bytes()).hexdigest(), digest)


if __name__ == '__main__':
    unittest.main()


@unittest.skipUnless(os.environ.get('GNATDOC_CAPTURE_BROWSER_TESTS') == '1', 'opt-in live Chromium tests')
class LiveBrowser(unittest.TestCase):
    """Chromium navigation of every projection; tampered pages must fail."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            'check_declaration_markers_browser', ROOT.parent / 'scripts/check_declaration_markers_browser.py')
        cls.check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.check)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / 'root'
        (cls.root / 'src').mkdir(parents=True)
        (cls.root / 'src/markers.ads').write_text(POSITIVE, encoding='utf-8')
        (cls.root / 'enhance.toml').write_text(CONFIG, encoding='utf-8')
        cls.site = Path(cls.tmp.name) / 'site'
        shutil.copytree(PRISTINE, cls.site)
        config = load(cls.root, 'enhance.toml')
        enhance(config, cls.site)
        verify(config, cls.site)
        native = (PRISTINE / 'api' / PAGE).read_text(encoding='utf-8')
        cls.opens = [m[1] or m[2] for m in SECTION.finditer(native) if m[3] == 'Open']

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tampered(self, name, edit):
        copy = Path(self.tmp.name) / name
        shutil.copytree(self.site, copy)
        page = copy / 'api' / PAGE
        before = page.read_text(encoding='utf-8')
        after = edit(before)
        self.assertNotEqual(before, after)
        page.write_text(after, encoding='utf-8')
        return self.check.run(self.root, 'enhance.toml', copy)

    def test_every_projection_navigates_to_its_native_text(self):
        report = self.check.run(self.root, 'enhance.toml', self.site)
        self.assertEqual(report['status'], 'pass', report['failures'])
        self.assertEqual(report['projections'], len(EXPECTED))
        self.assertEqual(report['rules'], dict(sorted(Counter(r for r, _ in EXPECTED.values()).items())))
        self.assertEqual(len(report['checks']), 2 * (3 * len(EXPECTED) + 1))

    def test_tampered_pages_fail(self):
        first, second = self.opens

        def render_marker(text):
            # GNATdoc's snippet ends at the specification's last token.
            end = text.index('\n</code></pre>', text.index(f'id={first}>'))
            return text[:end] + ' is abstract' + text[end:]

        def swap_overloads(text):
            return text.replace(first, 'Z' * 64).replace(second, first).replace('Z' * 64, second)

        def duplicate_link(text):
            link = f'<li><a href=#{first}>Open</a>'
            self.assertEqual(text.count(link), 1)
            return text.replace(link, link + link)

        def off_origin(text):
            return text.replace('</h1>', '</h1><img src="https://example.invalid/x.png" alt="">', 1)

        cases = {'marker-rendered': (render_marker, 'rendered declaration equals native text'),
                 'swapped-overloads': (swap_overloads, 'rendered declaration equals native text'),
                 'duplicate-link': (duplicate_link, 'one summary link'),
                 'off-origin-request': (off_origin, 'no page error or request problem')}
        for name, (edit, failing) in cases.items():
            with self.subTest(tamper=name):
                report = self.tampered(name, edit)
                self.assertEqual(report['status'], 'fail')
                self.assertEqual({f['check'] for f in report['failures']}, {failing})
                self.assertEqual({f.get('javascript') for f in report['failures']}, {True, False})
