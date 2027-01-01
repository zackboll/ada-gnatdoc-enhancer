#!/usr/bin/env python3
"""Compare formal packages and published type links with GNAT's cross-reference.

Takes an enhanced site with a source view, its source root and the ALI files of
a GNAT build of the same sources. GNAT alone decides which declaration a name
denotes; the enhancer's resolver is the subject and never the authority.

* Every formal package GNAT records (entity kind K of a formal part) is one the
  enhancer resolved, with the same declaring line and the same template.
* Every type link inside a declaration names the entity GNAT resolved there, and
  its href is that entity's own native declaration.
* A link to a concrete instance's explanatory summary names the library instance
  GNAT recorded for that very reference, so Float32 and Float64 cannot swap.
* A formal package member that GNAT resolves and the page does not link is
  reported as an omission, never silently dropped.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.formal_packages import own_formals, resolve
from ada_gnatdoc_enhancer.generic_instances import ANCHOR
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.util import require, sorted_json

ENTITY = re.compile(r'(\d+)(\S)(\d+)[* ]("[^"]*"|[A-Za-z]\w*)(?:\[(?:(\d+)\|)?(\d+)[^\]]*\])?')
REFERENCE = re.compile(r'(?:(\d+)\|)?(\d+)([a-zA-Z<>=^])(\d+)(?:\[(?:(\d+)\|)?(\d+)[^\]]*\])?')
TOKEN = re.compile(r'"[^"\n]*"|\w+|\S')
SECTION = re.compile(r'<h4 id="?([0-9a-f]{64})"?>[^<]*</h4>.*?<pre class=ada-code-snippet><code>(.*?)</code></pre>', re.S)
LINK = re.compile(r'<a class="type-reference" href="([^"]+)" data-type="([^"]+)"[^>]*>([^<]+)</a>')
HEADING = re.compile(r'<h1>([^<]+)</h1>')


def cross_reference(folder):
    """GNAT's resolved positions and package entities, from every ALI file."""
    positions, instances, through = {}, {}, {}
    for ali in sorted(Path(folder).glob('*.ali')):
        text = re.sub(r'\n\. ', ' ', ali.read_text(encoding='latin-1'))
        lines = text.splitlines()
        units = [line.split()[1] for line in lines if line.startswith('D ')]
        current = None
        for line in lines:
            if line.startswith('X '):
                current = units[int(line.split()[1]) - 1]
                continue
            match = ENTITY.match(line) if current else None
            if match is None:
                continue
            entity = current, int(match[1]), match[4].lower()
            if match[2] == 'K' and match[6]:
                instances[current, int(match[1]), match[4].lower()] = (
                    units[int(match[5]) - 1] if match[5] else current, int(match[6]))
            where = current
            for found in REFERENCE.finditer(line[match.end():].partition(' ')[2]):
                where = units[int(found[1]) - 1] if found[1] else where
                if found[3] == 'r':
                    place = where, int(found[2]), int(found[4])
                    positions.setdefault(place, set()).add(entity)
                    if found[6]:
                        # An instance in the referencing file itself has no unit number.
                        through.setdefault(place, set()).add(
                            (units[int(found[5]) - 1] if found[5] else where, int(found[6])))
    return positions, instances, through


def source_tokens(text):
    result = []
    for number, line in enumerate(text.split('\n'), 1):
        code = re.sub(r'"[^"\n]*"|--.*', lambda m: '' if m[0].startswith('--') else m[0], line)
        result += [(m[0].lower(), number, m.start() + 1) for m in TOKEN.finditer(code)]
    return result


def occurrences(tokens, snippet):
    """Token slices of the source declarations that this native snippet renders."""
    words = [t[0] for t in tokens]
    wanted = [m[0].lower() for m in TOKEN.finditer(snippet)]
    while wanted[-1:] == [';']:
        wanted.pop()
    size = len(wanted)
    return [tokens[i:i + size] for i in range(len(words) - size + 1) if words[i:i + size] == wanted and
            words[i + size] in (';', 'with', 'is', 'renames')]


def formal_packages(source, instances):
    """Each resolved formal package beside GNAT's entity; both inventories must be equal."""
    rows, claimed = [], set()
    for key, pkg in sorted(source.items()):
        formals = [f for f in own_formals(pkg) if f.kind == 'package']
        if not formals:
            continue
        entries = resolve(pkg, source)
        # Defining positions, read from the source text and not from the resolver.
        tokens = source_tokens(pkg.source)
        defined = [(tokens[i + 2][0], tokens[i + 2][1]) for i in range(len(tokens) - 2)
                   if [t[0] for t in tokens[i:i + 2]] == ['with', 'package']]
        for formal in formals:
            # A formal part precedes its own package: the nearest one before a
            # nested package, the first one of the file for the library unit.
            lines = [line for name, line in defined if name == formal.name and
                     (pkg.parent is None or line <= pkg.package_line)]
            require(lines, f'formal package without a source declaration: {pkg.name}.{formal.name}')
            line = lines[0] if pkg.parent is None else lines[-1]
            position = pkg.path.name, line, formal.name
            require(position not in claimed, f'formal package claimed twice: {pkg.name}.{formal.name}')
            claimed.add(position)
            template = entries[formal.name].package.template
            require(position in instances, f'GNAT records no such formal package: {pkg.name}.{formal.name}')
            require(instances[position][0] == source[template].path.name,
                    f'GNAT resolves another template: {pkg.name}.{formal.name}')
            rows.append(dict(package=pkg.name, formal=formal.name, line=line, template=source[template].name,
                             associations=[[n, None if v is None else list(v)]
                                           for n, v in entries[formal.name].package.associations]))
    declared = {(p.path.name, line, name) for p in source.values() for name, line in
                ((t[i + 2][0], t[i + 2][1]) for t in [source_tokens(p.source)] for i in range(len(t) - 2)
                 if [w[0] for w in t[i:i + 2]] == ['with', 'package'])}
    require(declared == claimed, f'formal packages without an owner: {sorted(declared ^ claimed)}')
    return rows


