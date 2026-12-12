# Check every Core prototype candidate against GNAT ALI defining-token body references.
import os
import json, re
from pathlib import Path
W = Path(os.environ['BODY003_WORKSPACE'])
ali = (W/'core/obj/opencv-core.ali').read_text()
deps = re.findall(r'^D (\S+)', ali, re.M)
si, bi = deps.index('opencv-core.ads') + 1, deps.index('opencv-core.adb') + 1
part = ali.split('\nX %d opencv-core.ads\n' % si)[1].split('\nX ')[0]
refs = {}
for m in re.finditer(r'^(\d+)([UV])(\d+)\*(\w+)([^\n]*(?:\n\.[^\n]*)*)', part, re.M):
    line, kind, col, name, rest = m.groups()
    active = si; found = []
    for r in re.finditer(r'\s(?:(\d+)\|)?(\d+)([a-z<>=^])(\d+)(?=\s|$)', rest):
        if r[1]: active = int(r[1])
        if active == bi and r[3] == 'b': found.append(int(r[2]))
    refs[(int(line), name.lower())] = found
adds = json.loads((W/'retained.json').read_bytes())['core']['additions']
ok = 0; bad = []
for a in adds:
    got = refs.get((a['line'], a['name'].lower()))
    if got == [a['body_line']]: ok += 1
    else: bad.append((a, got))
print('core candidates', len(adds), 'compiler-confirmed', ok, 'mismatches', bad)
