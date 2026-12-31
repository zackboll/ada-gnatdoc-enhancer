"""Additive release contracts; installed archive auditing is a separate gate."""
from dataclasses import replace
import json
from pathlib import Path
import tomllib
import unittest

from ada_gnatdoc_enhancer import __version__
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from _helper import Fixture


class ReleaseContracts(unittest.TestCase):
    def test_source_metadata_version_license_and_python(self):
        root = Path(__file__).resolve().parents[1]
        metadata = tomllib.loads((root/'pyproject.toml').read_text())['project']
        self.assertEqual(metadata['version'], __version__)
        self.assertEqual(__version__, '0.1.12')
        self.assertEqual(metadata['license'], 'Apache-2.0')
        self.assertEqual(metadata['license-files'], ['LICENSE'])
        self.assertEqual(metadata['requires-python'], '>=3.11')
        self.assertEqual(metadata['dependencies'], [])
        self.assertEqual(metadata['optional-dependencies']['guides'],
                         ['markdown-it-py==3.0.0', 'mdurl==0.1.2'])

    def test_presentation_manifest_is_release_version_bound(self):
        fx = Fixture(); self.addCleanup(fx.cleanup)
        enhance(fx.config, fx.site)
        manifest = fx.site/'api/presentation.json'
        data = json.loads(manifest.read_text())
        self.assertEqual(data['enhancer_version'], '0.1.12')
        data['enhancer_version'] = '0.1.0'
        manifest.write_text(json.dumps(data))
        before = hashes(fx.site)
        with self.assertRaises(EnhancementError):verify(fx.config, fx.site)
        self.assertEqual(before, hashes(fx.site))

    def test_previous_release_manifest_is_rejected_without_mutation(self):
        fx = Fixture(); self.addCleanup(fx.cleanup)
        enhance(fx.config, fx.site)
        manifest = fx.site/'api/presentation.json'
        data = json.loads(manifest.read_text())
        for version in ('0.1.3', '0.1.4', '0.1.5', '0.1.6', '0.1.7', '0.1.8', '0.1.9', '0.1.10', '0.1.11', '0.1.1'):
            with self.subTest(version=version):
                data['enhancer_version'] = version
                manifest.write_text(json.dumps(data))
                before = hashes(fx.site)
                with self.assertRaises(EnhancementError):verify(fx.config, fx.site)
                self.assertEqual(before, hashes(fx.site))

    def test_default_and_symbol_only_router_byte_contracts(self):
        # GNATDOC-019 changes the default runtime, not the released artifacts or
        # the independently qualified symbol router.
        for symbols, expected in [(False, 'e32e0a9fcbccffbe94268ff933905e5616a52d4d89969c52e7d539acdb102522'),
                                  (True, '233cf43211a711d0d64dfba2815bc2d9cc887720faed0ca38f464bc6d29e145f')]:
            with self.subTest(symbols=symbols):
                fx = Fixture(); self.addCleanup(fx.cleanup)
                config = replace(fx.config, symbol_bookmarks=symbols,
                                 default_package='OpenCV.Core' if symbols else '')
                enhance(config, fx.site)
                self.assertEqual(hashes(fx.site)['api/gnatdoc-navigation.js'], expected)