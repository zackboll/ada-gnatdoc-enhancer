#!/usr/bin/env python3
"""Compare complete v0.1.12 publications to either pinned v0.1.11 authority.

``compare`` is the contract for every input that v0.1.11 already publishes,
schema-1 generic instances included: only the serialized release-version line of
``api/presentation.json`` may differ. Against frozen merged main it holds for
every input.

``compare_matrices`` is the official-v0.1.11 contract for qualified fixed
matrices (PR #58 and PR #66). Its baseline is the official publication of the
same corpus and pins, either without ``[generic_instances]`` (v0.1.11 rejects
these records) or with the schema-1 record v0.1.11 accepts. Only these differ:

* one instance summary per instance page, whose destinations are the template,
  member, element and Mat-copy targets of the compiled source and native pages;
* instance type links in declarations, exactly the ones GNAT resolves, keeping
  every baseline link;
* the index's hidden instance metadata and the official instance router;
* the counts and hashes those changes determine, and the version line.

The oracle is GNAT's cross-reference and the Ada sources. No candidate bytes
ever authorize a difference.
"""
import argparse
import collections
import html
import json
from pathlib import Path
import re

from compare_release_0110_0111 import release_transition as previous_transition
from compare_release_016_017 import files, require
from compare_release_017_018 import MANIFEST, manifest, replace_once, sha


RELEASED, CANDIDATE = '0.1.11', '0.1.12'
OLD = b'  "enhancer_version": "0.1.11",\n'
NEW = b'  "enhancer_version": "0.1.12",\n'
INDEX = 'api/index.html'
NAVIGATION = 'api/gnatdoc-navigation.js'
ANCHOR = 'instance-members-summary'
# Template package -> (array type, numeric formals, members in declaration order).
TEMPLATES = {'opencv.core.vectors': ('Vector', ('Length',), ('Component_Index', 'Vector')),
             'opencv.core.fixed_matrices': ('Matrix', ('Row_Count', 'Column_Count'),
                                            ('Row_Index', 'Column_Index', 'Matrix'))}
INSTANCE_LINK = re.compile(r'<a class="type-reference" href="([^"<>]+)" '
                           r'data-type="([a-z0-9_.]+\.(?:vector|matrix))">([A-Za-z0-9_.]+)</a>')
SUMMARY = re.compile(r'<section class="generic-instance-summary" id="instance-members-summary">.*?</section>', re.S)
METADATA = re.compile(r'<div id="instance-reference-navigation" hidden>.*?</div>', re.S)
HEADING = re.compile(r'<h1>(.*?)</h1>', re.S)
NATIVE_SECTION = re.compile(r'<h4 id="?([0-9a-f]+)"?>([^<]*)</h4>')
SNIPPET = re.compile(r'<pre[^>]*>(.*?)</pre>', re.S)
CONTEXT = '<h2 id=compilation-units>'
DESCRIPTION = '<h2>Description</h2>'
SEARCH_AUTHORITY = '<div id="documentation-search-authority"'
ADA_TOKEN = re.compile(r'"[^"\n]*"|\w+|\S')
REFERENCE = re.compile(r'(?:(\d+)\|)?(\d+)([A-Za-z<>=^])(\d+)(?:\[(?:(\d+)\|)?(\d+)[^\]]*\])?')


def advance(raw):
    """The exact v0.1.11 -> v0.1.12 transition of one canonical serialized manifest."""
    return replace_once(raw, OLD, NEW)


def release_transition(raw, release):
    """``compare_release_0110_0111.release_transition``, extended to v0.1.12.

    Used by the BODY projections, whose baselines are frozen v0.1.9 engines.
    """
    if release == CANDIDATE:
        return advance(previous_transition(raw, RELEASED))
    return previous_transition(raw, release)


