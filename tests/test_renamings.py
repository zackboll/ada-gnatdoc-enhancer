"""GNATDOC-PUBLICATION-004: renamings of other packages' subprograms.

The sources in `renaming-fixtures/site` were compiled with five GNAT versions
and rendered with GNATdoc 26.0.0. `scripts/qualify_renamings.py` repeats both,
confirms every body line and names every renamed declaration from GNAT's
cross-reference (`targets.json`). The pages of the source cases are GNATdoc's.
These tests need neither tool.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ada_gnatdoc_enhancer import native_html, profiles
from ada_gnatdoc_enhancer.language import reserved_words
from ada_gnatdoc_enhancer.profiles import reconcile, renaming_profile, tokens

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / 'renaming-fixtures'
SOURCE, PRISTINE = FIXTURES / 'site/source/src', FIXTURES / 'site/pristine'
CASES = {case['id']: case for case in json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8'))}
TARGETS = json.loads((FIXTURES / 'targets.json').read_text(encoding='utf-8'))
NO_BODY, RENAMING = 'no-qualified-package-body', 'specification-renaming'
CROSS, SAME = 'cross-package-subprogram-renaming-profile', 'subprogram-renaming-profile'
# Every public subprogram: specification line, body line and the reason for a
# missing link. GNAT confirms every body line.
LINKS = [
    ['Renaming_Holders.Hold', 18, None, NO_BODY], ['Renaming_Holders.Own', 28, None, NO_BODY],
    ['Renaming_Holders.Via_Targets', 23, None, NO_BODY],
    ['Renaming_Targets.Child.Advance', 12, None, NO_BODY], ['Renaming_Targets.Child.Parse', 8, None, NO_BODY],
    ['Renaming_Targets.Make', 11, 9, None], ['Renaming_Targets.Make', 16, 4, None],
    ['Renaming_Targets.Reset', 21, 14, None], ['Renaming_Targets.Step', 25, 24, None],
    ['Renaming_Targets.Step', 30, 19, None],
    ['Renamings.Blank', 20, None, RENAMING], ['Renamings.Bump', 68, None, 'implementation-renaming'],
    ['Renamings.Chained', 52, None, RENAMING], ['Renamings.Clear', 35, None, RENAMING],
    ['Renamings.Extend', 25, None, RENAMING], ['Renamings.From_Image', 41, None, RENAMING],
    ['Renamings.From_Number', 30, None, RENAMING], ['Renamings.Mixed_CASE', 46, None, RENAMING],
    ['Renamings.Own', 15, None, RENAMING], ['Renamings.Ping', 77, None, 'ambiguous-specification-candidates'],
    ['Renamings.Poke', 60, None, RENAMING], ['Renamings.Prod', 64, None, RENAMING],
    ['Renamings.Say', 73, None, 'implementation-renaming'], ['Renamings.Touch', 56, 5, None],
]
# Market.Validation.Statistics.Trials at framework d841ae7e161c9d472bef1e97c2243b056a1e8e80, and
# GNATdoc 26.0.0's rendering of it: the declaration that blocked the Validation closure.
FRAMEWORK = 'Market.Validation.Statistics.Trials'
OWN = 'function Own (Value : String) return Text renames Ada.Strings.Unbounded.To_Unbounded_String;'
OWN_NATIVE = 'function Own (Value : String) return Text\n'


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT.parent / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


QUALIFIER = script('qualify_renamings')


def outcome(projection):
    """Rule and claim of a projection, or None: a rejection fails an assertion, not with an error."""
    return None if projection is None else (projection.rule, projection.target_name)


def links(result):
    return sorted((d[1:] for d in result['destinations'] if d[0] in ('function', 'procedure')), key=str)


class Publication(unittest.TestCase):
    """Schema-2 publication of the compiled fixture site and its cases."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def publish(self, mode='gnat2022', name='site', source=SOURCE, pages=PRISTINE):
        return QUALIFIER.publish(source, pages, mode, self.temp / name)

    def test_every_renaming_keeps_its_own_line_and_gets_no_body_link(self):
        result = self.publish()
        self.assertEqual(result['outcome'], 'accept', result.get('reason'))
        self.assertTrue(result['idempotent'])
        self.assertEqual(links(result), sorted(LINKS, key=str))
        data = json.loads((self.temp / 'site/site/api/presentation.json').read_text(encoding='utf-8'))
        self.assertEqual(data['source_view']['schema_version'], 2)

    def test_the_default_mode_gives_the_same_links(self):
        self.assertEqual(links(self.publish(None)), sorted(LINKS, key=str))

    def test_only_this_packages_subprograms_are_claimed_and_gnat_agrees(self):
        found = {}
        for row in self.publish()['profiles']:
            if 'renaming' in row['rule']:
                found[row['package'] + '.' + row['name']] = {'engine_rule': row['rule'], 'engine_claim': row['source_target']}
        self.assertEqual(found, {k: {f: v[f] for f in ('engine_rule', 'engine_claim')} for k, v in TARGETS.items()})
        # Recorded from GNAT: each claim is the subprogram GNAT names; every other target is elsewhere.
        for name, row in TARGETS.items():
            with self.subTest(name=name):
                if row['engine_claim']:
                    self.assertEqual((row['target_file'], row['target'].split()[1].lower()),
                                     (name.rpartition('.')[0].lower().replace('.', '-') + '.ads',
                                      row['engine_claim'].rpartition('.')[2]))
                else:
                    self.assertNotEqual(row['target_file'], name.rpartition('.')[0].lower().replace('.', '-') + '.ads')

    def test_own_anchor_specification_link_search_entry_and_line_only(self):
        result = self.publish()
        self.assertEqual(result['outcome'], 'accept')
        report = QUALIFIER.Qualifier('gcc', None, self.temp).navigation(self.temp / 'site', SOURCE, None)
        self.assertEqual(report['problems'], [])
        self.assertEqual(len(report['declarations']), 15)
        own = report['declarations']['Renamings.Own@15']
        self.assertEqual([list(view) for view in own['views']], [['source/src/renamings.ads.html#L15', 'View specification']])
        self.assertEqual((own['body_omission'], own['search_records'], own['snippet_links']), (RENAMING, 1, 1))

    def test_recorded_cases(self):
        for name, case in CASES.items():
            with self.subTest(case=name):
                source = QUALIFIER.case_source(case, self.temp / name / 'source')
                pages = QUALIFIER.case_pages(case, self.temp / name / 'pages')
                result = QUALIFIER.publish(source, pages, 'gnat2022', self.temp / name / 'work')
                self.assertTrue(QUALIFIER.judged(case, result),
                                {k: v for k, v in result.items() if k not in ('destinations', 'profiles')})

    def test_a_case_with_another_outcome_is_not_judged_as_recorded(self):
        case = dict(CASES['cross-wrong-return'], enhancer='reject', reason='anything')
        source = QUALIFIER.case_source(case, self.temp / 'source')
        result = QUALIFIER.publish(source, QUALIFIER.case_pages(case, self.temp / 'pages'), 'gnat2022', self.temp / 'work')
        self.assertFalse(QUALIFIER.judged(case, result))
        self.assertFalse(QUALIFIER.judged(dict(CASES['cross-wrong-return'], rule=SAME), result))
        # A claim must be the recorded one, and no claim is recorded as none.
        self.assertFalse(QUALIFIER.judged(dict(CASES['cross-wrong-return'], claim='Renamings.make'), result))
        case = CASES['same-package-standard-prefix']
        result = QUALIFIER.publish(QUALIFIER.case_source(case, self.temp / 'standard'),
                                   QUALIFIER.case_pages(case, self.temp / 'standard-pages'), 'gnat2022', self.temp / 'standard-work')
        self.assertTrue(QUALIFIER.judged(case, result))
        self.assertFalse(QUALIFIER.judged({k: v for k, v in case.items() if k != 'claim'}, result))
        self.assertFalse(QUALIFIER.judged(dict(case, claim='Renamings.prod'), result))

    def test_without_the_declaring_package_the_site_is_rejected(self):
        # The engine's callers state the package; without it the defect returns.
        original = profiles.renaming_profile
        with mock.patch.object(profiles, 'renaming_profile',
                               lambda items, declarations, reserved=None, owner=None: original(items, declarations, reserved)):
            profiles.reconcile.cache_clear()
            result = self.publish(name='mutant')
        profiles.reconcile.cache_clear()
        self.assertEqual(result['outcome'], 'reject')
        self.assertRegex(result['reason'], 'native declaration profile unmatched or swapped: Renaming_Holders.Hold')
        self.assertEqual(self.publish(name='control')['outcome'], 'accept')


