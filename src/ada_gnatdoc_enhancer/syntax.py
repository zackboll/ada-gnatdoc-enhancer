"""Deterministic GNATdoc Ada lexical highlighting and source-backed type links.

Inspired by the Apache-2.0 OpenCV Core/Imgproc/Geometry enhancers. This module
keeps native source text, HTML entities, GNATdoc ids and hyperlink markup intact.
"""
from __future__ import annotations

import html
import re
from functools import lru_cache
from pathlib import Path

from .config import Config
from .errors import EnhancementError
from .inventory import Package
from .language import RESERVED
from .native_html import NativeSite
from .source_lexer import tick_after_lexeme
from .util import IDENT, QNAME, digest, require

LEXEME = re.compile(
    r'(?P<comment>--[^\n]*)|(?P<string>"(?:[^"\n]|"")*")|'
    r"(?P<character>'[^\n]')|(?P<attribute>'[A-Za-z][A-Za-z0-9_]*)|"
    r'(?P<number>[0-9][0-9_]*\#[0-9A-Fa-f_]+(?:\.[0-9A-Fa-f_]+)?\#'
    r'(?:[Ee][+-]?[0-9][0-9_]*)?|[0-9][0-9_]*(?:\.(?!\.)[0-9][0-9_]*)?'
    r'(?:[Ee][+-]?[0-9][0-9_]*)?)|'
    r'(?P<identifier>[A-Za-z][A-Za-z0-9_]*)|'
    r'(?P<operator>:=|=>|\.\.|\*\*|/=|<=|>=|<>|[&+*/=<>:;,.()|\-])')
TYPE_LINK = re.compile(r'<a class="type-reference" href="([^"<>]+)" data-type="([A-Za-z0-9_.]+)"(?: target="_top")?>([^<>]+)</a>')
SPAN = re.compile(r'<span class="ada-(?:keyword|number|string|character|attribute|comment|operator)">([^<]*)</span>')
CODE = re.compile(r'(<pre class=ada-code-snippet><code>)(.*?)(</code></pre>)', re.S)
SIMPLE_TYPE = re.compile(r'^'+QNAME+'$', re.I)
TYPE_MARK = re.compile(
    r'(?<![\w.])(?:return|of|\bis\s+(?:new|access|not\s+null\s+access)|:\s*(?:not\s+null\s+)?(?:aliased\s+)?(?:(?:in\s+out|in|out|access|constant)\s+)*)\s*('
    + QNAME + r')\b', re.I)
# A complete declaration snippet, not arbitrary "is Name" syntax. Attributes,
# null exclusions and other unsupported subtype indications remain unguessed.
SUBTYPE_BASE = re.compile(
    r'^\s*subtype\s+' + IDENT + r'\s+is\s+(' + QNAME +
    r')(?=\s*(?:;|\(|\brange\b))', re.I)
STANDARD = frozenset('integer natural positive boolean float long_float long_long_float string wide_string duration character wide_character interfaces'.split())


def escaped_offsets(raw: str):
    text, starts, ends = [], [], []
    for m in re.finditer(r'&(?:#[0-9]+|#x[0-9a-fA-F]+|[A-Za-z0-9]+);|.', raw, re.S):
        for char in html.unescape(m.group()):
            text.append(char); starts.append(m.start()); ends.append(m.end())
    return ''.join(text), starts, ends


def plain(raw: str):
    value = SPAN.sub(lambda m:m[1], raw)
    value = TYPE_LINK.sub(lambda m:m[3], value)
    require('<' not in value,
            "unsupported or nested HTML tags inside Ada declaration snippet")
    return html.unescape(value)


def highlighted(raw: str, reserved: frozenset[str] = RESERVED):
    original = plain(raw)
    # The last significant lexeme, across type links: an apostrophe after a
    # name, literal or closing bracket is a tick, by the source lexer's rule.
    previous = [None]

    def tick():
        return previous[0] is not None and tick_after_lexeme(previous[0][1], reserved)

    def interval(piece):
        text,starts,ends = escaped_offsets(piece)
        adds=[];at=0
        while match := LEXEME.search(text, at):
            gap = text[at:match.start()].strip()
            if gap: previous[0] = ('other', gap[-1])
            kind=match.lastgroup
            if kind=='character' and tick():
                # Character'('A'): the tick stays plain, as every other tick.
                previous[0] = ('other', "'"); at = match.start() + 1
                continue
            at = match.end()
            if kind != 'comment': previous[0] = (kind, match.group())
            if kind=='identifier':
                if match.group().lower() not in reserved: continue
                kind='keyword'
            a,b=starts[match.start()],ends[match.end()-1]
            adds.append((a,b,f'<span class="ada-{kind}">{piece[a:b]}</span>'))
        gap = text[at:].strip()
        if gap: previous[0] = ('other', gap[-1])
        for a,b,s in reversed(adds): piece=piece[:a]+s+piece[b:]
        return piece
    results, pos = [], 0
    for match in TYPE_LINK.finditer(raw):
        results.append(interval(raw[pos:match.start()]))
        results.append(match[0]); previous[0] = ('identifier', html.unescape(match[3]).rpartition('.')[2])
        pos=match.end()
    results.append(interval(raw[pos:]))
    final=''.join(results)
    require(plain(final)==original, "highlighting changed visible declaration text")
    return final


