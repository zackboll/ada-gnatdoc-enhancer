from pathlib import Path
exec((Path(__file__).resolve().parent/'research.py').read_text().split("\n\nreport = {")[0])
import itertools
import json
from collections import Counter
ALL = list(P.EXTENSIONS)
full = measure(set(ALL))
targets = {a['anchor'] for a in full['additions']}
cache = {}


def recovered(flags):
    key = frozenset(flags)
    if key not in cache:
        cache[key] = {a['anchor'] for a in measure(set(flags))['additions']}
    return cache[key]


minimal = {a: [] for a in targets}
for size in (1, 2, 3):
    for combo in itertools.combinations(ALL, size):
        for a in recovered(combo) & targets:
            if not any(set(m) <= set(combo) for m in minimal[a]):
                minimal[a].append(combo)
missing = [a for a, m in minimal.items() if not m]
assert not missing, missing
sets = Counter(tuple(sorted(map(tuple, m))) for m in minimal.values())
for s, n in sets.most_common():
    print(n, ' | '.join('+'.join(x) for x in s))
json.dump({a: [list(x) for x in m] for a, m in minimal.items()}, open('requirements.json', 'w'), indent=1)
