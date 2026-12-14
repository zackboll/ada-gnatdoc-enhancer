"""The actual schema-2 enhance/verify path requires reviewed private evidence."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest


class SupplementalPrivateEvidence(unittest.TestCase):
    def run_fixture(self, compiler):
        scripts = Path(__file__).resolve().parents[1]/'scripts'
        sys.path.insert(0, str(scripts))
        try:
            from qualify_body_private_evidence import qualify
            with TemporaryDirectory() as directory:
                return qualify(Path(directory)/'fixture', compiler=compiler)
        finally:
            sys.path.pop(0)

    def test_private_authorization_and_input_mutations(self):
        report = self.run_fixture(compiler=False)
        self.assertEqual(len(report['rejections']), 9)

    @unittest.skipUnless(shutil.which('gnatmake'), 'optional GNAT compiler not installed')
    def test_private_child_compiler_qualification(self):
        report = self.run_fixture(compiler=True)
        rows = [r for r in report['reconciliation'].values() if r['blockers']]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row['without_private_evidence'], (None, 'ambiguous-body-candidates'))