def _local_shadow(pkg: Package, name: str) -> bool:
    return any(d.name.lower()==name and d.kind not in ('type','subtype')
               for d in pkg.declarations)


def external_visible(owner: str, pkg: Package) -> bool:
    """Narrow external guard, not a general Ada semantic resolver.

    Private/limited context clauses do not authorize a public type mark.
    Package aliases, instances, nested scopes and prefix declarations require
    semantics outside this adapter and therefore cannot grant external links.
    """
    return _external_profile(owner,pkg.source,pkg.reserved)


@lru_cache(maxsize=64)
def _external_profile(owner: str, source: str, reserved: frozenset[str] = RESERVED) -> bool:
    # Cache only immutable source text, never filesystem validation or evidence.
    from .inventory import HEADER, mask_ada, visible_prefix
    masked=mask_ada(source,reserved=reserved);header=HEADER.search(masked)
    if header is None or header[3].lower()!='is':return False
    context=masked[:header.start()]
    if re.search(r'\bgeneric\b',context,re.I):return False
    public=mask_ada(visible_prefix(source,header.end(),reserved),reserved=reserved)
    if re.search(r'\b(package|generic|task|protected|begin|declare)\b',public,re.I):return False
    prefix=owner.split('.')[0]
    if re.search(r'(?im)^\s*'+re.escape(prefix)+r'\s*(?:,|:)',public):return False
    restricted=set()
    for clause in re.finditer(r'(?im)^\s*(?:private\s+|limited\s+)+with\s+([^;]+);',context):
        restricted.update(n.strip().lower() for n in clause[1].split(','))
    return owner not in restricted


@lru_cache(maxsize=64)
def _current_package_prefix(key: str, selector: str, source: str,
                            reserved: frozenset[str] = RESERVED) -> bool:
    """Prove a short current-package prefix in a deliberately flat subset.

    Inventory.declarations is not a scope table (notably it omits objects).
    Instead decline *every* bare use of the actual short identifier in the
    masked public region. This includes defining names in same-line and comma
    lists, enum literals, formals, components and discriminants, regardless of
    whether the inventory models them. It also deliberately rejects some safe
    nondefining uses; this is not a general Ada semantic front end.
    """
    from .inventory import HEADER, mask_ada
    masked=mask_ada(source,reserved=reserved);header=HEADER.search(masked)
    if (header is None or header[1] or header[2].lower()!=key or
            header[3].lower()!='is'):
        return False
    if re.search(r'\bgeneric\b',masked[:header.start()],re.I):return False
    public=masked[header.end():]
    # A partial view with aspects is outside this lexical subset: PRIVATE WITH
    # must not masquerade as the private-part boundary and conceal later names.
    if re.search(r'\bprivate\s+with\b',public,re.I):return False
    # Unlike a line-start-only boundary, this also sees same-line PRIVATE.
    # Public partial views end in "private;" and do not start the private part.
    boundary=re.search(r'\bprivate\b(?!\s*;)',public,re.I)
    if boundary is not None:public=public[:boundary.start()]
    else:
        closing=re.search(r'\bend\s+(?:'+QNAME+r'\s*)?;\s*$',public,re.I)
        if closing is None:return False
        public=public[:closing.start()]
    if re.search(r'\b(package|generic|task|protected|begin|declare|renames)\b',public,re.I):
        return False
    # Derived types can implicitly inherit enumeration literals/subprograms;
    # their defining names are not necessarily present in this source unit.
    if re.search(r'\bis\s+new\b',public,re.I):return False
    short=key.rsplit('.',1)[-1]
    for use in re.finditer(r'\b'+re.escape(short)+r'\b',public,re.I):
        before=public[:use.start()].rstrip()
        after=public[use.end():].lstrip()
        if not after.startswith('.') and not before.endswith('.'):
            return False
    return re.search(r'\b(?:type|subtype)\s+'+re.escape(selector)+r'\b',public,re.I) is not None


