"""GNATdoc 26 native page discovery and public source reconciliation."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config
from .errors import EnhancementError, UnsupportedStructure
from .inventory import Declaration, Package, direct_callables
from .profiles import reconcile
from .util import PAGE_NAME, digest, require, regular

HEADING = re.compile(r'<h1>([^<]+)</h1>')
SECTION = re.compile(r'<h4 id=(?:"([a-f0-9]{64})"|([a-f0-9]{64}))>([^<]+)</h4>\s*<pre class=ada-code-snippet><code>(.*?)</code></pre>', re.S)
NATIVE_ITEM = re.compile(r'<a href=(?:"([a-f0-9]{64}\.html)"|([a-f0-9]{64}\.html)) target=document-content>([^<]+)</a>')
ENTITIES = re.compile(r'<h3>([^<]+)</h3><ul>((?:<li><a href=(?:"[^"<>]+"|[^\s"<>]+)>[^<]+</a>)*)</ul>')
ENTITY = re.compile(r'<li><a href=(?:"([^"<>]+)"|([^\s"<>]+))>([^<]+)</a>')
# GNATdoc 26.0.0 `unit.xhtml` lists every documented entity of a package
# under one of these headings. A callable, type or subtype is one that the
# source inventory supports and must reconcile; the others are not inventoried.
SUPPORTED_CATEGORIES = frozenset(('Simple Types', 'Array Types', 'Record Types', 'Interface Types',
                                  'Tagged Types', 'Access Types', 'Subtypes', 'Subprograms'))
OTHER_CATEGORIES = frozenset(('Generic formal parameters', 'Exceptions', 'Task Types and Tasks',
                              'Protected Types and Protected Objects', 'Constants', 'Variables',
                              'Entries', 'Generic Instantiations'))
# An identifier: an operator such as "+" is documented but not inventoried.
NAME = re.compile(r'[A-Za-z](?:_?[A-Za-z0-9])*\Z')


@dataclass(frozen=True)
class Section:
    anchor: str
    name: str
    code: str


@dataclass
class NativePage:
    path: Path
    package: str
    sections: list[Section]
    original: str
    nested_declarations: dict[str, Declaration] = field(default_factory=dict)
    declarations: dict[str, Declaration] = field(default_factory=dict)


@dataclass
class NativeSite:
    api: Path
    index: str
    original_css: bytes
    pages: dict[str, NativePage]
    nav_entries: list[tuple[str, str]]
    profile_matches: list[dict]


def native_declarations(page: NativePage) -> dict[str, str] | None:
    """The callables, types and subtypes GNATdoc documents: anchor to category.

    This is native evidence, independent of the source inventory: GNATdoc's
    own entity list, checked against the page's declarations. Operators and
    generic declarations are not inventoried and are left out. None for a
    page without GNATdoc 26's entity list, such as a synthetic fixture.
    """
    sections = {s.anchor: s for s in page.sections}
    text = page.original
    if '<h2>Entities</h2>' not in text:
        return None
    require(text.count('<h2>Entities</h2>') == 1 and text.count('<h2>Description</h2>') == 1 and
            text.index('<h2>Entities</h2>') < text.index('<h2>Description</h2>'),
            f"unsupported native entity list: {page.package}")
    region = text[text.index('<h2>Entities</h2>') + len('<h2>Entities</h2>'):text.index('<h2>Description</h2>')]
    blocks = list(ENTITIES.finditer(region))
    require(''.join(m[0] for m in blocks) == region, f"unsupported native entity list: {page.package}")
    listed = {}
    for block in blocks:
        category = html.unescape(block[1])
        require(category in SUPPORTED_CATEGORIES | OTHER_CATEGORIES,
                f"unknown native entity category: {page.package}: {category}")
        for item in ENTITY.finditer(block[2]):
            href, name = html.unescape(item[1] or item[2]), html.unescape(item[3])
            if PAGE_NAME.fullmatch(href) and category in ('Task Types and Tasks',
                                                          'Protected Types and Protected Objects'):
                continue  # Documented on a page of its own; not inventoried.
            anchor = href[1:]
            require(re.fullmatch(r'#[a-f0-9]{64}', href) and anchor not in listed and anchor in sections and
                    sections[anchor].name == name,
                    f"native entity list differs from the page's declarations: {page.package}.{name}")
            listed[anchor] = category
    require(set(listed) == set(sections), f"native declaration missing from the entity list: {page.package}")
    return {anchor: category for anchor, category in listed.items() if category in SUPPORTED_CATEGORIES and
            NAME.match(sections[anchor].name) and not re.match(r'\s*generic\b', sections[anchor].code, re.I)}


def snapshot(config: Config, site: Path) -> NativeSite:
    from .inventory import packages
    api = site / 'api'
    regular(api / 'index.html'); regular(api / 'gnatdoc.css')
    source = packages(config)
    excluded = {key: reason for pkg in source.values() for key, reason in pkg.excluded_nested.items()}
    exact = config.source_view.get('schema_version') == 2

    def read(path):
        return (regular(path).read_bytes().decode('utf-8') if exact else
                regular(path).read_text(encoding='utf-8'))

    records = {}
    for path in sorted(api.glob('*.html')):
        if path.name == 'index.html': continue
        require(PAGE_NAME.fullmatch(path.name) is not None, f"unknown native HTML filename: {path.name}")
        original = read(path)
        heading = HEADING.findall(original)
        require(len(heading) == 1, f"invalid native package h1: {path.name}")
        name = html.unescape(heading[0])
        key = name.lower()
        require(key not in excluded, f'unsupported native nested package {name}: {excluded.get(key)}')
        require(key in source and key not in records, f"unrecognized or duplicated native package: {name}")
        package = source[key]
        if package.scope is not None:
            require(name == package.name and path.name == digest(key.encode()) + '.html',
                    f'native package destination differs from source owner: {name}')
        sections = [Section(m[1] or m[2], html.unescape(m[3]), html.unescape(m[4]))
                    for m in SECTION.finditer(original)]
        require(len({x.anchor for x in sections}) == len(sections), f"duplicate native declaration anchors: {name}")
        records[key] = NativePage(path, name, sections, original)
    require(set(records) == set(source), f"source/native package mismatch: {sorted(set(records) ^ set(source))}")
    index = read(api / 'index.html')
    # Parse native links; tagged-type entries may share the same page and carry
    # fragments, hence only compare the compilation-units list.
    nav_body = index.split('<h2 id=tagged-types>', 1)[0]
    nav_items = [(html.unescape(x[2]), x[0] or x[1]) for x in NATIVE_ITEM.findall(nav_body)]
    require(len(nav_items) == len(records), "incomplete native compilation-unit navigation")
    expected = {(p.package.lower(), p.path.name) for p in records.values()}
    require({(name.lower(), target) for name,target in nav_items} == expected,
            "native navigation package destinations mismatch")
    require(len({name.lower() for name,_ in nav_items}) == len(nav_items), "duplicate native navigation name")
    require('iframe name=document-content' in index, "missing GNATdoc document-content frame")
    # Validate supported original declaration profiles against the Ada source.
    # A same-named but different overload is never accepted as equivalent.
    profile_matches=[]
    for key, package in source.items():
        page=records[key]
        categories = None
        if package.parent is not None:
            from .nested_packages import check_anchor, check_category, entity_categories
            from .formal_packages import failure, has_formal_packages
            reason = failure(package, source) if has_formal_packages(package) else None
            require(reason is None, f'unsupported formal package in {package.name}: {reason}')
            categories = entity_categories(page)
            require((package.name, page.path.name) in nav_items,
                    f'native nested index spelling or destination mismatch: {package.name}')
        callables=direct_callables(package)
        used=set()
        for decl in package.declarations:
            found=[]
            for section in page.sections:
                if section.name.lower()!=decl.name.lower():continue
                projection=reconcile(decl.signature,section.code,callables,package.reserved,package.name)
                if projection is not None:found.append((section,projection))
            require(len(found)==1,
                    f"native declaration profile unmatched or swapped: {package.name}.{decl.name} at {decl.line}; "
                    "requires unique exact or supported source-verified profile (unsupported/ambiguous projection rejected)")
            section,projection=found[0]
            page.declarations[section.anchor] = decl
            if categories is not None:
                check_category(package, decl, categories[section.anchor])
                check_anchor(package, decl, section.anchor, source)
                page.nested_declarations[section.anchor] = decl
            require(section.anchor not in used,
                    f"ambiguous source declarations share native anchor: {package.name}.{decl.name}")
            used.add(section.anchor)
            if projection.rule!='exact':
                profile_matches.append({'package':package.name,'name':decl.name,'line':decl.line,
                    'page':page.path.name,'anchor':section.anchor,'rule':projection.rule,
                    'hidden_literals':projection.hidden_literals,
                    'omitted_source_tokens':list(projection.omitted_source_tokens),
                    'source_target':(package.name+'.'+projection.target_name if projection.target_name else None),
                    'omitted_text_ownership':'source only; not visibly rendered by GNATdoc'})
                if projection.lone_commas:
                    # Rendered by GNATdoc, absent from the source, left as they are.
                    profile_matches[-1]['renderer_lone_comma_lines']=projection.lone_commas
        if categories is not None:
            # A nested page: every native section, formals included, is owned.
            unexpected = [s.name for s in page.sections if s.anchor not in used]
            require(not unexpected, f'unsupported native nested declaration: {package.name}: {unexpected}')
        # The converse: no callable, type or subtype that GNATdoc documents is
        # silently absent from the source inventory, and so from source links
        # and search. Neither side is derived from the other.
        documented=native_declarations(page)
        lost=[s.name for s in page.sections
              if documented is not None and s.anchor in documented and s.anchor not in used]
        require(not lost,
                f"public declarations documented by GNATdoc are missing from the source inventory: "
                f"{package.name}: {', '.join(lost)}" +
                (f" (declaration boundaries not established: {package.inventory_error})"
                 if package.inventory_error else ''))
        # A failed inventory is never published as an empty one, whatever the page
        # lists: a page without sections or without an entity list is no evidence
        # that the package declares nothing. Only a successful inventory may be empty.
        require(package.inventory_error is None,
                f"declaration boundaries not established: {package.name}: {package.inventory_error}")
    return NativeSite(api, index, (api / 'gnatdoc.css').read_bytes(), records, nav_items, profile_matches)


def verified_types(site: NativeSite, source: dict[str, Package]) -> dict[str, tuple[Path, str]]:
    """Source and GNATdoc must independently support each type destination."""
    result = {}
    for key, page in site.pages.items():
        pkg = source[key]
        for name, declaration in pkg.public_types.items():
            matches = [s for s in page.sections if s.name.lower() == name and
                       re.match(r'^\s*(?:type|subtype)\s+'+re.escape(name)+r'\b', s.code, re.I)]
            require(len(matches) == 1, f"type declaration lacks unique real GNATdoc anchor: {pkg.name}.{name}")
            result[f"{key}.{name}"] = (page.path, matches[0].anchor)
    return result
