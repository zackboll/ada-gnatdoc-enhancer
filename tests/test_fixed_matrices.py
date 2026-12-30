"""Fixed-matrix qualification controls over reduced authentic GNATdoc data."""
from dataclasses import replace
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest import mock

from ada_gnatdoc_enhancer import generic_instances, instance_references
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.generic_instances import ANCHOR, qualification, summaries
from ada_gnatdoc_enhancer.instance_references import resolve, targets
from ada_gnatdoc_enhancer.inventory import _one, direct_callables, normalized, packages
from ada_gnatdoc_enhancer.language import MODES, RESERVED
from ada_gnatdoc_enhancer.native_html import snapshot, verified_types
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.profiles import reconcile
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.syntax import type_positions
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

    def test_consecutive_imports_are_read_only_under_schema_2(self):
        signature = 'function Get (Value : OpenCV.Core.Float64_Matx3x3.Matrix) return Mat;'
        code = ('with Ada.Streams;\nwith OpenCV.Core.Float64_Matx3x3;\n'
                'package OpenCV.Core.Accessor is\n' + signature + '\nend OpenCV.Core.Accessor;')
        path = self.root/'accessor.ads'
        path.write_text(code)
        pkg = _one(path)
        source = dict(self.source, **{pkg.name.lower(): pkg})
        config = self.pinned()
        approved = targets(config, self.source, self.native)
        start, end, name = next(mark for mark in type_positions(signature)
                                if mark[2].endswith('.Matrix'))
        found = resolve(name, signature, start, end, pkg, source, approved)
        self.assertEqual(found.identity, FLOAT64 + '.matrix')
        # Schema-1 records keep the released reading, so their output is unchanged.
        released = {key: replace(value, every_import=False) for key, value in approved.items()}
        self.assertIsNone(resolve(name, signature, start, end, pkg, source, released))
        # Reading every clause must not admit a private or limited import.
        for qualifier in ('private', 'limited'):
            with self.subTest(qualifier=qualifier):
                path.write_text(code.replace('\nwith OpenCV', f'\n{qualifier} with OpenCV'))
                self.assertIsNone(resolve(name, signature, start, end, _one(path), source, approved))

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

FOUR = {f'opencv.core.float{bits}_matx4x4': (f'Float{bits}', page) for bits, page in (
    (32, '17ac93f1037788775a27a956ee962bc45412f22361bdabb45b4792cdc2862414.html'),
    (64, '9097ec144047a9d06fb934f218f1d80943aa3b22f6f8a96897341535d5a1a6f2.html'))}
ALL = (FLOAT32, FLOAT64, *FOUR)
ACCESSOR_PAGE = '08ffc5bd34cbd7744535b9b019d84495fed059d63feb4b999a247c8b22b6b707.html'
# Every instance the four-matrix fixture approves, with its exact native page.
IMPORTABLE = tuple((f'OpenCV.Core.{name}', member, page) for name, member, page in (
    ('UInt8_Vec2', 'Vector', 'e4a53bc2fadb6312c53f37e2e9893de203c9851744fc0cd8deb7a925633364ee.html'),
    ('Float16_Vec3', 'Vector', '7b926e05c9907ee7865b04d8df79efba40eb39bd03c780ab2f84184b31fd7332.html'),
    ('Float32_Vec4', 'Vector', '31ff495bceb4792ef0089f519ebb479eb3009f2be680e34034a07c3a4c65e578.html'),
    ('Float64_Vec2', 'Vector', 'd1b2f5cd1eb1397ab175d6abb28c3d6f429390f2f98f513546532da3810d0607.html'),
    ('Float32_Matx3x3', 'Matrix', 'a611e64021df940a12b402bafba0357f4752c504b859a2cc9eb73cd108b89593.html'),
    ('Float64_Matx3x3', 'Matrix', DOUBLE_PAGE),
    ('Float32_Matx4x4', 'Matrix', FOUR['opencv.core.float32_matx4x4'][1]),
    ('Float64_Matx4x4', 'Matrix', FOUR['opencv.core.float64_matx4x4'][1])))
