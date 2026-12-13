"""Exact v0.1.8 publication parity with independently supplied completion lines."""
from html import escape
import json
import posixpath
import re

from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, replace_once, sha


def compare(baseline, candidate, *, schema, destinations=None):
    """Project only independently qualified (spec path, spec line) -> body lines.

    The candidate's metadata and HTML never select the allowable differences.
    Every byte outside the projected additions and the exact manifest delta is
    compared, including the package correspondence and all source code markup.
    """
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys(), 'publication file inventory changed')
    a, b = (manifest(p[MANIFEST], '0.1.8') for p in (old, new))
    for data in (a, b):
        require(data.get('source_view', {}).get('schema_version', 0) == schema,
                'unexpected source-view schema')
    wanted = project(old, a, schema=schema, destinations=destinations)
    differences = sorted(n for n in old if new[n] != wanted[n])
    require(not differences, 'unclassified v0.1.8 publication delta: '+repr(differences))
    return dict(baseline='official-v0.1.8', files=len(old),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(v) for n, v in old.items()},
                candidate_sha256={n: sha(v) for n, v in new.items()})


def project(old, a, *, schema, destinations):
    """Build expected bytes from released data and independent lines only."""
    return project_additions(old, a, schema=schema, destinations=destinations,
                             omission='implementation-expression', kinds=('function',))


def project_additions(old, a, *, schema, destinations, omission, kinds):
    """Shared byte projection; each campaign fixes its own allowed transition."""
    wanted = dict(old)
    destinations = dict(destinations or {})
    changed = set()
    if destinations:
        require(schema == 2, 'body deltas require schema 2')
        identity = a['source_view']
        bodies = {row['package']: row for row in identity['bodies']}
        native = {row['package']: next(n for n, html in a['original_api_html'].items()
                                      if '<h1>'+escape(row['package'])+'</h1>' in html)
                  for row in identity['files'] if row['package'] in bodies}
        count = len(destinations)
        for spec in identity['files']:
            affected = False
            for entry in spec['declarations']:
                key = spec['source'], entry['line']
                if entry['kind'] not in kinds or key not in destinations:
                    continue
                body = bodies[spec['package']]
                line = destinations.pop(key)
                expected = omission[key] if isinstance(omission, dict) else omission
                require(entry.pop('body_omission', None) == expected and
                        0 < line <= body['lines'], 'not an omitted bounded expression candidate' if
                        omission == 'implementation-expression' else 'not an omitted unsupported profile')
                entry.update(body_source=body['source'], body_line=line)
                name = native[spec['package']]
                text = wanted[name]
                pattern = (rb'<h4 id=(?:"{0}"|{0})>[^<]+</h4>'
                           rb'<a class="view-source" target="_top" href="source/[^\"]+">View specification</a>')
                matches = re.findall(pattern.replace(b'{0}', re.escape(entry['anchor'].encode())), text)
                require(len(matches) == 1, 'missing original native declaration link')
                addition = (f' <a class="view-source" target="_top" href="source/{body["source"]}'
                            f'.html#L{line}">View body</a>').encode()
                wanted[name] = replace_once(text, matches[0], matches[0]+addition)
                changed.add(name); affected = True
            if affected:
                paired = [e for e in spec['declarations'] if 'body_line' in e]
                for page, other, local, remote, label in (
                        (spec['page'], body['page'], 'line', 'body_line', 'View body'),
                        (body['page'], spec['page'], 'body_line', 'line', 'View specification')):
                    prefix = posixpath.relpath(other, posixpath.dirname(page))
                    rows = []
                    for e in sorted(paired[1:], key=lambda x: x[local]):
                        i, j = e[local], e[remote]
                        rows.append(f'<li><a href="#L{i}">{escape(e["name"])} (line {i})</a> — '
                                    f'<a href="{prefix}#L{j}">{label} at line {j}</a></li>')
                    start = f'<nav aria-label="Ada source correspondence"><p><a href="{prefix}#L{paired[0][remote]}">{label}</a></p>'.encode()
                    tail = re.findall(re.escape(start)+rb'(.*?)</nav>', old[page])
                    require(len(tail) == 1, 'missing/changed package correspondence')
                    prev = start + tail[0] + b'</nav>'
                    section = '<details><summary>Corresponding operations</summary><ul>' + ''.join(rows) + '</ul></details>'
                    wanted[page] = replace_once(old[page], prev, start+section.encode()+b'</nav>')
                    changed.add(page)
        require(not destinations, 'unconsumed independent expression destinations')
        for n in changed:
            require(a['output_sha256'][n] == sha(old[n]), 'incorrect baseline output hash: '+n)
            a['output_sha256'][n] = sha(wanted[n])
        a['counts']['body_operation_links'] += count
        a['counts']['body_operation_omissions'] -= count
        wanted[MANIFEST] = (json.dumps(a, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode()
    return wanted