"""Disposable publication-delta simulation per cumulative tier (never shipped).

The official v0.1.9 wheel renders each tier with body_destinations.reconcile
wrapped at runtime: the released result is computed first and only the
precomputed, compiler-checked additions for that tier replace omissions. Every
output file is then compared with the official schema-2 publication.
"""
import os
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import shutil

import authored_html
import body_view_audit as audit
import body_source_inventory as ownership

from ada_gnatdoc_enhancer import body_destinations
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify

W = Path(os.environ['BODY003_WORKSPACE'])
root = W/'mel/source'; native = root/'_site'
official = W/'mel/official-schema2'
report = json.loads((root/'obj/docs/coverage.json').read_bytes())
ext = json.loads((W/'extensions.json').read_bytes())
original = body_destinations.reconcile
cfg = replace(load(root, 'docs/gnatdoc-body-effective.toml'),
              guide_sha256=hashlib.sha256((root/'docs/gnatdoc-authored.json').read_bytes()).hexdigest())


def files(site):
    return {p.relative_to(site).as_posix(): p.read_bytes() for p in sorted(site.rglob('*')) if p.is_file()}


old = files(official)
old_manifest = json.loads(old['api/presentation.json'])
results = {}
for tier, data in ext['tiers'].items():
    additions = {a['anchor']: a['body_line'] for a in data['additions']}

    def patched(pkg, declarations, specification, implementation, sources, _add=additions):
        result = original(pkg, declarations, specification, implementation, sources)
        for anchor, line in _add.items():
            if anchor in result:
                assert result[anchor][0] is None, 'would replace a released link'
                result[anchor] = line, None
        return result

    body_destinations.reconcile = patched
    try:
        site = W/'mel'/('sim-' + tier)
        if site.exists():
            shutil.rmtree(site)
        shutil.copytree(native, site)
        counts = enhance(cfg, site); verify(cfg, site)
        new = files(site)
        repeat = W/'mel'/('sim-' + tier + '-repeat')
        if repeat.exists():
            shutil.rmtree(repeat)
        shutil.copytree(native, repeat); enhance(cfg, repeat); verify(cfg, repeat)
        assert files(repeat) == new, 'non-reproducible simulated rebuild'
        enhance(cfg, site); verify(cfg, site)
        assert files(site) == new, 'non-idempotent simulated publication'
        shutil.rmtree(repeat)
    finally:
        body_destinations.reconcile = original
    assert old.keys() == new.keys(), 'file inventory changed'
    changed = sorted(n for n in old if old[n] != new[n])
    manifest = json.loads(new['api/presentation.json'])
    # Every manifest difference must be one of: added body link fields on added
    # anchors, their removed omission, counts, and output hashes of changed files.
    before = {(f['source'], e['line']): e for f in old_manifest['source_view']['files'] for e in f['declarations']}
    after = {(f['source'], e['line']): e for f in manifest['source_view']['files'] for e in f['declarations']}
    transitions = {}
    for key, entry in before.items():
        if entry != after[key]:
            assert entry.get('anchor') in additions and 'body_omission' in entry and 'body_line' in after[key]
            assert {k: v for k, v in entry.items() if k != 'body_omission'} == \
                {k: v for k, v in after[key].items() if k not in ('body_line', 'body_source')}
            transitions[entry['anchor']] = entry['body_omission']
    assert set(transitions) == set(additions)
    stripped = lambda m: {k: v for k, v in m.items() if k not in ('source_view', 'counts', 'output_sha256')}
    assert stripped(old_manifest) == stripped(manifest), 'unrelated manifest field changed'
    assert set(old_manifest['output_sha256']) == set(manifest['output_sha256'])
    hash_changes = {n for n in old_manifest['output_sha256'] if old_manifest['output_sha256'][n] != manifest['output_sha256'][n]}
    assert hash_changes == set(changed) - {'api/presentation.json'}, 'hash/changed-file mismatch'
    count_delta = {k: manifest['counts'][k] - old_manifest['counts'][k] for k in manifest['counts']
                   if manifest['counts'][k] != old_manifest['counts'][k]}
    kinds = {'native': [n for n in changed if n.startswith('api/') and n.endswith('.html') and '/source/' not in n],
             'spec_pages': [n for n in changed if n.endswith('.ads.html')],
             'body_pages': [n for n in changed if n.endswith('.adb.html')],
             'manifest': [n for n in changed if n == 'api/presentation.json']}
    results[tier] = dict(additions=len(additions), files=len(new), changed=len(changed),
                         changed_by_kind={k: len(v) for k, v in kinds.items()},
                         count_delta=count_delta, transitions=dict(sorted(
                             __import__('collections').Counter(transitions.values()).items())),
                         changed_files=changed,
                         changed_sha256={n: hashlib.sha256(new[n]).hexdigest() for n in changed},
                         enhancer_counts={k: counts[k] for k in ('body_operation_links', 'body_operation_omissions')})
    print(tier, json.dumps({k: v for k, v in results[tier].items() if k not in ('changed_files', 'changed_sha256')}))
(W/'publication-delta.json').write_text(json.dumps(results, indent=1) + '\n')
