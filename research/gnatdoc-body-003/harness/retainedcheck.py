# GNAT cross-check of every retained-fixture prototype candidate (mel, commands, core).
import os
import hashlib, json, re
from pathlib import Path
W = Path(os.environ['BODY003_WORKSPACE'])
REPO = Path(__file__).resolve().parents[3]/'tests/real-fixtures'
prov = json.loads((REPO/'body-navigation/provenance.json').read_bytes())
OBJ = {'mel': W/'retained-1d7cf8a11ee6fc154fee2b577aa7296b5a1fbd0a',
       'commands': W/'retained-72492c53b0dd4a71d322bcb4b0f45a18b602ca9e', 'core': W/'core'}

def refs(ali_path, spec, body):
    ali = ali_path.read_text(); deps = re.findall(r'^D (\S+)', ali, re.M)
    si, bi = deps.index(spec) + 1, deps.index(body) + 1
    part = ali.split('\nX %d %s\n' % (si, spec))[1].split('\nX ')[0]
    out = {}
    for m in re.finditer(r'^(\d+)([UV])(\d+)\*(\w+)([^\n]*(?:\n\.[^\n]*)*)', part, re.M):
        line, kind, col, name, rest = m.groups(); active = si; found = []
        for r in re.finditer(r'\s(?:(\d+)\|)?(\d+)([a-z<>=^])(\d+)(?=\s|$)', rest):
            if r[1]: active = int(r[1])
            if active == bi and r[3] == 'b': found.append(int(r[2]))
        out[(int(line), name.lower())] = found
    return out

data = json.loads((W/'retained.json').read_bytes()); result = {}
for name, info in data.items():
    ok = 0; bad = []; cache = {}
    for a in info['additions']:
        stem = a['package'].lower().replace('.', '-')
        if stem not in cache:
            obj = OBJ[name]/'obj'/(stem + '.ali')
            cache[stem] = refs(obj, stem + '.ads', stem + '.adb')
        got = cache[stem].get((a['line'], a['name'].lower()))
        if got == [a['body_line']]: ok += 1
        else: bad.append((a, got))
    # Source identity: the compiled bytes equal the retained fixture bytes.
    same = []
    src = OBJ[name]/'src'/('ada/src' if name != 'core' else 'src')
    for stem in cache:
        for ext in ('.ads', '.adb'):
            compiled = (src/(stem + ext)).read_bytes()
            kind = 'mel' if name == 'commands' else name
            folder = 'public' if name == 'core' else 'ada/src'
            candidates = [REPO/'body-navigation'/name/'authority'/folder/(stem + ext),
                          REPO/'body-navigation'/kind/'authority'/folder/(stem + ext),
                          REPO/('search-' + kind)/'authority'/folder/(stem + ext)]
            retained = next((p for p in candidates if p.exists()), None)
            same.append(retained is not None and retained.read_bytes() == compiled)
    result[name] = dict(candidates=len(info['additions']), confirmed=ok, mismatches=bad,
                        sources_identical=all(same), checked_files=len(same))
    print(name, {k: v for k, v in result[name].items() if k != 'mismatches'}, bad[:3])
(W/'retained-compiler.json').write_text(json.dumps(result, indent=1) + '\n')
