"""Fail-closed v0.1.12 comparison contracts, without compilers, release downloads or authorities.

The publications are real engine output over the reduced authentic GNATdoc
fixtures. The stand-in for GNAT's cross-reference is read from the sources
alone; the release qualification itself uses GNAT.
"""
import importlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify


ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(ROOT/'scripts'), *sys.path]):
    audit = importlib.import_module('compare_release_0111_0112')
    authorities = importlib.import_module('release_0112_authorities')
    previous = importlib.import_module('compare_release_0110_0111')
    qualifier = importlib.import_module('qualify_release_0111_0112')


def references(sources):
    """(file, line, column) of every ``Instance.Vector`` or ``Instance.Matrix`` mark, from text alone."""
    names = {m[1].lower() for text in sources.values()
             for m in re.finditer(r'\bpackage\s+([\w.]+)\s+is\s+new\b', text)}
    found = {}
    for filename, text in sources.items():
        for number, line in enumerate(text.split('\n'), 1):
            for match in re.finditer(r'([\w.]+)\.(Vector|Matrix)\b', line.partition('--')[0]):
                if match[1].lower() in names:
                    found[filename, number, match.start(2) + 1] = match[1].lower()
    return found


class VersionTransition(unittest.TestCase):
    def test_only_the_exact_version_line_advances(self):
        raw = b'{\n  "enhancer_version": "0.1.11",\n  "tool": "x"\n}\n'
        self.assertEqual(audit.advance(raw), raw.replace(b'0.1.11', b'0.1.12'))
        for bad in (raw.replace(b'0.1.11', b'0.1.10'), raw + raw):
            with self.assertRaises(ValueError):
                audit.advance(bad)

    def test_release_transition_extends_the_published_one(self):
        raw = b'{\n  "enhancer_version": "0.1.9",\n  "tool": "x"\n}\n'
        # The v0.1.10 step is imported on first use.
        scripts = patch.object(sys, 'path', [str(ROOT/'scripts'), *sys.path])
        scripts.start(); self.addCleanup(scripts.stop)
        for release in (True, '0.1.10', '0.1.11'):
            self.assertEqual(audit.release_transition(raw, release), previous.release_transition(raw, release))
        self.assertEqual(audit.release_transition(raw, '0.1.12'), raw.replace(b'0.1.9', b'0.1.12'))
        for unknown in (None, False, '0.1.13'):
            with self.assertRaisesRegex(ValueError, 'unknown release engine'):
                audit.release_transition(raw, unknown)


class Authorities(unittest.TestCase):
    def test_identities_are_pinned_independently_of_the_candidate(self):
        self.assertEqual((authorities.RELEASED, authorities.CANDIDATE), ('0.1.11', '0.1.12'))
        self.assertEqual(authorities.OFFICIAL_COMMIT, 'fab97ae8fa546f82cdf2fe3b0e4b59b89f1b0c8e')
        self.assertEqual(authorities.FROZEN, '4877922c7844c0b5d39b313f58838bc0aa1b4bbd')
        with self.assertRaisesRegex(ValueError, 'unknown frozen main authority'):
            authorities.check_frozen(ROOT, commit='0'*40)
        with self.assertRaisesRegex(ValueError, 'exactly one release authority'):
            authorities.render('', ROOT)

    def test_this_tree_is_the_candidate_version(self):
        for name, marker in authorities.VERSION_LINES.items():
            self.assertEqual((ROOT/name).read_bytes().count(marker % b'0.1.12'), 1, name)

    def test_the_workflow_runs_the_candidate_gates_against_these_authorities(self):
        workflow = (ROOT/'.github/workflows/ci.yml').read_text()
        job = re.search(r'(?ms)^  examples-current-release:\n(.*?)(?=^  [\w-]+:\n|\Z)', workflow)[1]
        step = next(part for part in job.split('      - name: ') if '; REL-026)' in part.partition('\n')[0])
        self.assertNotIn('if:', step)
        for expected in (authorities.FROZEN, authorities.OFFICIAL_WHEEL, authorities.OFFICIAL_SDIST,
                         'scripts/qualify_release_0111_0112.py', 'scripts/qualify_expression_compatibility.py',
                         'scripts/qualify_source_view.py', 'published="$RUNNER_TEMP/examples-release-0112"',
                         'git worktree add --detach "$published" 61e9714f9ccd45c387488db8dc9c66e91e2f060f',
                         '[[ $mode == normal ]] || flags=(-O)'):
            self.assertIn(expected, step)
        self.assertEqual(step.count('-B "${flags[@]}" "$published/scripts/'), 3)
        self.assertNotIn('GITHUB_WORKSPACE', step)


