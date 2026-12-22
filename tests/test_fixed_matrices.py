"""Fixed-matrix qualification controls over reduced authentic GNATdoc data."""
from dataclasses import replace
import copy
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.generic_instances import ANCHOR, qualification, summaries
from ada_gnatdoc_enhancer.instance_references import targets
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.native_html import snapshot, verified_types
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, sorted_json


FIXTURES = Path(__file__).parent/'real-fixtures'
FLOAT32 = 'opencv.core.float32_matx3x3'
FLOAT64 = 'opencv.core.float64_matx3x3'
COPY = 'OpenCV.Core.Float32_Matx3x3_Conversions'
DOUBLE_PAGE = '19cbadd0c376e6ae4ee9e2140b8b5d9762c7e526e65434c6a9dca4aae1131291.html'


class FixedMatrices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        shutil.copytree(FIXTURES/'generic-core', cls.root, dirs_exist_ok=True)
        cls.pristine = cls.root/'pristine'
        cls.settings = cls.root/'enhancer.toml'
        cls.config = replace(load(cls.root, cls.settings.name), instance_references=True,
                             symbol_bookmarks=True, default_package='OpenCV.Core')
        cls.legacy = cls.root/'legacy'
        shutil.copytree(cls.pristine, cls.legacy)
        enhance(cls.config, cls.legacy)
        cls.record_file = cls.root/'qualification.json'
        cls.record = json.loads(cls.record_file.read_bytes())

        extra = FIXTURES/'fixed-matrices'
        shutil.copyfile(extra/'opencv-core-float64_matx3x3.ads',
                        cls.root/'source/opencv-core-float64_matx3x3.ads')
        shutil.copyfile(extra/DOUBLE_PAGE, cls.pristine/'api'/DOUBLE_PAGE)
        index = cls.pristine/'api/index.html'
        index.write_text(index.read_text().replace('>OpenCV.Core.Float32_Matx3x3</a>',
            '>OpenCV.Core.Float32_Matx3x3</a><li><a href=' + DOUBLE_PAGE +
            ' target=document-content>OpenCV.Core.Float64_Matx3x3</a>', 1))
        cls.source = packages(cls.config)
        cls.native = snapshot(cls.config, cls.pristine)
        cls.record['schema_version'] = 2
        cls.record['source_sha256']['source/opencv-core-float64_matx3x3.ads'] = digest(
            (extra/'opencv-core-float64_matx3x3.ads').read_bytes())
        cls.record['native_sha256'] = hashes(cls.pristine)
        cls.record['instances'][FLOAT32]['mat_conversion'] = COPY
        cls.record['instances'][FLOAT64] = dict(package='OpenCV.Core.Float64_Matx3x3',
            template='opencv.core.fixed_matrices', element_type='Float64_Value',
            element_owner='opencv', dimensions=[3, 3], mat_conversion=None)

    def pinned(self, record=None, raw=None):
        payload = raw if raw is not None else sorted_json(self.record if record is None else record)
        self.record_file.write_text(payload)
        return replace(self.config, generic_instances=dict(self.config.generic_instances,
                                                            sha256=digest(payload.encode())))

    def test_distinct_summaries_and_unchanged_copy_behavior(self):
        config = self.pinned()
        rendered, counts = summaries(config, self.source, self.native)
        approved = targets(config, self.source, self.native, rendered)
        self.assertEqual(counts['matrix_summaries'], 2)
        self.assertEqual(counts['generic_conversion_package_links'], 1)
        self.assertEqual(counts['generic_summary_links'], 27)
        self.assertNotIn(COPY, approved[FLOAT64+'.matrix'].summary)
        self.assertEqual(approved[FLOAT64+'.matrix'].href, DOUBLE_PAGE+'#'+ANCHOR)
        old_page = approved[FLOAT32+'.matrix'].page
        self.assertNotEqual(old_page, DOUBLE_PAGE)
        self.assertIn(approved[FLOAT32+'.matrix'].summary, (self.legacy/'api'/old_page).read_text())
        self.assertNotIn(FLOAT64+'.matrix', verified_types(self.native, self.source))

    def test_invalid_re_pinned_matrix_records(self):
        cases = (
            ('wrong rows', FLOAT64, 'dimensions', [2, 3], 'associations changed'),
            ('wrong columns', FLOAT64, 'dimensions', [3, 4], 'associations changed'),
            ('Boolean dimension', FLOAT64, 'dimensions', [True, 3], 'invalid qualified instance'),
            ('wrong type', FLOAT64, 'element_type', 'Float32_Value', 'associations changed'),
            ('wrong owner', FLOAT64, 'element_owner', 'opencv.core', 'associations changed'),
            ('duplicate name', FLOAT64, 'package', 'OpenCV.Core.Float32_Matx3x3', 'associations changed'),
            ('misattributed copy', FLOAT64, 'mat_conversion', COPY, 'matrix copy relationship'),
            ('omitted real copy', FLOAT32, 'mat_conversion', None, 'matrix copy relationship'),
            ('existing wrong page', FLOAT32, 'mat_conversion', 'OpenCV.Core', 'matrix copy relationship'),
        )
        for label, key, field, value, reason in cases:
            with self.subTest(label=label):
                record = copy.deepcopy(self.record)
                record['instances'][key][field] = value
                with self.assertRaisesRegex(ValueError, reason):
                    qualification(self.pinned(record), self.source, self.native)

    def test_unqualified_and_duplicate_instance_keys(self):
        record = copy.deepcopy(self.record)
        del record['instances'][FLOAT64]
        with self.assertRaisesRegex(ValueError, 'additional instances'):
            qualification(self.pinned(record), self.source, self.native)
        raw = sorted_json(self.record).replace(f'"{FLOAT64}": {{',
                                               f'"{FLOAT64}": {{}}, "{FLOAT64}": {{', 1)
        with self.assertRaisesRegex(ValueError, 'duplicate generic qualification key'):
            qualification(self.pinned(raw=raw), self.source, self.native)

    def test_verify_rejects_swapped_destination_even_with_resealed_output(self):
        config = self.pinned()
        with TemporaryDirectory() as temp:
            site = Path(temp)/'site'
            shutil.copytree(self.pristine, site)
            enhance(config, site)
            verify(config, site)
            index = site/'api/index.html'
            original = index.read_text()
            correct = f'href="{DOUBLE_PAGE}#{ANCHOR}" data-instance="{FLOAT64}.matrix"'
            self.assertIn(correct, original)
            swapped = correct.replace(DOUBLE_PAGE, self.native.pages[FLOAT32].path.name)
            index.write_text(original.replace(correct, swapped, 1))
            manifest = site/'api/presentation.json'
            payload = json.loads(manifest.read_bytes())
            payload['output_sha256']['api/index.html'] = digest(index.read_bytes())
            manifest.write_text(sorted_json(payload))
            with self.assertRaises(ValueError):
                verify(config, site)