def check(site, root, config_name, objects):
    config = load(root, config_name)
    source = packages(config)
    positions, instances, through = cross_reference(objects)
    view = json.loads((site/'api/presentation.json').read_text(encoding='utf-8'))['source_view']
    declared = {}
    for unit in view['files']:
        for group in [unit, *unit.get('nested_packages', [])]:
            for item in group['declarations']:
                if item['anchor'] is not None:
                    declared[item['anchor']] = (Path(unit['source']).name, item['line'],
                                                item['name'].rpartition('.')[2].lower())
    result = Counter(); wrong = []; omitted = []
    prefixes = {key: {f.name for f in own_formals(p) if f.kind == 'package'} for key, p in source.items()}
    page_of = {}
    for page in sorted((site/'api').glob('*.html')):
        heading = HEADING.search(page.read_text(encoding='utf-8'))
        if heading:
            page_of[html.unescape(heading[1]).lower()] = page.name
    for page in sorted((site/'api').glob('*.html')):
        text = page.read_text(encoding='utf-8')
        heading = HEADING.search(text)
        key = html.unescape(heading[1]).lower() if heading else None
        if key not in source:
            continue
        pkg = source[key]; tokens = source_tokens(pkg.source)
        visible = set(prefixes[key]) | (prefixes[pkg.parent] if pkg.parent else set())
        for anchor, code in SECTION.findall(text):
            plain = html.unescape(re.sub(r'<[^>]+>', '', code))
            links = [(m.start(), m[1], m[2], html.unescape(m[3])) for m in LINK.finditer(code)]
            places = occurrences(tokens, plain)
            if not places:
                result['snippets_without_source_match'] += 1
                wrong += [dict(package=pkg.name, reason='linked snippet lacks a source declaration', link=i)
                          for _, _, i, _ in links]
                continue
            # Link index -> index of its last name token inside the snippet.
            named = {}
            for start, href, identity, label in links:
                before = html.unescape(re.sub(r'<[^>]+>', '', code[:start]))
                named[len(TOKEN.findall(before)) + len(TOKEN.findall(label)) - 1] = href, identity
            for index, (href, identity) in named.items():
                entities = [positions.get((pkg.path.name, *p[index][1:]), set()) for p in places]
                if href.endswith('#' + ANCHOR):
                    owner, _, name = identity.rpartition('.')
                    used = [through.get((pkg.path.name, *p[index][1:]), set()) for p in places]
                    template = re.search(r'\bis\s+new\s+([\w.]+)', re.sub(r'--.*', '', source[owner].source))
                    member = source[template[1].lower()]
                    entity = member.path.name, member.public_types[name].source_line, name
                    if (href.partition('#')[0] == page_of[owner] and all(e == {entity} for e in entities) and
                            all({file for file, _ in u} == {source[owner].path.name} for u in used)):
                        result['instance_links_agree'] += 1
                    else:
                        wrong.append(dict(package=pkg.name, link=identity, href=href,
                                          gnat=[sorted(e) for e in entities], instance=[sorted(u) for u in used]))
                    continue
                target = declared.get(href.partition('#')[2])
                if target is not None and any(e == {target} for e in entities) and all(
                        e == {target} for e in entities if e):
                    result['links_agree'] += 1
                    owner = identity.rpartition('.')[0]
                    result['formal_member_links'] += places[0][index - 1][0] == '.' and \
                        places[0][index - 2][0] in visible and source[owner].path != pkg.path
                else:
                    wrong.append(dict(package=pkg.name, link=identity, published=target,
                                      gnat=[sorted(e) for e in entities]))
            for index in range(2, len(places[0])):
                if (index not in named and places[0][index - 1][0] == '.' and
                        places[0][index - 2][0] in visible and places[0][index - 3][0] != '.'):
                    omitted.append(dict(package=pkg.name, line=places[0][index][1],
                                        name=places[0][index - 2][0] + '.' + places[0][index][0]))
    rows = formal_packages(source, instances)
    return dict(formal_packages=rows, formal_package_count=len(rows), counts=dict(sorted(result.items())),
                unlinked_formal_members=omitted, disagreements=wrong, result='fail' if wrong else 'pass')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('site', 'source-root', 'objects', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--config', default='enhancer.toml')
    args = parser.parse_args()
    report = check(args.site.resolve(), args.source_root.resolve(), args.config, args.objects.resolve())
    args.output.write_text(sorted_json(report), encoding='utf-8')
    print(json.dumps(dict(report, formal_packages=None, disagreements=report['disagreements'][:5],
                          disagreement_count=len(report['disagreements']))))
    sys.exit(report['result'] != 'pass')


if __name__ == '__main__':
    main()
