#!/usr/bin/env python3
"""Draft a reviewed schema-2 correspondence pin from authentic GNAT ALI files."""
import argparse
from pathlib import Path

from body_package_compiler import CrossReferences
from ada_gnatdoc_enhancer.body_destinations import reconcile
from ada_gnatdoc_enhancer.body_sources import body_evidence, inventory
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.destinations import source_destinations
from ada_gnatdoc_enhancer.generic_bodies import candidates, matching_profile, point
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.source_view import check_native, native_evidence
from ada_gnatdoc_enhancer.util import digest, require, sorted_json


def draft(config, pristine, objects):
    source = packages(config)
    native = snapshot(config, pristine)
    pin = native_evidence(config.root, config.source_view)
    check_native(native, pin)
    specs, bodies, units = inventory(config, source, generic_bodies=True)
    require(specs == pin['sources'] and body_evidence(source, bodies) == pin['bodies'],
            'compiler evidence inputs are not authorized by the reviewed source-view pin')
    result, omitted, readers = {}, [], {}
    historical = {}
    for owner, destinations in source_destinations(config, native, source).items():
        if owner in bodies and units[owner] is not None and not units[owner].generic:
            historical.update(reconcile(source[owner], destinations, units[owner], bodies[owner].unit, units))
    for owner, decl, section, header, spec, impl, body in candidates(source, native, units, bodies):
        if historical.get(section.anchor, (None, None))[0] is not None:
            continue
        pkg = source[owner]
        source_file = pkg.path.name
        obj = objects/(pkg.path.stem+'.ali')
        body_file = Path(body.name).name
        if not obj.is_file():
            omitted.append((owner, decl.name, decl.source_line, 'no-compiler-artifact'))
            continue
        if obj not in readers:
            readers[obj] = CrossReferences(obj, {source_file: pkg.path, body_file: config.root/body.name},
                                           quoted_names=True)
        reader = readers[obj]
        start = (source_file, *point(pkg.source, spec, header, pkg.reserved))
        entity = reader.entities.get(start)
        if entity is None or entity.name != header.name or entity.kind != {'procedure': 'U', 'function': 'V'}[header.kind]:
            omitted.append((owner, decl.name, decl.source_line, 'no-compiler-declaration'))
            continue
        ends = [ref for ref, role, instance in entity.refs if role == 'b' and instance is None]
        if len(ends) != 1 or ends[0][0] != body_file:
            omitted.append((owner, decl.name, decl.source_line, 'no-authorized-compiler-completion'))
            continue
        body_text = body.raw.decode()
        matches = [h for h in impl.headers if h.name == header.name and h.kind == header.kind
                   and h.form in ('body', 'expression') and matching_profile(header, h, impl)]
        if len(matches) != 1 or point(body_text, impl, matches[0], pkg.reserved) != ends[0][1:]:
            omitted.append((owner, decl.name, decl.source_line, 'unsupported-or-nonconformant-compiler-completion'))
            continue
        def token_at(pos):
            return (pos[0], pos[1], pos[2]-1) if header.name.startswith('"') else pos
        reader.check_token(token_at(start), header.name)
        reader.check_token(token_at(ends[0]), header.name)
        require(section.anchor not in result, 'duplicate compiler declaration anchor')
        result[section.anchor] = dict(owner=owner, spec=start[1:], body=ends[0][1:])
    require(result, 'no qualified generic operation correspondences')
    return dict(schema_version=1, native_manifest_sha256=config.source_view['native_manifest_sha256'],
                operations=result), omitted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'pristine', 'objects', 'output', 'omissions'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--config', default='enhancer.toml')
    args = parser.parse_args()
    config = load(args.root, args.config)
    pin, omissions = draft(config, args.pristine, args.objects)
    payload = sorted_json(pin).encode()
    with args.output.open('xb') as stream:
        stream.write(payload)
    with args.omissions.open('x') as stream:
        stream.write(sorted_json(omissions))
    print('[source_view.generic_implementations]')
    print(f'manifest = "{args.output.relative_to(config.root).as_posix()}"')
    print(f'sha256 = "{digest(payload)}"')
    print(f'# {len(pin["operations"])} verified mappings; {len(omissions)} classified omissions')


if __name__ == '__main__':
    main()