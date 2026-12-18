"""GNATDOC-PUBLICATION-001-R1: audits in `compare_declaration_markers.py`.

Each corpus run executes the real script on copies of the installed engine.
A fault is appended to the copy's `profiles.py` and is active only under
`python -c`, which is how the script runs the audit, so `enhance` and
`verify` succeed and the output stays byte-identical.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import ada_gnatdoc_enhancer
import test_declaration_markers as markers

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT.parent / 'scripts' / 'compare_declaration_markers.py'
DURING_AUDIT = "\nimport sys\nif sys.argv[0] == '-c':\n    "
FAULTS = {
    'working': '',
    'failing': DURING_AUDIT + "raise SystemExit('audit unavailable')\n",
    'silent': DURING_AUDIT + "raise SystemExit(0)\n",
    # Reported as another rule: other rule counts and another row digest.
    'other-rules': DURING_AUDIT + "MARKER_RULES = dict.fromkeys(MARKER_RULES, 'other-profile')\n",
    # Same rule counts; only the omitted tokens in the rows differ.
    'other-rows': DURING_AUDIT + ("original = marker_profile\n    def marker_profile(items):\n"
                                  "        found = original(items)\n        return found and (*found[:2], ())\n"),
}


def script():
    spec = importlib.util.spec_from_file_location('compare_declaration_markers', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CorpusComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix='gnatdoc-comparison-')
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        (cls.work / 'root/src').mkdir(parents=True)
        (cls.work / 'root/src/markers.ads').write_text(markers.POSITIVE, encoding='utf-8')
        (cls.work / 'root/enhance.toml').write_text(markers.CONFIG, encoding='utf-8')
        shutil.copytree(markers.PRISTINE, cls.work / 'pristine')
        (cls.work / 'corpora.json').write_text(json.dumps([
            {'name': 'markers', 'source_root': 'root', 'config': 'enhance.toml', 'pristine': 'pristine'}]), encoding='utf-8')
        for name, fault in FAULTS.items():
            engine = cls.work / 'engines' / name / 'ada_gnatdoc_enhancer'
            shutil.copytree(Path(ada_gnatdoc_enhancer.__file__).parent, engine,
                            ignore=shutil.ignore_patterns('__pycache__'))
            with (engine / 'profiles.py').open('a', encoding='utf-8') as out:
                out.write(fault)

    def compare(self, baseline, candidate):
        """Exit status and the corpus entry; everything but the audits succeeds."""
        workspace = self.work / f'{baseline}-{candidate}'
        done = subprocess.run(
            [sys.executable, '-B', SCRIPT, '--python', sys.executable, '--baseline', self.work / 'engines' / baseline,
             '--candidate', self.work / 'engines' / candidate, '--corpora', self.work / 'corpora.json',
             '--workspace', workspace], capture_output=True, text=True, timeout=600)
        self.assertTrue((workspace / 'comparison.json').is_file(), done.stderr)
        entry = json.loads((workspace / 'comparison.json').read_text(encoding='utf-8'))['corpora']['markers']
        self.assertTrue(entry['identical'] and entry['inputs_preserved'])
        self.assertEqual([entry[k][rc] for k in ('baseline', 'candidate') for rc in ('enhance_rc', 'verify_rc')], [0] * 4)
        return done.returncode, entry

    def assert_failed(self, rc, entry):
        self.assertNotEqual(rc, 0)
        self.assertEqual((entry['result'], entry['same_audit']), ('fail', False))

    def test_engine_digest_ignores_bytecode(self):
        # R1 of GNATDOC-PUBLICATION-003: a digest that covers timestamped bytecode cannot be reproduced.
        used = self.work / 'engines/used'
        shutil.copytree(self.work / 'engines/working', used)
        for name in ('ada_gnatdoc_enhancer/__pycache__/profiles.cpython-313.pyc', 'ada_gnatdoc_enhancer/adapters/__pycache__/mel.pyc',
                     'stray.pyc'):
            (used / name).parent.mkdir(parents=True, exist_ok=True)
            (used / name).write_bytes(b'timestamped')
        self.compare('working', 'used')
        report = json.loads((self.work / 'working-used/comparison.json').read_text(encoding='utf-8'))
        self.assertEqual(report['baseline_engine_sha256'], report['candidate_engine_sha256'])
        module = script()
        self.assertGreater(len(module.tree_hashes(used)), len(module.engine_hashes(used)))
        source = used / 'ada_gnatdoc_enhancer/profiles.py'
        before = module.engine_hashes(used)
        source.write_text(source.read_text(encoding='utf-8') + '\n', encoding='utf-8')
        self.assertNotEqual(before, module.engine_hashes(used))

    def test_matching_audits_pass(self):
        rc, entry = self.compare('working', 'working')
        self.assertEqual((rc, entry['result'], entry['same_audit']), (0, 'pass', True))
        for label in ('baseline', 'candidate'):
            self.assertEqual((entry[label]['audit_rc'], entry[label]['audit_diagnostics']), (0, ''))
            self.assertEqual(sum(entry[label]['audit']['rules'].values()), 20)

    def test_identical_failed_audits_fail(self):
        rc, entry = self.compare('failing', 'failing')
        self.assert_failed(rc, entry)
        for label in ('baseline', 'candidate'):
            self.assertEqual((entry[label]['audit_rc'], entry[label]['audit']), (1, None))
            self.assertIn('audit unavailable', entry[label]['audit_diagnostics'])

    def test_one_failed_audit_fails(self):
        for engines, failed, passed in ((('failing', 'working'), 'baseline', 'candidate'),
                                        (('working', 'failing'), 'candidate', 'baseline')):
            with self.subTest(failed=failed):
                rc, entry = self.compare(*engines)
                self.assert_failed(rc, entry)
                self.assertEqual((entry[failed]['audit_rc'], entry[failed]['audit']), (1, None))
                self.assertIn('audit unavailable', entry[failed]['audit_diagnostics'])
                self.assertEqual((entry[passed]['audit_rc'], entry[passed]['audit_diagnostics']), (0, ''))
                self.assertIsInstance(entry[passed]['audit'], dict)

    def test_missing_audit_results_fail(self):
        # Exit status zero without a result, identically for both engines.
        rc, entry = self.compare('silent', 'silent')
        self.assert_failed(rc, entry)
        for label in ('baseline', 'candidate'):
            self.assertEqual((entry[label]['audit_rc'], entry[label]['audit']), (0, None))
            self.assertIn('invalid audit result', entry[label]['audit_diagnostics'])

    def test_differing_successful_audits_fail(self):
        for candidate, same_rules in (('other-rules', False), ('other-rows', True)):
            with self.subTest(candidate=candidate):
                rc, entry = self.compare('working', candidate)
                self.assert_failed(rc, entry)
                before, after = (entry[k]['audit'] for k in ('baseline', 'candidate'))
                self.assertEqual([entry[k]['audit_rc'] for k in ('baseline', 'candidate')], [0, 0])
                self.assertEqual(before['rules'] == after['rules'], same_rules)
                self.assertNotEqual(before['rows_sha256'], after['rows_sha256'])


class AuditEvidence(unittest.TestCase):
    """Structure of one recorded audit, without running an engine."""

    VALID = {'version': '0', 'rules': {'exact': 2}, 'rows_sha256': 'a' * 64}

    def setUp(self):
        self.script = script()

    def entry(self, rc, stdout='', stderr=''):
        return self.script.audit_entry(subprocess.CompletedProcess([], rc, stdout, stderr))

    def test_valid_result(self):
        entry = self.entry(0, json.dumps(self.VALID))
        self.assertEqual(entry, {'audit_rc': 0, 'audit': self.VALID, 'audit_diagnostics': ''})
        self.assertTrue(self.script.same_audit(entry, entry))

    def test_status_is_authoritative(self):
        # A complete result on standard output does not excuse a failure.
        for rc in (1, 2, -9):
            entry = self.entry(rc, json.dumps(self.VALID))
            self.assertIsNone(entry['audit'])
            self.assertFalse(self.script.same_audit(entry, entry))
        self.assertEqual(self.entry(1)['audit_diagnostics'], 'audit failed without output')
        failed = {'audit_rc': 1, 'audit': self.VALID, 'audit_diagnostics': ''}
        self.assertFalse(self.script.same_audit(failed, failed))

    def test_rule_counts_and_row_digests_must_both_match(self):
        valid = self.entry(0, json.dumps(self.VALID))
        for change in ({'rules': {'exact': 1}}, {'rules': {'exact': 2, 'unmatched': 1}}, {'rows_sha256': 'b' * 64}):
            with self.subTest(change=change):
                other = self.entry(0, json.dumps({**self.VALID, **change}))
                self.assertIsNotNone(other['audit'])
                self.assertFalse(self.script.same_audit(valid, other))
                self.assertFalse(self.script.same_audit(other, valid))

    def test_invalid_results(self):
        for value in (None, [], 'text', {}, {**self.VALID, 'rules': None}, {**self.VALID, 'rules': ['exact']},
                      {**self.VALID, 'rules': {'exact': '2'}}, {**self.VALID, 'rules': {'exact': True}},
                      {**self.VALID, 'rows_sha256': None}, {**self.VALID, 'rows_sha256': 'a' * 63},
                      {**self.VALID, 'rows_sha256': 'a' * 64 + '\n'}):
            with self.subTest(value=value):
                entry = self.entry(0, json.dumps(value))
                self.assertIsNone(entry['audit'])
                self.assertIn('invalid audit result', entry['audit_diagnostics'])
                self.assertFalse(self.script.same_audit(entry, entry))
        for text in ('', 'not JSON', json.dumps(self.VALID)[:-1]):
            with self.subTest(text=text):
                self.assertIsNone(self.entry(0, text, 'warning')['audit'])
                self.assertIn('warning', self.entry(0, text, 'warning')['audit_diagnostics'])


if __name__ == '__main__':
    unittest.main()
