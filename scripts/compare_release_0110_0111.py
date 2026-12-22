#!/usr/bin/env python3
"""Compare complete v0.1.11 publications to either pinned v0.1.10 authority.

``compare`` is the exact contract for retained inputs, which both authorities
publish: only the serialized release-version line of ``api/presentation.json``
may differ, in every browsing mode. Against frozen feature-complete main this
holds for every input, including those newly supported by PUBLICATION-005/006.

``compare_new_inputs`` is the official-v0.1.10 contract for an input that
v0.1.10 accepted but published incompletely (PUBLICATION-005: declarations
silently omitted after a qualified character literal). Nothing that v0.1.10
published may be lost, moved or reassigned. Each added declaration, search
record and type link is proven by GNAT's inventory, the specification source and
v0.1.10's own native page. All other changed bytes (source links, navigation,
search authority, counts) must be exactly what the verified additions determine.
Inputs that v0.1.10 rejected (PUBLICATION-006 nested generics) have no official
publication; their rejection is reproduced separately and they are compared to
frozen main only.

No candidate bytes ever authorize a difference.
"""
import argparse
import html
import json
from pathlib import Path
import posixpath
import re

from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, replace_once, sha


RELEASED, CANDIDATE = '0.1.10', '0.1.11'
OLD = b'  "enhancer_version": "0.1.10",\n'
NEW = b'  "enhancer_version": "0.1.11",\n'
SEARCH = 'api/gnatdoc-search-index.json'
INDEX = 'api/index.html'


def advance(raw):
    """The exact v0.1.10 -> v0.1.11 transition of one canonical serialized manifest."""
    return replace_once(raw, OLD, NEW)


def release_transition(raw, release):
    """The exact transition of a canonical v0.1.9 manifest to a release engine's.

    ``release`` is True (historical meaning: v0.1.10), '0.1.10' or '0.1.11'.
    Used by the BODY projections, whose baselines are frozen v0.1.9 engines.
    """
    from compare_release_019_0110 import advance as advance_0110

    require(release is True or release in ('0.1.10', CANDIDATE), 'unknown release engine: '+repr(release))
    raw = advance_0110(raw)
    return raw if release in (True, '0.1.10') else advance(raw)


def canonical(old, schema):
    """The parsed baseline manifest: v0.1.10, canonical, of this schema and describing its files."""
    a = manifest(old[MANIFEST], RELEASED)
    source = a.get('source_view', {})
    require((schema == 0 and 'source_view' not in a) or
            (schema != 0 and isinstance(source, dict) and
             type(source.get('schema_version')) is int and source['schema_version'] == schema),
            'unexpected source-view schema')
    require(old[MANIFEST] == (json.dumps(a, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode(),
            'noncanonical baseline presentation manifest')
    require(all(n in old and h == sha(old[n]) for n, h in a['output_sha256'].items()),
            'baseline presentation manifest does not describe its publication')
    return a


def compare(baseline, candidate, *, authority, schema):
    """Exact version-only parity of two independently reconstructed publications."""
    require(authority in ('official', 'frozen') and type(schema) is int and schema in (0, 1, 2),
            'unknown compatibility authority or schema')
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys(), 'publication file inventory changed')
    require(MANIFEST in old, 'missing presentation manifest')
    canonical(old, schema)
    b = manifest(new[MANIFEST], CANDIDATE)
    require(b.get('source_view', {}).get('schema_version', 0) == schema, 'unexpected source-view schema')
    wanted = dict(old)
    wanted[MANIFEST] = advance(wanted[MANIFEST])
    differences = sorted(n for n in old if new[n] != wanted[n])
    require(not differences, 'unclassified v0.1.11 publication delta: '+repr(differences))
    return dict(authority=authority, schema=schema, files=len(old),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(v) for n, v in old.items()},
                candidate_sha256={n: sha(v) for n, v in new.items()})


H4 = re.compile(r'<h4 id="?([0-9a-f]{64})"?>([^<]*)</h4>')
VIEW = re.compile(r'(?: ?<a class="view-source"[^>]*>[^<]*</a>)+')
CODE = re.compile(r'(<pre class=ada-code-snippet><code>)(.*?)(</code></pre>)', re.S)
TYPE = re.compile(r'<a class="type-reference" href="([^"<>]+)" data-type="([a-z0-9_.]+)">([^<>]+)</a>')
SPAN = re.compile(r'<span class="ada-(keyword|operator|character|number|string|attribute)">([^<>]*)</span>')
SPANS = dict(keyword=r'[A-Za-z]+', operator=r'[^\w\s\'"]+', character=r"'.'", number=r'[0-9][\w.#+-]*',
             string=r'".*"', attribute=r"'?[A-Za-z_]+")
