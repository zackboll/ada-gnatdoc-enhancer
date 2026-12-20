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


@dataclass
class NativeSite:
    api: Path
    index: str
    original_css: bytes
    pages: dict[str, NativePage]
    nav_entries: list[tuple[str, str]]
    profile_matches: list[dict]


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
            unexpected = [s.name for s in page.sections if s.anchor not in used]
            require(not unexpected, f'unsupported native nested declaration: {package.name}: {unexpected}')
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