U8, F16, F32V, F64V, M32, M64, N32, N64 = (package for package, _, _ in IMPORTABLE)
# GNAT-valid context clauses and the positions in IMPORTABLE each one imports.
LAYOUTS = {
    'same line': (f'with {U8}; with {F16}; with {F32V};', (0, 1, 2)),
    'several names': (f'with {U8}, {F16};\nwith {F32V}, {F64V}, {M32};\nwith {M64};', (0, 1, 2, 3, 4, 5)),
    'multiline': (f'with\n  {U8},\n  {F16}\n;\nwith\n{F32V};\nwith {F64V};', (0, 1, 2, 3)),
    'comments': (f'with {U8}; -- with {N64};\n\n--  with {N64};\n\twith {F16};  -- ;\n\n\nwith {F32V};',
                 (0, 1, 2)),
    'use clauses': (f'with {U8}; use {U8};\nwith {F16};\nwith {F32V}; use {F16}, {F32V};\nwith {M64};',
                    (0, 1, 2, 5)),
    'pragmas': (f'pragma Ada_2022;\npragma Warnings (Off, "; with {N64};");\nwith {U8};\n'
                f'pragma Elaborate_All ({U8});\nwith {F16};\nwith {F32V};', (0, 1, 2)),
    'duplicates': (f'with {U8}; with {U8};\nwith {F16};\nwith {U8}, {F16};\nwith {F32V};', (0, 1, 2)),
    'case and CRLF': (f'WITH {U8};\r\nWith {F16};\r\nwith {F32V};', (0, 1, 2)),
    'restricted': (f'with {U8};\nprivate with {N64};\nwith {F16};\nlimited with {N32};\nwith {F32V};\n'
                   f'limited private with {M64};\nwith {F64V};', (0, 1, 2, 3)),
}
# Every instance the four-matrix fixture approves, with its exact native page.
IMPORTABLE = tuple((f'OpenCV.Core.{name}', member, page) for name, member, page in (
    ('UInt8_Vec2', 'Vector', 'e4a53bc2fadb6312c53f37e2e9893de203c9851744fc0cd8deb7a925633364ee.html'),
    ('Float16_Vec3', 'Vector', '7b926e05c9907ee7865b04d8df79efba40eb39bd03c780ab2f84184b31fd7332.html'),
    ('Float32_Vec4', 'Vector', '31ff495bceb4792ef0089f519ebb479eb3009f2be680e34034a07c3a4c65e578.html'),
    ('Float64_Vec2', 'Vector', 'd1b2f5cd1eb1397ab175d6abb28c3d6f429390f2f98f513546532da3810d0607.html'),
    ('Float32_Matx3x3', 'Matrix', 'a611e64021df940a12b402bafba0357f4752c504b859a2cc9eb73cd108b89593.html'),
    ('Float64_Matx3x3', 'Matrix', DOUBLE_PAGE),
    ('Float32_Matx4x4', 'Matrix', FOUR['opencv.core.float32_matx4x4'][1]),
    ('Float64_Matx4x4', 'Matrix', FOUR['opencv.core.float64_matx4x4'][1])))
U8, F16, F32V, F64V, M32, M64, N32, N64 = (package for package, _, _ in IMPORTABLE)
# GNAT-valid context clauses and the positions in IMPORTABLE each one imports.
LAYOUTS = {
    'same line': (f'with {U8}; with {F16}; with {F32V};', (0, 1, 2)),
    'several names': (f'with {U8}, {F16};\nwith {F32V}, {F64V}, {M32};\nwith {M64};', (0, 1, 2, 3, 4, 5)),
    'multiline': (f'with\n  {U8},\n  {F16}\n;\nwith\n{F32V};\nwith {F64V};', (0, 1, 2, 3)),
    'comments': (f'with {U8}; -- with {N64};\n\n--  with {N64};\n\twith {F16};  -- ;\n\n\nwith {F32V};', (0, 1, 2)),
    'use clauses': (f'with {U8}; use {U8};\nwith {F16};\nwith {F32V}; use {F16}, {F32V};\nwith {M64};', (0, 1, 2, 5)),
    'pragmas': (f'pragma Ada_2022;\npragma Warnings (Off, "; with {N64};");\nwith {U8};\n'
                f'pragma Elaborate_All ({U8});\nwith {F16};\nwith {F32V};', (0, 1, 2)),
    'duplicates': (f'with {U8}; with {U8};\nwith {F16};\nwith {U8}, {F16};\nwith {F32V};', (0, 1, 2)),
    'case and CRLF': (f'WITH {U8};\r\nWith {F16};\r\nwith {F32V};', (0, 1, 2)),
    'restricted': (f'with {U8};\nprivate with {N64};\nwith {F16};\nlimited with {N32};\nwith {F32V};\n'
                   f'limited private with {M64};\nwith {F64V};', (0, 1, 2, 3)),
}


