"""BODY-003 baseline: official v0.1.9 wheel vs. independent MEL auditor + GNAT.

Run with the official-env interpreter and PYTHONPATH=<auditors>. Writes
baseline.json (per-callable official/independent outcomes) and the release
identity of the official schema-2 publication into the research workspace.
"""
import os
from collections import Counter
from dataclasses import replace
from hashlib import sha256
import importlib.metadata as md
import json
from pathlib import Path
import shutil
import sys

import authored_html
import body_source_inventory as ownership
import body_view_audit as audit
import source_modes as modes
from local_type_audit import Authority

from ada_gnatdoc_enhancer import __file__ as module, __version__
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.pipeline import enhance, verify

W = Path(os.environ['BODY003_WORKSPACE'])
WHEEL = '62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811'
dist = md.distribution('ada-gnatdoc-enhancer')
origin = json.loads(dist.read_text('direct_url.json'))
assert __version__ == dist.version == '0.1.9'
assert origin['archive_info']['hashes']['sha256'] == WHEEL, 'not the official wheel'
assert Path(module).resolve().is_relative_to((W/'official-env').resolve()), module

root = W/'mel/source'; native = root/'_site'
report = json.loads((root/'obj/docs/coverage.json').read_bytes())
specs, bodies = ownership.inventory(root)
compiled_dir = W/'mel/compiled'
if compiled_dir.exists():
    shutil.rmtree(compiled_dir)
compiled = ownership.compile_units(root, compiled_dir, specs, bodies)
data = audit.evidence(root, native, specs, bodies)
expected = audit.reconstruct(root, native, Authority(root, native, ledger=report['native']),
                             specs, bodies, compiled, data)
_, _, identity, details = expected
metrics = audit.metrics(specs, bodies, details)

filename = audit.bind(root, native, specs, bodies, data)
base = authored_html.bind(root, native, report, filename)
site = W/'mel/official-schema2'
if site.exists():
    shutil.rmtree(site)
shutil.copytree(native, site)
result = enhance(base, site)
verify(base, site)
official = json.loads((site/'api/presentation.json').read_bytes())['source_view']
assert base.source_view['schema_version'] == 2


def inventory(source):
    return {(f['source'], e['line']): dict(e, package=f['package'])
            for f in source['files'] for e in f['declarations'] if e['kind'] in ('function', 'procedure')}


left, right = inventory(official), inventory(identity)
assert left.keys() == right.keys(), 'callable inventory differs'
names = Counter(e['name'] for e in left.values())
rows = []
for key in sorted(left):
    a = left[key]; b = right[key]
    same = {k: v for k, v in a.items() if k != 'package'} == {k: v for k, v in b.items() if k != 'package'}
    rows.append(dict(package=a['package'], name=a['name'], kind=a['kind'], anchor=a['anchor'],
                     spec=key[0], line=key[1], overloaded=names[a['name']] > 1,
                     official=dict(body_line=a.get('body_line'), body_source=a.get('body_source'),
                                   body_omission=a.get('body_omission')),
                     independent_agrees=same))
direct = [r for r in rows if r['official']['body_line']]
omitted = [r for r in rows if r['official']['body_omission']]
summary = dict(
    callables=len(rows), direct=len(direct), omissions=len(omitted),
    overload_destinations=sum(r['overloaded'] for r in direct),
    disagreements=sum(not r['independent_agrees'] for r in rows),
    reasons=dict(Counter(r['official']['body_omission'] for r in omitted).most_common()),
    independent_total=metrics['total'], enhancer_counts=result if isinstance(result, dict) else None,
    presentation_sha256=sha256((site/'api/presentation.json').read_bytes()).hexdigest())
(W/'baseline.json').write_text(json.dumps(dict(summary=summary, rows=rows), indent=1) + '\n')
(W/'independent-identity.json').write_text(json.dumps(identity, indent=1) + '\n')
print(json.dumps(summary, indent=1))
