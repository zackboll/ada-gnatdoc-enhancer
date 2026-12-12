"""Disposable MEL measurement of BODY-003 extensions (consumer-specific; not tracked).

1. Parity: prototype Units equal released parse_unit; prototype.reconcile with
   no flags equals released.reconcile and the official v0.1.9 publication.
2. Each extension alone, cumulative tiers, leave-one-out: additive additions,
   each checked against the exact GNAT defining-token destination. Any
   incorrect line is a hard failure.
3. Shadow regressions: released results the unmerged extended result would
   have changed (the additive merge discards them; reported as risk).
"""
import os
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import prototype as P  # noqa: E402
import body_source_inventory as own  # noqa: E402
from ada_gnatdoc_enhancer import body_destinations as released  # noqa: E402
from ada_gnatdoc_enhancer.body_inventory import parse_unit  # noqa: E402

W = Path(os.environ['BODY003_WORKSPACE'])
root = W/'mel/source'
base = json.loads((W/'baseline.json').read_bytes())
diag = {(d['specification'], d['line']): d for d in json.loads((W/'diagnostics.json').read_bytes())}
specs, bodies = own.inventory(root)
units, facts, bunits, bfacts = {}, {}, {}, {}
for key, s in specs.items():
    # Production parity: reconcile() only receives parsed *public* specifications.
    if s.private:
        continue
    units[key], facts[key] = P.parse(s.raw.decode(), body=False)
    assert units[key] == parse_unit(s.raw.decode(), body=False), key
for key, b in bodies.items():
    bunits[key], bfacts[key] = P.parse(b.raw.decode(), body=True)
    assert bunits[key] == parse_unit(b.raw.decode(), body=True), key
rows = defaultdict(list)
for r in base['rows']:
    rows[r['package'].lower()].append(r)
official = {r['anchor']: (r['official']['body_line'], r['official']['body_omission']) for r in base['rows']}
by_anchor = {r['anchor']: r for r in base['rows']}


def run(flags):
    out = {}; reserved = {}
    for key, entries in rows.items():
        decls = [(r['kind'], r['name'].rsplit('.', 1)[1], r['line'], r['anchor']) for r in entries]
        scope = P.Scope(key, units, facts, bunits.get(key), bfacts.get(key), flags)
        result, ordinary = P.reconcile(key, decls, scope)
        out.update(result); reserved[key] = ordinary
    return out, reserved


plain, plain_reserved = run(())
assert plain == official, 'prototype without flags differs from official v0.1.9'
for key, entries in rows.items():
    native = [SimpleNamespace(declaration=SimpleNamespace(kind=r['kind'], name=r['name'].rsplit('.', 1)[1],
                                                          source_line=r['line']),
                              section=SimpleNamespace(anchor=r['anchor'])) for r in entries]
    direct = released.reconcile(SimpleNamespace(name=key), native, units[key], bunits.get(key), units)
    assert direct == {a: plain[a] for a in direct}, key
print('parity: prototype(no flags) == released.reconcile == official publication (1108 callables)')


def measure(flags):
    extended, reserved = run(flags)
    merged, added = {}, {}
    for key, entries in rows.items():
        anchors = [r['anchor'] for r in entries]
        m, a = P.additive({x: official[x] for x in anchors}, plain_reserved[key],
                          {x: extended[x] for x in anchors}, reserved[key])
        merged.update(m); added.update(a)
    checked = []
    for anchor, line in sorted(added.items()):
        r = by_anchor[anchor]; d = diag[(r['spec'], r['line'])]
        (compiler,) = d['compiler_destinations']
        ok = compiler['line'] == line and compiler['enhancer_form'] in ('body', 'expression')
        assert ok, ('INCORRECT DESTINATION', r['name'], r['line'], line, compiler)
        checked.append(dict(anchor=anchor, package=r['package'], name=r['name'].rsplit('.', 1)[1],
                            line=r['line'], body_line=line, column=compiler['column'],
                            form=compiler['enhancer_form'], released=official[anchor][1]))
    shadow = {a: [official[a], extended[a]] for a in official
              if official[a][0] is not None and extended[a] != official[a]}
    still = {a: extended[a] for a in official if merged[a][0] is None}
    return dict(flags=sorted(flags), added=len(added), direct=sum(1 for v in merged.values() if v[0]),
                omissions=dict(Counter(v[1] for v in merged.values() if v[1])),
                shadow_regressions=len(shadow), shadow=shadow, additions=checked,
                remaining_internal=dict(Counter(v[1] for v in still.values())))


report = {'single': {}, 'tiers': {}, 'leave_one_out': {}}
for flag in P.EXTENSIONS:
    m = measure({flag}); report['single'][flag] = m
    print('%-24s +%-3d shadow=%d' % (flag, m['added'], m['shadow_regressions']))
TIERS = {
    'T1': ('literal-defaults', 'name-defaults', 'class-wide', 'access-subprogram'),
    'T2': ('package-renaming', 'enclosing-abbreviation', 'local-instance'),
    'T3': ('aliased', 'conformance-exclusion'),
    'T4': ('use-visibility',),
}
flags = set()
for tier, names in TIERS.items():
    flags |= set(names)
    m = measure(flags); report['tiers'][tier] = m
    print('%s cumulative +%-3d direct=%d omitted=%d shadow=%d %s' % (
        tier, m['added'], m['direct'], sum(m['omissions'].values()), m['shadow_regressions'], m['omissions']))
full = report['tiers']['T4']['added']
for flag in P.EXTENSIONS:
    report['leave_one_out'][flag] = full - measure(set(P.EXTENSIONS) - {flag})['added']
print('unique contribution (leave-one-out):', report['leave_one_out'])
(W/'extensions.json').write_text(json.dumps(report, indent=1) + '\n')
