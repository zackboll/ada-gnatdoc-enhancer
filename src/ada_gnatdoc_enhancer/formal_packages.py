"""Formal package parameters: source-owned associations, never instances.

``with package P is new T (...)`` declares a parameter of a generic unit. It
is not a library-level instance and has no expansion of its own. GNAT resolves
P.Member to the declaration of Member in the template T; that is the only
destination derived here, and only from the template's own inventory.

This is a bounded association checker, not an Ada front end. Whatever it
cannot establish is an error for the caller to reject or leave unlinked.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from .body_inventory import parse_generic_template, parse_unit
from .errors import EnhancementError
from .language import lexeme
from .profiles import closing, identifier, type_mark
from .source_lexer import tokenize
from .util import require

STANDARD = frozenset('''boolean character wide_character wide_wide_character string
wide_string wide_wide_string integer natural positive short_integer long_integer
long_long_integer float short_float long_float long_long_float duration'''.split())
DISCRETE = (('(', '<>', ')'), ('range', '<>'), ('mod', '<>'))
FLOAT = ('digits', '<>')
FIXED = ('delta', '<>')
DECIMAL = ('delta', '<>', 'digits', '<>')
PRIVATE = ('private',)
LIMITED = ('limited', 'private')
DEFINITE = (*DISCRETE, FLOAT, FIXED, DECIMAL, PRIVATE)
STANDARD_CATEGORIES = {
    **dict.fromkeys(('boolean', 'character', 'wide_character', 'wide_wide_character'), DISCRETE[0]),
    **dict.fromkeys(('integer', 'natural', 'positive', 'short_integer', 'long_integer', 'long_long_integer'),
                    DISCRETE[1]),
    **dict.fromkeys(('float', 'short_float', 'long_float', 'long_long_float'), FLOAT),
    'duration': FIXED,
}
INTEGERS = frozenset(('standard.integer', 'standard.natural', 'standard.positive'))
NUMBER = re.compile(r'[0-9]+(?:_[0-9]+)*\Z')


@dataclass(frozen=True)
class Formal:
    """One generic formal parameter, in declaration order."""
    name: str
    kind: str  # type, object, package, subprogram or unsupported
    definition: tuple[str, ...] = ()  # of a type; the subtype mark of an object
    default: tuple[str, ...] = ()
    template: str = ''
    actuals: tuple[tuple[str | None, tuple[str, ...]], ...] = ()


@dataclass(frozen=True)
class FormalPackage:
    """A checked formal package. An association of None is a box."""
    identity: str
    template: str
    associations: tuple[tuple[str, tuple | None], ...]


@dataclass(frozen=True)
class Entry:
    formal: Formal
    identity: str
    package: FormalPackage | None = None


def words_of(text, reserved):
    return tuple(t.text if t.kind in ('string', 'character') else lexeme(t.text.lower(), reserved)
                 for t in tokenize(text, reserved) if t.kind not in ('space', 'comment'))


def statement(words, at):
    """Index after the semicolon that ends the statement starting at `at`."""
    while at < len(words):
        if words[at] == '(':
            at = closing(words, at)
        elif words[at] == ';':
            return at + 1
        at += 1
    raise EnhancementError('incomplete generic formal part')


def parse_actuals(items):
    """(selector or None, tokens) for each association, in source order."""
    groups = []; start = at = 0
    while at < len(items):
        if items[at] == '(':
            at = closing(items, at)
        elif items[at] == ',':
            groups.append(items[start:at]); start = at + 1
        at += 1
    groups.append(items[start:])
    result = []
    for group in groups:
        selector = None
        if group[1:2] == ('=>',):
            selector, group = group[0], group[2:]
            require(selector == 'others' or identifier(selector), 'unsupported generic association selector')
        require(group and '=>' not in group[:1], 'empty generic association')
        result.append((selector, tuple(group)))
    return tuple(result)


def parse_formal(words):
    """The parameters declared by one complete formal declaration."""
    words = tuple(words)
    require(words[-1:] == (';',), 'incomplete generic formal declaration')
    body = words[:-1]
    if body[:2] == ('with', 'package'):
        require(len(body) > 5 and identifier(body[2]) and body[3:5] == ('is', 'new'),
                'unsupported formal package declaration')
        end = 5
        while end < len(body) and body[end] != '(':
            end += 1
        require(type_mark(body[5:end]), 'unsupported formal package template name')
        actuals = ()
        if end < len(body):
            require(closing(body, end) == len(body) - 1 and end + 1 < len(body) - 1,
                    'unsupported formal package actual part')
            actuals = parse_actuals(body[end+1:-1])
        return (Formal(body[2], 'package', template=''.join(body[5:end]), actuals=actuals),)
    if body[:1] == ('with',):
        require(body[1:2] in (('function',), ('procedure',)) and len(body) > 2, 'unsupported generic formal')
        return (Formal(body[2], 'subprogram'),)
    if body[:1] == ('type',):
        # Unknown discriminants stay in the definition, so only a box matches it.
        require(len(body) > 1 and identifier(body[1]), 'unsupported generic formal type')
        return (Formal(body[1], 'type', body[3:] if body[2:3] == ('is',) else body[2:]),)
    require(':' in body, 'unsupported generic formal')
    colon = body.index(':'); names = body[:colon]; mark = body[colon+1:]; default = ()
    require(len(names) % 2 == 1 and all(identifier(t) if i % 2 == 0 else t == ',' for i, t in enumerate(names)),
            'unsupported generic formal object')
    if ':=' in mark:
        split = mark.index(':='); default = mark[split+1:]; mark = mark[:split]
        require(default, 'unsupported generic formal object default')
    for mode in (('in', 'out'), ('in',)):
        if mark[:len(mode)] == mode:
            mark = mark[len(mode):]
            break
    # An access definition or null exclusion keeps the name, which still hides
    # outer declarations, but no subtype mark.
    return tuple(Formal(name, 'object', mark if type_mark(mark) else (), default) for name in names[::2])


@lru_cache(maxsize=256)
def library_formals(text, reserved):
    """Formals of a library generic package declaration, or None for any other unit."""
    words = words_of(text, reserved); at = 0
    while words[at:at+1] and words[at] in ('with', 'use', 'pragma', 'limited', 'private'):
        if words[at:at+2] == ('private', 'generic'):
            return None
        at = statement(words, at)
    if words[at:at+1] != ('generic',):
        return None
    at += 1; result = []
    while words[at:at+1] and words[at] not in ('package', 'function', 'procedure'):
        end = statement(words, at)
        if words[at] not in ('use', 'pragma'):
            try:
                result.extend(parse_formal(words[at:end]))
            except EnhancementError:
                # Publications without this feature stay unaffected; resolve() rejects it.
                name = next((w for w in words[at:end] if identifier(w)), '')
                result.append(Formal(name, 'unsupported'))
        at = end
    end = at + 1
    while words[end:end+1] and words[end] not in ('is', 'renames', ';'):
        end += 1
    if words[at:at+1] != ('package',) or words[end:end+1] != ('is',) or words[end+1:end+2] == ('new',):
        return None  # A generic renaming or subprogram is not a package template.
    return tuple(result)


@lru_cache(maxsize=256)
def scope_unit(text, reserved):
    return parse_unit(text, body=False, reserved=reserved) or parse_generic_template(text, reserved)


def own_formals(pkg):
    if pkg.parent is None:
        return library_formals(pkg.source, pkg.reserved) or ()
    return tuple(f for d in pkg.declarations if d.formal
                 for f in parse_formal(words_of(d.signature, pkg.reserved)))


def has_formal_packages(pkg):
    return any(f.kind in ('package', 'unsupported') for f in own_formals(pkg))


def ordinary_imports(root):
    unit = scope_unit(root.source, root.reserved)
    require(unit is not None, f'unsupported generic library scope: {root.name}')
    # A private or limited clause makes nothing visible to a public formal part.
    names = {c.name for c in unit.with_clauses if not c.private and not c.limited}
    return names - {c.name for c in unit.with_clauses if c.private or c.limited}


def bound(scope, name):
    """Whether a scope directly declares `name`, private parts included."""
    unit = scope.scope if scope.parent is not None else scope_unit(scope.source, scope.reserved)
    require(unit is not None, f'cannot establish visible declarations: {scope.name}')
    return name in unit.direct


def ancestors(key):
    while '.' in key:
        key = key.rpartition('.')[0]
        yield key


def lexical(pkg, source, root, where):
    """Library owner and ancestor packages, after ruling out declared homographs."""
    from .nested_packages import scope_chain
    chain = list(scope_chain(pkg, source))
    library = chain[-1]
    outer = list(ancestors(library.name.lower()))
    require(all(scope in source for scope in outer), f'missing ancestor scope: {where}')
    # The simple name of an enclosing unit is directly visible as well.
    require(not any('.' in key and key.rpartition('.')[2] == root
                    for key in [*(s.name.lower() for s in chain), *outer]),
            f'name denotes an enclosing unit: {where}')
    require(not any(bound(scope, root) for scope in chain), f'shadowed name: {where}')
    return library, outer


def template_of(name, pkg, source, entries):
    """The one library generic package that a formal package's NEW name denotes."""
    root = name.split('.')[0]
    where = f'{pkg.name}: {name}'
    require(root not in entries, f'formal package template is hidden by a generic formal: {where}')
    library, outer = lexical(pkg, source, root, where)
    imports = ordinary_imports(library)
    visible = imports | {a for i in imports for a in ancestors(i)}
    target = name
    for scope in outer:
        require(not bound(source[scope], root), f'shadowed name: {where}')
        if scope + '.' + root in visible:
            target = scope + '.' + name
            break
    require(target in imports and target in source, f'unknown or unimported formal package template: {where}')
    require(source[target].parent is None and
            library_formals(source[target].source, source[target].reserved) is not None,
            f'formal package template is not a library generic package: {where}')
    return target


