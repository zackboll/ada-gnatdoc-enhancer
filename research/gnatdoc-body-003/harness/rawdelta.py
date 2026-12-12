# Compare the *unmerged* extended reconcile with the release for all 1,108 callables.
from pathlib import Path
exec((Path(__file__).resolve().parent/'research.py').read_text().split("\n\ndef measure")[0])
from collections import Counter
ext, _ = run(set(P.EXTENSIONS))
changed = {a: (official[a], ext[a]) for a in official if official[a] != ext[a]}
kinds = Counter()
for a, (o, n) in changed.items():
    if o[0] is not None: kinds['released-link-changed'] += 1
    elif n[0] is None: kinds['omission-reason-changed:%s->%s' % (o[1], n[1])] += 1
    else: kinds['omission->link'] += 1
print(dict(kinds))