def serialized(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode()


def canonical(publication, version):
    """The parsed manifest of one publication: canonical, of this version and describing its files."""
    value = manifest(publication[MANIFEST], version)
    require(publication[MANIFEST] == serialized(value), 'noncanonical presentation manifest')
    require(all(n in publication and h == sha(publication[n]) for n, h in value['output_sha256'].items()),
            'presentation manifest does not describe its publication')
    return value


def compare(baseline, candidate, *, authority, schema):
    """Exact version-only parity of two independently reconstructed publications."""
    require(authority in ('official', 'frozen') and type(schema) is int and schema in (0, 1, 2),
            'unknown compatibility authority or schema')
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys(), 'publication file inventory changed')
    require(MANIFEST in old, 'missing presentation manifest')
    a = canonical(old, RELEASED)
    b = manifest(new[MANIFEST], CANDIDATE)
    for value in (a, b):
        require(value.get('source_view', {}).get('schema_version', 0) == schema, 'unexpected source-view schema')
    wanted = dict(old)
    wanted[MANIFEST] = advance(wanted[MANIFEST])
    differences = sorted(n for n in old if new[n] != wanted[n])
    require(not differences, 'unclassified v0.1.12 publication delta: '+repr(differences))
    return dict(authority=authority, schema=schema, files=len(old),
                changed_files=sorted(n for n in old if old[n] != new[n]),
                baseline_sha256={n: sha(v) for n, v in old.items()},
                candidate_sha256={n: sha(v) for n, v in new.items()})


def compiler_references(objects):
    """(source file, line, column) -> the fixed-array instance that GNAT resolved there."""
    arrays = {t.replace('.', '-')+'.ads': kind for t, (kind, _, _) in TEMPLATES.items()}
    found = {}
    for ali in sorted(Path(objects).glob('*.ali')):
        lines = ali.read_text(encoding='latin-1').splitlines()
        units = [line.split()[1] for line in lines if line.startswith('D ')]
        current = entity = unit = None
        for line in lines:
            if line.startswith('X '):
                current, entity = units[int(line.split()[1]) - 1], None
                continue
            if current not in arrays:
                continue
            if line.startswith('. '):
                rest = line[2:]
            else:
                header, _, rest = line.partition(' ')
                entity = re.match(r'\d+\w\d+.([A-Za-z_]+)', header)
                entity, unit = entity and entity[1], None
            if entity != arrays[current]:
                continue
            for match in REFERENCE.finditer(rest):
                if match[1]:
                    unit = units[int(match[1]) - 1]
                if not match[6]:
                    continue
                instance = units[int(match[5]) - 1] if match[5] else current
                key = (unit or current, int(match[2]), int(match[4]))
                value = instance.removesuffix('.ads').replace('-', '.')
                require(found.setdefault(key, value) == value, f'conflicting GNAT reference {key}')
    return found


def source_tokens(text):
    tokens = []
    for number, line in enumerate(text.split('\n'), 1):
        code = re.sub(r'"[^"\n]*"|--.*', lambda m: '' if m[0].startswith('--') else m[0], line)
        tokens += [(m[0].lower(), number, m.start() + 1) for m in ADA_TOKEN.finditer(code)]
    return tokens


class Oracle:
    """What GNAT resolved and what the specifications say, independent of every engine.

    ``sources`` maps specification file names to text; ``references`` is
    ``compiler_references`` of the same sources.
    """

    def __init__(self, sources, references):
        self.sources, self.references = sources, references
        self.instances, self.conversions, self.names = {}, {}, {}
        code = [re.sub(r'--.*', '', sources[name]) for name in sorted(sources)]
        for text in code:
            for match in re.finditer(r'\bpackage\s+([\w.]+)\s+is\s+new\s+([\w.]+)\s*\(([^()]*)\)\s*;', text, re.I):
                if match[2].lower() not in TEMPLATES:
                    continue
                actuals = {n.strip().lower(): v.strip() for n, v in
                           (part.split('=>') for part in match[3].split(','))}
                require(match[1].lower() not in self.instances, 'duplicate instantiation: '+match[1])
                self.instances[match[1].lower()] = (match[1], match[2].lower(), actuals)
        for text in code:
            for declared in re.findall(r'\bpackage\s+([\w.]+)\s+is\b', text, re.I):
                self.names[declared.lower()] = declared
        for text in code:
            owner = re.search(r'\bpackage\s+([\w.]+)\s+is\b', text, re.I)
            for match in re.finditer(r'\bfunction\s+To_Mat\s*\(\s*Value\s*:\s*([\w.]+)\.Matrix\s*\)\s*'
                                     r'return\s+Mat\s*;', text, re.I):
                require(owner is not None and self.conversions.setdefault(match[1].lower(), owner[1]) == owner[1],
                        'ambiguous Mat-copy source relationship: '+match[1])
        require(self.instances, 'oracle has no fixed-array instance')
        require(set(self.conversions) <= set(self.instances), 'Mat-copy operation of an unknown instance')

    @classmethod
    def compiled(cls, source_dir, objects):
        sources = {p.name: p.read_text(encoding='utf-8') for p in sorted(Path(source_dir).glob('*.ads'))}
        return cls(sources, compiler_references(objects))

    def declaration(self, package, plain):
        """GNAT's instance references inside the one source declaration that this native snippet renders.

        ``None`` if no unique declaration matches the snippet."""
        name = package.lower().replace('.', '-')+'.ads'
        require(name in self.sources, 'page without specification: '+package)
        tokens = source_tokens(self.sources[name])
        words = [t[0] for t in tokens]
        wanted = [m[0].lower() for m in ADA_TOKEN.finditer(plain)]
        while wanted and wanted[-1] == ';':
            wanted.pop()
        starts = [i for i in range(len(words) - len(wanted) + 1) if words[i:i + len(wanted)] == wanted
                  and words[i + len(wanted):i + len(wanted) + 1] in ([';'], ['with'])]
        if len(starts) != 1:
            return None
        found = []
        for _, line, column in tokens[starts[0]:starts[0] + len(wanted)]:
            instance = self.references.get((name, line, column))
            if instance:
                require(instance in self.instances, 'GNAT reference to an unknown instance: '+instance)
                found.append(instance + '.' + TEMPLATES[self.instances[instance][1]][0].lower())
        return found


