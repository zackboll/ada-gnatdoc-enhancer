"""Offline evidence gates and opt-in live Chromium capture regressions."""
import importlib
import os
from pathlib import Path
import struct
import sys
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch
import zlib


with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    helper = importlib.import_module('browser_capture')
    campaign = importlib.import_module('check_browser_reproducibility')


def png(rgba, level=6):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))

    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\0' + bytes(rgba), level)) + chunk(b'IEND', b''))


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name)
        self.data = png([20, 40, 60, 255])

    def side(self, identity, data=None):
        data = self.data if data is None else data
        path = self.output/f'{identity}.png'
        path.write_bytes(data)
        record = dict(identity=identity, png=path.name, error=None, state=[{'ready': 'complete'}],
                      events=dict(unexpected_requests=[], runtime_errors=[]), sha256=helper.sha(data))
        helper.write_json(path.with_suffix('.json'), record)
        return record

    def compare(self, *sides, equal=True):
        return helper.compare(self.output, 'pair', list(sides), ['a', 'b'], equal=equal)

    def test_independent_exact_equality(self):
        result = self.compare(self.side('a'), self.side('b'))
        self.assertTrue(result['passed'])
        self.assertTrue(result['screenshot_bytes_equal'])

    def test_incomplete_or_changed_evidence(self):
        a, b = self.side('a'), self.side('b')
        for filename, message in [('b.json', 'side record'), ('b.png', 'missing PNG')]:
            with self.subTest(filename=filename):
                path = self.output/filename
                data = path.read_bytes()
                path.unlink()
                self.assertIn(message, self.compare(a, b)['error'])
                path.write_bytes(data)
        (self.output/'b.png').write_bytes(b'replaced')
        self.assertIn('digest mismatch', self.compare(a, b)['error'])
        self.assertIn('incomplete comparison', self.compare(a)['error'])

    def test_duplicate_or_out_of_order(self):
        a, b = self.side('a'), self.side('b')
        self.assertIn('duplicate capture', self.compare(a, a)['error'])
        self.assertIn('duplicate capture', self.compare(a, dict(b, png=a['png']))['error'])
        self.assertIn('wrong capture order', self.compare(b, a)['error'])

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'Pillow is an optional diagnostics tool')
    def test_pixel_and_encoding_differences_fail_without_rewriting_originals(self):
        a = self.side('a')
        for data, kind in [(png([21, 40, 60, 253]), 'pixels'),
                           (png([20, 40, 60, 255], level=0), 'encoding-only')]:
            with self.subTest(kind=kind):
                result = self.compare(a, self.side('b', data))
                self.assertFalse(result['passed'])
                self.assertFalse(result['screenshot_bytes_equal'])
                diff = result['difference']
                self.assertEqual(diff['kind'], kind)
                self.assertEqual(diff['dimensions'], [[1, 1], [1, 1]])
                self.assertEqual(diff['differing_pixels'], int(kind == 'pixels'))
                self.assertEqual(diff['max_rgba'], [1, 0, 0, 2] if kind == 'pixels' else [0]*4)
                self.assertEqual(diff['bounds'], [0, 0, 1, 1] if kind == 'pixels' else None)
                self.assertTrue((self.output/diff['difference_image']).is_file())
                self.assertEqual((self.output/'a.png').read_bytes(), self.data)
                self.assertEqual((self.output/'b.png').read_bytes(), data)
                self.assertEqual(self.compare(a, self.side('b', data), equal=False)['passed'], kind == 'pixels')

    def test_campaign_sizes_orders_and_complete_matrix(self):
        plan = campaign.plan('qualification')
        self.assertEqual(len(plan), 134)
        self.assertEqual(len({case['id'] for case in plan}), 134)
        for theme in ('light', 'dark'):
            actual = [case for case in plan if case['theme'] == theme and case['arrangement'] == 'actual']
            self.assertEqual(len(actual), 30)
            self.assertEqual(sum(case['sides'][0] == 'baseline' for case in actual), 15)
            self.assertEqual({case['process'] for case in actual}, {0, 1, 2})
        for process in (3, 4):
            matrix = [case for case in plan if case['process'] == process]
            self.assertEqual(len({(case['width'], case['theme'], case['javascript'], case['page'])
                                  for case in matrix}), 24)


@unittest.skipUnless(os.environ.get('GNATDOC_CAPTURE_BROWSER_TESTS') == '1', 'opt-in live Chromium tests')
class LiveCapture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        pw = cls.enterClassContext(sync_playwright())
        cls.browser = pw.chromium.launch(**helper.launch_options(helper.CAPTURE_BACKEND))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.origin = self.enterContext(helper.serve(self.root))

    def render(self, source, *, javascript=True, timeout=5000, relative='index.html', identity='a'):
        html = self.root/relative
        html.parent.mkdir(parents=True, exist_ok=True)
        html.write_text('<!doctype html><meta charset=utf-8>' + source)
        context = helper.new_context(self.browser, 390, 'light', javascript)
        try:
            return helper.capture(context, f'{self.origin}/{relative}', self.root/f'{identity}.png',
                                  width=390, theme='light', javascript=javascript, identity=identity, timeout=timeout)
        finally:
            context.close()

    def test_js_disabled_preserves_disabled_scripts_and_exact_independent_captures(self):
        html = '<p>Visible</p><script>throw Error("must not execute")</script>'
        a = self.render(html, javascript=False)
        b = self.render(html, javascript=False, identity='b')
        self.assertFalse(a['javascript'])
        self.assertEqual(a['events']['runtime_errors'], [])
        self.assertTrue(helper.compare(self.root, 'pair', [a, b], ['a', 'b'])['passed'])

    def test_runtime_error_is_recorded_and_rejected(self):
        a = self.render('<script>throw Error("runtime control")</script>')
        b = self.render('<script>throw Error("runtime control")</script>', identity='b')
        self.assertIn('runtime control', a['events']['runtime_errors'][0])
        result = helper.compare(self.root, 'pair', [a, b], ['a', 'b'])
        self.assertTrue(result['screenshot_bytes_equal'])
        self.assertFalse(result['passed'])

    def test_external_request_is_blocked_and_rejected(self):
        url = 'http://127.0.0.1:1/unexpected.png'
        record = self.render(f'<img src="{url}">')
        self.assertEqual(record['events']['unexpected_requests'], [url])
        self.assertIn('capture browser errors', record['error'])
        self.assertTrue((self.root/'a.png').is_file())

    def test_unresolved_api_frame_has_bounded_failure(self):
        start = monotonic()
        record = self.render('<iframe></iframe>', timeout=700, relative='api/index.html')
        self.assertLess(monotonic() - start, 4)
        self.assertIn('Timeout', record['error'])
        self.assertFalse((self.root/'a.png').exists())
        self.assertTrue((self.root/'a.json').is_file())
        self.assertTrue(any(frame['url'] == 'about:blank' for frame in record['state']))