"""BODY-006 campaign evidence: ledger consistency and qualification-tool controls.

Covers the shipped campaign ledger against the per-callable audit, and the
negative controls of the correspondence auditor's publication inventory and of
the fresh-versus-retained reconstruction comparator.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import importlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(ROOT/'scripts'), *sys.path]):
    correspondence = importlib.import_module('audit_implementation_correspondence')
    reconstruction = importlib.import_module('compare_reconstruction')
EVIDENCE = ROOT/'docs/evidence/body006'
RESEARCH = ROOT/'research/gnatdoc-body-003/omissions.json'
# Pinned GNAT correspondence of immutable MEL e108396b: distinct native anchors,
# specification defining tokens and implementation defining tokens, and the
# SHA-256 of the sorted (anchor, kind, qualified, specification, implementation)
# inventory independently reviewed for BODY-006.
IDENTITIES = dict(anchors=1108, specifications=1108, implementations=1107)
INVENTORY_SHA256 = 'd7ae1daafe7f4920ed9795a2afbd6e1c4f382048646f0a6aa4763e0ffd25f841'
STAGES = ('v0.1.9', 'BODY-004A', 'BODY-004B', 'BODY-004C', 'BODY-005')
RELEASED_RULES = {'ordinary-body': 'released ordinary-body resolver (v0.1.8)',
                  'expression-function': 'BODY-002 expression-function resolution (v0.1.9)'}


def read(name):
    # Both records ship in the sdist (MANIFEST.in); absence is a failure, never a skip.
    return json.loads((EVIDENCE/name).read_bytes())


def require(condition, message):
    # Explicit checks, not assert: the suite also runs under python -O.
    if not condition:
        raise ValueError(message)


def inventory_sha256(rows):
    inventory = sorted([r['anchor'], r['kind'], r['qualified'], r['specification'], r['implementation']] for r in rows)
    return hashlib.sha256(json.dumps(inventory, separators=(',', ':')).encode()).hexdigest()


def validate(ledger, audit, research):
    """Distinct identities, the complete inventory and every reconciled total; raises ValueError."""
    rows, mel, summary = audit['callables'], ledger['coverage']['immutable_mel'], audit['summary']
    identities = dict(anchors=len({r['anchor'] for r in rows}),
                      specifications=len({tuple(r['specification']) for r in rows}),
                      implementations=len({tuple(r['implementation']) for r in rows if r['implementation']}))
    require(len(rows) == mel['callables'] == summary['callables'] == IDENTITIES['anchors'],
            'callable row count differs: '+str(len(rows)))
    require(identities == IDENTITIES, 'callable identities are not distinct: '+repr(identities))
    require(inventory_sha256(rows) == INVENTORY_SHA256, 'callable inventory differs from the pinned GNAT inventory')
    for row in rows:
        require(row['qualified'] == row['package']+'.'+row['name'] and row['kind'] in ('function', 'procedure') and
                row['specification'][0].endswith('.ads'), 'inconsistent callable identity: '+row['anchor'])
        if row['implementation'] is None:
            require(row['classification'] == 'renaming-as-declaration' and row['introduced'] is None,
                    'unexplained omitted implementation: '+row['qualified'])
        else:
            require(row['classification'] in RELEASED_RULES and
                    row['implementation'][0] == row['specification'][0][:-1]+'b' and
                    (row['classification'] != 'expression-function' or row['kind'] == 'function'),
                    'inconsistent implementation classification: '+row['qualified'])
    forms = Counter(r['classification'] for r in rows)
    require((forms['ordinary-body'], forms['expression-function'], forms['renaming-as-declaration']) ==
            (mel['ordinary'], mel['expression'], mel['renaming_as_declaration']) ==
            (summary['ordinary'], summary['expression'], summary['renaming']), 'classification totals differ')
    # Stage attribution: every destination keeps the stage that first published it.
    introduced = Counter(r['introduced'] for r in rows if r['introduced'])
    require(set(introduced) == set(STAGES) and dict(introduced) == mel['introduced'] ==
            {k: v for k, v in summary['introduced'].items() if k != 'omitted'} and
            summary['introduced'].get('omitted') == summary['omissions'], 'stage attribution totals differ')
    cumulative = {stage: sum(introduced[s] for s in STAGES[:i+1]) for i, stage in enumerate(STAGES)}
    released = [r for r in rows if r['introduced'] == 'v0.1.9']
    require(cumulative == summary['stages'] == {k: v for k, v in mel['stages'].items() if k != 'v0.1.8'} and
            mel['stages']['v0.1.8'] == sum(r['classification'] == 'ordinary-body' for r in released),
            'cumulative stage coverage differs')
    require(all(r['rule'] == RELEASED_RULES[r['classification']] for r in released),
            'released destination attributed to a research rule')
    require(summary['official_preserved'] == len(released) and
            summary['additions'] == len(rows)-len(released)-summary['omissions'] and
            summary['verified'] == mel['authorized_supplemental'] == cumulative['BODY-005'],
            'destination totals differ')
    # Every non-released callable is exactly one frozen BODY-003 research omission with the same GNAT identities.
    oracle = {r['anchor']: r for r in research['omissions']}
    require(len(oracle) == len(research['omissions']) == research['counts']['omissions'],
            'research inventory is not distinct')
    later = {r['anchor']: r for r in rows if r['introduced'] != 'v0.1.9'}
    require(set(later) == set(oracle), 'non-released callables differ from the research omission inventory')
    for anchor, row in later.items():
        old = oracle[anchor]
        compiler = old['compiler'] and [old['compiler'][k] for k in ('body', 'line', 'column')]
        require((old['package']+'.'+old['name'], old['kind'], [old['specification'], old['line'], old['defining_column']],
                 compiler or None, old['released_omission'], old['root_cause']) ==
                (row['qualified'], row['kind'], row['specification'], row['implementation'], row['released_omission'],
                 row['research_root_cause']), 'research and GNAT identities differ: '+row['qualified'])
    omitted = [r['qualified'] for r in rows if r['implementation'] is None]
    require(omitted == [o['callable'] for o in ledger['omissions']['intentional']] and
            len(omitted) == summary['omissions'] == mel['callables']-mel['authorized_supplemental'],
            'omission inventory differs')
    return identities


class CampaignLedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger, cls.audit = read('campaign-ledger.json'), read('callables.json')
        cls.rows = cls.audit['callables']

    def test_coverage_matches_independent_callable_audit(self):
        mel = self.ledger['coverage']['immutable_mel']
        forms = Counter(r['classification'] for r in self.rows)
        self.assertEqual((len(self.rows), forms['ordinary-body'], forms['expression-function'],
                          forms['renaming-as-declaration']),
                         (mel['callables'], mel['ordinary'], mel['expression'], mel['renaming_as_declaration']))
        introduced = Counter(r['introduced'] for r in self.rows if r['introduced'])
        self.assertEqual(dict(introduced), mel['introduced'])
        summary = self.audit['summary']
        self.assertEqual((summary['verified'], summary['unpinned']), (mel['authorized_supplemental'], mel['unpinned']))
        self.assertEqual(summary['stages'], {k: v for k, v in mel['stages'].items() if k != 'v0.1.8'})
        self.assertEqual(round(100*summary['verified']/summary['callables'], 2), mel['percent_authorized'])

    def test_every_callable_is_compiler_confirmed_and_attributed(self):
        rules = {r['id']: r for r in self.ledger['rules']}
        for row in self.rows:
            self.assertTrue(row['compiler_confirmed'], row['qualified'])
            self.assertEqual(len(row['specification']), 3)
            if row['implementation'] is None:
                self.assertEqual(row['classification'], 'renaming-as-declaration')
                continue
            self.assertEqual(len(row['implementation']), 3)
            if row['introduced'] != 'v0.1.9':
                self.assertTrue(set(row['rule']) <= set(rules), row['qualified'])
                self.assertTrue(all(rules[r]['status'] == 'supported' for r in row['rule']))
                stages = {rules[r]['stage'] for r in row['rule']}
                self.assertIn(row['introduced'], stages, row['qualified'])

    def test_e10_unsupported_and_never_attributed(self):
        self.assertEqual(next(r for r in self.ledger['rules'] if r['id'] == 'E10')['status'], 'unsupported')
        self.assertFalse(any('E10' in (r['rule'] if isinstance(r['rule'], list) else []) for r in self.rows))

    def test_omission_inventory(self):
        omitted = [r for r in self.rows if r['implementation'] is None]
        intentional = self.ledger['omissions']['intentional']
        self.assertEqual([r['qualified'] for r in omitted], [o['callable'] for o in intentional])
        self.assertEqual(omitted[0]['omission'], intentional[0]['reason'])
        supplemental = [r for r in self.rows if r['introduced'] == 'BODY-004C']
        self.assertEqual(len(supplemental), len(self.ledger['omissions']['configuration_dependent']))
        self.assertTrue(all(r['qualified'] == 'AMS.MEL.IR.Image.Close' and 'E7' in r['rule'] for r in supplemental))
        self.assertEqual(self.audit['summary']['unpinned_omissions'],
                         {'ambiguous-body-candidates': 2, 'specification-renaming': 1})

    def test_identity_classes_are_distinguished(self):
        classes = set(self.ledger['identity_classes'])
        self.assertEqual(self.audit['component_fields'], ['role', 'identity', 'definition'])
        seen = Counter(identity for r in self.rows for _, identity, _ in r['components'])
        self.assertEqual(set(seen), classes)
        self.assertEqual(dict(seen), self.audit['summary']['type_components'])

    def test_supplemental_contract(self):
        native = self.ledger['evidence_dependencies']['native_manifest']['fields']
        supplemental = self.ledger['evidence_dependencies']['supplemental_evidence']['fields']
        self.assertEqual(sorted(native), self.audit['supplemental']['native_manifest_fields'])
        self.assertEqual(sorted(supplemental), self.audit['supplemental']['supplemental_fields'])
        self.assertTrue(self.audit['supplemental']['search_index_identical'])
        self.assertEqual(self.audit['supplemental']['private_units_published'], 0)

    def test_distinct_identities_and_complete_inventory(self):
        research = json.loads(RESEARCH.read_bytes())
        self.assertEqual(validate(self.ledger, self.audit, research), IDENTITIES)


class CampaignLedgerRegressionControls(unittest.TestCase):
    """Forged ledgers that keep the row count must still be rejected."""

    @classmethod
    def setUpClass(cls):
        cls.ledger, cls.audit = read('campaign-ledger.json'), read('callables.json')
        cls.research = json.loads(RESEARCH.read_bytes())

    def forged(self, change):
        ledger, audit = deepcopy(self.ledger), deepcopy(self.audit)
        rows = audit['callables']
        index = {r['qualified']: i for i, r in enumerate(rows)}
        change(rows, index, ledger, audit)
        return ledger, audit

    def reject(self, message, change):
        ledger, audit = self.forged(change)
        with self.assertRaisesRegex(ValueError, message):
            validate(ledger, audit, self.research)

    def test_rejects_duplicate_record_replacing_a_callable(self):
        # Independent review: v0.1.9 Stacked_Image.Enable replaced by a copy of Stacked_Image.Close.
        def change(rows, index, *_):
            rows[index['AMS.MEL.IR.Stacked_Image.Enable']] = deepcopy(rows[index['AMS.MEL.IR.Stacked_Image.Close']])
        self.reject('identities are not distinct', change)

    def test_rejects_missing_callable_identity(self):
        # Same row count, distinct identities, but one pinned callable is replaced by an unknown one.
        def change(rows, index, *_):
            row = rows[index['AMS.MEL.IR.Stacked_Image.Enable']]
            row.update(anchor='0'*64, specification=[row['specification'][0], 9999, 14],
                       implementation=[row['implementation'][0], 9999, 14])
        self.reject('differs from the pinned GNAT inventory', change)

    def test_rejects_duplicate_implementation_identity(self):
        def change(rows, index, *_):
            enable = rows[index['AMS.MEL.IR.Stacked_Image.Enable']]
            enable['implementation'] = list(rows[index['AMS.MEL.IR.Stacked_Image.Close']]['implementation'])
        self.reject('identities are not distinct', change)

    def test_rejects_inconsistent_stage_attribution(self):
        def change(rows, index, *_):
            rows[index['AMS.MEL.IR.Stacked_Image.As_Channel']]['introduced'] = 'BODY-004A'
        self.reject('stage attribution totals differ', change)

    def test_rejects_inconsistent_classification_totals(self):
        def change(rows, index, ledger, audit):
            audit['summary']['ordinary'] += 1
        self.reject('classification totals differ', change)

    def test_rejects_inconsistent_omission_inventory(self):
        def change(rows, index, ledger, audit):
            ledger['omissions']['intentional'] = []
        self.reject('omission inventory differs', change)

    def test_auditor_rejects_duplicate_and_missing_identities(self):
        rows = [dict(r, specification=tuple(r['specification']),
                     implementation=r['implementation'] and tuple(r['implementation'])) for r in self.audit['callables']]
        self.assertEqual(correspondence.distinct_identities(rows), IDENTITIES)
        index = {r['qualified']: i for i, r in enumerate(rows)}
        duplicate = list(rows)
        duplicate[index['AMS.MEL.IR.Stacked_Image.Enable']] = rows[index['AMS.MEL.IR.Stacked_Image.Close']]
        for forged in (duplicate, rows[1:]):
            with self.subTest(rows=len(forged)), self.assertRaisesRegex(ValueError, 'identities are not distinct'):
                correspondence.distinct_identities(forged)


class PublicationInventoryControls(unittest.TestCase):
    """The correspondence auditor reads each published callable exactly once."""

    ANCHOR, OTHER = 'a'*64, 'b'*64

    def audit(self, declarations):
        with TemporaryDirectory() as work:
            site = Path(work)
            (site/'api').mkdir()
            (site/correspondence.MANIFEST).write_text(json.dumps(dict(source_view=dict(
                files=[dict(source='p.ads', declarations=declarations)]))))
            ledger = [dict(anchor=self.ANCHOR, specification=('p.ads', 1, 11), implementation=('p.adb', 2, 11)),
                      dict(anchor=self.OTHER, specification=('p.ads', 3, 11), implementation=None)]
            return correspondence.audit_publication('control', site, ledger)

    def entry(self, anchor, line, **fields):
        return dict(anchor=anchor, kind='procedure', line=line, **fields)

    def test_positive_unique_callables(self):
        linked, omissions = self.audit([self.entry(self.ANCHOR, 1, body_source='p.adb', body_line=2),
                                        self.entry(self.OTHER, 3, body_omission='specification-renaming'),
                                        dict(self.entry(self.ANCHOR, 1), kind='type')])
        self.assertEqual((linked, omissions), ({self.ANCHOR: ('p.adb', 2)}, {self.OTHER: 'specification-renaming'}))

    def test_rejects_duplicate_anchor_with_conflicting_implementation(self):
        # Independent review: a wrong first entry (line 999) followed by the correct one (line 2).
        forged = [self.entry(self.ANCHOR, 1, body_source='p.adb', body_line=999),
                  self.entry(self.ANCHOR, 1, body_source='p.adb', body_line=2),
                  self.entry(self.OTHER, 3, body_omission='specification-renaming')]
        for declarations in (forged, forged[1::-1]+forged[2:]):
            with self.subTest(first=declarations[0]['body_line']), \
                    self.assertRaisesRegex(ValueError, 'control: duplicate published callable anchors'):
                self.audit(declarations)

    def test_rejects_duplicate_anchor_with_identical_evidence(self):
        entry = self.entry(self.ANCHOR, 1, body_source='p.adb', body_line=2)
        with self.assertRaisesRegex(ValueError, 'duplicate published callable anchors'):
            self.audit([entry, dict(entry), self.entry(self.OTHER, 3, body_omission='specification-renaming')])


class ReconstructionComparisonControls(unittest.TestCase):
    """Absent, empty or malformed evidence is never reported as reproduced."""

    WORKSPACES = ('/work/fresh-replay', '/work/retained-campaign')
    STAMPS = ('20261215030000', '20261213220000')

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.roots = [Path(self.temp.name, side) for side in ('fresh', 'retained')]
        for root, workspace, stamp in zip(self.roots, self.WORKSPACES, self.STAMPS):
            (root/'site/api').mkdir(parents=True)
            (root/'site/api/index.html').write_bytes(b'<!DOCTYPE html>\n')
            (root/'compiled').mkdir()
            # Only the workspace path and dependency timestamps differ between the two sides.
            (root/'compiled/unit.ali').write_text(f'V "GNAT Lib v16"\nD unit.ads\t\t{stamp} 1a2b3c4d\n'
                                                  f'X 1 {workspace}/unit.ads\n')
            (root/'ledger.json').write_text(json.dumps(dict(units=1, ali_sha256=stamp, origin=workspace)))

    def compare(self, sites=(), ledgers=(), compiled=()):
        fresh, retained = self.roots
        return reconstruction.compare(fresh, retained, self.WORKSPACES[0], self.WORKSPACES[1],
                                      list(sites), list(ledgers), list(compiled))

    def reject(self, message, **requested):
        with self.assertRaisesRegex(ValueError, message):
            self.compare(**requested)

    def test_positive_valid_evidence_with_narrow_normalization(self):
        result = self.compare(sites=['site'], ledgers=['ledger.json'], compiled=['compiled'])
        self.assertEqual(result, dict(sites={'site': dict(files=1, identical=True)},
                                      ledgers={'ledger.json': dict(byte_identical=False,
                                                                   equal_without_volatile_fields=True)},
                                      ali={'compiled': dict(files=1, equal_after_path_and_timestamp_normalization=True)}))

    def test_rejects_differences_beyond_normalization(self):
        (self.roots[1]/'site/api/index.html').write_bytes(b'<!doctype html>\n')
        self.reject('publication differs', sites=['site'])
        (self.roots[1]/'ledger.json').write_text(json.dumps(dict(units=2)))
        self.reject('ledger differs', ledgers=['ledger.json'])
        (self.roots[1]/'compiled/unit.ali').write_text('V "GNAT Lib v15"\n')
        self.reject('ALI differs', compiled=['compiled'])

    def test_rejects_missing_publication_directories(self):
        self.reject('missing publication directory', sites=['absent'])
        (self.roots[0]/'only-fresh/api').mkdir(parents=True)
        (self.roots[0]/'only-fresh/api/index.html').write_bytes(b'x')
        self.reject('missing publication directory', sites=['only-fresh'])

    def test_rejects_empty_publication_directories(self):
        for root in self.roots:
            (root/'empty/api').mkdir(parents=True)
        self.reject('empty publication directory', sites=['empty'])

    def test_rejects_missing_compiled_directories(self):
        self.reject('missing compiled directory', compiled=['absent'])

    def test_rejects_compiled_directories_without_ali_files(self):
        for root in self.roots:
            (root/'objects').mkdir()
            (root/'objects/unit.o').write_bytes(b'\x7fELF')
        self.reject('compiled directory without ALI files', compiled=['objects'])

    def test_rejects_missing_or_malformed_requested_ledgers(self):
        self.reject('missing ledger', ledgers=['absent.json'])
        for content in (b'', b'{\n', b'\xff\xfe', b'null', b'{}', b'[]', b'3'):
            with self.subTest(content=content):
                for root in self.roots:
                    (root/'bad.json').write_bytes(content)
                self.reject('malformed ledger|empty or non-container ledger', ledgers=['bad.json'])
        (self.roots[1]/'ledger.json').unlink()
        self.reject('missing ledger', ledgers=['ledger.json'])

    def test_rejects_empty_or_unsafe_requests(self):
        self.reject('no evidence requested')
        self.reject('duplicate requested publication', sites=['site', 'site'])
        for name in ('', '../fresh/site', '/tmp', 'site\\api'):
            with self.subTest(name=name):
                self.reject('invalid requested publication name', sites=[name])

    def test_rejects_missing_evidence_root(self):
        self.roots[1] = Path(self.temp.name, 'absent')
        self.reject('missing evidence root', sites=['site'])


if __name__ == '__main__':
    unittest.main()