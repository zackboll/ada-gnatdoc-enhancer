"""Fixed-matrix qualification controls over reduced authentic GNATdoc data."""
from dataclasses import replace
import copy
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from ada_gnatdoc_enhancer import generic_instances
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.generic_instances import ANCHOR, qualification, summaries
from ada_gnatdoc_enhancer.instance_references import targets
from ada_gnatdoc_enhancer.inventory import direct_callables, normalized, packages
from ada_gnatdoc_enhancer.language import MODES, RESERVED
from ada_gnatdoc_enhancer.native_html import snapshot, verified_types
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.profiles import reconcile
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, sorted_json


FIXTURES = Path(__file__).parent/'real-fixtures'
FLOAT32 = 'opencv.core.float32_matx3x3'
FLOAT64 = 'opencv.core.float64_matx3x3'
COPY = 'OpenCV.Core.Float32_Matx3x3_Conversions'
SIGNATURES = ('function To_Mat (Value : OpenCV.Core.Float32_Matx3x3.Matrix) return Mat;',
              'function To_Matx3x3 (Image : Mat) return OpenCV.Core.Float32_Matx3x3.Matrix;')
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

    def float32_item(self):
        return dict(package='OpenCV.Core.Float32_Matx3x3', element_type='Float32_Value',
                    dimensions=[3, 3], mat_conversion=COPY)

    def competing(self, declarations, reserved=RESERVED):
        """The source inventory with one more package declaring `declarations`."""
        original = self.source[COPY.lower()]
        other = replace(original, name='OpenCV.Core.Other_Conversions', reserved=reserved,
                        declarations=declarations)
        return dict(self.source, **{other.name.lower(): other})

    def test_copy_comparisons_use_the_reserved_words_of_the_declaring_file(self):
        # A marker word per file changes no reading, but tells the lists apart.
        source = {key: replace(pkg, reserved=RESERVED | {f'marker_{number}'})
                  for number, (key, pkg) in enumerate(sorted(self.source.items()))}
        copy_package = source[COPY.lower()]
        other = replace(copy_package, name='OpenCV.Core.Other', reserved=RESERVED | {'marker_other'},
                        declarations=[replace(copy_package.declarations[0],
                                              signature='function To_Mat (Value : Integer) return Mat;')])
        source[other.name.lower()] = other
        with mock.patch.object(generic_instances, 'normalized', wraps=normalized) as spelled:
            generic_instances.matrix_conversion(self.float32_item(), source, self.native)
        calls = [call.args for call in spelled.call_args_list]
        self.assertTrue(all(len(args) == 2 for args in calls))
        for pkg in (copy_package, other):
            for text in (pkg.declarations[0].signature, *SIGNATURES):
                with self.subTest(package=pkg.name, text=text):
                    self.assertIn((text, pkg.reserved), calls)
        self.assertIn((copy_package.source, copy_package.reserved), calls)
        foreign = [args for args in calls if args[0] == copy_package.source and args[1] != copy_package.reserved]
        self.assertEqual(foreign, [])

    def test_copy_profiles_state_the_declaring_package(self):
        pkg = self.source[COPY.lower()]
        with mock.patch.object(generic_instances, 'reconcile', wraps=reconcile) as compared:
            generic_instances.matrix_conversion(self.float32_item(), self.source, self.native)
        self.assertTrue(compared.call_args_list)
        self.assertEqual(len(direct_callables(pkg)), 2)
        for call in compared.call_args_list:
            self.assertEqual(call.args[2:], (direct_callables(pkg), pkg.reserved, COPY))

    def test_renamings_of_another_package_are_not_copy_declarations(self):
        # The declaring-package context must not admit a cross-package renaming.
        pkg = self.source[COPY.lower()]
        renamed = replace(pkg, source=pkg.source.replace(
            'return Mat;', 'return Mat renames OpenCV.Core.Other.To_Mat;', 1))
        self.assertNotEqual(renamed.source, pkg.source)
        with self.assertRaisesRegex(ValueError, 'unverified matrix conversion declarations'):
            generic_instances.matrix_conversion(
                self.float32_item(), dict(self.source, **{COPY.lower(): renamed}), self.native)

    def test_a_second_declaring_package_is_ambiguous_in_every_language_mode(self):
        declarations = self.source[COPY.lower()].declarations
        for mode, reserved in (('default', RESERVED), *MODES.items()):
            source = self.competing(declarations, reserved)
            for name in (COPY, 'OpenCV.Core.Other_Conversions', None):
                with self.subTest(mode=mode, recorded=name), \
                        self.assertRaisesRegex(ValueError, 'ambiguous matrix copy relationship'):
                    generic_instances.matrix_conversion(
                        dict(self.float32_item(), mat_conversion=name), source, self.native)

    def test_every_language_mode_renders_the_same_summaries(self):
        config = self.pinned()
        expected = summaries(config, self.source, self.native)
        for mode in MODES:
            with self.subTest(mode=mode):
                configured = replace(config, language_mode=mode)
                source = packages(configured)
                self.assertEqual(source[COPY.lower()].reserved, MODES[mode])
                self.assertEqual(summaries(configured, source, snapshot(configured, self.pristine)), expected)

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