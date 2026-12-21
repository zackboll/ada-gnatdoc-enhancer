"""Narrow, lexical source/native projections for GNATdoc 26.0.0.

These are presentation equivalences, not Ada semantic equivalences. Hidden
source text is never evidence of native rendering. See the compatibility doc.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from .errors import EnhancementError
from .inventory import mask_ada, normalized
from .language import RESERVED, Unreserved, lexeme
from .source_lexer import tick_after_lexeme

TOKEN = re.compile(
    r'(?P<space>\s+)|(?P<comment>--[^\n]*)|'
    r'(?P<string>"(?:[^"\n]|"")*")|(?P<character>\'[^\n]\')|'
    r'[A-Za-z][A-Za-z0-9_]*|'
    r'[0-9][0-9_]*(?:\#[0-9A-Fa-f_.]+\#|\.(?!\.)[0-9_]+)?(?:[Ee][+-]?[0-9_]+)?|'
    r':=|=>|\.\.|\*\*|/=|<=|>=|<>|[&+*/=<>:;,.()|\-\']|…')
IDENTIFIER = re.compile(r'[a-z](?:[a-z0-9]|_[a-z0-9])*\Z')


def tokens(text: str, reserved: frozenset[str] = RESERVED) -> tuple[str, ...]:
    result=[];pos=0;depth=0
    while pos<len(text):
        match=TOKEN.match(text,pos)
        if match is None:
            raise EnhancementError('unsupported declaration-profile lexical syntax')
        pos=match.end()
        if match.lastgroup in ('space','comment'):continue
        token=match[0]
        if match.lastgroup=='character' and result and tick_after_lexeme(result[-1],reserved):
            # The tick of Character'('A'), by the source lexer's rule.
            token="'";pos=match.start()+1
        elif match.lastgroup not in ('string','character'):token=lexeme(token.lower(),reserved)
        if token=='(':depth+=1
        elif token==')':
            depth-=1
            if depth<0:raise EnhancementError('unbalanced declaration-profile parentheses')
        result.append(token)
    if depth:raise EnhancementError('unbalanced declaration-profile parentheses')
    return tuple(result)


def identifier(token):
    """Reserved words cannot stand in for a name or enumeration literal."""
    return isinstance(token,Unreserved) or IDENTIFIER.fullmatch(token) is not None and token not in RESERVED


def closing(items, start):
    depth=0
    for i in range(start,len(items)):
        if items[i]=='(':depth+=1
        elif items[i]==')':
            depth-=1
            if depth==0:return i
    raise EnhancementError('unbalanced declaration-profile parentheses')


def type_mark(items):
    return bool(items) and all(identifier(t) if i%2==0 else t=='.'
                               for i,t in enumerate(items)) and len(items)%2==1


def parameters(items):
    """Named formals, optional modes, qualified type marks and complete defaults."""
    groups=[];start=0;depth=0
    for i,t in enumerate(items):
        if t=='(':depth+=1
        elif t==')':depth-=1
        elif t==';' and depth==0:groups.append(items[start:i]);start=i+1
    groups.append(items[start:])
    for group in groups:
        if ':' not in group:return False
        colon=group.index(':');names=group[:colon]
        if not names or len(names)%2!=1 or not all(
                identifier(t) if i%2==0 else t==',' for i,t in enumerate(names)):return False
        rest=group[colon+1:]
        for mode in (('in','out'),('in',),('out',)):
            if rest[:len(mode)]==mode:rest=rest[len(mode):];break
        if ':=' in rest:
            at=rest.index(':=');default=rest[at+1:];rest=rest[:at]
            if not default or any(t in (';',':=','declare','begin','end','…') for t in default):return False
        if not type_mark(rest):return False
    return True


def expression_profile(items):
    """Return the entire callable profile only for a supported expression body."""
    at=0
    if items[:2]==('not','overriding'):at=2
    elif items[:1]==('overriding',):at=1
    if items[at:at+1]!=('function',):return None
    at+=1
    if at>=len(items) or not identifier(items[at]):return None
    at+=1
    if items[at:at+1]==('(',):
        end=closing(items,at)
        if not parameters(items[at+1:end]):return None
        at=end+1
    if items[at:at+1]!=('return',):return None
    at+=1;return_start=at
    while at<len(items) and items[at]!='is':at+=1
    if not type_mark(items[return_start:at]) or items[at:at+2]!=('is','('):return None
    end=closing(items,at+1)
    body=items[at+2:end]
    # Deliberately exclude declarative expressions and aspect-bearing bodies.
    # Semicolons in quoted tokens are harmless; free semicolons are not.
    if not body or any(t in (';','declare','begin','end','function','procedure','is','…') for t in body):return None
    if items[end+1:]!=(';',):return None
    return items[:at]


def enumeration(items, *, abbreviated=False):
    if len(items)<7 or items[0]!='type' or not identifier(items[1]) or items[2:4]!=('is','('):return None
    if items[-2:]!=(')',';'):return None
    members=items[4:-2]
    if not members or len(members)%2!=1:return None
    literals=[]
    for i,t in enumerate(members):
        if i%2:
            if t!=',':return None
        elif identifier(t) or (len(t)==3 and t[0]==t[-1]=="'") or (abbreviated and t=='…'):
            literals.append(t)
        else:return None
    if len(set(literals))!=len(literals):return None
    return tuple(literals)


def abbreviated_lines(source):
    """Replay GNATdoc 26.0.0's abbreviation of an enumeration of n > 10 literals.

    Same steps as `gnatdoc-comments-extractor-code_snippets.adb:103-273`, on
    the source declaration: blank every comment and the space before it,
    replace literal n-1 by an ellipsis, then delete literals n-2 down to 9.
    A literal below other code on its line goes with the preceding comma. A
    literal that starts its line also gives up the line: the rest of it (its
    comma) replaces the last character of the line above. If that line is a
    blanked comment or is empty, no comma is replaced and one is left alone.
    Returns the nonblank lines without indentation.
    """
    matches = [m for m in TOKEN.finditer(source) if m.lastgroup != 'space']
    literals = [m for m in matches if m.lastgroup != 'comment'][4:-2:2]
    lines = source.split('\n')

    def place(match):
        start = match.start()
        return source.count('\n', 0, start), start-source.rfind('\n', 0, start)-1, len(match[0])

    for match in matches:
        if match.lastgroup == 'comment':
            line, column, _ = place(match)
            lines[line] = lines[line][:column].rstrip()
    line, column, size = place(literals[-2])
    lines[line] = lines[line][:column]+'…'+lines[line][column+size:]
    for match in reversed(literals[8:-2]):
        line, column, size = place(match)
        before = lines[line][:column].rstrip();after = lines[line][column+size:]
        if before:lines[line] = before[:-1]+after
        else:
            lines[line-1] = lines[line-1][:-1]+after
            del lines[line]
    return [line.strip() for line in lines if line.strip()]


def lone_commas(source, native, owned, rendered):
    """The number of lone `,` lines of an otherwise valid abbreviation, or 0.

    `owned` is a verified enumeration of more than ten literals. The native
    tokens must be the declaration through the comma of literal 8, the excess
    commas, one ellipsis and the last literal. Each excess comma must be a
    whole line directly above the ellipsis line, with no other such line. The
    native lines must be exactly those GNATdoc derives from this source, which
    settles the count. Any other excess comma stays rejected.
    """
    excess = len(rendered)-25
    if excess < 1 or rendered != owned[:20]+(',',)*excess+('…',)+owned[-4:]:return 0
    lines = [line.strip() for line in native.split('\n') if line.strip()]
    ellipsis = next((i for i, line in enumerate(lines) if line.startswith('…')), 0)
    alone = [i for i, line in enumerate(lines) if line == ',']
    if alone != list(range(ellipsis-excess, ellipsis)) or lines != abbreviated_lines(source):return 0
    return excess


def callable_profile(items):
    """Consume a complete, simple callable spec; return its suffix boundary."""
    if len(items)<2 or items[0] not in ('procedure','function') or not identifier(items[1]):return None
    at=2
    if items[at:at+1]==('(',):
        end=closing(items,at)
        if not parameters(items[at+1:end]):return None
        at=end+1
    if items[0]=='function':
        if items[at:at+1]!=('return',):return None
        start=at+1;at=start
        while at<len(items) and (identifier(items[at]) or items[at]=='.'):at+=1
        if not type_mark(items[start:at]):return None
    return at


INDICATORS = (('not', 'overriding'), ('overriding',))
# Completion suffix of an ordinary, abstract or null subprogram declaration.
MARKER_SUFFIXES = {(';',): None, ('is', 'abstract', ';'): 'abstract', ('is', 'null', ';'): 'null'}
MARKER_RULES = {None: 'overriding-indicator-profile', 'abstract': 'abstract-subprogram-profile',
                'null': 'null-procedure-profile'}


def overriding_indicator(items):
    """The leading Ada overriding indicator tokens, or ()."""
    for candidate in INDICATORS:
        if items[:len(candidate)] == candidate:
            return candidate
    return ()


def formal_part(items):
    """Nonempty formal groups `Name {, Name} : ...` split at top-level `;`.

    Only the group structure is checked here. Every token after the colon
    (mode, subtype mark or access definition, default) is compared with the
    native rendering token for token by the caller.
    """
    groups = [];start = 0;depth = 0
    for i, t in enumerate(items):
        if t == '(':depth += 1
        elif t == ')':depth -= 1
        elif t == ';' and depth == 0:groups.append(items[start:i]);start = i+1
    groups.append(items[start:])
    for group in groups:
        if ':' not in group:return False
        colon = group.index(':');names = group[:colon]
        if not names or len(names) % 2 != 1 or not all(
                identifier(t) if i % 2 == 0 else t == ',' for i, t in enumerate(names)):return False
        if not group[colon+1:] or group[colon+1] in (':=', ';', ')'):return False
    return True


def marker_profile(items):
    """`[overriding indicator] specification [is abstract | is null];`

    GNATdoc 26.0.0 renders a subprogram declaration as its specification
    only (from the first to the last token of `F_Subp_Spec`), so the
    indicator and an `is abstract`/`is null` completion are source-owned and
    not rendered. Return `(rule, specification, omitted tokens)` only when the
    specification is complete: `procedure|function Identifier`, an optional
    balanced formal part with named groups, and for a function `return` and a
    (qualified) subtype mark; then exactly one of the three suffixes. A null
    completion must belong to a procedure. Aspects, renamings, bodies,
    instances, generic, operator and access-result forms are not projected.
    A declaration without indicator or completion is left to exact identity.
    """
    lead = overriding_indicator(items);spec = items[len(lead):]
    if len(spec) < 3 or spec[0] not in ('procedure', 'function') or not identifier(spec[1]):return None
    at = 2
    if spec[at:at+1] == ('(',):
        end = closing(spec, at)
        if not formal_part(spec[at+1:end]):return None
        at = end+1
    if spec[0] == 'function':
        if spec[at:at+1] != ('return',):return None
        start = at+1;at = start
        while at < len(spec) and (identifier(spec[at]) or spec[at] == '.'):at += 1
        if not type_mark(spec[start:at]):return None
    kind = MARKER_SUFFIXES.get(spec[at:], False)
    if kind is False or (kind is None and not lead):return None
    if kind == 'null' and spec[0] != 'procedure':return None
    return MARKER_RULES[kind], spec[:at], lead+spec[at:-1]


def imported_c_profile(items):
    """GNATdoc renders F_Subp_Spec, not the C import aspects that follow it."""
    if len(items) < 12:
        return None
    suffix = items[-11:]
    if (suffix[:9] != ('with', 'import', ',', 'convention', '=>', 'c', ',', 'external_name', '=>') or
            not re.fullmatch(r'"[A-Za-z][A-Za-z0-9_]*"', suffix[9]) or suffix[10] != ';'):
        return None
    spec = items[:-11]
    if len(spec) < 2 or spec[0] not in ('function', 'procedure') or not identifier(spec[1]):
        return None
    # Only ordinary named formals, subtype marks and anonymous object access
    # are needed here. Never project arbitrary WITH aspects or a partial spec.
    at = 2
    if spec[at:at+1] == ('(',):
        end = closing(spec, at)
        if not formal_part(spec[at+1:end]):
            return None
        first = at + 1
        for last in [i for i in range(first, end) if spec[i] == ';'] + [end]:
            group = spec[first:last]
            if ':' not in group:
                return None
            mark = group[group.index(':')+1:]
            first = last + 1
            for qualifier in (('access', 'constant'), ('access',), ('in', 'out'), ('in',), ('out',)):
                if mark[:len(qualifier)] == qualifier:
                    mark = mark[len(qualifier):]
                    break
            if not type_mark(mark):
                return None
        at = end + 1
    if spec[0] == 'function':
        if spec[at:at+1] != ('return',) or not type_mark(spec[at+1:]):
            return None
    elif len(spec) != at:
        return None
    return spec, suffix


def renaming_profile(items, declarations, reserved=RESERVED, owner=None):
    """`(specification, target or None, renamed name)` of a supported renaming.

    The renamed name is a direct name or an expanded name: identifiers
    separated by dots, nothing else. GNATdoc renders the specification only,
    so only the specification is compared with the rendering; the name is
    source text that the rendering does not show.

    Same package: a direct name, or an expanded name whose prefix could
    denote the declaring package `owner` by its own name (any trailing part
    of its full name, or `Standard.` and the full name), is the declaring
    package's evidence. It needs a unique direct, non-renaming target in a
    verified flat package, with the same profile up to the defining name.
    Distinguishable overloads, chains, cycles and generic scopes are
    rejected; missing or conflicting local evidence is never taken for
    another package's subprogram.

    Another package (GNATDOC-PUBLICATION-004): any other expanded name, only
    when the caller states `owner`. The enhancer has no evidence of which
    subprogram the name denotes (overloads, package renamings, inherited and
    runtime subprograms), so it claims none: the target is None, and nothing
    links to it. This includes a name that reaches the declaring package
    through a package renaming, which is not resolved.

    Operator, attribute, character-literal and other names, and any aspect,
    remain unsupported. An overload with a leading overriding indicator
    counts like any other, but such a declaration is not itself an eligible
    target.
    """
    at=callable_profile(items)
    if at is None or items[at:at+1]!=('renames',) or items[-1:]!=(';',):return None
    renamed=items[at+1:-1]
    if not renamed or len(renamed)%2==0 or not all(identifier(t) if i%2==0 else t=='.' for i,t in enumerate(renamed)):
        return None
    if len(renamed)>1:
        if owner is None:return None
        prefix=renamed[:-1:2];own=tuple(owner.lower().split('.'))
        # A trailing part of the full name, or the full name in Standard.
        if not (len(prefix)<=len(own) and own[len(own)-len(prefix):]==prefix or prefix==('standard',)+own):
            return items[:at],None,renamed
    target=renamed[-1]
    if target==items[1]:return None
    candidates=[]
    for declaration in declarations:
        owned=tokens(declaration,reserved);name=len(overriding_indicator(owned))+1
        # Keep the indicator: the eligibility check below must still see it.
        if owned[name:name+1]==(target,):candidates.append(owned)
    if len(candidates)!=1:return None
    owned=candidates[0];end=callable_profile(owned)
    if end is None or owned[end:]!=(';',):return None
    # Only the defining name may differ; every other profile token must agree.
    if owned[:1]+owned[2:end]!=items[:1]+items[2:at]:return None
    return items[:at],target,renamed


def record_convention_profile(items):
    """Simple component-only records; exactly one established Convention aspect."""
    if len(items)<12 or items[:1]!=('type',) or not identifier(items[1]):return None
    if items[2:4]!=('is','record'):return None
    suffix=('end','record','with','convention','=>','c',';')
    if items[-7:]!=suffix:return None
    components=items[4:-7]
    if not components or components[-1]!=';':return None
    names=set();start=0
    for at,token in enumerate(components):
        if token!=';':continue
        group=components[start:at];start=at+1
        if ':' not in group:return None
        colon=group.index(':');fields=group[:colon]
        if not fields or len(fields)%2!=1 or not all(
                identifier(t) if i%2==0 else t==',' for i,t in enumerate(fields)):return None
        if not type_mark(group[colon+1:]):return None
        for name in fields[::2]:
            if name in names:return None
            names.add(name)
    return items[:-5]+(';',)


@dataclass(frozen=True)
class Projection:
    rule: str
    hidden_literals: int = 0
    omitted_source_tokens: tuple[str, ...] = ()
    target_name: str | None = None
    lone_commas: int = 0


@lru_cache(maxsize=8192)
def reconcile(source: str, native: str, declarations: tuple[str, ...] = (),
              reserved: frozenset[str] = RESERVED, owner: str | None = None) -> Projection | None:
    """Exact identity stays the default. No arbitrary prefixes or wildcards.

    `declarations` are the direct callables of the declaring package, or ()
    if it is not flat; `owner` is its full name. Without `owner` a renaming
    of another package's subprogram is not reconciled.
    """
    expected=normalized(source,reserved).removesuffix(' ;').strip()
    # Preserve the existing supported aspect omissions, but ONLY at top level.
    # Strings/default expressions containing WITH PRE are not aspect clauses.
    masked=mask_ada(source,reserved=reserved)
    depth=0;cut=None
    for match in re.finditer(r'\(|\)|\bwith\s+(?:pre|post|global|depends)\b',masked,re.I):
        if match[0]=='(':depth+=1
        elif match[0]==')':depth-=1
        elif depth==0:cut=match.start();break
    if cut is not None:expected=normalized(source[:cut],reserved).strip()
    if normalized(native,reserved).removesuffix(' ;').strip()==expected:return Projection('exact')
    try:
        owned=tokens(source,reserved);rendered=tokens(native,reserved)
    except EnhancementError:
        return None
    imported = imported_c_profile(owned)
    if imported is not None and rendered == imported[0]:
        return Projection('c-import-aspect-profile', omitted_source_tokens=imported[1])
    try:
        renaming=renaming_profile(owned,declarations,reserved,owner)
    except EnhancementError:
        renaming=None
    if renaming is not None and rendered==renaming[0]:
        return Projection('subprogram-renaming-profile' if renaming[1] else
                          'cross-package-subprogram-renaming-profile',
                          omitted_source_tokens=('renames',*renaming[2],';'),target_name=renaming[1])
    record=record_convention_profile(owned)
    if record is not None and rendered==record:
        return Projection('record-convention-aspect',omitted_source_tokens=('with','convention','=>','c'))
    profile=expression_profile(owned)
    if profile is not None and rendered==profile:return Projection('expression-function-profile')
    # GNATdoc 26.0.0 also omits an expression function's overriding indicator.
    lead=overriding_indicator(owned)
    if profile is not None and lead and rendered==profile[len(lead):]:
        return Projection('expression-function-profile',omitted_source_tokens=lead)
    marker=marker_profile(owned)
    if marker is not None and rendered==marker[1]:
        return Projection(marker[0],omitted_source_tokens=marker[2])
    literals=enumeration(owned)
    if literals is not None and '…' in rendered:
        visible=enumeration(rendered,abbreviated=True)
        if (len(literals)>10 and visible==literals[:8]+('…',)+literals[-1:]
                and owned[:4]==rendered[:4]):
            return Projection('enumeration-first-eight-last',len(literals)-9)
        excess=lone_commas(source,native,owned,rendered) if len(literals)>10 else 0
        if excess:
            return Projection('enumeration-first-eight-last-lone-commas',len(literals)-9,
                              omitted_source_tokens=literals[8:-1],lone_commas=excess)
    return None