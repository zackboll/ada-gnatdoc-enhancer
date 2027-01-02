#!/usr/bin/env python3
"""Stage a candidate from retained inputs and audit its generic/member destinations."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.qualification import identities, preserve_native
from ada_gnatdoc_enhancer.util import digest, require, sorted_json
from inventory_generic_capabilities import inventory
from pin_generic_implementations import draft
from pin_source_view import pin
from qualify_release_0110_0111 import tree


def prepare(original, corpus, work):
    root = work/'input'
    shutil.copytree(original, root)
    path = root/'enhancer.toml'
    config = path.read_text().partition('[source_view]')[0]
    path.write_text(config)
    native = root/'native-generic.json'
    pin(root, path.name, corpus/'pristine', native, 2, generic_bodies=True)
    config += ('[source_view]\nschema_version = 2\nmode = "public-specifications-and-bodies"\n'
               f'native_manifest = "{native.name}"\nnative_manifest_sha256 = "{digest(native.read_bytes())}"\n')
    path.write_text(config)
    data, omitted = draft(load(root, path.name), corpus/'pristine', corpus/'core/lib')
    print('compiler mappings', dict(Counter(r['owner'] for r in data['operations'].values())), flush=True)
    (work/'compiler-omissions.json').write_text(sorted_json(omitted))
    path_ = root/'implementations.json'
    raw = sorted_json(data).encode()
    path_.write_bytes(raw)
    path.write_text(config + f'\n[source_view.generic_implementations]\nmanifest = "{path_.name}"\nsha256 = "{digest(raw)}"\n')
    return root, data


def qualify(original, baseline, corpus, work, *, reconstruct):
    work.mkdir(parents=True)
    root, pin = prepare(original, corpus, work)
    config = load(root, 'enhancer.toml')
    site = work/'site'
    shutil.copytree(corpus/'pristine', site)
    enhance(config, site)
    verify(config, site)
    native = preserve_native(identities(corpus/'pristine'), site, config=config, pristine=corpus/'pristine')
    data = inventory(root, corpus/'pristine', corpus/'core/lib', site)
    (work/'inventory.json').write_text(sorted_json(data))
    require(data['counts']['incorrect_references'] == 0, 'incorrect native member target')
    manifest = json.loads((site/'api/presentation.json').read_bytes())
    old = json.loads((baseline/'api/presentation.json').read_bytes())
    require((site/'api/gnatdoc-search-index.json').read_bytes() == (baseline/'api/gnatdoc-search-index.json').read_bytes(),
            'generic navigation changed existing search records')

    def declarations(artifact):
        return {row['anchor']: row for file in artifact['source_view']['files']
                for group in (file, *file.get('nested_packages', ())) for row in group['declarations'] if row['anchor']}

    a, b = declarations(old), declarations(manifest)
    require(a.keys() <= b.keys(), 'lost native source destinations')
    for anchor, row in a.items():
        require(all(b[anchor].get(k) == v for k, v in row.items() if k != 'body_omission'),
                'reassigned existing source or body destination: ' + anchor)
    for anchor, row in pin['operations'].items():
        require(anchor in b and b[anchor]['body_line'] == row['body'][0] and b[anchor]['line'] == row['spec'][0],
                'published destination differs from compiler pin: ' + anchor)
    native_ops = {r['anchor']: r for r in data['declarations'] if r.get('anchor')}
    require((b.keys() - a.keys()) <= native_ops.keys(), 'body publication fabricated a native declaration')
    if reconstruct:
        hashes = tree(site)
        enhance(config, site)
        require(tree(site) == hashes, 'generic publication changed during idempotent enhancement')
        regenerated = work/'regenerated'
        shutil.copytree(corpus/'regenerated', regenerated)
        enhance(config, regenerated)
        require(tree(regenerated) == hashes, 'generic publication differs from independent native regeneration')
    summary = dict(native=native, generic_inventory=data['counts'], body_links=len(pin['operations']),
                   retained_body_links=sum('body_line' in row for row in a.values()),
                   previous_body_omissions=sum('body_omission' in row for row in a.values()),
                   body_omissions=manifest['counts']['body_operation_omissions'])
    (work/'summary.json').write_text(sorted_json(summary))
    print(json.dumps(summary, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'baseline', 'corpus', 'work'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--reconstruct', action='store_true')
    args = parser.parse_args()
    qualify(args.original, args.baseline, args.corpus, args.work, reconstruct=args.reconstruct)


if __name__ == '__main__':
    main()