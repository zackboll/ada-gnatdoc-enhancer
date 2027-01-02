#!/usr/bin/env python3
"""Record source, native and independent GNAT coordinates for generic navigation."""
import argparse
from collections import Counter
from functools import cache
import html
import json
from pathlib import Path
import re

from body_package_compiler import CrossReferences, TOKEN
from check_formal_packages_with_gnat import LINK, occurrences, source_tokens
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.destinations import source_destinations
from ada_gnatdoc_enhancer.formal_packages import own_formals
from ada_gnatdoc_enhancer.generic_instances import ANCHOR
from ada_gnatdoc_enhancer.generic_scopes import Scopes
from ada_gnatdoc_enhancer.inventory import packages
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.source_lexer import tokenize
from ada_gnatdoc_enhancer.util import digest, require, sorted_json


def sha(path):
    return digest(path.read_bytes())


def position(pkg, offset, spelling):
    tokens = (t for t in tokenize(pkg.source[offset:], pkg.reserved)
              if t.kind not in ('space', 'comment'))
    for token in tokens:
        if token.text.lower() == spelling:
            start = offset + token.start
            return pkg.path.name, pkg.source.count('\n', 0, start) + 1, start - pkg.source.rfind('\n', 0, start)
        if token.text in (';', '(', 'is', ':'):
            break
    return None


