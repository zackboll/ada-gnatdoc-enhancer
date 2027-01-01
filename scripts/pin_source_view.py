#!/usr/bin/env python3
"""Record reviewed pristine GNATdoc/source identity before opt-in publication.

The result is input evidence, not a published manifest. Keep it under source
control and independently review it with the exact GNATdoc acquisition.
"""
import argparse
from dataclasses import replace
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.source_view import native_evidence, native_fingerprints, owned
from ada_gnatdoc_enhancer.util import digest, require, site_root, sorted_json


def pin(root, config_path, site, output, schema_version=1, *, generic_bodies=False):
    config = load(root, config_path)
    site = site_root(site)
    require(not (site/'api/presentation.json').exists(), 'native evidence requires pristine GNATdoc input')
    require(schema_version in (1, 2), 'unsupported source evidence schema')
    require(not generic_bodies or schema_version == 2, 'generic bodies require schema 2')
    if schema_version == 2:
        require(not config.source_view, 'pin with a configuration without [source_view]')
        from ada_gnatdoc_enhancer.body_sources import MODE, body_evidence, inventory, path_name
        require(all(not p.is_symlink() for p in (root.absolute(), *root.absolute().parents)),
                'symlink source-view root')
        require(output.absolute().is_relative_to(config.root) and not output.resolve().is_relative_to(site),
                'schema-2 evidence must be source-owned and outside the publication')
        path_name(config.root, output.absolute().relative_to(config.root).as_posix())
        require(all(not p.is_symlink() for p in output.absolute().parents), 'symlink evidence output path')
        config = replace(config, source_view={'schema_version': 2})
    native = snapshot(config, site)
    values = native_fingerprints(native)
    source = packages(config)
    data = dict(schema_version=schema_version, files=values)
    if schema_version == 2:
        from ada_gnatdoc_enhancer.metadata import check_native_input
        for name, text in [('api/index.html', native.index), *[
                ('api/' + p.path.name, p.original) for p in native.pages.values()]]:
            check_native_input(text, name)
        require(set(values) == {p.relative_to(site).as_posix() for p in (site/'api').rglob('*')
                               if p.is_file()}, 'unexpected pristine native API inventory')
        specs, bodies, _ = inventory(config, source, generic_bodies=generic_bodies)
        data.update(mode=MODE, sources=specs, bodies=body_evidence(source, bodies))
    else:
        data['sources'] = {p.path.relative_to(config.root).as_posix(): digest(owned(
            config.root, p.path.relative_to(config.root).as_posix()).read_bytes())
            for p in source.values()}
    raw = sorted_json(data).encode()
    with output.open('xb') as stream: stream.write(raw)
    print('native_manifest_sha256 = "' + digest(raw) + '"')


def pin_supplemental(root, config_path, native_manifest, native_sha256, output, private_specs):
    """Draft an explicit dependency pin for review, never infer authorization."""
    from ada_gnatdoc_enhancer.body_inventory import parse_private_library
    from ada_gnatdoc_enhancer.body_sources import MODE, path_name
    from ada_gnatdoc_enhancer.language import reserved_words

    config = load(root, config_path)
    require(all(not p.is_symlink() for p in (root.absolute(), *root.absolute().parents)),
            'symlink source-view root')
    options = dict(schema_version=2, mode=MODE, native_manifest=native_manifest, native_manifest_sha256=native_sha256)
    native_evidence(config.root, options)
    require(output.absolute().is_relative_to(config.root), 'supplemental evidence must be source-owned')
    name = output.absolute().relative_to(config.root).as_posix()
    path_name(config.root, name)
    require(all(not p.is_symlink() for p in output.absolute().parents), 'symlink evidence output path')
    directories = [path_name(config.root, d) for d in config.sources]
    children, names, units = {}, set(), set()
    require(private_specs, 'select at least one private child')
    for name in private_specs:
        path = path_name(config.root, name)
        require(path.suffix == '.ads' and name.casefold() not in names and
                sum(path.is_relative_to(d) for d in directories) == 1, 'invalid supplemental private-child path')
        raw = owned(config.root, name).read_bytes()
        text = raw.decode('utf-8')
        unit = parse_private_library(text, reserved_words(text, config.language_mode, name))
        require(unit is not None and '.' in unit.name and unit.name not in units,
                'invalid or duplicate supplemental private child: ' + name)
        children[name] = dict(package=unit.name, sha256=digest(raw))
        names.add(name.casefold()); units.add(unit.name)
    raw = sorted_json(dict(schema_version=1, native_manifest_sha256=native_sha256, private_children=children)).encode()
    with output.open('xb') as stream: stream.write(raw)
    return dict(manifest=output.absolute().relative_to(config.root).as_posix(), sha256=digest(raw))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-root', type=Path, required=True)
    p.add_argument('--config', required=True)
    p.add_argument('--site', type=Path)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--schema-version', type=int, choices=(1, 2), default=1)
    p.add_argument('--native-manifest')
    p.add_argument('--native-manifest-sha256')
    p.add_argument('--private-spec', action='append')
    p.add_argument('--generic-bodies', action='store_true')
    a = p.parse_args()
    if a.private_spec:
        if a.site or a.generic_bodies or a.schema_version != 2 or not a.native_manifest or not a.native_manifest_sha256:
            p.error('supplemental pinning requires schema 2 and an existing native manifest and SHA-256, not --site')
        evidence = pin_supplemental(a.source_root, a.config, a.native_manifest, a.native_manifest_sha256,
                                    a.output, a.private_spec)
        print('[source_view.supplemental_evidence]')
        for key, value in evidence.items():
            print(f'{key} = "{value}"')
    else:
        if not a.site or a.native_manifest or a.native_manifest_sha256:
            p.error('native pinning requires --site, without an existing native pin')
        pin(a.source_root, a.config, a.site, a.output, a.schema_version, generic_bodies=a.generic_bodies)