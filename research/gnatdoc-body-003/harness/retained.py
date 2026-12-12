"""Run the prototype on the retained authentic fixtures (mel, core, commands).

Uses only the tracked inputs in tests/real-fixtures (read-only, copied to a
temporary directory in the same way as qualify_body_navigation.prepare).
Reports parity with the release and the number of additive candidates. No
compiler evidence exists for these exact acquisitions here; any candidate
is reported for later compiler qualification, not claimed as verified.
"""
from collections import Counter
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(REPO/'scripts'))
import prototype as P  # noqa: E402
from qualify_body_navigation import commands_overlay  # noqa: E402
from ada_gnatdoc_enhancer import body_destinations as released  # noqa: E402
from ada_gnatdoc_enhancer.body_inventory import parse_unit  # noqa: E402
from ada_gnatdoc_enhancer.body_sources import inventory  # noqa: E402
from ada_gnatdoc_enhancer.config import load  # noqa: E402
from ada_gnatdoc_enhancer.destinations import source_destinations  # noqa: E402
from ada_gnatdoc_enhancer.inventory import packages  # noqa: E402
from ada_gnatdoc_enhancer.native_html import snapshot  # noqa: E402
from ada_gnatdoc_enhancer.util import digest  # noqa: E402

fixtures = REPO/'tests/real-fixtures'; body_fixtures = fixtures/'body-navigation'
provenance = json.loads((body_fixtures/'provenance.json').read_bytes())
BASELINE = {"mel": "docs/gnatdoc-enhance.toml", "core": "default.toml"}
summary = {}
import os
FLAGS = os.environ.get('FLAGS')
FLAGS = set(FLAGS.split(',')) if FLAGS else set(P.EXTENSIONS)
for name in os.environ.get('ONLY', 'mel,core,commands').split(','):
    kind = 'mel' if name == 'commands' else name
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        fixture = fixtures/('search-' + kind)
        root = temp/'authority'; shutil.copytree(fixture/'authority', root)
        pristine = temp/'pristine'; shutil.copytree(fixture/'pristine', pristine)
        for path, sha in provenance[kind]['source_files'].items():
            raw = (body_fixtures/kind/'authority'/path).read_bytes()
            assert digest(raw) == sha
            (root/path).write_bytes(raw)
        if name == 'commands':
            commands_overlay(body_fixtures, root, pristine, provenance[name])
        config = load(root, BASELINE[kind])
        source = packages(config)
        native = snapshot(config, pristine)
        destinations = source_destinations(config, native, source)
        _, bodies, units = inventory(config, source)
        facts = {}; bfacts = {}; bunits = {}
        for key, pkg in source.items():
            unit, facts[key] = P.parse(pkg.source, body=False)
            assert unit == units[key]
        for key, body in bodies.items():
            bunits[key], bfacts[key] = P.parse(body.raw.decode('utf-8'), body=True)
            assert bunits[key] == body.unit
        totals = Counter(); added_total = []
        for key, pkg in sorted(source.items()):
            if units[key] is None:
                continue
            decls = [(d.declaration.kind, d.declaration.name, d.declaration.source_line, d.section.anchor)
                     for d in destinations[key] if d.declaration.kind in ('function', 'procedure')]
            native_decls = [d for d in destinations[key] if d.declaration.kind in ('function', 'procedure')]
            base = released.reconcile(pkg, native_decls, units[key], bunits.get(key), units)
            scope = P.Scope(key, units, facts, bunits.get(key), bfacts.get(key))
            plain, reserved0 = P.reconcile(key, decls, scope)
            assert plain == base, (name, key)
            scope = P.Scope(key, units, facts, bunits.get(key), bfacts.get(key), FLAGS)
            result, reserved = P.reconcile(key, decls, scope)
            merged, added = P.additive(base, reserved0, result, reserved)
            totals['callables'] += len(base)
            totals['released_links'] += sum(1 for v in base.values() if v[0])
            totals['candidate_additions'] += len(added)
            shadow = sum(1 for a in base if base[a][0] is not None and result[a] != base[a])
            totals['shadow_regressions'] += shadow
            for anchor, line in added.items():
                (d,) = [x for x in decls if x[3] == anchor]
                added_total.append(dict(package=pkg.name, name=d[1], line=d[2], body_line=line,
                                        released=base[anchor][1]))
        summary[name] = dict(totals, additions=added_total,
                             released_reasons=dict(Counter(r['released'] for r in added_total)))
        print(name, dict(totals), summary[name]['released_reasons'])
if not os.environ.get('FLAGS'): Path(os.environ['BODY003_WORKSPACE'])/'retained.json'.write_text(json.dumps(summary, indent=1) + '\n')
