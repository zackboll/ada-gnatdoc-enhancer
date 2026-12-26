"""Focused transfer and aggregate controls; no publications or browser runs."""

import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('examples_ci', ROOT / 'scripts/examples_ci.py')
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)


class ExamplesCI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / 'output'

    def write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def replay(self):
        root = self.root / 'replay'
        publication = root / 'candidate/demo/site/.hidden/asset.css'
        self.write(publication, b'qualified CSS')
        self.write(root / 'candidate/demo/authority/input.ads', b'not a publication')
        report = json.dumps({'demo': {'site': {'official': {'candidate_sha256': {
            '.hidden/asset.css': ci.digest(publication),
        }}}}}).encode()
        self.write(root / ci.REPLAY_REPORT, report)
        pin = patch.object(ci, 'REPLAY_REPORT_SHA', ci.sha(report))
        pin.start()
        self.addCleanup(pin.stop)
        return root, publication.relative_to(root)

    def test_transfer_only_qualified_publications(self):
        root, publication = self.replay()
        ci.stage_replay(root, self.output)
        ci.verify_replay(self.output)
        self.assertEqual(set(ci.files(self.output)), {ci.REPLAY_REPORT, publication.as_posix()})

    def test_replay_rejects_changed_report(self):
        root, _ = self.replay()
        (root / ci.REPLAY_REPORT).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'archived three-authority'):
            ci.stage_replay(root, self.output)

    def test_replay_rejects_missing_extra_changed_or_linked_files(self):
        root, publication = self.replay()
        for case in ('missing', 'extra', 'changed', 'symlink'):
            with self.subTest(case=case):
                output = self.root / case
                ci.stage_replay(root, output)
                path = output / publication
                if case == 'missing':
                    path.unlink()
                elif case == 'extra':
                    self.write(output / 'extra', b'extra')
                elif case == 'changed':
                    path.write_bytes(b'changed')
                else:
                    path.unlink()
                    path.symlink_to(root / publication)
                with self.assertRaises(ValueError):
                    ci.verify_replay(output)

    def evidence(self):
        reports = self.root / 'reports'
        lanes = self.root / 'lanes'
        lanes.mkdir()
        subject = dict(run='123', head='a'*40, tree='b'*40)
        for lane, paths in ci.LANES.items():
            for path in paths:
                if '*' not in path:
                    self.write(reports / path, b'{}\n')
        for width in (390, 1280):
            for theme in ('dark', 'light'):
                for js in (0, 1):
                    self.write(reports / f'verified-example-evidence/landing-{width}-{theme}-js{js}.png', b'PNG')
        for prefix in ci.BROWSER_PATHS:
            self.write(reports / prefix / 'results.json', b'[]\n')
        for name in ('baseline', 'feature-main', 'release-019', 'release-compatibility'):
            self.write(reports / f'example-sites/{name}.json', b'{}\n')
        for name in ('baseline', 'candidate', 'frozen'):
            self.write(reports / f'historical-example-sites/{name}.json', b'{}\n')
        pin = patch.dict(ci.BROWSER_PATHS, {name: ci.sha(b'results.json\n') for name in ci.BROWSER_PATHS})
        pin.start()
        self.addCleanup(pin.stop)
        for lane in ci.LANES:
            ci.collect(lane, reports, lanes / f'examples-evidence-{lane}', subject)
        return reports, lanes, subject

    def test_aggregate_preserves_all_paths_and_bytes(self):
        reports, lanes, subject = self.evidence()
        ci.combine(lanes, self.output, subject)
        self.assertEqual(ci.files(reports), ci.files(self.output))

    def test_aggregate_rejects_missing_and_extra_lanes(self):
        _, lanes, subject = self.evidence()
        (lanes / 'extra').mkdir()
        with self.assertRaisesRegex(ValueError, 'missing or extra'):
            ci.combine(lanes, self.output, subject)
        (lanes / 'extra').rmdir()
        (lanes / 'examples-evidence-successor-optimized').rename(self.root / 'missing')
        with self.assertRaisesRegex(ValueError, 'missing or extra'):
            ci.combine(lanes, self.output, subject)

    def test_aggregate_rejects_wrong_run_head_and_tree(self):
        _, lanes, subject = self.evidence()
        for field in subject:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'wrong identity'):
                ci.combine(lanes, self.output, dict(subject, **{field: 'wrong'}))

    def test_aggregate_rejects_modified_files_and_partial_lane_even_with_manifest(self):
        reports, lanes, subject = self.evidence()
        lane = 'retained-normal'
        (lanes / f'examples-evidence-{lane}' / ci.LANES[lane][0]).write_bytes(b'[]\n')
        with self.assertRaisesRegex(ValueError, 'changed evidence'):
            ci.combine(lanes, self.output, subject)
        old = lanes / f'examples-evidence-{lane}'
        old.rename(self.root / 'old')
        (reports / ci.LANES[lane][0]).unlink()
        ci.collect(lane, reports, old, subject)
        with self.assertRaisesRegex(ValueError, 'missing.*qualification.json'):
            ci.combine(lanes, self.output, subject)

    def test_aggregate_rejects_invalid_json_even_with_matching_manifest(self):
        reports, lanes, subject = self.evidence()
        lane = 'retained-optimized'
        old = lanes / f'examples-evidence-{lane}'
        old.rename(self.root / 'old')
        (reports / ci.LANES[lane][0]).write_bytes(b'null')
        ci.collect(lane, reports, old, subject)
        with self.assertRaisesRegex(ValueError, 'invalid JSON evidence'):
            ci.combine(lanes, self.output, subject)

    def test_aggregate_rejects_missing_browser_evidence_even_with_manifest(self):
        reports, lanes, subject = self.evidence()
        lane = 'legacy-chromium'
        old = lanes / f'examples-evidence-{lane}'
        old.rename(self.root / 'old')
        (reports / 'capture-evidence/results.json').unlink()
        ci.collect(lane, reports, old, subject)
        with self.assertRaisesRegex(ValueError, 'capture-evidence: incomplete'):
            ci.combine(lanes, self.output, subject)

    def test_identity_rejects_dirty_checkout(self):
        with patch.dict(os.environ, GITHUB_RUN_ID='123'), \
             patch.object(ci.subprocess, 'check_output', return_value='commit\ntree\n'), \
             patch.object(ci.subprocess, 'run', side_effect=ci.subprocess.CalledProcessError(1, 'git diff')):
            with self.assertRaises(ci.subprocess.CalledProcessError):
                ci.identity()


