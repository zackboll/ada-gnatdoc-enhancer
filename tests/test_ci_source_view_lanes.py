"""GNATDOC-CI-001: the source-view aggregate fails closed and the workflow matches its pins."""
import importlib
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import re
import shutil
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, 'path', [str(ROOT/'scripts'), *sys.path]):
    ci = importlib.import_module('source_view_ci')

COMMIT, TREE, RUN = 'c'*40, 'd'*40, '1'
PNG = b'\x89PNG\r\n\x1a\n'


def spec(steps, names, patterns):
    return ci.lane(len(names), ci.names_digest(names), steps, patterns)


SMALL = {'one': spec(('s1', 's2'), ['a/publication.json', 'a/x.png'], ('a/publication.json', 'a/*.png')),
         'two': spec(('s3',), ['b/compiler.log', 'b/ledger.json'], ('b/compiler.log', 'b/ledger.json'))}


class Aggregate(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for target in (patch.object(ci, 'LANES', SMALL), patch.object(ci, 'SETUP', ('s0',))):
            target.start()
            self.addCleanup(target.stop)
        self.lanes = self.root/'lanes'
        for name, files in (('one', {'a/publication.json': b'{"x": 1}', 'a/x.png': PNG}),
                            ('two', {'b/compiler.log': b'', 'b/ledger.json': b'[1]'})):
            temp = self.root/('temp-'+name)
            for path, data in files.items():
                (temp/path).parent.mkdir(parents=True, exist_ok=True)
                (temp/path).write_bytes(data)
            (temp/ci.STEPS).write_text(''.join(
                json.dumps(dict(sha256=s, exit=0, seconds=1.0))+'\n' for s in ('s0', *SMALL[name]['steps'])))
            ci.seal(name, temp, COMMIT, TREE, RUN, [])
            shutil.copytree(temp/ci.EVIDENCE, self.lanes/(ci.PREFIX+name))

    def run_aggregate(self, result='success', commit=COMMIT, tree=TREE, run=RUN):
        with redirect_stdout(io.StringIO()):
            ci.aggregate(result, self.lanes, self.root/'output', commit, tree, run)

    def rejected(self, message, **options):
        with self.assertRaisesRegex(ValueError, message):
            self.run_aggregate(**options)
        self.assertFalse((self.root/'output').exists())

    def manifest(self, change, name='one'):
        path = self.lanes/(ci.PREFIX+name)/'manifest.json'
        data = json.loads(path.read_bytes())
        change(data)
        path.write_text(json.dumps(data))

    def replace(self, relative, data):
        """Change evidence and reseal its digest, so only the content check can reject it."""
        (self.lanes/(ci.PREFIX+'one')/'files'/relative).write_bytes(data)
        self.manifest(lambda m: m['files'].update({relative: ci.digest(data)}))

    def test_complete_lanes_reproduce_the_single_job_layout(self):
        self.run_aggregate()
        self.assertEqual({p.relative_to(self.root/'output').as_posix()
                          for p in (self.root/'output').rglob('*') if p.is_file()},
                         {'a/publication.json', 'a/x.png', 'b/compiler.log', 'b/ledger.json',
                          'lanes/one.json', 'lanes/two.json'})

    def test_every_unsuccessful_lane_result_is_rejected(self):
        for result in ('failure', 'cancelled', 'skipped', ''):
            with self.subTest(result):
                self.rejected('did not all succeed', result=result)

    def test_missing_or_unknown_lane_is_rejected(self):
        extra = self.lanes/(ci.PREFIX+'three')
        extra.mkdir()
        self.rejected('wrong set of lane artifacts')
        extra.rmdir()
        shutil.rmtree(self.lanes/(ci.PREFIX+'two'))
        self.rejected('wrong set of lane artifacts')
        shutil.rmtree(self.lanes)
        self.rejected('wrong set of lane artifacts')

    def test_wrong_identity_is_rejected(self):
        self.rejected('wrong source commit or tree', commit='e'*40)
        self.rejected('wrong source commit or tree', tree='e'*40)
        self.rejected('another workflow run', run='2')

    def test_lane_substitution_is_rejected(self):
        shutil.rmtree(self.lanes/(ci.PREFIX+'two'))
        shutil.copytree(self.lanes/(ci.PREFIX+'one'), self.lanes/(ci.PREFIX+'two'))
        self.rejected('another lane')

    def test_modified_source_is_rejected(self):
        self.manifest(lambda m: m.update(modified=[' M scripts/x.py']))
        self.rejected('tracked source was modified')

    def test_omitted_changed_reordered_or_failed_step_is_rejected(self):
        path = self.lanes/(ci.PREFIX+'one')/'manifest.json'
        original = path.read_bytes()
        for label, change, message in (
                ('omitted', lambda m: m['steps'].pop(), 'missing, changed or reordered'),
                ('changed', lambda m: m['steps'][1].update(sha256='other'), 'missing, changed or reordered'),
                ('reordered', lambda m: m['steps'].reverse(), 'missing, changed or reordered'),
                ('failed', lambda m: m['steps'][2].update(exit=1), 'failed qualification step')):
            with self.subTest(label):
                self.manifest(change)
                self.rejected(message)
                path.write_bytes(original)

    def test_missing_evidence_is_rejected(self):
        (self.lanes/(ci.PREFIX+'one')/'files/a/x.png').unlink()
        self.rejected('differ from the manifest')
        self.manifest(lambda m: m['files'].pop('a/x.png'))
        self.rejected('missing evidence')

    def test_unpinned_evidence_is_rejected(self):
        self.replace('a/y.png', PNG)
        self.rejected('differs from its pin')

    def test_altered_or_malformed_evidence_is_rejected(self):
        (self.lanes/(ci.PREFIX+'one')/'files/a/x.png').write_bytes(PNG+b'changed')
        self.rejected('evidence bytes changed')
        self.replace('a/x.png', b'not an image')
        self.rejected('malformed evidence')
        self.replace('a/x.png', PNG)
        self.replace('a/publication.json', b'{"x": ')
        self.rejected('malformed evidence')
        self.replace('a/publication.json', b'{}')
        self.rejected('empty evidence')

    def test_malformed_manifest_is_rejected(self):
        (self.lanes/(ci.PREFIX+'one')/'manifest.json').write_text('{')
        self.rejected('')


class Step(unittest.TestCase):
    def test_exit_status_and_text_are_recorded_and_errexit_applies(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            for name, text, status in (('good', 'true\n', 0), ('bad', 'false\ntrue\n', 1)):
                (temp/name).write_text(text)
                self.assertEqual(ci.step(temp/name, temp), status)
            rows = [json.loads(row) for row in (temp/ci.STEPS).read_text().splitlines()]
        self.assertEqual([(r['sha256'], r['exit']) for r in rows],
                         [(ci.text_digest('true'), 0), (ci.text_digest('false\ntrue'), 1)])


class Workflow(unittest.TestCase):
    def setUp(self):
        text = (ROOT/'.github/workflows/ci.yml').read_text()
        self.jobs = dict(re.findall(r'(?ms)^  ([\w-]+):\n(.*?)(?=^  \S|\Z)', text))

    def test_every_lane_runs_exactly_its_pinned_steps(self):
        setup, lanes = [], {name: [] for name in ci.LANES}
        for block in re.split(r'(?m)^      - ', self.jobs['source-view-lane'])[1:]:
            run = re.search(r'(?ms)^        run: \|\n(.*?)(?=^ {0,8}\S|\Z)', block)
            if run is None:
                continue
            condition = re.search(r'(?m)^        if: (.*)$', block)
            digest = ci.text_digest(textwrap.dedent(run[1]))
            if condition is None:
                setup.append(digest)
            else:
                lanes[re.fullmatch(r"matrix\.lane == '([\w-]+)'", condition[1])[1]].append(digest)
        self.assertEqual(tuple(setup), ci.SETUP)
        self.assertEqual({name: tuple(steps) for name, steps in lanes.items()},
                         {name: pinned['steps'] for name, pinned in ci.LANES.items()})

    def test_historical_body_navigation_uses_one_frozen_authority(self):
        job = self.jobs['source-view-lane']
        self.assertIn('git worktree add --detach "$RUNNER_TEMP/body-release-019" '
                      '39198ef71aa15b1b237c26742cd2bcf98d1ba008', job)
        run = re.search(r"(?m)^        if: matrix\.lane == 'body-navigation'\n"
                        r'        run: \|\n((?: {10}[^\n]+\n)+)', job)
        self.assertIsNotNone(run)
        # Running the frozen driver puts its own directory first for sibling imports.
        self.assertEqual(textwrap.dedent(run[1]).splitlines(), [
            'frozen="$RUNNER_TEMP/body-release-019"',
            'PYTHONPATH="$frozen/src" python "$frozen/scripts/qualify_body_navigation.py" '
            '--repository "$frozen" --workspace "$RUNNER_TEMP/body-navigation" '
            '--starting-main "$RUNNER_TEMP/source-feature-main" '
            '--historical-main "$RUNNER_TEMP/source-starting-main" '
            '--official-python "$RUNNER_TEMP/body-baseline-env/bin/python" --browser',
        ])

    def test_matrix_and_stable_aggregate(self):
        job = self.jobs['source-view-lane']
        self.assertEqual(sorted(re.search(r'(?m)^        lane: \[(.*)\]$', job)[1].split(', ')), sorted(ci.LANES))
        self.assertIn('shell: python3 scripts/source_view_ci.py step {0}\n', job)
        self.assertNotIn('continue-on-error', job)
        final = self.jobs['source-view-browser']
        self.assertIn('    needs: source-view-lane\n    if: always()\n', final)
        self.assertIn('LANES_RESULT: ${{ needs.source-view-lane.result }}\n', final)
        self.assertNotIn('continue-on-error', final)


if __name__ == '__main__':
    unittest.main()