class Rule(unittest.TestCase):
    """The reconciliation of one renaming with its rendering."""

    def test_the_framework_declaration(self):
        result = reconcile(OWN, OWN_NATIVE, (), owner=FRAMEWORK)
        self.assertEqual(outcome(result), (CROSS, None))
        self.assertEqual(result.omitted_source_tokens,
                         ('renames', 'ada', '.', 'strings', '.', 'unbounded', '.', 'to_unbounded_string', ';'))
        # The defect: without the declaring package, or before this change, nothing matched.
        self.assertIsNone(reconcile(OWN, OWN_NATIVE, ()))

    def test_the_rendering_must_be_the_whole_specification(self):
        for native in ('function Own (Value : String) return String', 'function Own (Value : in out String) return Text',
                       'function Own (Item : String) return Text', 'function Own (Value : String := "") return Text',
                       'function Own (Value : String)', 'function Own return Text', 'procedure Own (Value : String)',
                       'function Own (Value : String) return Text renames Ada', 'function Other (Value : String) return Text'):
            with self.subTest(native=native):
                self.assertIsNone(reconcile(OWN, native, (), owner=FRAMEWORK))

    def test_a_name_that_could_denote_the_declaring_package_needs_its_evidence(self):
        local = 'function To_Unbounded_String (Value : String) return Text;'
        for prefix in ('Trials', 'Statistics.Trials', 'Validation.Statistics.Trials', 'MARKET.Validation.Statistics.Trials',
                       'Standard.Market.Validation.Statistics.Trials', 'STANDARD.market.Validation.Statistics.TRIALS'):
            source = OWN.replace('Ada.Strings.Unbounded', prefix)
            with self.subTest(prefix=prefix):
                self.assertIsNone(reconcile(source, OWN_NATIVE, (), owner=FRAMEWORK))
                self.assertIsNone(reconcile(source, OWN_NATIVE, (local.replace('Value', 'Item'), OWN), owner=FRAMEWORK))
                self.assertIsNone(reconcile(source, OWN_NATIVE, (local, local, OWN), owner=FRAMEWORK))
                found = reconcile(source, OWN_NATIVE, (local, OWN), owner=FRAMEWORK)
                self.assertEqual(outcome(found), (SAME, 'to_unbounded_string'))
                self.assertEqual(found.omitted_source_tokens[-3:], ('.', 'to_unbounded_string', ';'))

    def test_the_local_target_must_conform_and_be_another_declaration(self):
        # Another result, mode or default is no evidence; nor is a homograph of the renaming itself.
        source = OWN.replace('Ada.Strings.Unbounded', 'Trials')
        for local in ('function To_Unbounded_String (Value : String) return String;',
                      'function To_Unbounded_String (Value : in out String) return Text;',
                      'function To_Unbounded_String (Value : String := "") return Text;',
                      'procedure To_Unbounded_String (Value : String);'):
            with self.subTest(local=local):
                self.assertIsNone(reconcile(source, OWN_NATIVE, (local, OWN), owner=FRAMEWORK))
        itself = 'function Own (Value : String) return Text;'
        for name in ('Own', 'Trials.Own', 'Market.Validation.Statistics.Trials.Own'):
            with self.subTest(name=name):
                self.assertIsNone(reconcile(OWN.replace('Ada.Strings.Unbounded.To_Unbounded_String', name), OWN_NATIVE,
                                            (itself,), owner=FRAMEWORK))

    def test_another_prefix_is_another_package(self):
        for prefix in ('Statistics', 'Validation', 'Market', 'Market.Validation', 'Other.Trials', 'Trials.Inner',
                       'Market.Validation.Statistics.Trials.Inner', 'X.Market.Validation.Statistics.Trials',
                       # Standard and a library unit's name: only the full name is the declaring package.
                       'Standard', 'Standard.Trials', 'Standard.Validation.Statistics.Trials',
                       'Standard.Standard.Market.Validation.Statistics.Trials',
                       'Market.Standard.Validation.Statistics.Trials'):
            with self.subTest(prefix=prefix):
                found = reconcile(OWN.replace('Ada.Strings.Unbounded', prefix), OWN_NATIVE, (), owner=FRAMEWORK)
                self.assertEqual(outcome(found), (CROSS, None))

    def test_only_identifiers_separated_by_dots(self):
        for name in ('Ada."&"', '"&"', 'Text\'Image', "'A'", 'Ada.Strings.', '.Ada', 'Ada..Strings', 'Ada.Strings.F (1)',
                     'Ada.Strings.F with Inline', 'Ada.Strings.F; procedure P', 'Ada.Strings.F.all', 'Ada.Strings.F\'Access',
                     'Ada.Strings.Some_\x00', 'Ada.Strings.F 1', ''):
            with self.subTest(name=name):
                source = OWN.replace('Ada.Strings.Unbounded.To_Unbounded_String', name)
                self.assertIsNone(reconcile(source, OWN_NATIVE, (), owner=FRAMEWORK))
        # A comment inside the renamed name is still the same tokens.
        self.assertEqual(outcome(reconcile(OWN.replace('Strings.', 'Strings -- why\n .'), OWN_NATIVE, (), owner=FRAMEWORK)),
                         (CROSS, None))

    def test_a_reserved_word_is_not_part_of_a_name(self):
        source = OWN.replace('Ada.Strings.Unbounded', 'Ada.Some.Unbounded')
        self.assertIsNone(reconcile(source, OWN_NATIVE, (), reserved_words('', 'gnat2012'), FRAMEWORK))
        self.assertEqual(outcome(reconcile(source, OWN_NATIVE, (), reserved_words('', 'gnat2005'), FRAMEWORK)), (CROSS, None))

    def test_the_same_package_rule_is_unchanged(self):
        mel = {x['name']: x for x in json.loads((ROOT / 'real-fixtures/mel-excerpts.json').read_text(encoding='utf-8'))}
        source = mel['Add_Job_Intervals']['source_signature']
        native = __import__('html').unescape(native_html.SECTION.fullmatch(mel['Add_Job_Intervals']['native_excerpt'])[4])
        targets = (mel['Add_RX_Job_Intervals']['source_signature'],)
        for owner in (None, 'AMS.MEL.RF.C2'):
            with self.subTest(owner=owner):
                found = reconcile(source, native, targets, owner=owner)
                self.assertEqual(outcome(found), (SAME, 'add_rx_job_intervals'))
                self.assertEqual(found.omitted_source_tokens, ('renames', 'add_rx_job_intervals', ';'))
                self.assertIsNone(reconcile(source, native, (), owner=owner))

    def test_renaming_profile_results(self):
        items = tokens(OWN)
        self.assertEqual(renaming_profile(items, (), owner=FRAMEWORK), (items[:9], None, items[10:-1]))
        self.assertIsNone(renaming_profile(items, ()))

    def test_every_engine_caller_of_subprogram_profiles_states_the_declaring_package(self):
        # Without it a renaming of another package's subprogram fails again (S2).
        # The two callers without declarations compare type declarations only.
        source = Path(native_html.__file__).parent
        calls = []
        for path in sorted(source.glob('*.py')):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            if not any(isinstance(node, ast.ImportFrom) and node.module == 'profiles' and
                       'reconcile' in [a.name for a in node.names] for node in ast.walk(tree)):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, 'id', None) == 'reconcile':
                    calls.append((path.name, len(node.args) >= 5 or any(k.arg == 'owner' for k in node.keywords)))
        self.assertEqual(sorted(calls), [('destinations.py', True), ('external_types.py', False),
                                         ('generic_bodies.py', True), ('generic_instances.py', True),
                                         ('instance_references.py', False), ('native_html.py', True)])