def type_actual(words, pkg, source, entries):
    name = ''.join(words); where = f'{pkg.name}: {name}'
    require(type_mark(words), f'unsupported actual type: {where}')
    entry = entries.get(words[0])
    if entry is not None:
        from .nested_packages import scope_chain
        declaring = entry.identity.rpartition('.')[0]
        for owner in scope_chain(pkg, source):
            if owner.name.lower() == declaring:
                break
            require(not bound(owner, words[0]), f'shadowed name: {where}')
        else:
            raise EnhancementError(f'unknown declaring scope: {where}')
        if entry.formal.kind == 'type' and len(words) == 1:
            return 'formal', entry.identity
        require(entry.package is not None and len(words) == 3 and
                words[2] in source[entry.package.template].public_types, f'unsupported actual type: {where}')
        return 'member', entry.identity, words[2]
    library, outer = lexical(pkg, source, words[0], where)
    if len(words) == 1:
        for scope in outer:
            if name in source[scope].public_types:
                return 'type', scope + '.' + name
            require(not bound(source[scope], name), f'shadowed name: {where}')
        require(name in STANDARD, f'unresolved actual type: {where}')
        return 'type', 'standard.' + name
    owner, _, selected = name.rpartition('.')
    require(not any(bound(source[scope], words[0]) for scope in outer), f'shadowed name: {where}')
    require((owner in outer or owner in ordinary_imports(library)) and owner in source and
            selected in source[owner].public_types, f'unresolved actual type: {where}')
    return 'type', name


