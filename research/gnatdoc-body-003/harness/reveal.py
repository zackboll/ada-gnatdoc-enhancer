from pathlib import Path
exec((Path(__file__).resolve().parent/'research.py').read_text().split("\n\ndef measure")[0])
from collections import Counter
import json
TIERS = [('T1', ('literal-defaults', 'name-defaults', 'class-wide', 'access-subprogram')),
         ('T2', ('package-renaming', 'enclosing-abbreviation', 'local-instance')),
         ('T3', ('aliased', 'conformance-exclusion')), ('T4', ('use-visibility',))]
out = {}
def reasons(flags):
    ext, _ = run(set(flags))
    changed = {}
    for a in official:
        o, n = official[a], ext[a]
        if o != n and n[0] is None:
            r = by_anchor[a]
            changed[a] = dict(package=r['package'], name=r['name'].rsplit('.',1)[1], line=r['line'], released=o[1], revealed=n[1])
    return changed
flags = ()
for tier, names in TIERS:
    flags = flags + names
    found = reasons(flags)
    out["cumulative-" + tier] = found
    print(tier, len(found), Counter((v["released"], v["revealed"]) for v in found.values()))
for f in P.EXTENSIONS:
    found = reasons((f,))
    out["single-" + f] = found
    if found: print(f, len(found), Counter((v["released"], v["revealed"]) for v in found.values()))
json.dump(out, open('revealed.json','w'), indent=1)