class Oracle(unittest.TestCase):
    """The cross-reference reader of the qualifier, on an excerpt of a real GNAT 14.2 ALI file."""

    ALI = '\n'.join([f'D unit{n}.ads\t\t20260101000000 00000000' for n in range(1, 8)] +
                    ['D a-strunb.ads\t\t20240801000000 00000000'] +
                    [f'D unit{n}.ads\t\t20260101000000 00000000' for n in range(9, 12)] +
                    ['D p.ads\t\t20260101000000 00000000', 'X 8 a-strunb.ads',
                     '108V13*To_Unbounded_String{91R9} 12|4r76', '114V13*To_Unbounded_String{91R9} 12|5r80',
                     'X 12 p.ads', '4V13*Own=4:76{8|91R9}', '5V13*Count=5:80{8|91R9}', '6U14*Put 6>19 7r44', '7U14*Show=7:44'])

    def test_each_renaming_denotes_the_overload_gnat_chose(self):
        found = QUALIFIER.renamed_entities(QUALIFIER.xref(self.ALI))
        self.assertEqual({k: (v['file'], v['line'], v['name']) for k, v in found.items()},
                         {('p.ads', 4, 'own'): ('a-strunb.ads', 108, 'To_Unbounded_String'),
                          ('p.ads', 5, 'count'): ('a-strunb.ads', 114, 'To_Unbounded_String'),
                          ('p.ads', 7, 'show'): ('p.ads', 6, 'Put')})

    def test_a_missing_reference_names_nothing(self):
        found = QUALIFIER.renamed_entities(QUALIFIER.xref(self.ALI.replace(' 12|5r80', '')))
        self.assertIsNone(found['p.ads', 5, 'count'])

    def test_a_case_names_its_own_renamings_and_limits(self):
        # Excerpt of GNAT 14.2's ALI file for the source of case cross-own-package-through-renaming.
        case = CASES['cross-own-package-through-renaming']
        ali = '\n'.join(['D renaming_alias.ads\t\t20261218030750 308ae2a5 renaming_alias%s',
                         'D renaming_targets.ads\t\t20261218030750 268683ba renaming_targets%s',
                         'D renaming_targets-child.ads  20261218030750 eaa145a8 renaming_targets.child%s',
                         'X 1 renaming_alias.ads', '4K9*Renaming_Alias=4:32 3|3w6 17r52',
                         'X 2 renaming_targets.ads', '3K9*Renaming_Targets 32e21 3|4r9 9r56 13r54 19r5',
                         '11V13*Make{6I9} 3|9r73', '25U14*Step 3|13r71',
                         'X 3 renaming_targets-child.ads', '4K26*Child 2|3k9 3|17r67 19l22 19e27',
                         '9V13*Parse=9:73{2|6I9}', '13U14*Advance=13:71 17r73', '17U14*Again=17:73'])
        profiles = [{'package': 'Renaming_Targets.Child', 'name': name, 'line': line, 'rule': CROSS, 'source_target': None}
                    for name, line in (('Parse', 6), ('Advance', 11), ('Again', 15))]
        with tempfile.TemporaryDirectory() as temp:
            source = QUALIFIER.case_source(case, Path(temp) / 'src')
            qualifier = QUALIFIER.Qualifier('gcc', None, Path(temp))
            check = lambda extra: qualifier.targets(source, {'renaming_targets-child.ali': ali}, profiles, extra=extra)
            found = check(case['targets'])
            self.assertEqual(found['problems'], [])
            self.assertEqual({k: (v['target_line'], v['engine_rule'], v.get('limit')) for k, v in found['renamings'].items()},
                             {'Renaming_Targets.Child.Parse': (11, CROSS, None), 'Renaming_Targets.Child.Advance': (25, CROSS, None),
                              'Renaming_Targets.Child.Again': (13, CROSS, True)})
            # Unrecorded, or not marked as the limit, GNAT's target in the same package needs the same-package rule.
            self.assertEqual(len(check(None)['problems']), 2)
            again = {k: v for k, v in case['targets']['Renaming_Targets.Child.Again'].items() if k != 'limit'}
            self.assertEqual(check({'Renaming_Targets.Child.Again': again})['problems'],
                             ['Renaming_Targets.Child.Again: a subprogram of the same package without the same-package rule'])

    def test_declaration_text(self):
        text = 'package P is\n   function To_Unbounded_String\n     (Source : String)  return Unbounded_String\n   with\n' \
               '     Post => True;  -- a comment; with a semicolon\nend P;\n'
        self.assertEqual(QUALIFIER.declaration(text, 2), 'function To_Unbounded_String (Source : String) return Unbounded_String')