def unlinked(text):
    """The page as rendered without its instance links."""
    return INSTANCE_LINK.sub(lambda m: m[3].replace('.', '<span class="ada-operator">.</span>'), text)


def native_pages(publication):
    """Native package name -> API page file name, from each page's own heading."""
    pages = {}
    for name, value in publication.items():
        if re.fullmatch(r'api/[0-9a-f]+\.html', name):
            title = HEADING.search(value.decode())
            require(title is not None and html.unescape(title[1]).lower() not in pages, 'ambiguous native page: '+name)
            pages[html.unescape(title[1]).lower()] = name[4:]
    return pages


def native_anchor(publication, pages, package, entity):
    """The one native declaration section of ``entity`` on this package's page."""
    require(package.lower() in pages, 'missing native page: '+package)
    text = publication['api/' + pages[package.lower()]].decode()
    found = [a for a, n in NATIVE_SECTION.findall(text) if n.lower() == entity.lower()]
    require(len(found) == 1, f'ambiguous native declaration: {package}.{entity}')
    return found[0]


def expected_summary(publication, pages, oracle, key):
    """The one summary these sources and native pages determine, rebuilt without any engine.

    Returns its exact text and its number of links.
    """
    name, template, actuals = oracle.instances[key]
    kind, formals, members = TEMPLATES[template]
    element = actuals['element_type']
    owner = 'OpenCV.Core' if element == 'Float16_Value' else 'OpenCV'
    links = []

    def link(destination, label):
        links.append(destination)
        return '<a href="' + html.escape(destination, quote=True) + '">' + html.escape(label) + '</a>'

    def declaration(package, entity, label):
        return link(pages[package.lower()] + '#' + native_anchor(publication, pages, package.lower(), entity), label)

    template_link = link(pages[template], oracle.names[template])
    args = [('Element_Type', declaration(owner, element, owner + '.' + element))]
    args += [(f, str(int(actuals[f.lower()]))) for f in formals]
    sizes = [int(actuals[f.lower()]) for f in formals]
    if kind == 'Vector':
        length, = sizes
        meanings = [f'Natural range 0 .. {length - 1}',
                    f'Array of {length} {element} components, indexed by Component_Index']
    else:
        rows, columns = sizes
        meanings = [f'Natural range 0 .. {rows - 1}', f'Natural range 0 .. {columns - 1}',
                    f'{rows} \u00d7 {columns} array of {element} elements, indexed by (Row_Index, Column_Index)']
    member_rows = ''.join('<tr><th scope="row">' + declaration(template, member, member) + '</th><td>' +
                          html.escape(meaning) + '</td></tr>' for member, meaning in zip(members, meanings))
    text = ('<section class="generic-instance-summary" id="' + ANCHOR + '"><h2>Instantiated Members</h2>'
            '<p>Explanatory instantiated equivalents, not additional source declarations.</p>'
            '<p>Instance: ' + html.escape(name) + '</p><p>Generic template: ' + template_link + '</p>'
            '<h3>Actual generic arguments</h3><table><thead><tr><th scope="col">Formal</th>'
            '<th scope="col">Actual</th></tr></thead><tbody>' +
            ''.join('<tr><th scope="row">' + f + '</th><td>' + a + '</td></tr>' for f, a in args) +
            '</tbody></table><h3>Instantiated members</h3>'
            '<p>Member links lead to the generic template declarations, not native instance-member declarations.</p>'
            '<table><thead><tr><th scope="col">Member</th><th scope="col">Meaning</th></tr></thead><tbody>' +
            member_rows + '</tbody></table>'
            '<p>This is an ordinary Ada array, not a cv::Mat. Assignment follows Ada value semantics '
            'for the actual element type; this generic introduces no native handle. '
            'Ada array assignment is distinct from OpenCV Mat storage ownership.</p>')
    if kind == 'Vector':
        text += ('<p>With the corresponding typed OpenCV APIs, each vector value represents one '
                 'complete multi-channel element. Component indices specify channel positions, '
                 'not semantic channel names.</p>')
    elif key in oracle.conversions:
        conversion = oracle.conversions[key]
        text += ('<p>The separate ' + link(pages[conversion.lower()], conversion) +
                 ' package copies between this array and Mat storage; it does not imply shared native storage.</p>')
    if element == 'Float16_Value':
        text += ('<p>Float16_Value stores exact IEEE-754 binary16 encodings. Stored representation '
                 'and numerical interpretation are distinct; numeric conversion uses To_Float32/To_Float16.</p>')
    return (text + '</section>').encode('ascii', 'xmlcharrefreplace').decode('ascii'), len(links)