def concrete_category(pkg, name, before=None):
    """Category of a public type or a plain subtype of an earlier local type.

    Resolve subtype bases in the declaration's scope, never in the scope that
    supplies the actual. Only the template's own formal definitions are used
    for its member types; a box does not reveal the type of a future actual.
    """
    decl = pkg.public_types.get(name)
    if decl is None or pkg.inventory_error or decl.formal or decl.token_offset is None:
        return None
    if before is not None and decl.token_offset >= before:
        return None
    words = words_of(decl.signature, pkg.reserved)
    if words[:3] != (decl.kind, name, 'is') or words[-1:] != (';',):
        return None  # No discriminants, partial/incomplete declarations or extended headers.
    definition = words[3:-1]
    if decl.kind == 'subtype':
        if len(definition) != 1 or not identifier(definition[0]):
            return None
        base = definition[0]
        if base in pkg.public_types:
            return concrete_category(pkg, base, decl.token_offset)
        formal = next((f for f in own_formals(pkg) if f.name == base), None)
        if formal is not None and formal.kind == 'type' and not bound(pkg, base):
            return formal.definition
        return None
    if len(definition) > 1 and '<>' not in definition:
        category = {'digits': FLOAT, 'range': DISCRETE[1], 'mod': DISCRETE[2]}.get(definition[0])
        if category is not None:
            return category
        if definition[0] == 'delta' and NUMBER.fullmatch(definition[1].replace('.', '')):
            # Do not mistake an attribute such as T'Digits in an expression
            # for the decimal fixed-point definition's keyword.
            if definition[2:3] == ('digits',):
                return DECIMAL
            if definition[2:3] == ('range',):
                return FIXED
        if definition[0] == '(' and definition[-1] == ')':
            return DISCRETE[0]
    if (definition in (PRIVATE, ('null', 'record')) or
            definition[:1] == ('record',) and definition[-2:] == ('end', 'record')):
        return PRIVATE
    if (definition in (LIMITED, ('limited', 'null', 'record')) or
            definition[:2] == ('limited', 'record') and definition[-2:] == ('end', 'record')):
        return LIMITED
    return None