class FourFixedMatrices(unittest.TestCase):
    """The two 3x3 and two 4x4 instances qualified together (CORE-AFFINE-001)."""

    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        shutil.copytree(FIXTURES/'generic-core', cls.root, dirs_exist_ok=True)
        cls.pristine = cls.root/'pristine'
        cls.config = replace(load(cls.root, 'enhancer.toml'), instance_references=True,
                             symbol_bookmarks=True, default_package='OpenCV.Core')
        cls.record_file = cls.root/'qualification.json'
        record = json.loads(cls.record_file.read_bytes())
        record['schema_version'] = 2
        record['instances'][FLOAT32]['mat_conversion'] = COPY

        pages = {FLOAT64: ('Float64', DOUBLE_PAGE, 3),
                 **{key: (element, page, 4) for key, (element, page) in FOUR.items()}}
        links = ''
        for key, (element, page, size) in pages.items():
            name = f'OpenCV.Core.{element}_Matx{size}x{size}'
            spec = key.replace('.', '-') + '.ads'
            shutil.copyfile(FIXTURES/'fixed-matrices'/spec, cls.root/'source'/spec)
            shutil.copyfile(FIXTURES/'fixed-matrices'/page, cls.pristine/'api'/page)
            record['source_sha256']['source/' + spec] = digest((cls.root/'source'/spec).read_bytes())
            record['instances'][key] = dict(
                package=name, template='opencv.core.fixed_matrices', element_type=element + '_Value',
                element_owner='opencv', dimensions=[size, size], mat_conversion=None)
            links += f'<li><a href={page} target=document-content>{name}</a>'
        index = cls.pristine/'api/index.html'
        anchor = '>OpenCV.Core.Float32_Matx3x3</a>'
        index.write_text(index.read_text().replace(anchor, anchor + links, 1))
        record['native_sha256'] = hashes(cls.pristine)
        cls.record = record
        cls.source = packages(cls.config)
        cls.native = snapshot(cls.config, cls.pristine)

    def pinned(self, record=None):
        payload = sorted_json(self.record if record is None else record)
        self.record_file.write_text(payload)
        return replace(self.config, generic_instances=dict(self.config.generic_instances,
                                                            sha256=digest(payload.encode())))

    def test_four_distinct_identities_dimensions_and_copy_relationships(self):
        config = self.pinned()
        instances, _ = qualification(config, self.source, self.native)
        rendered, counts = summaries(config, self.source, self.native)
        approved = targets(config, self.source, self.native, rendered)
        self.assertEqual(counts['matrix_summaries'], 4)
        self.assertEqual(counts['generic_conversion_package_links'], 1)
        # Four vector summaries of 4 links, four matrix summaries of 5, one Mat copy.
        self.assertEqual(counts['generic_summary_links'], 37)
        self.assertEqual(len({approved[key + '.matrix'].page for key in ALL}), 4)
        for key in ALL:
            with self.subTest(key=key):
                size = 4 if key in FOUR else 3
                element = 'Float32' if 'float32' in key else 'Float64'
                self.assertEqual(instances[key]['dimensions'], [size, size])
                self.assertEqual(instances[key]['element_type'], element + '_Value')
                summary = approved[key + '.matrix'].summary
                self.assertIn(f'{size} &#215; {size} array of {element}_Value elements', summary)
                self.assertIn('Instance: ' + instances[key]['package'] + '</p>', summary)
                self.assertEqual(COPY in summary, key == FLOAT32)
                self.assertNotIn(key + '.matrix', verified_types(self.native, self.source))

    def test_wrong_metadata_and_omitted_4x4_instances_are_rejected(self):
        for key, (element, _) in FOUR.items():
            other = 'Float64' if element == 'Float32' else 'Float32'
            cases = (
                ('dimensions', [3, 3], 'associations changed'),
                ('dimensions', [4, 3], 'associations changed'),
                ('element_type', other + '_Value', 'associations changed'),
                ('package', f'OpenCV.Core.{other}_Matx4x4', 'associations changed'),
                ('template', 'opencv.core.vectors', 'invalid qualified instance|associations changed'),
                ('mat_conversion', COPY, 'matrix copy relationship'),
                ('mat_conversion', f'OpenCV.Core.{element}_Matx4x4_Conversions', 'matrix copy relationship'),
            )
            for field, value, reason in cases:
                with self.subTest(key=key, field=field, value=value):
                    record = copy.deepcopy(self.record)
                    record['instances'][key][field] = value
                    if value == 'opencv.core.vectors':
                        del record['instances'][key]['mat_conversion']
                    with self.assertRaisesRegex(ValueError, reason):
                        qualification(self.pinned(record), self.source, self.native)
            with self.subTest(key=key, omitted=True):
                record = copy.deepcopy(self.record)
                del record['instances'][key]
                with self.assertRaisesRegex(ValueError, 'additional instances'):
                    qualification(self.pinned(record), self.source, self.native)

    def test_schema_1_cannot_describe_a_4x4_instance(self):
        record = copy.deepcopy(self.record)
        record['schema_version'] = 1
        for item in record['instances'].values():
            item.pop('mat_conversion', None)
        with self.assertRaisesRegex(ValueError, 'unsupported legacy matrix conversion relationship'):
            qualification(self.pinned(record), self.source, self.native)

    def test_publication_is_deterministic_idempotent_and_fails_closed(self):
        config = self.pinned()
        with TemporaryDirectory() as temp:
            def published(name):
                site = Path(temp)/name
                shutil.copytree(self.pristine, site)
                enhance(config, site)
                verify(config, site)
                return site, {p.relative_to(site).as_posix(): p.read_bytes()
                              for p in site.rglob('*') if p.is_file()}

            site, first = published('first')
            self.assertEqual(published('second')[1], first)
            enhance(config, site)
            self.assertEqual({p.relative_to(site).as_posix(): p.read_bytes()
                              for p in site.rglob('*') if p.is_file()}, first)
            # A resealed swap between the two 4x4 precisions is still detected.
            index = site/'api/index.html'
            (key32, (_, page32)), (key64, (_, page64)) = FOUR.items()
            correct = f'href="{page64}#{ANCHOR}" data-instance="{key64}.matrix"'
            original = index.read_text()
            self.assertIn(correct, original)
            index.write_text(original.replace(correct, correct.replace(page64, page32), 1))
            manifest = site/'api/presentation.json'
            payload = json.loads(manifest.read_bytes())
            payload['output_sha256']['api/index.html'] = digest(index.read_bytes())
            manifest.write_text(sorted_json(payload))
            with self.assertRaises(ValueError):
                verify(config, site)


