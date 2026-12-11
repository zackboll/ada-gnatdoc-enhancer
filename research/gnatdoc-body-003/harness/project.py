"""Byte-level projection of each simulated tier from official v0.1.9 bytes.

Generalizes scripts/compare_expression_destinations.project (BODY-002) to any
released omission reason and both callable kinds. Expected bytes are built only
from the official publication and the compiler-checked line map; every file of
the simulated publication must equal the projection exactly.
"""
import os
from html import escape
import hashlib
import json
from pathlib import Path
import posixpath
import re

W = Path(os.environ['BODY003_WORKSPACE'])
MANIFEST = 'api/presentation.json'
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def files(site):
    return {p.relative_to(site).as_posix(): p.read_bytes() for p in sorted(site.rglob('*')) if p.is_file()}


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('ambiguous projection anchor')
    return text.replace(old, new, 1)


def navigation(old, wanted, spec, body, changed):
    paired = [e for e in spec['declarations'] if 'body_line' in e]
    for page, other, local, remote, label in (
            (spec['page'], body['page'], 'line', 'body_line', 'View body'),
            (body['page'], spec['page'], 'body_line', 'line', 'View specification')):
        prefix = posixpath.relpath(other, posixpath.dirname(page))
        rows = [f'<li><a href="#L{e[local]}">{escape(e["name"])} (line {e[local]})</a> — '
                f'<a href="{prefix}#L{e[remote]}">{label} at line {e[remote]}</a></li>'
                for e in sorted(paired[1:], key=lambda x: x[local])]
        start = (f'<nav aria-label="Ada source correspondence"><p><a href="{prefix}#L'
                 f'{paired[0][remote]}">{label}</a></p>').encode()
        tail = re.findall(re.escape(start) + rb'(.*?)</nav>', old[page])
        if len(tail) != 1:
            raise ValueError('missing/changed package correspondence: ' + page)
        section = '<details><summary>Corresponding operations</summary><ul>' + ''.join(rows) + '</ul></details>'
        wanted[page] = replace_once(old[page], start + tail[0] + b'</nav>', start + section.encode() + b'</nav>')
        changed.add(page)


def project(old, destinations):
    a = json.loads(old[MANIFEST]); wanted = dict(old); changed = set(); count = len(destinations)
    destinations = dict(destinations); transitions = {}
    identity = a['source_view']
    bodies = {row['package']: row for row in identity['bodies']}
    native = {row['package']: next(n for n, h in a['original_api_html'].items()
                                    if '<h1>' + escape(row['package']) + '</h1>' in h)
              for row in identity['files'] if row['package'] in bodies}
    for spec in identity['files']:
        affected = False
        for entry in spec['declarations']:
            if entry.get('anchor') not in destinations:
                continue
            body = bodies[spec['package']]; line = destinations.pop(entry['anchor'])
            reason = entry.pop('body_omission', None)
            if reason is None or entry['kind'] not in ('function', 'procedure') or not 0 < line <= body['lines']:
                raise ValueError('not an omitted callable')
            transitions[entry['anchor']] = reason
            entry.update(body_source=body['source'], body_line=line)
            name = native[spec['package']]
            pattern = (rb'<h4 id=(?:"{0}"|{0})>[^<]+</h4>'
                       rb'<a class="view-source" target="_top" href="source/[^\"]+">View specification</a>')
            matches = re.findall(pattern.replace(b'{0}', re.escape(entry['anchor'].encode())), wanted[name])
            if len(matches) != 1:
                raise ValueError('missing native declaration link')
            addition = (f' <a class="view-source" target="_top" href="source/{body["source"]}'
                        f'.html#L{line}">View body</a>').encode()
            wanted[name] = replace_once(wanted[name], matches[0], matches[0] + addition)
            changed.add(name); affected = True
        if affected:
            navigation(old, wanted, spec, bodies[spec['package']], changed)
    if destinations:
        raise ValueError('unconsumed destinations')
    for n in changed:
        if a['output_sha256'][n] != sha(old[n]):
            raise ValueError('incorrect baseline output hash: ' + n)
        a['output_sha256'][n] = sha(wanted[n])
    a['counts']['body_operation_links'] += count
    a['counts']['body_operation_omissions'] -= count
    wanted[MANIFEST] = (json.dumps(a, sort_keys=True, ensure_ascii=False, indent=2) + '\n').encode()
    return wanted, transitions


def tree(site_files):
    return sha(json.dumps({n: sha(v) for n, v in site_files.items()}, sort_keys=True).encode())


old = files(W/'mel/official-schema2')
ext = json.loads((W/'extensions.json').read_bytes())
summary = {}
for tier, data in ext['tiers'].items():
    destinations = {x['anchor']: x['body_line'] for x in data['additions']}
    wanted, transitions = project(old, destinations)
    new = files(W/'mel'/('sim-' + tier))
    if new.keys() != wanted.keys():
        raise SystemExit('inventory differs: ' + tier)
    differences = sorted(n for n in new if new[n] != wanted[n])
    if differences:
        raise SystemExit('unclassified bytes in %s: %r' % (tier, differences[:5]))
    changed = sorted(n for n in old if old[n] != new[n])
    summary[tier] = dict(
        additions=len(destinations), files=len(new), changed_files=len(changed),
        unchanged_files=len(new) - len(changed),
        official_manifest_sha256=sha(old[MANIFEST]), candidate_manifest_sha256=sha(new[MANIFEST]),
        official_tree_sha256=tree(old), candidate_tree_sha256=tree(new),
        transitions={r: sum(1 for v in transitions.values() if v == r) for r in sorted(set(transitions.values()))},
        changed={n: [sha(old[n]), sha(new[n])] for n in changed})
    print(tier, 'byte-exact projection:', len(changed), 'changed /', len(new), 'files;', summary[tier]['transitions'])
(W/'projection.json').write_text(json.dumps(summary, indent=1, sort_keys=True) + '\n')