def declaration_page(name, old, new, oracle, destinations):
    """Only instance links differ, every baseline link is kept and each declaration's links are GNAT's."""
    require(unlinked(old) == unlinked(new), 'unclassified v0.1.12 publication delta: '+name)
    package = html.unescape(HEADING.search(old)[1])
    before, after = (re.split(r'(?=<h4 )', text) for text in (old, new))
    require(not INSTANCE_LINK.search(before[0]) and not INSTANCE_LINK.search(after[0]),
            'instance link outside a declaration: '+name)
    added = unmatched = 0
    for previous, section in zip(before[1:], after[1:], strict=True):
        code, former = SNIPPET.search(section), SNIPPET.search(previous)
        code, former = code[1] if code else '', former[1] if former else ''
        got = INSTANCE_LINK.findall(code)
        require(len(got) == len(INSTANCE_LINK.findall(section)), 'instance link outside a declaration: '+name)
        if not code:
            continue
        plain = html.unescape(re.sub(r'<[^>]+>', '', code))
        expected = oracle.declaration(package, plain)
        if expected is None:
            require(not got and not re.search(r'\.(?:Vector|Matrix)\b', plain),
                    'unverified instance type in an unmatched declaration: '+name)
            unmatched += 1
            continue
        require([g[1] for g in got] == expected,
                f'instance links are not those GNAT resolves: {name}: {[g[1] for g in got]} != {expected}')
        for href, identity, label in got:
            require(identity.endswith(label.lower()) and href == destinations[identity],
                    'wrong instance destination: '+name)
        remaining = iter(got)
        require(all(any(link == other for other in remaining) for link in INSTANCE_LINK.findall(former)),
                'a v0.1.11 instance link was lost, moved or reassigned: '+name)
        added += len(got) - len(INSTANCE_LINK.findall(former))
    return added, unmatched