class Publications(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        corpus = root/'corpus'
        with patch.object(sys, 'path', [str(ROOT/'tests'), *sys.path]):
            qualifier.matrix_corpus(ROOT, corpus, schema=2)
        for name, settings in (('plain', 'plain.toml'), ('matrices', 'enhancer.toml')):
            site = root/name
            shutil.copytree(corpus/'native', site)
            config = load(corpus, settings)
            enhance(config, site)
            verify(config, site)
        cls.plain, cls.candidate = root/'plain', root/'matrices'
        # The released publication of the same inputs carries only its own version line.
        cls.released = root/'released'
        shutil.copytree(cls.plain, cls.released)
        manifest = cls.released/audit.MANIFEST
        manifest.write_bytes(manifest.read_bytes().replace(audit.NEW, audit.OLD))
        sources = {p.name: p.read_text() for p in (corpus/'source').glob('*.ads')}
        cls.oracle = audit.Oracle(sources, references(sources))
        cls.router = (cls.candidate/audit.NAVIGATION).read_bytes()

    def copy(self, source):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        target = Path(tmp.name)/'site'
        shutil.copytree(source, target)
        return target

    def matrices(self, candidate, oracle=None):
        return audit.compare_matrices(self.released, candidate, oracle=oracle or self.oracle, navigation=self.router)

    def test_version_only_parity(self):
        report = audit.compare(self.released, self.plain, authority='official', schema=0)
        self.assertEqual(report['changed_files'], [audit.MANIFEST])
        site = self.copy(self.plain)
        page = next(p for p in sorted((site/'api').glob('*.html')) if p.name != 'index.html')
        page.write_bytes(page.read_bytes() + b' ')
        qualifier.reseal(site)
        with self.assertRaisesRegex(ValueError, 'unclassified v0.1.12 publication delta'):
            audit.compare(self.released, site, authority='frozen', schema=0)
        with self.assertRaisesRegex(ValueError, 'unknown compatibility authority or schema'):
            audit.compare(self.released, self.plain, authority='previous', schema=0)

    def test_the_authentic_matrix_publication_is_accepted(self):
        report = self.matrices(self.candidate)
        count = len(self.oracle.instances)
        self.assertEqual((report['instances'], report['summaries_added'], report['unmatched_unlinked_declarations']),
                         (count, count, 1))  # OpenCV.Make_Scalar of the reduced fixture
        self.assertGreaterEqual(report['type_links_added'], 8)
        self.assertEqual(self.oracle.conversions,
                         {'opencv.core.float32_matx3x3': 'OpenCV.Core.Float32_Matx3x3_Conversions'})

    def test_resealed_mutations_are_rejected_by_their_own_rule(self):
        with patch.object(sys, 'path', [str(ROOT/'tests'), *sys.path]):
            matrices = importlib.import_module('test_fixed_matrices')
        accessor, single = 'api/' + matrices.ACCESSOR_PAGE, matrices.IMPORTABLE[4][2]
        double = matrices.DOUBLE_PAGE
        text = (self.candidate/accessor).read_text()
        link = next(m[0] for m in audit.INSTANCE_LINK.finditer(text) if m[1].startswith(single))
        bare = link.partition('>')[2].rpartition('<')[0].replace('.', '<span class="ada-operator">.</span>')
        wrong = 'instance links are not those GNAT resolves'
        for name, before, after, message in (
                (accessor, link, link + link, 'unclassified v0.1.12 publication delta'),
                (accessor, link, bare, wrong),
                (accessor, 'Accepts the Float32_Matx3x3 value',
                 'Accepts the ' + link.partition('>')[0] + '>Float32_Matx3x3</a> value',
                 'instance link outside a declaration'),
                (accessor, link, link.replace(single, double), 'wrong instance destination'),
                (accessor, link, link.replace('float32_matx3x3', 'float64_matx3x3'), wrong),
                (accessor, 'Use_Float32_Matx3x3', 'Use_Float32_Matx3x9', 'unclassified v0.1.12 publication delta'),
                ('api/' + single, 'Instantiated Members', 'Instantiated Member',
                 'instance summary is not the one the sources determine'),
                (audit.INDEX, single + '#' + audit.ANCHOR, double + '#' + audit.ANCHOR,
                 'index differs beyond the verified instance metadata'),
                (audit.NAVIGATION, 'function', 'function ', 'navigation is not the official v0.1.11 instance router'),
                ('api/gnatdoc.css', '{', '{ ', 'unclassified v0.1.12 publication delta')):
            with self.subTest(name=name, message=message):
                site = self.copy(self.candidate)
                raw = (site/name).read_bytes()
                self.assertIn(before.encode(), raw)
                (site/name).write_bytes(raw.replace(before.encode(), after.encode(), 1))
                qualifier.reseal(site)
                with self.assertRaisesRegex(ValueError, '^' + re.escape(message)):
                    self.matrices(site)
        site = self.copy(self.candidate)
        data = json.loads((site/audit.MANIFEST).read_bytes())
        data['counts']['linked_types'] += 1
        (site/audit.MANIFEST).write_bytes(audit.serialized(data))
        with self.assertRaisesRegex(ValueError, 'manifest counts are not those of the verified publication'):
            self.matrices(site)

    def test_a_link_the_compiler_does_not_resolve_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'instance links are not those GNAT resolves'):
            self.matrices(self.candidate, audit.Oracle(self.oracle.sources, {}))


if __name__ == '__main__':
    unittest.main()
