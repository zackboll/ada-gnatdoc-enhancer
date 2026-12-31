"""Return links must follow library identities, not source filenames or output metadata."""
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch

from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.source_view import render
from ada_gnatdoc_enhancer.util import digest, sorted_json
from _helper import Fixture

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'), *sys.path]):
    from qualify_source_return import authority, backlink_mutations, coverage, compare
    from compare_release_018_019 import compare as compare_historical
    from compare_release_019_0110 import compare as compare_release
    from compare_release_0111_0112 import compare as compare_successor


class ReturnLinks(unittest.TestCase):
    def setUp(self):
        fx = Fixture(); self.addCleanup(fx.cleanup)
        self.root, self.site, self.config = fx.root, fx.site, fx.config
        self.deep = 'src/one/two/three/same.ads'
        self.instance = 'additional/four/same.ads'
        self.body = 'src/five/same.adb'
        for name in (self.deep, self.instance, self.body):
            (self.root/name).parent.mkdir(parents=True, exist_ok=True)
        (self.root/'src/opencv-core.ads').rename(self.root/self.deep)
        (self.root/self.body).write_bytes(b'package body OpenCV.Core is\r\n'
            b'   function Convert (Source : Mat) return Mat is (Source);\r\nend OpenCV.Core;')
        (self.root/self.instance).write_text('with OpenCV.Core.Vectors;\n'
            'package Vector_Instance is new OpenCV.Core.Vectors (Float);\n')
        api = self.site/'api'; index = api/'index.html'
        index.write_text(index.read_text().replace('</ul><h2 id=tagged-types>',
            '<li><a href='+('f'*64)+'.html target=document-content>Vector_Instance</a>'
            '</ul><h2 id=tagged-types>', 1))
        (api/('f'*64+'.html')).write_text('<!DOCTYPE html><html>'
            '<link rel=stylesheet href=gnatdoc.css><body class=content><h1>Vector_Instance</h1>'
            '<h2>Description</h2></body></html>\n')
        self.config = replace(self.config, sources=('src', 'additional'),
                              expected_packages=(*self.config.expected_packages, 'Vector_Instance'))
        self.native = self.root/'pristine'; shutil.copytree(self.site, self.native)

    def enable(self, schema):
        specs = {self.deep: 'OpenCV.Core', self.instance: 'Vector_Instance',
                 'src/opencv-core-sparse.ads': 'OpenCV.Core.Sparse',
                 'src/opencv-core-vectors.ads': 'OpenCV.Core.Vectors'}
        def entry(name, unit):
            sha = digest((self.root/name).read_bytes())
            return dict(package=unit, sha256=sha) if schema == 2 else sha
        pin = dict(schema_version=schema, files=hashes(self.native),
                   sources={name: entry(name, unit) for name, unit in specs.items()})
        mode = 'public-specifications'
        if schema == 2:
            mode += '-and-bodies'
            pin.update(mode=mode, bodies={self.body: entry(self.body, 'OpenCV.Core')})
        value = sorted_json(pin).encode(); (self.root/'pin.json').write_bytes(value)
        self.expected = authority(self.root, self.native, 'pin.json', digest(value))
        return replace(self.config, source_view=dict(schema_version=schema, mode=mode,
                       native_manifest='pin.json', native_manifest_sha256=digest(value)))

    def test_both_schemas_nested_ownership_return_to_native_heading(self):
        for schema, highlighted in product((1, 2), (False, True)):
            with self.subTest(schema=schema, highlighted=highlighted):
                config = replace(self.enable(schema), highlight=highlighted)
                left = self.root/f'left-{schema}-{highlighted}'
                right = self.root/f'right-{schema}-{highlighted}'
                for site in (left, right):
                    shutil.copytree(self.native, site)
                    enhance(config, site)
                    self.assertEqual(verify(config, site)['mode'], 'verified')
                before = hashes(left)
                self.assertEqual(enhance(config, left)['mode'], 'verified')
                self.assertEqual(hashes(right), before)
                self.assertEqual(hashes(left), before)
                measured = coverage(left, self.root, self.expected)
                self.assertEqual(measured['specification_pages'], 4)
                self.assertEqual(measured['body_pages'], schema - 1)
                self.assertEqual(measured['verified_backlinks'], 3 + schema)
                self.assertEqual(measured['backlink_coverage_percent'], 100)
                self.assertIn('href="../../../'+('f'*64)+'.html">Back to API documentation',
                              (left/'api/source'/f'{self.instance}.html').read_text())

    def test_missing_wrong_and_resealed_substitution_rejected(self):
        config = self.enable(2); enhance(config, self.site)
        manifest = self.site/'api/presentation.json'; original = manifest.read_bytes()
        published = self.site/'api/source'/f'{self.body}.html'
        raw = published.read_bytes()
        record = self.expected[published.relative_to(self.site).as_posix()]
        href = record['href'].encode()
        link = b'<p><a href="'+href+b'">Back to API documentation</a></p>'
        self.assertIn(link, raw)
        for changed in (b'', link+link, link.replace(href, b'../../../'+b'f'*64+b'.html'),
                        link.replace(href, b'../../../'+b'e'*64+b'.html'),
                        link.replace(href, b'/'+record['api'].encode()),
                        link.replace(b'<a ', b'<a hidden '), link.replace(href, href+b'#L1')):
            with self.subTest(changed=changed):
                mutant = raw.replace(link, changed, 1); published.write_bytes(mutant)
                data = json.loads(original)
                data['output_sha256'][published.relative_to(self.site).as_posix()] = digest(mutant)
                manifest.write_text(sorted_json(data))
                measured = coverage(self.site, self.root, self.expected)
                self.assertEqual(measured['missing_backlinks'] + measured['invalid_backlinks'], 1)
                with self.assertRaises(EnhancementError): verify(config, self.site)
                with self.assertRaises(EnhancementError): enhance(config, self.site)
        published.write_bytes(raw); data = json.loads(original)
        # A substituted original in presentation.json cannot bless a new target.
        data['original_api_html'][record['api']] += '\n'
        manifest.write_text(sorted_json(data))
        with self.assertRaisesRegex(EnhancementError, 'independently pinned'):
            verify(config, self.site)

    def test_disabled_control_has_no_source_pages_or_return_links(self):
        frozen = self.root/'disabled'; shutil.copytree(self.native, frozen)
        for site in (self.site, frozen): enhance(self.config, site); verify(self.config, site)
        self.assertFalse((self.site/'api/source').exists())
        self.assertFalse(compare(frozen, self.site, {})['changed'])

    def test_compatibility_projection_keeps_exact_historical_checks(self):
        def without_return(config, name, raw, *, api_page=None, navigation=''):
            return render(config, name, raw, navigation=navigation)

        for schema in (1, 2):
            with self.subTest(schema=schema):
                config = self.enable(schema)
                old, new = (self.root/f'{label}-{schema}' for label in ('without-return', 'with-return'))
                for site in (old, new): shutil.copytree(self.native, site)
                with patch('ada_gnatdoc_enhancer.source_view.render', side_effect=without_return):
                    enhance(config, old)
                baseline = old/'api/presentation.json'
                original = json.loads(baseline.read_bytes())
                original['enhancer_version'] = '0.1.9'
                baseline.write_text(sorted_json(original))
                enhance(config, new); verify(config, new)
                # v0.1.12 changes only its version line: official v0.1.11 already publishes these returns.
                released = self.root/f'v0111-{schema}'
                shutil.copytree(new, released)
                path = released/'api/presentation.json'
                data = json.loads(path.read_bytes()); data['enhancer_version'] = '0.1.11'
                path.write_text(sorted_json(data))
                self.assertEqual(compare_successor(released, new, authority='official', schema=schema)['changed_files'],
                                 ['api/presentation.json'])
                for label in backlink_mutations(new, self.expected):
                    with self.subTest(successor_mutation=label), self.assertRaisesRegex(ValueError, 'unclassified v0.1.12'):
                        compare_successor(released, new, authority='official', schema=schema)
                # The historical gates stay pinned to the historical versions.
                new = self.root/f'v0110-{schema}'
                shutil.copytree(released, new)
                path = new/'api/presentation.json'
                data = json.loads(path.read_bytes()); data['enhancer_version'] = '0.1.10'
                path.write_text(sorted_json(data))
                historical_old, historical_new = (self.root/f'{label}-{schema}'
                                                   for label in ('v018', 'v019'))
                for site, historical, version in ((old, historical_old, '0.1.8'), (new, historical_new, '0.1.9')):
                    shutil.copytree(site, historical)
                    path = historical/'api/presentation.json'
                    data = json.loads(path.read_bytes())
                    data['enhancer_version'] = version
                    path.write_text(sorted_json(data))
                compare_historical(historical_old, historical_new, authority='official', schema=schema,
                                   backlinks=self.expected)
                for label in backlink_mutations(historical_new, self.expected):
                    with self.subTest(historical_mutation=label), self.assertRaisesRegex(ValueError, 'unclassified v0.1.9'):
                        compare_historical(historical_old, historical_new, authority='official', schema=schema,
                                           backlinks=self.expected)
                compare_release(old, new, authority='official', schema=schema, backlinks=self.expected)
                with self.assertRaisesRegex(ValueError, 'unclassified v0.1.10'):
                    compare_release(old, new, authority='official', schema=schema)
                for label in backlink_mutations(new, self.expected):
                    with self.subTest(mutation=label), self.assertRaisesRegex(ValueError, 'unclassified v0.1.10'):
                        compare_release(old, new, authority='official', schema=schema, backlinks=self.expected)
                # A correctly placed hyperlink must not bless a different line number.
                name = next(iter(self.expected))
                page = new/name
                raw = page.read_bytes().replace(b'id="L1"', b'id="L999"', 1)
                self.assertNotEqual(raw, page.read_bytes())
                page.write_bytes(raw)
                manifest = new/'api/presentation.json'
                data = json.loads(manifest.read_bytes())
                data['output_sha256'][name] = digest(raw)
                manifest.write_text(sorted_json(data))
                with self.assertRaisesRegex(ValueError, 'unclassified v0.1.10'):
                    compare_release(old, new, authority='official', schema=schema, backlinks=self.expected)