class ConsecutiveImports(unittest.TestCase):
    """Every ordinary WITH clause grants its import, and nothing else does.

    The Accessor source and its unmodified GNATdoc 26 page import all eight
    instances in consecutive clauses.
    """
    pinned = FourFixedMatrices.pinned

    @classmethod
    def setUpClass(cls):
        FourFixedMatrices.setUpClass.__func__(cls)
        spec = 'opencv-core-accessor.ads'
        shutil.copyfile(FIXTURES/'fixed-matrices'/spec, cls.root/'source'/spec)
        shutil.copyfile(FIXTURES/'fixed-matrices'/ACCESSOR_PAGE, cls.pristine/'api'/ACCESSOR_PAGE)
        index = cls.pristine/'api/index.html'
        anchor = '>OpenCV.Core.Float32_Matx3x3</a>'
        index.write_text(index.read_text().replace(
            anchor, anchor + f'<li><a href={ACCESSOR_PAGE} target=document-content>OpenCV.Core.Accessor</a>', 1))
        cls.record['source_sha256']['source/' + spec] = digest((cls.root/'source'/spec).read_bytes())
        cls.record['native_sha256'] = hashes(cls.pristine)
        cls.source = packages(cls.config)
        cls.native = snapshot(cls.config, cls.pristine)

    def approved(self):
        config = self.pinned()
        return targets(config, self.source, self.native)

    def links(self, context, approved=None, resolver=resolve):
        """What a package with this context links, keyed by the package it names."""
        approved = self.approved() if approved is None else approved
        signatures = [f'procedure Use_{index} (Value : {package}.{member});'
                      for index, (package, member, _) in enumerate(IMPORTABLE)]
        path = self.root/'probe.ads'
        path.write_text(context + '\npackage OpenCV.Core.Probe is\n' + '\n'.join(signatures) +
                        '\nend OpenCV.Core.Probe;\n')
        pkg = _one(path)
        source = dict(self.source, **{pkg.name.lower(): pkg})
        found = {}
        for signature, (package, _, _) in zip(signatures, IMPORTABLE):
            (start, end, name), = [mark for mark in type_positions(signature) if '.' in mark[2]]
            target = resolver(name, signature, start, end, pkg, source, approved)
            if target is not None:
                found[package] = (target.identity, target.href)
        return found

    def expected(self, *positions):
        return {package: (f'{package}.{member}'.lower(), page + '#' + ANCHOR)
                for package, member, page in (IMPORTABLE[position] for position in positions)}

    def test_every_count_and_position_of_consecutive_clauses(self):
        approved = self.approved()
        self.assertEqual(sorted(approved), sorted(f'{p}.{m}'.lower() for p, m, _ in IMPORTABLE))
        self.assertTrue(all(target.every_import for target in approved.values()))
        for count in range(1, len(IMPORTABLE) + 1):
            for order in (range(count), range(count - 1, -1, -1)):
                with self.subTest(count=count, first=order[0]):
                    context = ''.join(f'with {IMPORTABLE[i][0]};\n' for i in order)
                    # Exactly the imported types; every other one stays unresolved.
                    self.assertEqual(self.links(context, approved), self.expected(*order))

    def test_clause_layouts_link_exactly_the_ordinary_imports(self):
        approved = self.approved()
        for label, (context, positions) in LAYOUTS.items():
            with self.subTest(label):
                self.assertEqual(self.links(context, approved), self.expected(*positions))

    def test_lookalike_foreign_and_unterminated_clauses_grant_nothing(self):
        approved = self.approved()
        for label, context in (
                ('parent only', 'with OpenCV.Core;'),
                ('wrong owner', f'with Ada.Streams;\nwith Other.{M64.rsplit(".", 1)[1]};'),
                ('longer name', f'with Ada.Streams;\nwith {M64}.Extra;'),
                ('sibling name', f'with Ada.Streams;\nwith {M64}_Conversions;'),
                ('comment', f'with Ada.Streams; -- with {M64};\n--  ; with {M64};'),
                ('literal', f'with Ada.Streams;\npragma Warnings (Off, "; with {M64};");'),
                ('use only', f'with Ada.Streams;\nuse {M64};'),
                ('restricted only', f'private with {U8}; limited with {F16}; limited private with {M64};'),
                ('unterminated', f'with {M64}\nwith {M32};')):
            with self.subTest(label):
                self.assertEqual(self.links(context, approved), {})

    def test_other_records_keep_the_released_reading(self):
        released = {key: replace(value, every_import=False) for key, value in self.approved().items()}
        context = ''.join(f'with {package};\n' for package, _, _ in IMPORTABLE)
        self.assertEqual(self.links(context, released), self.expected(0, 2, 4, 6))

    def mutant(self, old, new):
        """The reference module with exactly one reviewed expression damaged."""
        code = Path(instance_references.__file__).read_text()
        self.assertEqual(code.count(old), 1, old)
        module = ModuleType('ada_gnatdoc_enhancer.instance_references_mutant')
        module.__package__ = 'ada_gnatdoc_enhancer'
        with mock.patch.dict(sys.modules, {module.__name__: module}):
            exec(compile(code.replace(old, new), module.__name__, 'exec'), module.__dict__)
        return module.resolve, module.targets(self.pinned(), self.source, self.native)

    def test_damaged_readers_are_detected_for_their_own_reason(self):
        context, positions = LAYOUTS['restricted']
        every = ''.join(f'with {package};\n' for package, _, _ in IMPORTABLE)
        with self.subTest('alternate clauses skipped again'):
            resolver, approved = self.mutant("r'(?:^|(?<=;))' if every_import", "r'(?:^|;)' if every_import")
            self.assertEqual(self.links(every, approved, resolver), self.expected(0, 2, 4, 6))
        with self.subTest('package ownership ignored'):
            resolver, approved = self.mutant('return approved.get(token) if owner in imports else None',
                                             'return approved.get(token)')
            self.assertEqual(self.links('with Ada.Streams;', approved, resolver), self.expected(*range(8)))
        with self.subTest('restricted imports admitted'):
            resolver, approved = self.mutant(r"boundary + r'\s*with",
                                             r"boundary + r'\s*(?:(?:private|limited)\s+)*with")
            self.assertEqual(self.links(context, approved, resolver), self.expected(0, 1, 2, 3, 5, 6, 7))
        with self.subTest('wrong destination'):
            resolver, approved = self.mutant('InstanceReference(identity, key, page.path.name,',
                                             "InstanceReference(identity, key, 'index.html',")
            self.assertEqual(self.links(context, approved, resolver),
                             {name: (identity, 'index.html#' + ANCHOR)
                              for name, (identity, _) in self.expected(*positions).items()})

    @unittest.skipUnless(shutil.which('gnatmake'), 'optional GNAT compiler not installed')
    def test_gnat_accepts_every_linked_layout(self):
        for label, (context, positions) in LAYOUTS.items():
            with self.subTest(label), TemporaryDirectory() as temp:
                units = {'OpenCV': '', 'OpenCV.Core': '',
                         **{package: f'   type {member} is null record;\n' for package, member, _ in IMPORTABLE}}
                units = {name: f'package {name} is\n   pragma Pure;\n{body}end {name};\n'
                         for name, body in units.items()}
                uses = ''.join(f'   procedure Use_{i} (Value : {IMPORTABLE[i][0]}.{IMPORTABLE[i][1]});\n'
                               for i in positions)
                units['OpenCV.Core.Probe'] = f'{context}\npackage OpenCV.Core.Probe is\n{uses}end OpenCV.Core.Probe;\n'
                for name, text in units.items():
                    (Path(temp)/(name.lower().replace('.', '-') + '.ads')).write_text(text)
                run = subprocess.run(['gnatmake', '-q', '-c', '-gnatc', '-gnat2022', 'opencv-core-probe.ads'],
                                     cwd=temp, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)

    def published(self, temp):
        config = self.pinned()
        site = Path(temp)/'site'
        shutil.copytree(self.pristine, site)
        enhance(config, site)
        verify(config, site)
        return config, site

    def test_authentic_page_links_each_consecutive_import_exactly_once(self):
        native = (self.pristine/'api'/ACCESSOR_PAGE).read_text()
        anchors = re.findall(r'<h4 id=([0-9a-f]+)>', native)
        self.assertEqual(len(set(anchors)), len(IMPORTABLE))
        with TemporaryDirectory() as temp:
            _, site = self.published(temp)
            page = (site/'api'/ACCESSOR_PAGE).read_text()
            self.assertEqual(re.findall(r'<h4 id="?([0-9a-f]+)"?>', page), anchors)
            declarations = dict(re.findall(r'<h4 id="?[0-9a-f]+"?>Use_(\w+)</h4><pre[^>]*>(.*?)</pre>', page, re.S))
            self.assertEqual(len(declarations), len(IMPORTABLE))
            for package, member, destination in IMPORTABLE:
                with self.subTest(package=package):
                    found = re.findall(r'<a class="type-reference" href="([^"]+)" data-type="([^"]+)">',
                                       declarations[package.rsplit('.', 1)[1]])
                    self.assertEqual(found, [(destination + '#' + ANCHOR, f'{package}.{member}'.lower())])

    def test_resealed_duplicate_fabricated_swapped_or_dropped_links_are_rejected(self):
        with TemporaryDirectory() as temp:
            config, site = self.published(temp)
            page, manifest = site/'api'/ACCESSOR_PAGE, site/'api/presentation.json'
            original, sealed = page.read_text(), manifest.read_bytes()
            single = IMPORTABLE[4][2] + '#' + ANCHOR
            double = DOUBLE_PAGE + '#' + ANCHOR
            link = re.search('<a class="type-reference" href="' + re.escape(single) + '"[^>]*>.*?</a>', original)[0]
            for case, damaged in (
                    ('duplicate', original.replace(link, link + link, 1)),
                    ('fabricated', original.replace('procedure', link, 1)),
                    ('swapped precision', original.replace(link, link.replace(single, double), 1)),
                    ('dropped', original.replace(link, re.sub(r'<[^>]+>', '', link), 1))):
                with self.subTest(case):
                    self.assertNotEqual(damaged, original)
                    page.write_text(damaged)
                    payload = json.loads(sealed)
                    payload['output_sha256']['api/' + ACCESSOR_PAGE] = digest(page.read_bytes())
                    manifest.write_text(sorted_json(payload))
                    with self.assertRaisesRegex(ValueError, 'enhanced output does not match source/manifest'):
                        verify(config, site)
            page.write_text(original)
            manifest.write_bytes(sealed)
            verify(config, site)