def actual_category(value, words, source, entries):
    kind, identity, *member = value
    if kind == 'formal':
        return entries[words[0]].formal.definition
    if kind == 'member':
        return concrete_category(source[entries[words[0]].package.template], member[0])
    owner, _, name = identity.rpartition('.')
    if owner == 'standard':
        return STANDARD_CATEGORIES.get(name)
    return concrete_category(source[owner], name)


def type_compatible(wanted, actual):
    if wanted == PRIVATE:
        return actual in DEFINITE
    if wanted == LIMITED:
        return actual in (*DEFINITE, LIMITED)
    if wanted == DISCRETE[0]:
        return actual in DISCRETE
    # Matching tokens are not sufficient evidence for derived, access, array,
    # tagged or discriminated formal types, whose matching rules go further.
    return wanted in (*DISCRETE[1:], FLOAT, FIXED, DECIMAL) and wanted == actual


def integer_object(formal, pkg, source, entries):
    """Whether a formal object has a predefined integer subtype, so that types can be compared."""
    return bool(formal.definition) and type_actual(formal.definition, pkg, source, entries)[1] in INTEGERS


def object_actual(words, pkg, source, entries):
    if len(words) == 1:
        if NUMBER.match(words[0]):
            return 'value', str(int(words[0].replace('_', '')))
        entry = entries.get(words[0])
        if entry is not None and entry.formal.kind == 'object' and integer_object(entry.formal, pkg, source, entries):
            return 'formal', entry.identity
    raise EnhancementError(f"unsupported actual object: {pkg.name}: {' '.join(words)}")


def substituted(value, given):
    """A template-space association, in the space of the instantiating unit."""
    if value[0] in ('formal', 'package') and value[1] in given:
        return given[value[1]]
    if value[0] == 'member' and value[1] in given:
        package = given[value[1]]
        return None if package is None else ('member', package[1], value[2])
    return value


def compatible(parameter, actual, given, where):
    """RM 12.7: the actual instance must match every association that is not a box."""
    require(actual.template == parameter.template, f'actual package has another template: {where}')
    observed = dict(actual.associations)
    for name, value in parameter.associations:
        if value is None:
            continue
        expected = substituted(value, given)
        require(expected is not None and observed[name] == expected,
                f'incompatible formal package association: {where}.{name}')


def selected_actuals(formal, order, where):
    """Actual tokens by formal name, and whether a box covers the others."""
    if formal.actuals == ((None, ('<>',)),):
        return {}, True
    named = {}; others = False
    for position, (selector, words) in enumerate(formal.actuals):
        require(not others, f'association after OTHERS: {where}')
        if selector == 'others':
            require(words == ('<>',), f'OTHERS association requires a box: {where}')
            others = True
            continue
        if selector is None:
            # Positional associations come first, so each earlier one is named.
            require(all(s is None for s, _ in formal.actuals[:position]) and position < len(order) and
                    words != ('<>',), f'misplaced or excess positional association: {where}')
            selector = order[position]
        require(selector in order, f'unknown generic formal: {where}: {selector}')
        require(selector not in named, f'duplicate generic association: {where}: {selector}')
        named[selector] = words
    return named, others