class Workflow(unittest.TestCase):
    def test_aggregate_rejects_failed_skipped_cancelled_and_missing_upstream_results(self):
        workflow = (ROOT / '.github/workflows/ci.yml').read_text()
        job = re.search(r'(?ms)^  examples-browser:\n(.*?)(?=^  \S|\Z)', workflow)[1]
        self.assertIn('    if: always()\n', job)
        self.assertNotIn('continue-on-error', job)
        self.assertEqual(set(re.search(r'^    needs: \[(.*)\]$', job, re.M)[1].split(', ')), {
            'examples-release-replay', 'examples-replay-qualification', 'examples-current-release',
            'examples-legacy-chromium', 'examples-independent-chromium',
        })
        check = job.split('      - name: Require all qualification jobs to succeed\n')[1]
        self.assertIn('        if: always()\n', check)
        self.assertIn("RESULTS: ${{ join(needs.*.result, ' ') }}", check)
        script = re.search(r'^        run: (.*)$', check, re.M)[1]
        for result, code in [('success '*4 + status, int(status != 'success'))
                             for status in ('success', 'failure', 'cancelled', 'skipped')] + [
                                 ('success success success success', 1), ('', 1)]:
            with self.subTest(result=result):
                self.assertEqual(subprocess.run(['bash', '-c', script], env=dict(os.environ, RESULTS=result))
                                 .returncode, code)


if __name__ == '__main__':
    unittest.main()