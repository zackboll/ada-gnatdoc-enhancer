#!/usr/bin/env python3
"""Stage real Core sources and pristine GNATdoc for matrix qualification.

A CORE-QUAT-001 checkout has the two 3x3 matrices. A CORE-AFFINE-001 checkout
also has the two 4x4 matrices. Any other fixed-matrix set is rejected.
"""
import argparse
import json
import shutil
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.generic_instances import discover
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.qualification import hashes
from ada_gnatdoc_enhancer.util import digest, require, sorted_json


FLOAT32 = 'opencv.core.float32_matx3x3'
BASE_CONFIG = '''schema_version = 1
project = "CORE-QUAT-001 matrix qualification"

[gnatdoc]
version = "26.0.0"

[sources]
directories = ["public"]
comment_style = "leading"

[navigation]
mode = "packages"
symbol_bookmarks = true
default_package = "OpenCV.Core"

[search]
schema_version = 1
mode = "documentation"

[presentation]
type_links = true
'''


def added_matrices(core):
    """The audited matrices missing from the historical Core record."""
    def present(bits, size):
        return (core/f'src/opencv-core-float{bits}_matx{size}x{size}.ads').is_file()

    four_by_four = [present(32, 4), present(64, 4)]
    require(present(64, 3) and four_by_four[0] == four_by_four[1],
            'unaudited fixed-matrix source set')
    return {f'opencv.core.float{bits}_matx{size}x{size}': dict(
                package=f'OpenCV.Core.Float{bits}_Matx{size}x{size}',
                template='opencv.core.fixed_matrices', element_type=f'Float{bits}_Value',
                element_owner='opencv', dimensions=[size, size])
            for bits, size in ((64, 3), (32, 4), (64, 4)) if present(bits, size)}


def stage(core, pristine, output, schema):
    """Use the reviewed Core vector inventory plus the audited matrices."""
    expected = json.loads((core/'docs/verified-examples/'
                           'public-generic-qualification-core-doc-ver-001.json').read_text())['instances']
    added = added_matrices(core)
    require(FLOAT32 in expected and not set(added) & set(expected) and len(expected) == 25,
            'unexpected historical Core instance inventory')
    expected.update(added)
    output.mkdir(parents=True, exist_ok=False)
    public = output/'public'
    public.mkdir()
    for path in sorted((core/'src').iterdir()):
        if path.suffix in ('.ads', '.adb'):
            shutil.copyfile(path, public/path.name)
    settings = output/'enhancer.toml'
    base = BASE_CONFIG
    if any(item['dimensions'] == [4, 4] for item in added.values()):
        base = base.replace('CORE-QUAT-001', 'CORE-AFFINE-001')
    settings.write_text(base, encoding='utf-8')
    config = load(output, settings.name)
    source = packages(config)
    snapshot(config, pristine)
    discover(source, expected)
    if schema == 2:
        expected[FLOAT32]['mat_conversion'] = 'OpenCV.Core.Float32_Matx3x3_Conversions'
        for key in added:
            expected[key]['mat_conversion'] = None
    record = dict(schema_version=schema, instances=expected, native_sha256=hashes(pristine),
                  source_sha256={p.path.relative_to(output).as_posix(): digest(p.path.read_bytes())
                                 for p in source.values()})
    payload = sorted_json(record).encode()
    (output/'matrix-qualification.json').write_bytes(payload)
    settings.write_text(base + '\n[generic_instances]\n'
                        'qualification = "matrix-qualification.json"\n'
                        f'sha256 = "{digest(payload)}"\nincoming_references = true\n', encoding='utf-8')
    if schema == 2:
        from pin_source_view import pin
        manifest = output/'native-bodies.json'
        pin(output, settings.name, pristine, manifest, schema_version=2)
        with settings.open('a', encoding='utf-8') as stream:
            stream.write('\n[source_view]\nschema_version = 2\n'
                         'mode = "public-specifications-and-bodies"\n'
                         'native_manifest = "native-bodies.json"\n'
                         f'native_manifest_sha256 = "{digest(manifest.read_bytes())}"\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('core', 'pristine', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--schema', type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    stage(args.core.resolve(), args.pristine.resolve(), args.output.resolve(), args.schema)


if __name__ == '__main__':
    main()