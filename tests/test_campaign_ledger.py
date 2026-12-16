"""Consistency of the BODY-006 campaign ledger with the per-callable audit."""
from collections import Counter
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT/'docs/evidence/body006'


def read(name):
    # Both records ship in the sdist (MANIFEST.in); absence is a failure, never a skip.
    return json.loads((EVIDENCE/name).read_bytes())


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


if __name__ == '__main__':
    unittest.main()