def resolve(name: str, pkg: Package, source: dict[str, Package],
            targets: dict[str, tuple[Path,str]], external: dict[str,str]) -> tuple[str, str] | None:
    """Conservative resolution: never choose a destination from name alone."""
    token=name.lower(); key=pkg.name.lower()
    if token in STANDARD or token in pkg.reserved: return None
    if '.' in token:
        owner=token.rsplit('.',1)[0]
        if token.count('.')==1 and owner==key.rsplit('.',1)[-1] and owner!=key:
            # Sole candidate: this source package, never a suffix search or an
            # external fallback. Existing full-owner resolution stays below.
            identity=key+'.'+token.split('.')[1]
            if (source.get(key) is pkg and token.split('.')[1] in pkg.public_types
                    and identity in targets and _current_package_prefix(key,token.split('.')[1],pkg.source,pkg.reserved)):
                return identity,'local'
            return None
        if owner!=key and not key.startswith(owner+'.') and owner not in pkg.imports:
            return None
        if token in targets: return token, 'local'
        exact=next((k for k in external if k.lower()==token),None)
        if exact is None:return None
        # A source-owned package never acquires imported or aliased type owners.
        if owner in source:return None
        # Decline qualified prefixes shadowed in the current public scope.
        prefix=token.split('.')[0]
        if any(d.name.lower()==prefix for d in pkg.declarations):return None
        if not external_visible(owner,pkg):return None
        return exact,'external'
    # A local non-type declaration prevents guessing an ancestor type.
    if _local_shadow(pkg,token): return None
    p=key
    while p:
        fullname=p+'.'+token
        if fullname in targets: return fullname,'local'
        if p in source and _local_shadow(source[p],token): return None
        p=p.rpartition('.')[0]
    # Unqualified names imported via use are potentially ambiguous. Explicit
    # one-owner resolution is allowed only if exactly one imported type matches.
    matches=[p+'.'+token for p in pkg.uses if p+'.'+token in targets and p in pkg.imports]
    return (matches[0],'local') if len(matches)==1 else None


def type_positions(code: str, reserved: frozenset[str] = RESERVED):
    """Typed contexts only; do not link constraints, defaults or attributes."""
    positions=[]
    from .inventory import mask_ada
    masked=mask_ada(code,reserved=reserved)
    matches=list(TYPE_MARK.finditer(masked))
    base=SUBTYPE_BASE.match(masked)
    if base is not None:matches.append(base)
    for m in sorted(matches,key=lambda m:m.start(1)):
        word=m[1]
        if word.lower() not in reserved and word.lower() not in STANDARD:
            positions.append((m.start(1),m.end(1),word))
    return positions


def _current_type_context(text: str, start: int, end: int, reserved: frozenset[str] = RESERVED) -> bool:
    """Additional fail-closed context guard for newly eligible relative names."""
    from .inventory import mask_ada
    masked=mask_ada(text,reserved=reserved)
    if re.match(r"\s*'",masked[end:]):return False
    # A supported type mark precedes its own default/constraint. A later mark
    # inside an expression, aspect or default cannot acquire this new authority.
    segment=masked[:start].rsplit(';',1)[-1]
    if ':=' in segment or '=>' in segment or re.search(r'\bwith\b',segment,re.I):
        return False
    if re.search(r'\b(?:range|digits|delta)\b',segment,re.I):return False
    # A colon must directly follow a defining-name list. In particular reject
    # quantified expressions, even if an extractor recognizes their colon.
    colon=re.search(r'('+IDENT+r'(?:\s*,\s*'+IDENT+r')*)\s*:\s*'
                    r'(?:(?:not|null|aliased|in|out|access|constant)\s+)*$',segment,re.I)
    if colon is not None:
        prefix=segment[:colon.start()].rstrip()
        return not prefix or prefix.endswith('(') or re.search(r'\brecord$',prefix,re.I) is not None
    # The other existing contexts (return, array element, access/derived type,
    # ordinary subtype base) must remain declaration contexts, not expressions.
    return re.match(r'^\s*(?:type|subtype|function|procedure|overriding|not)\b',masked,re.I) is not None


def generic_target(name, text, start, end, pkg, declaration, scopes, targets, summaries):
    """Resolve an admitted type mark without inventing instance-member anchors."""
    if scopes is None or declaration is None or not _current_type_context(text, start, end, pkg.reserved):
        return None
    prefix = name.split('.', 1)[0].lower()
    from .formal_packages import words_of
    words = words_of(declaration.signature, pkg.reserved)
    if any(w == prefix and words[i+1:i+2] != ('.',) and words[max(0,i-1):i] != ('.',)
           for i, w in enumerate(words)):
        return None  # Parameters, components and discriminants may hide a prefix.
    member = scopes.member(name, pkg, declaration.token_offset)
    if member is None:
        return None
    # This extension does not qualify direct selections from a library
    # instance (notably Mat-copy profiles with summaries disabled). A local
    # instance/alias hop, or a relative owner in such a scope, is new evidence.
    if not any(h.name for h in member.hops) and not (
            not member.hops and scopes.has_nested_package_reference(pkg.name.lower())):
        return None
    instances = [h for h in member.hops if h.reference.form == 'instance']
    if len(instances) == 1 and not instances[0].name:
        identity = instances[0].owner + '.' + member.name
        summary = (summaries or {}).get(identity)
        if summary is not None:
            return identity, summary.href
    identity = member.identity
    target = targets.get(identity)
    if target and target[1] == digest(identity.encode()):
        return identity, target[0].name + '#' + target[1]
    return None


