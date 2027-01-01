"""GNATdoc 26 ownership checks for public nested generic specifications.

GNATdoc hashes Libadalang's unique identifying name for each filename and
fragment. Here it is an additional check of an *observed* destination, never
a way to generate one. In particular, byte-identical sibling declarations
do not have interchangeable destinations.
"""
import html
import re

from .body_destinations import STANDARD, profile
from .errors import EnhancementError
from .profiles import callable_profile, overriding_indicator, tokens, type_mark
from .util import IDENT, digest, require


FORMAL = re.compile(r'type (' + IDENT + r') is (?:(?:limited )?private|'
                    r'array \( ([A-Za-z0-9_. ]+) range <> \) of ([A-Za-z0-9_. ]+)) ;')
SCALAR = re.compile(r'type (' + IDENT + r') is (?:(?:digits|range|mod) <>|\( <> \)) ;')
ENTITIES = re.compile(r'<h3>([^<]+)</h3><ul>((?:<li><a href=(?:"#[a-f0-9]{64}"|#[a-f0-9]{64})>[^<]+</a>)*)</ul>')
ENTITY = re.compile(r'<li><a href=(?:"#([a-f0-9]{64})"|#([a-f0-9]{64}))>([^<]+)</a>')


def formal_type(words, reserved):
    match = FORMAL.fullmatch(' '.join(words))
    return (match is not None and match[1] not in reserved and
            (match[2] is None or all(type_mark(tuple(mark.split())) for mark in match.groups()[1:])))


def nested_formals(formals, reserved):
    """(kind, name) of each formal of a nested generic, or None if unsupported.

    Scalar formal types and formal objects are admitted only beside a formal
    package. Every other formal part keeps the PUBLICATION-006 contract.
    """
    if all(formal_type(words, reserved) for words in formals):
        return [('type', words[1]) for words in formals]
    if not any(words[:2] == ['with', 'package'] for words in formals):
        return None
    from .formal_packages import parse_formal
    result = []
    for words in formals:
        if words[:1] == ['type']:
            scalar = SCALAR.fullmatch(' '.join(words))
            if not formal_type(words, reserved) and (scalar is None or scalar[1] in reserved):
                return None
            result.append(('type', words[1]))
            continue
        try:
            formal, *more = parse_formal(words)
        except EnhancementError:
            return None
        if more or formal.name in reserved or not (
                formal.kind == 'package' or formal.kind == 'object' and formal.definition):
            return None
        result.append(('formal-' + formal.kind, formal.name))
    return result


def scope_chain(pkg, source):
    """Only lexical parents, not packages with coincidentally matching prefixes."""
    seen = set()
    while pkg is not None:
        key = pkg.name.lower()
        require(key not in seen, 'cyclic nested package ownership')
        seen.add(key)
        yield pkg
        if pkg.parent is None:
            return
        parent = source.get(pkg.parent)
        require(parent is not None and parent.path == pkg.path and key.rpartition('.')[0] == pkg.parent,
                'invalid nested package ownership')
        pkg = parent


def type_identity(mark, pkg, source, position):
    """Narrow visibility proof for a formal or direct public subtype mark."""
    from .formal_packages import member, own_formals
    mark = mark.lower()
    *prefix, name = mark.split('.')
    standard = True
    for owner in scope_chain(pkg, source):
        key = owner.name.lower()
        if owner.scope is None:
            return None
        standard &= not any(clause.public and clause.kind != 'type' for clause in owner.scope.use_clauses)
        short = key.rsplit('.', 1)[-1]
        if prefix and (prefix[0] in owner.scope.direct or prefix[0] in owner.public_types):
            return None
        hiding = [f for f in own_formals(owner) if f.name == (prefix[0] if prefix else name)]
        if hiding and prefix:
            # A formal package member; every other formal hides outer names.
            found = member(prefix[0], name, owner, source) if len(prefix) == 1 else None
            return found and found[0]
        if hiding and hiding[0].kind != 'type':
            return None
        if hiding and owner.parent is None:
            # Library formals are not inventoried, but precede the package.
            return None if name in owner.scope.direct else key + '.' + name
        if prefix and '.'.join(prefix) not in (key, short):
            continue
        declaration = owner.public_types.get(name)
        bindings = owner.scope.direct.get(name, [])
        if not bindings and not (declaration and declaration.formal):
            if prefix:
                return None
            continue
        if (declaration is None or declaration.token_offset is None or position is None or
                declaration.token_offset > position or
                (not declaration.formal and sum(b.public for b in bindings) != 1) or
                (declaration.formal and bindings)):
            return None
        return key + '.' + name
    if name in STANDARD and (prefix == ['standard'] or not prefix and standard):
        return 'standard.' + name
    return None


def check_anchor(pkg, decl, anchor, source):
    identity = pkg.name.lower() + '.' + decl.name.lower()
    if decl.kind in ('procedure', 'function'):
        items = tokens(decl.signature, pkg.reserved)
        items = items[len(overriding_indicator(items)):]
        end = callable_profile(items)
        call = None if end is None else profile(items[:end], lambda parts:
            type_identity(''.join(parts), pkg, source, decl.token_offset))
        require(call is not None and call.result is not None and all(f.subtype for f in call.formals),
                f'unsupported nested callable identity: {pkg.name}.{decl.name}')
        arguments = ', '.join(f.subtype for f in call.formals)
        identity += '((' + arguments + ') -> ' + call.result + ')' if call.result else '(' + arguments + ')'
        if items[end:end+1] == ('renames',) or items[end:end+2] == ('is', '('):
            identity += '$'
    require(anchor == digest(identity.encode()),
            f'native nested declaration destination mismatch: {pkg.name}.{decl.name}')


def entity_categories(page):
    """Require the nested page's own listing to cover precisely its sections."""
    _, marker, tail = page.original.partition('<h2>Entities</h2>')
    contents, close, _ = tail.partition('<h2>Description</h2>')
    require(marker and close and page.original.count(marker) == 1,
            f'missing native nested entity list: {page.package}')
    sections = {s.anchor: s for s in page.sections}
    categories = {}
    end = 0
    for block in ENTITIES.finditer(contents):
        require(not contents[end:block.start()].strip(), f'invalid native nested entity list: {page.package}')
        end = block.end()
        for item in ENTITY.finditer(block[2]):
            anchor = item[1] or item[2]
            require(anchor in sections and anchor not in categories and sections[anchor].name == html.unescape(item[3]),
                    f'native nested entity destination mismatch: {page.package}.{item[3]}')
            categories[anchor] = block[1]
    require(not contents[end:].strip() and set(categories) == set(sections),
            f'incomplete native nested entity list: {page.package}')
    return categories


def check_category(pkg, decl, category):
    if decl.formal:
        valid = category == 'Generic formal parameters'
    elif decl.kind in ('function', 'procedure'):
        valid = category == 'Subprograms'
    elif decl.kind == 'subtype':
        valid = category == 'Subtypes'
    else:
        valid = category in ('Simple Types', 'Record Types', 'Array Types', 'Interface Types',
                             'Tagged Types', 'Access Types')
    require(valid, f'native nested declaration category mismatch: {pkg.name}.{decl.name}')