@unittest.skipUnless(os.environ.get('GNATDOC_CAPTURE_BROWSER_TESTS') == '1', 'opt-in live Chromium tests')
class LiveBrowser(unittest.TestCase):
    """Chromium follows every link of the fixture site; an invented link fails."""

    @classmethod
    def setUpClass(cls):
        cls.check = script('check_source_navigation_browser')
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        result = QUALIFIER.publish(SOURCE, PRISTINE, 'gnat2022', Path(cls.temp.name) / 'site')
        if result['outcome'] != 'accept':
            raise AssertionError(result['reason'])

    def test_every_link_and_search_result(self):
        work = Path(self.temp.name) / 'site'
        report = self.check.run(work / 'root', work / 'site')
        self.assertEqual(report['status'], 'pass', report['failures'][:5])
        linked = sum(row[2] is not None for row in LINKS)
        self.assertEqual((report['body_links'], report['reciprocal_links']), (2 * linked, 4 * linked))
        self.assertGreaterEqual(report['searches'], len(LINKS))

    def test_invented_links_fail(self):
        work = Path(self.temp.name) / 'site'
        page = next(p.name for p in (work / 'site/api').glob('*.html') if '<h1>Renamings</h1>' in p.read_text(encoding='utf-8'))
        spec = '<a class="view-source" target="_top" href="source/src/renamings.ads.html#L15">View specification</a>'
        cases = {
            'body-link-for-a-renaming': (page, lambda t: t.replace(spec, spec + spec.replace(
                'renamings.ads.html#L15">View specification', 'renamings.adb.html#L5">View body'))),
            'specification-link-to-the-target': (page, lambda t: t.replace(spec, spec.replace('#L15', '#L56'))),
            'moved-renaming-line': ('source/src/renamings.ads.html', lambda t: t.replace('id="L15"', 'id="L15x"')),
        }
        for name, (path, change) in cases.items():
            with self.subTest(tamper=name):
                copy = Path(self.temp.name) / name
                shutil.copytree(work / 'site', copy)
                before = (copy / 'api' / path).read_text(encoding='utf-8')
                self.assertNotEqual(before, change(before))
                (copy / 'api' / path).write_text(change(before), encoding='utf-8')
                self.assertEqual(self.check.run(work / 'root', copy)['status'], 'fail')


if __name__ == '__main__':
    unittest.main()
