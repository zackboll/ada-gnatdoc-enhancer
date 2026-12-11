# How often would each rule *fire* anywhere (all spec and body headers), not only on omissions?
from pathlib import Path
exec((Path(__file__).resolve().parent/'research.py').read_text().split("plain, plain_reserved = run(())")[0])
from collections import Counter
import json
fires = Counter(); identities = {}
for key in rows:
    for flag in P.EXTENSIONS:
        scope0 = P.Scope(key, units, facts, bunits.get(key), bfacts.get(key), ())
        scope = P.Scope(key, units, facts, bunits.get(key), bfacts.get(key), {flag})
        for unit, impl in ((units[key], False), (bunits.get(key), True)):
            if unit is None: continue
            for h in unit.headers:
                a = P.bind(scope0, h, impl); b = P.bind(scope, h, impl)
                if a != b:
                    fires[flag, 'spec' if not impl else 'body'] += 1
print(dict(fires))
json.dump({'%s/%s' % k: v for k, v in fires.items()}, open('exposure.json', 'w'), indent=1)