def linked(raw: str, pkg: Package, source: dict[str, Package],
           native: NativeSite, targets: dict[str,tuple[Path,str]], config: Config,
           instance_targets=None, declaration=None, generic_scopes=None):
    require('<' not in raw,"type linking requires raw GNATdoc snippets")
    text,starts,ends=escaped_offsets(raw)
    inserts=[]
    from .formal_packages import reference as formal_reference
    from .inventory import mask_ada
    base=SUBTYPE_BASE.match(mask_ada(text,reserved=pkg.reserved))
    for a,b,name in type_positions(text,pkg.reserved):
        target_attribute=''
        relative=(name.count('.')==1 and
                  name.split('.')[0].lower()==pkg.name.rsplit('.',1)[-1].lower() and
                  name.rsplit('.',1)[0].lower()!=pkg.name.lower())
        if pkg.parent is not None:
            from .nested_packages import type_identity
            if declaration is None or relative and not _current_type_context(text,a,b,pkg.reserved):continue
            identity = type_identity(name, pkg, source, declaration.token_offset)
            if identity not in targets and config.generic_instances:
                identity = formal_reference(name,text,a,b,pkg,source)
            target = (identity, 'local') if identity in targets else None
        elif relative and not _current_type_context(text,a,b,pkg.reserved):continue
        elif base is not None and (a,b)==base.span(1) and not external_visible(pkg.name.lower(),pkg):
            # Reuse the existing flat public-scope guard also for local bases.
            # A snippet alone must not newly authorize a nested/aliased scope.
            target = None
        else:
            target=resolve(name,pkg,source,targets,config.externals)
        if target is None and pkg.parent is None and config.generic_instances:
            # The generic record binds the sources and native pages of these links.
            identity=formal_reference(name,text,a,b,pkg,source)
            if identity in targets:target=identity,'local'
        if target is None:
            from .instance_references import resolve as instance_resolve
            explanation=instance_resolve(name,text,a,b,pkg,source,instance_targets)
            if explanation is not None:
                identity,url=explanation.identity,explanation.href
            else:
                generic=generic_target(name,text,a,b,pkg,declaration,generic_scopes,targets,instance_targets)
                if generic is None:continue
                identity,url=generic
        else:
            identity,kind=target
            if kind=='external':
                url=config.externals[identity]
                if config.external_type_target == '_top':target_attribute=' target="_top"'
            else:
                target_page,anchor=targets[identity]
                url=target_page.name+'#'+anchor
        src_a,src_b=starts[a],ends[b-1]
        encoded=raw[src_a:src_b]
        inserts.append((src_a,src_b,
                        f'<a class="type-reference" href="{html.escape(url,quote=True)}" '
                        f'data-type="{identity}"{target_attribute}>{encoded}</a>'))
    # Only accept nonoverlapping type-mark spans.
    used=set()
    for start,end,_ in inserts:
        require(not any(i in used for i in range(start,end)),"overlapping type positions")
        used.update(range(start,end))
    for a,b,markup in reversed(inserts):raw=raw[:a]+markup+raw[b:]
    require(plain(raw)==text,"type linker changed escaped original declaration")
    return raw,len(inserts)


def transform_page(original: str, pkg: Package, source: dict[str,Package],
                   native: NativeSite, targets, config:Config, instance_targets=None, generic_scopes=None):
    counts={'links':0,'snippets':0}
    declarations = {}
    if config.type_links and (pkg.parent is not None or generic_scopes is not None):
        from .native_html import SECTION
        verified = native.pages[pkg.name.lower()].declarations
        for section in SECTION.finditer(original):
            anchor = section[1] or section[2]
            if pkg.parent is not None:
                require(anchor in verified, f'unverified nested snippet: {pkg.name}.{html.unescape(section[3])}')
            if anchor in verified:
                declarations[section.start(4)] = verified[anchor]
    def render(m):
        raw=m[2];before=plain(raw)
        if config.type_links:
            raw,linked_count=linked(raw,pkg,source,native,targets,config,instance_targets,
                                    declarations.get(m.start(2)),generic_scopes)
            counts['links']+=linked_count
        if config.highlight:raw=highlighted(raw,pkg.reserved)
        require(plain(raw)==before,"snippet not text preserving")
        counts['snippets']+=1
        return m[1]+raw+m[3]
    return CODE.sub(render,original),counts