def compare_matrices(baseline, candidate, *, oracle, navigation):
    """The exact official-v0.1.11 contract for qualified fixed matrices; see the module documentation.

    ``navigation`` is the official v0.1.11 instance router for this configuration.
    """
    old, new = files(baseline), files(candidate)
    require(old.keys() == new.keys(), 'publication file inventory changed')
    a, b = canonical(old, RELEASED), manifest(new[MANIFEST], CANDIDATE)
    require(new[MANIFEST] == serialized(b), 'noncanonical candidate presentation manifest')
    require(set(a) == set(b) and all(a[k] == b[k] for k in a if k not in
                                     ('enhancer_version', 'counts', 'output_sha256')),
            'unclassified v0.1.12 manifest delta')
    require(a['output_sha256'].keys() == b['output_sha256'].keys() and
            all(h == sha(new[n]) for n, h in b['output_sha256'].items()),
            'candidate presentation manifest does not describe its publication')
    pages = native_pages(old)
    require(pages == native_pages(new), 'native page inventory changed')
    require(set(oracle.instances) <= set(pages), 'an instance has no native page')
    destinations = {key + '.' + TEMPLATES[t][0].lower(): pages[key] + '#' + ANCHOR
                    for key, (_, t, _) in oracle.instances.items()}
    instance_pages = {'api/' + pages[key]: key for key in oracle.instances}
    summarized = a['counts'].get('qualified_generic_instances', 0)
    require(summarized in (0, len(oracle.instances)), 'baseline has another instance inventory')
    metadata = ('<div id="instance-reference-navigation" hidden>' + ''.join(
        f'<a href="{href}" data-instance="{identity}"></a>'
        for identity, href in sorted(destinations.items())) + '</div>')
    native = {'api/' + page for page in pages.values()}
    added = unmatched = links = 0
    for name in sorted(old.keys() - {MANIFEST}):
        before, after = old[name], new[name]
        if name == INDEX:
            text = before.decode()
            if not summarized:
                # Search adds its authority block after this metadata, so it follows it.
                following = SEARCH_AUTHORITY if SEARCH_AUTHORITY in text else CONTEXT
                require(not METADATA.search(text) and text.count(following) == 1, 'unexpected baseline index')
                text = text.replace(following, metadata + following, 1)
            require(METADATA.findall(text) == [metadata] and after.decode() == text,
                    'index differs beyond the verified instance metadata')
        elif name == NAVIGATION:
            require(after == navigation and (not summarized or before == navigation),
                    'navigation is not the official v0.1.11 instance router')
        elif name in instance_pages:
            key, text = instance_pages[name], before.decode()
            sections = SUMMARY.findall(after.decode())
            require(len(sections) == 1, 'missing or duplicated instance summary: '+name)
            wanted, count = expected_summary(old, pages, oracle, key)
            require(sections[0] == wanted, 'instance summary is not the one the sources determine: '+name)
            if not summarized:
                require(not SUMMARY.search(text) and text.count(DESCRIPTION) == 1, 'unexpected baseline instance page')
                text = text.replace(DESCRIPTION, sections[0] + DESCRIPTION, 1)
            require(after.decode() == text, 'instance page differs beyond its summary: '+name)
            links += count
        elif name in native:
            # Every declaration of every page, changed or not: a missing link is a failure too.
            page_added, page_unmatched = declaration_page(name, before.decode(), after.decode(), oracle, destinations)
            added += page_added
            unmatched += page_unmatched
        else:
            require(before == after, 'unclassified v0.1.12 publication delta: '+name)
    counts = dict(a['counts'])
    counts['linked_types'] += added
    counts['linked_local_types'] += added
    if not summarized:
        templates = [t for _, t, _ in oracle.instances.values()]
        kinds = collections.Counter(templates)
        counts.update(
            qualified_generic_instances=len(templates), presentation_only_anchors=len(templates),
            vector_summaries=kinds['opencv.core.vectors'], matrix_summaries=kinds['opencv.core.fixed_matrices'],
            generic_summary_links=links, generic_template_links=len(templates),
            generic_actual_type_links=len(templates),
            generic_member_links=sum(len(TEMPLATES[t][2]) for t in templates),
            generic_conversion_package_links=len(oracle.conversions),
            native_instance_member_declarations=0, unsupported_instances=[])
    require(b['counts'] == counts, 'manifest counts are not those of the verified publication')
    return dict(files=len(old), changed_files=sorted(n for n in old if old[n] != new[n]),
                instances=len(oracle.instances), summaries_added=0 if summarized else len(oracle.instances),
                type_links_added=added, unmatched_unlinked_declarations=unmatched)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('baseline', 'candidate'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--authority', choices=('official', 'frozen'), required=True)
    parser.add_argument('--schema', type=int, choices=(0, 1, 2), required=True)
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2, sort_keys=True))