def associate(formal, pkg, source, entries, active):
    """Check one formal package completely: template, associations and packages."""
    where = f'{pkg.name}.{formal.name}'
    template = template_of(formal.template, pkg, source, entries)
    parameters = resolve(source[template], source, active)
    named, others = selected_actuals(formal, list(parameters), where)
    given = {}; result = []
    for name, parameter in parameters.items():
        kind = parameter.formal.kind; words = named.get(name)
        if words is None and not others and kind == 'object' and parameter.formal.default:
            value = 'default', parameter.identity
        elif words is None:
            require(others, f'missing generic association: {where}: {name}')
            value = None
        elif words == ('<>',):
            value = None
        elif kind == 'type':
            value = type_actual(words, pkg, source, entries)
            require(type_compatible(parameter.formal.definition, actual_category(value, words, source, entries)),
                    f'incompatible formal type association: {where}: {name}')
        elif kind == 'object':
            require(integer_object(parameter.formal, source[template], source, parameters),
                    f'unsupported actual object type: {where}: {name}')
            value = object_actual(words, pkg, source, entries)
        elif kind == 'package':
            entry = entries.get(words[0]) if len(words) == 1 else None
            require(entry is not None and entry.package is not None,
                    f'actual is not an earlier formal package: {where}: {name}')
            value = 'package', entry.identity
            compatible(parameter.package, entry.package, given, f'{where}: {name}')
        else:
            raise EnhancementError(f'unsupported formal subprogram association: {where}: {name}')
        given[parameter.identity] = value
        result.append((name, value))
    return FormalPackage(pkg.name.lower() + '.' + formal.name, template, tuple(result))


def resolve(pkg, source, active=()):
    """Checked formals visible inside `pkg`; inner declarations hide outer ones."""
    key = pkg.name.lower()
    require(key not in active, f'circular formal package template: {pkg.name}')
    entries = {}
    if pkg.parent is not None:
        require(pkg.parent in source, 'invalid nested package ownership')
        entries.update(resolve(source[pkg.parent], source, active))
    seen = set()
    for formal in own_formals(pkg):
        require(formal.name not in seen, f'duplicate generic formal: {pkg.name}.{formal.name}')
        seen.add(formal.name)
        require(formal.kind != 'unsupported', f'unsupported generic formal: {pkg.name}.{formal.name}')
        require(not bound(pkg, formal.name), f'generic formal is also declared: {pkg.name}.{formal.name}')
        package = associate(formal, pkg, source, entries, (*active, key)) if formal.kind == 'package' else None
        entries[formal.name] = Entry(formal, key + '.' + formal.name, package)
    return entries


def failure(pkg, source):
    """Why the visible formal parts cannot be established, or None."""
    try:
        resolve(pkg, source)
    except EnhancementError as error:
        return str(error)
    return None


def member(prefix, name, owner, source):
    """(formal identity, template identity) of a type selected from a formal package.

    Only formals that `owner` itself declares are considered; the caller walks
    the lexical scopes.
    """
    if not any(f.name == prefix and f.kind == 'package' for f in own_formals(owner)):
        return None
    if failure(owner, source) is not None or bound(owner, prefix):
        return None
    package = resolve(owner, source)[prefix].package
    declaration = source[package.template].public_types.get(name)
    if declaration is None or declaration.formal:
        return None
    return package.identity + '.' + name, package.template + '.' + name


def reference(name, text, start, end, pkg, source):
    """Template identity of a formal package member named in a declaration.

    The destination is the template's genuine declaration, as in GNAT's own
    cross-reference. It says nothing about any concrete instance.
    """
    from .nested_packages import scope_chain
    from .syntax import _current_type_context
    prefix, _, selected = name.lower().rpartition('.')
    if not prefix or '.' in prefix or not _current_type_context(text, start, end, pkg.reserved):
        return None
    # A parameter, component or discriminant of the same name hides the package.
    words = words_of(text, pkg.reserved)
    if any(word == prefix and words[i+1:i+2] != ('.',) and words[max(i-1, 0):i] != ('.',)
           for i, word in enumerate(words)):
        return None
    for owner in scope_chain(pkg, source):
        if any(f.name == prefix for f in own_formals(owner)):
            found = member(prefix, selected, owner, source)
            return found and found[1]
        if bound(owner, prefix) or owner.name.lower().rpartition('.')[2] == prefix:
            return None
    return None


def accounting(source):
    """Number of formal package parameters by declaring generic package."""
    counts = {pkg.name: sum(f.kind == 'package' for f in own_formals(pkg)) for pkg in source.values()}
    return {name: count for name, count in sorted(counts.items()) if count}