def inventory(root, native, objects, site):
    config = load(root, 'enhancer.toml')
    source = packages(config)
    snapshot_ = snapshot(config, native)
    scopes = Scopes(source)
    paths = {p.name: p for directory in config.sources for p in (root/directory).rglob('*.ad?')}
    no_data = CrossReferences.__new__(CrossReferences)
    no_data.entities = {}; no_data.occurrences = {}

    @cache
    def compiler(source_file):
        ali = objects/(Path(source_file).stem + '.ali')
        return CrossReferences(ali, paths) if ali.is_file() else no_data

    by_anchor = {}
    scope_rows, declarations, references = [], [], []
    for owner, group in source_destinations(config, snapshot_, source).items():
        pkg = source[owner]
        unit = scopes.unit(owner)
        if unit is None:
            continue
        reader = compiler(pkg.path.name)
        formals = own_formals(pkg)
        formals_by_name = {f.name: f for f in formals}
        scope_rows.append(dict(owner=owner, parent=pkg.parent, file=pkg.path.name,
                               line=pkg.package_line or unit.line, generic=unit.generic or pkg.parent is not None,
                               page=snapshot_.pages[owner].path.name,
                               library_reference=scopes.library_refs[owner].reference.form
                               if owner in scopes.library_refs else None,
                               formals=[dict(name=f.name, kind=f.kind, template=f.template,
                                             actuals=f.actuals) for f in formals]))
        for name, bindings in unit.direct.items():
            for binding in bindings:
                if not binding.public or not binding.package_reference:
                    continue
                offset = pkg.scope_offset + unit.offsets[binding.position]
                pos = position(pkg, offset, name)
                entity = reader.entities.get(pos)
                declarations.append(dict(owner=owner, name=name, kind=binding.package_reference.form,
                                         definition=pos, source_target=binding.package_reference.target,
                                         compiler=entity.kind if entity else None, anchor=None))
        for item in group:
            decl = item.declaration
            pos = (position(pkg, decl.token_offset, decl.name.lower())
                   if decl.token_offset is not None else None)
            entity = reader.entities.get(pos)
            targets = [where for where, role, inst in entity.refs if role == 'b' and inst is None] if entity else []
            require(len(targets) <= 1, f'multiple compiler completions: {pos}')
            row = dict(owner=owner, name=decl.name.lower(), kind=decl.kind, formal=decl.formal,
                       anchor=item.section.anchor, page=item.page.path.name, definition=pos,
                       compiler=entity.kind if entity else None, completion=targets[0] if targets else None)
            require(item.href not in by_anchor, f'duplicate native destination: {item.href}')
            by_anchor[item.href] = row
            declarations.append(row)

    for owner, page in snapshot_.pages.items():
        pkg = source[owner]
        reader = compiler(pkg.path.name)
        tokens = source_tokens(pkg.source)
        text = (site/'api'/page.path.name).read_text()
        for section in page.sections:
            href = page.path.name + '#' + section.anchor
            row = by_anchor.get(href)
            if row is None:
                declarations.append(dict(owner=owner, name=section.name.lower(), kind='native-only',
                                         anchor=section.anchor, page=page.path.name))
                continue
            if row['definition'] is None:
                continue
            places = occurrences(tokens, section.code)
            places = [p for p in places if (row['name'], *row['definition'][1:]) in p]
            if len(places) != 1:
                continue
            place = places[0]
            code = re.search(r'<h4 id="?' + section.anchor + r'"?>[^<]+</h4>.*?'
                             r'<pre class=ada-code-snippet><code>(.*?)</code></pre>', text, re.S)
            require(code is not None, 'published section is missing: ' + href)
            links = {}
            for link in LINK.finditer(code[1]):
                before = html.unescape(re.sub(r'<[^>]*>', '', code[1][:link.start()]))
                at = len(TOKEN.findall(before)) + len(TOKEN.findall(html.unescape(link[3]))) - 1
                require(at not in links, 'duplicate published reference')
                links[at] = link[1], link[2]
            for i, (name, line, column) in enumerate(place):
                if i < 2 or place[i-1][0] != '.' or place[i+1:i+2] and place[i+1][0] == '.':
                    continue
                pos = pkg.path.name, line, column
                marks = {(e.definition, instance) for e, instance in reader.occurrences.get(pos, ()) if e.name == name}
                if not marks:
                    continue
                first = i-2
                while first >= 2 and place[first-1][0] == '.':
                    first -= 2
                qualifiers = []
                for part, qline, qcolumn in place[first:i:2]:
                    for entity, instance in reader.occurrences.get((pkg.path.name, qline, qcolumn), ()):
                        if entity.name != part or entity.kind not in 'Kk':
                            continue
                        alias = re.match(r'=(\d+):(\d+)', entity.tail)
                        generic = re.match(r'\[(?:(\d+)\|)?(\d+)\]', entity.tail)
                        qualifiers.append(dict(definition=entity.definition, name=part, instance=instance,
                                               rename_use=(pkg.path.name, *map(int, alias.groups())) if alias else None,
                                               template=(reader.file(generic[1]) if generic[1] else entity.definition[0],
                                                         int(generic[2])) if generic else None))
                if not qualifiers:
                    continue
                published = links.get(i)
                target = by_anchor.get(published[0]) if published else None
                instance_summary = bool(published and published[0].endswith('#'+ANCHOR))
                correct = None
                if target:
                    correct = len(marks) == 1 and target['definition'] == next(iter(marks))[0]
                    correct &= published[1] == target['owner'] + '.' + target['name']
                elif instance_summary:
                    instance_owner = published[1].rpartition('.')[0]
                    targets = {p['page']: p['file'] for p in scope_rows if p['owner'] == instance_owner}
                    correct = (len(marks) == 1 and all(instance and instance[0] == targets.get(published[0].split('#')[0])
                                                       for _, instance in marks))
                references.append(dict(owner=owner, declaration=href, occurrence=pos,
                                       spelling=''.join(w for w, _, _ in place[first:i+1]), qualifiers=qualifiers,
                                       compiler=sorted(marks, key=repr), link=published, correct=correct,
                                       presentation_only=instance_summary))
    return dict(scopes=scope_rows, declarations=declarations, references=references,
                counts=dict(native_pages=len(snapshot_.pages), native_sections=sum(len(p.sections) for p in snapshot_.pages.values()),
                            declarations=dict(Counter(r['kind'] for r in declarations)),
                            correct_references=sum(r['correct'] is True for r in references),
                            incorrect_references=sum(r['correct'] is False for r in references)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'native', 'objects', 'site', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.root, args.native, args.objects, args.site)
    result['ali_sha256'] = {p.name: sha(p) for p in sorted(args.objects.glob('*.ali'))}
    args.output.write_text(sorted_json(result))
    print(json.dumps(result['counts'], sort_keys=True))
    return bool(result['counts']['incorrect_references'])


if __name__ == '__main__':
    raise SystemExit(main())