NAVIGATION = re.compile(r'<nav aria-label="Ada source correspondence">.*?</nav>', re.S)
AUTHORITY = re.compile(r'<div id="documentation-search-authority"[^>]*>.*?</div>', re.S)
COMMENT = re.compile(r'"(?:[^"\n]|"")*"|(?<![\w)])\'[^\n]\'|--[^\n]*')
# Reserved words after which an apostrophe still opens a literal (all, delta and digits do not).
BEFORE_LITERAL = frozenset(('and', 'case', 'else', 'elsif', 'if', 'in', 'is', 'mod', 'not', 'or', 'range', 'rem',
                            'return', 'then', 'when', 'while', 'xor'))
CALLABLE, INDEXED = ('function', 'procedure'), ('function', 'procedure', 'type', 'subtype')


def serialized(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode()


def compact(source):
    """Ada text without comments or white space."""
    return ''.join(COMMENT.sub(lambda m: '' if m[0].startswith('--') else m[0], source).split())


def plain(markup):
    return html.unescape(re.sub(r'<[^>]+>', '', markup))


def link(href, label, *, native=False):
    return ('<a' + (' class="view-source" target="_top"' if native else '') + ' href="' + html.escape(href, quote=True) +
            '">' + html.escape(label) + '</a>')


class Oracle:
    """GNAT's declarations and the exact specification sources, both independent of either engine.

    ``inventory`` maps package -> GNAT's rows; ``sources`` maps package -> specification text.
    """

    def __init__(self, inventory, sources):
        self.inventory, self.sources = inventory, sources

    def row(self, package, short, line, kind=None):
        rows = [r for r in self.inventory.get(package, ())
                if r['name'] == short and r['line'] == line and r['expected']]
        require(len(rows) == 1 and kind in (None, rows[0]['kind']),
                f'added declaration is not in the independent compiler inventory: {package}.{short} line {line}')
        return rows[0]

    def extent(self, package, line):
        """(leading comment lines, source from the declaration's line up to the next declaration)."""
        lines = self.sources[package].split('\n')
        later = [r['line'] for r in self.inventory[package]
                 if r['line'] > line and r['category'] != 'enumeration literal']
        first = line - 1
        while first and lines[first - 1].strip().startswith('--'):
            first -= 1
        return lines[first:line - 1], '\n'.join(lines[line - 1:min(later, default=len(lines) + 1) - 1])

    def denotes(self, package, line, snippet):
        """The native snippet is the declaration in the source at this line, not merely one of its name."""
        text = compact(plain(snippet))
        return bool(text) and compact(self.extent(package, line)[1]).startswith(text)

    def omission(self, package, row):
        """The one body-omission reason GNAT's record and the declaration's source allow."""
        if row['body'] is not None:
            return 'unsupported-or-unresolved-profile'  # GNAT has a body; the omission must say it is unresolved.
        if row['category'] in ('abstract', 'renaming'):
            return 'specification-'+row['category']
        source = compact(self.extent(package, row['line'])[1]).lower()
        return ('specification-null' if re.match(r'procedure[^;]*isnull;', source) else
                'specification-expression' if source.startswith('function') and 'is(' in source else None)

    def search_text(self, package, line, text):
        """The indexed text is exactly this declaration's source, without then with its comment lines."""
        leading, source = self.extent(package, line)
        for start in range(len(leading) + 1):
            for end in (m.end() for m in re.finditer(';', source)):
                signature = '\n'.join([*leading[start:], source[:end]])
                code = ' '.join(re.sub(r'(?m)^\s*--[^\n]*', '', signature).split())
                if text == code + ' ' + ' '.join(signature.split()):
                    return True
        return False


class Pages:
    """The native API pages of the v0.1.10 publication: the authority for names, anchors and snippets."""

    def __init__(self, old):
        self.package, self.sections = {}, {}
        for name, raw in old.items():
            if re.fullmatch(r'api/[0-9a-f]{64}\.html', name):
                text = raw.decode()
                heading = re.findall(r'<h1>([^<]+)</h1>', text)
                require(len(heading) == 1, 'native page has no unique package heading: '+name)
                package = html.unescape(heading[0])
                require(package not in self.package, 'duplicate native package page: '+package)
                self.package[package] = name
                heads = list(H4.finditer(text))
                for head, following in zip(heads, [*heads[1:], None]):
                    code = CODE.search(text, head.end(), following.start() if following else len(text))
                    require(code is not None and (name, head[1]) not in self.sections, 'invalid native declaration section')
                    self.sections[name, head[1]] = (html.unescape(head[2]), code[2])

    def verify(self, oracle, package, short, line, anchor):
        """The anchor is this package's native section of exactly the declaration at this source line."""
        section = self.sections.get((self.package.get(package), anchor))
        require(section is not None and section[0] == short and oracle.denotes(package, line, section[1]),
                f'added declaration does not denote its native section: {package}.{short} line {line}')


def ticks(text, at):
    """Whether the apostrophe at ``at`` follows a name, literal or closing bracket, so it is a tick."""
    before = re.search(r'(\w+|[)\]"\'])\s*\Z', text[:at])
    return before is not None and before[1].lower() not in BEFORE_LITERAL


def code_markup(name, old, new, pages, oracle):
    """Re-highlighted code: equal text, lexically valid spans, every type link kept, each new one proven."""
    require(plain(old) == plain(new), 'native page text changed: '+name)
    rest = SPAN.sub(lambda m: '' if re.fullmatch(SPANS[m[1]], html.unescape(m[2]), re.S) else m[0], new)
    require('<' not in TYPE.sub('', rest), 'unclassified native code markup: '+name)

    def references(markup):
        return {(len(plain(markup[:m.start()])), *m.groups()) for m in TYPE.finditer(markup)}
    before, after = references(old), references(new)
    require(before <= after, 'a v0.1.10 type link was lost or changed: '+name)

    # A newly linked qualified name replaces its "." span; the link itself is proven below.
    linked = [(at, at + len(html.unescape(label))) for at, _, _, label in after - before]

    def tokens(markup, *kinds):
        found = ((len(plain(markup[:m.start()])), m[1], plain(m[2])) for m in SPAN.finditer(markup) if m[1] in kinds)
        return {t for t in found if not any(start <= t[0] < end for start, end in linked)}

    def overlaps(token, others):
        return any(token[0] < at + len(value) and at < token[0] + len(token[2]) for at, _, value in others)

    # Only an apostrophe that v0.1.10 misread as opening a character literal may be re-highlighted.
    steady = ('keyword', 'number', 'string', 'attribute')
    old_characters, new_characters = tokens(old, 'character'), tokens(new, 'character')
    removed, added = old_characters - new_characters, new_characters - old_characters
    require(tokens(old, *steady) == tokens(new, *steady) and
            all(ticks(plain(old), at) for at, _, _ in removed) and
            all(overlaps(t, removed) for t in added) and
            all(overlaps(t, removed | added) for t in tokens(old, 'operator') ^ tokens(new, 'operator')),
            'unrelated highlighting change: '+name)
    for _, href, identity, label in sorted(after - before):
        page, _, anchor = href.partition('#')
        short = pages.sections.get(('api/'+page, anchor), ('',))[0]
        owners = [p for p, n in pages.package.items() if n == 'api/'+page]
        rows = [r for p in owners for r in oracle.inventory.get(p, ())
                if r['name'] == short and r['expected'] and r['kind'] in ('type', 'subtype')]
        require(len(rows) == 1 and identity == (owners[0]+'.'+short).lower() and
                label.lower() in (short.lower(), identity), 'added type link is not a compiler-proven type: '+href)
        pages.verify(oracle, owners[0], short, rows[0]['line'], anchor)
    return len(after)


def native_page(name, old, new, entries, schema, pages, oracle):
    """Old page + proven code markup + exactly the source links of the verified declarations."""
    bare_old, bare_new = VIEW.sub('', old), VIEW.sub('', new)
    outside = lambda text: CODE.sub(r'\1\3', text)
    require(H4.findall(old) == H4.findall(new), 'native anchors changed: '+name)
    require(outside(bare_old) == outside(bare_new), 'native page text changed: '+name)
    links = sum(code_markup(name, a[2], b[2], pages, oracle)
                for a, b in zip(CODE.finditer(bare_old), CODE.finditer(bare_new), strict=True))
    expected = bare_new
    for e in entries:
        added = link(f"source/{e['source']}.html#L{e['line']}", 'View specification' if schema == 2 else 'View source',
                     native=True)
        if 'body_line' in e:
            added += ' ' + link(f"source/{e['body_source']}.html#L{e['body_line']}", 'View body', native=True)
        marker = (f"<h1>{html.escape(e['name'])}</h1>" if e['anchor'] is None else
                  next(m[0] for m in H4.finditer(expected) if m[1] == e['anchor']))
        require(expected.count(marker) == 1, 'ambiguous native declaration heading: '+name)
        expected = expected.replace(marker, marker + added, 1)
    require(new == expected, 'source links are not exactly those of the verified declarations: '+name)
    return links


def correspondence(page, other, entries, *, reverse=False):
    """The specification/body navigation that these declarations determine."""
    here, there = ('body_line', 'line') if reverse else ('line', 'body_line')
    target = posixpath.relpath(other, posixpath.dirname(page)) + '#L'
    label = 'View specification' if reverse else 'View body'
    items = ''.join(f"<li>{link('#L%d' % e[here], '%s (line %d)' % (e['name'], e[here]))} \u2014 "
                    f"{link(target + str(e[there]), '%s at line %d' % (label, e[there]))}</li>"
                    for e in sorted(entries[1:], key=lambda e: e[here]))
    return ('<nav aria-label="Ada source correspondence"><p>' + link(target + str(entries[0][there]), label) + '</p>' +
            ('<details><summary>Corresponding operations</summary><ul>' + items + '</ul></details>' if items else '') +
            '</nav>')


def source_views(a, b, pages, oracle):
    """Every v0.1.10 entry unchanged and in order; every other entry proven by the compiler and native page."""
    def frame(view):
        return {**view, 'files': [{k: v for k, v in f.items() if k != 'declarations'} for f in view['files']]}
    require(frame(a) == frame(b) and all('nested_packages' not in f for f in b['files']),
            'published source inventory changed')
    added = []
    for before, after in zip(a['files'], b['files'], strict=True):
        package, old, new = after['package'], before['declarations'], after['declarations']
        require([e for e in new if e in old] == old, 'a v0.1.10 destination was lost, moved or reassigned: '+package)
        anchors = [e['anchor'] for e in new]
        require(len(set(anchors)) == len(anchors), 'duplicate published declaration identity: '+package)
        for e in (e for e in new if e not in old):
            owner, _, short = e['name'].rpartition('.')
            row = oracle.row(package, short, e['line'], e['kind'])
            require(owner == package, 'added declaration has another owner: '+e['name'])
            pages.verify(oracle, package, short, e['line'], e['anchor'])
            extra = set(e) - {'kind', 'name', 'line', 'anchor'}
            if b['schema_version'] == 2 and e['kind'] in CALLABLE:
                proven = ((extra == {'body_source', 'body_line'} and row['body'] is not None and
                           [posixpath.relpath(e['body_source'], posixpath.dirname(after['source'])), e['body_line']] ==
                           row['body']) or (extra == {'body_omission'} and e['body_omission'] == oracle.omission(package, row)))
                require(proven, 'added declaration has an unproven body: '+e['name'])
            else:
                require(not extra, 'added declaration has unclassified fields: '+e['name'])
            added.append([package, e['name'], e['line']])
    return added


def search_records(old, new, view, pages, oracle):
    """Every v0.1.10 record unchanged and in order; every other record rebuilt from the oracle."""
    a, b = json.loads(old), json.loads(new)
    require(new == serialized(b) and {**a, 'records': 0} == {**b, 'records': 0}, 'noncanonical or changed search index')
    a, b = a['records'], b['records']
    require([r for r in b if r in a] == a, 'a v0.1.10 search record was lost or changed')
    require(b == sorted(b, key=lambda r: (r['name'].lower(), r['kind'])) and len({r['href'] for r in b}) == len(b),
            'search records are unordered or duplicated')
    names = [r['name'] for r in b]
    ordinals, added = {}, []
    for record in b:
        name = record['name']
        ordinals[name] = ordinals.get(name, 0) + 1
        if record in a:
            continue
        package, _, short = name.rpartition('.')
        page, _, anchor = record['href'].partition('#')
        rows = [r for r in oracle.inventory.get(package, ())
                if r['name'] == short and r['expected'] and r['kind'] in INDEXED]
        require(rows, 'added search record is not in the independent compiler inventory: '+name)
        section = pages.sections.get(('api/'+page, anchor))
        require('api/'+page == pages.package.get(package) and section is not None and section[0] == short,
                'added search record has a wrong destination: '+name)
        rows = [r for r in rows if oracle.denotes(package, r['line'], section[1])]
        total = names.count(name)
        label = name + (f' (overload {ordinals[name]}/{total})' if total > 1 else '')
        require(len(rows) == 1 and set(record) == {'href', 'kind', 'label', 'name', 'text'} and
                record['kind'] == ('operation' if rows[0]['kind'] in CALLABLE else 'symbol') and
                record['label'] == label and oracle.search_text(package, rows[0]['line'], record['text']),
                'added search record does not describe its declaration: '+name)
        added.append([package, name, rows[0]['line']])
    if view is not None:
        indexed = {pages.package[f['package']][4:]+'#'+e['anchor'] for f in view['files']
                   for e in f['declarations'] if e['kind'] in INDEXED}
        require(indexed == {r['href'] for r in b if '#' in r['href']}, 'search records and declarations differ')
    return b, added


def search_authority(payload, records):
    links = ''.join(f'<a href="{html.escape(r["href"], quote=True)}"' +
                    (' target="document-content"' if r['kind'] != 'guide' else '') +
                    f' data-search-name="{html.escape(r["name"], quote=True)}" data-search-kind="{r["kind"]}"></a>'
                    for r in records)
    return ('<div id="documentation-search-authority" hidden data-schema="1" data-sha256="' + sha(payload) +
            f'" data-count="{len(records)}">{links}</div>')


def compare_new_inputs(baseline, candidate, *, schema, oracle):
    """Official v0.1.10 against a candidate for an input v0.1.10 published incompletely.

    Nothing is admitted for being in the candidate: additions are proven by
    ``oracle`` and v0.1.10's native pages, and every other changed byte must be
    what those verified additions determine. Returns the verified additions.
    """
    require(type(schema) is int and schema in (0, 1, 2), 'unknown schema')
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys(), 'publication file inventory changed')
    require(MANIFEST in old and SEARCH in old and INDEX in old, 'missing presentation manifest or search index')
    a = canonical(old, schema)
    b = manifest(new[MANIFEST], CANDIDATE)
    require(new[MANIFEST] == serialized(b), 'noncanonical candidate presentation manifest')
    require(set(a) == set(b) and all(a[k] == b[k] for k in a if k not in
                                     ('enhancer_version', 'counts', 'output_sha256', 'source_view')),
            'unclassified v0.1.11 manifest delta')
    require(a['output_sha256'].keys() == b['output_sha256'].keys() and
            all(h == sha(new[n]) for n, h in b['output_sha256'].items()),
            'candidate presentation manifest does not describe its publication')
    pages = Pages(old)
    view = b.get('source_view')
    added = source_views(a['source_view'], view, pages, oracle) if schema else []
    records, added_search = search_records(old[SEARCH], new[SEARCH], view, pages, oracle)

    entries, navigation = {}, {}
    for f in view['files'] if schema else ():
        entries[pages.package[f['package']]] = [{**e, 'source': f['source']} for e in f['declarations']]
        paired = [e for e in f['declarations'] if 'body_line' in e]
        if paired:
            other = 'api/source/'+paired[0]['body_source']+'.html'
            navigation[f['page']] = correspondence(f['page'], other, paired)
            navigation[other] = correspondence(other, f['page'], paired, reverse=True)
    type_links = 0
    for name in sorted(old.keys() - {MANIFEST, SEARCH}):
        before, after = old[name], new[name]
        if name in pages.package.values():
            type_links += native_page(name, before.decode(), after.decode(), entries.get(name, ()), schema, pages, oracle)
        elif name == INDEX:
            text = before.decode()
            require(len(AUTHORITY.findall(text)) == 1, 'missing search authority')
            require(after.decode() == AUTHORITY.sub(lambda _: search_authority(new[SEARCH], records), text),
                    'index page differs beyond the verified search authority')
        elif name in navigation:
            text = before.decode()
            require(len(NAVIGATION.findall(text)) == 1, 'missing source correspondence: '+name)
            require(NAVIGATION.sub('', text) == NAVIGATION.sub('', after.decode()), 'published source text changed: '+name)
            require(after.decode() == NAVIGATION.sub(lambda _: navigation[name], text),
                    'source correspondence is not that of the verified declarations: '+name)
        else:
            require(before == after, 'unclassified publication delta: '+name)
    counts = dict(a['counts'])
    counts.update(linked_types=type_links, linked_local_types=type_links - counts['linked_external_types'])
    if schema:
        published = [e for f in view['files'] for e in f['declarations']]
        counts['source_links'] = len(published)
        if schema == 2:
            counts.update(body_operation_links=sum('body_line' in e and e['anchor'] is not None for e in published),
                          body_operation_omissions=sum('body_omission' in e for e in published))
    require(b['counts'] == counts, 'manifest counts are not those of the verified publication')
    preserved = sum(len(f['declarations']) for f in a['source_view']['files']) if schema else 0
    return dict(schema=schema, files=len(old), changed_files=sorted(n for n in old if old[n] != new[n]),
                preserved_destinations=preserved, added_destinations=sorted(added),
                preserved_search_records=len(records) - len(added_search), added_search_records=len(added_search))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'candidate'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--authority', choices=('official', 'frozen'), required=True)
    parser.add_argument('--schema', type=int, choices=(0, 1, 2), required=True)
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2, sort_keys=True))
