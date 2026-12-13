"""Restricted grammatical and lexical identity evidence for body correspondence.

The native GNATdoc projection does not use this grammar. This is not an Ada
legality checker: it relates profiles in independently qualified Ada sources.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from .errors import EnhancementError
from .profiles import closing, identifier, type_mark

INTEGER = re.compile(r'[0-9]+(?:_[0-9]+)*\Z')
DECIMAL_REAL = re.compile(r'[0-9]+(?:_[0-9]+)*\.[0-9]+(?:_[0-9]+)*\Z')
STRING = re.compile(r'"(?:[^"\r\n]|"")*"\Z')
MODES = (('in', 'out'), ('in',), ('out',))


@dataclass(frozen=True)
class InstanceMember:
    owner: str
    instance: str
    position: int
    generic: str
    member: str


Mark = str | InstanceMember


@dataclass(frozen=True)
class ClassWide:
    base: Mark


@dataclass(frozen=True)
class AccessProfile:
    kind: str
    not_null: bool
    protected: bool
    formals: tuple[tuple[str, str, Mark | ClassWide], ...]
    result: Mark | ClassWide  # empty string for a procedure


Subtype = Mark | ClassWide | AccessProfile


@dataclass(frozen=True)
class Formal:
    name: str
    mode: str
    subtype: Subtype | None
    default: tuple[str, ...] = ()
    aliased: bool = False


@dataclass(frozen=True)
class Profile:
    # None for a mark means resolution failed, not a wildcard match.
    formals: tuple[Formal, ...]
    result: Mark | ClassWide | None

    @property
    def resolved(self):
        return self.result is not None and all(
            formal.subtype is not None and formal.default != ('?',) for formal in self.formals)

    @property
    def explicitly_aliased(self):
        return any(formal.aliased for formal in self.formals)


class UnsupportedProfile(ValueError):
    """A grammar outside the implemented correspondence subset."""


def split_top(items, delimiter):
    start = 0; i = 0
    while i < len(items):
        if items[i] == '(':
            i = closing(items, i)
        elif items[i] == delimiter:
            yield items[start:i]
            start = i + 1
        i += 1
    yield items[start:]


class Binder:
    def __init__(self, resolve_type, resolve_default, *, allow_aliased=False, resolve_aliased=None):
        self.resolve_type = resolve_type
        self.resolve_default = resolve_default
        self.allow_aliased = allow_aliased
        self.resolve_aliased = resolve_aliased if resolve_aliased is not None else resolve_type

    def mark(self, items, hiding, *, aliased=False):
        base = items
        for suffix in (("'class",), ("'", 'class')):
            if items[-len(suffix):] == suffix:
                base = items[:-len(suffix)]
                break
        if not type_mark(base):
            raise UnsupportedProfile()
        resolve = self.resolve_aliased if aliased else self.resolve_type
        identity = None if base[0] in hiding else resolve(base)
        if base == items or identity is None:
            return identity
        return None if isinstance(identity, str) and identity.startswith('standard.') else ClassWide(identity)

    def access(self, items, hiding):
        not_null = items[:2] == ('not', 'null')
        items = items[2:] if not_null else items
        if items[:1] != ('access',):
            raise UnsupportedProfile()
        items = items[1:]
        protected = items[:1] == ('protected',)
        items = items[1:] if protected else items
        if not items or items[0] not in ('procedure', 'function'):
            raise UnsupportedProfile()
        kind, formals, result = self.callable(items[0], items[1:], hiding, nested=True)
        # An unresolved component never proves disjointness from an overload.
        if result is None or any(formal.subtype is None for formal in formals):
            return None
        return AccessProfile(kind, not_null, protected,
                             tuple((formal.name, formal.mode, formal.subtype) for formal in formals), result)

    def default(self, items, subtype, hiding):
        if len(items) == 1:
            token = items[0]
            if INTEGER.fullmatch(token) or DECIMAL_REAL.fullmatch(token) or STRING.fullmatch(token):
                return items
            if identifier(token) and token not in hiding and isinstance(subtype, str):
                identity = self.resolve_default(token, subtype)
                if identity is not None:
                    return identity
        return ('?',)

    def callable(self, kind, items, enclosing, *, nested):
        names = set()
        formals = []
        if items[:1] == ('(',):
            end = closing(items, 0)
            for group in split_top(items[1:end], ';'):
                parts = list(split_top(group, ':'))
                if len(parts) != 2:
                    raise UnsupportedProfile()
                ids, rest = parts
                new = ids[::2]
                if (not ids or len(ids) % 2 != 1 or any(t != ',' for t in ids[1::2])
                        or any(not identifier(t) for t in new) or len(new) != len(set(new)) or names.intersection(new)):
                    raise UnsupportedProfile()
                hiding = enclosing | names
                # RM 6.1(15/5–16): ALIASED precedes MODE in the subtype-mark
                # alternative, not the separate access_definition alternative.
                aliased = rest[:1] == ('aliased',)
                if aliased:
                    if not self.allow_aliased or nested:
                        raise UnsupportedProfile()
                    rest = rest[1:]
                mode = 'in'
                explicit_mode = False
                for prefix in MODES:
                    if rest[:len(prefix)] == prefix:
                        mode = ' '.join(prefix); rest = rest[len(prefix):]; explicit_mode = True; break
                parts = list(split_top(rest, ':='))
                if len(parts) > 2 or (len(parts) == 2 and (nested or not parts[1] or mode != 'in')):
                    raise UnsupportedProfile()
                mark = parts[0]
                if mark[:1] == ('access',) or mark[:2] == ('not', 'null'):
                    if nested or explicit_mode or aliased or len(parts) != 1:
                        raise UnsupportedProfile()
                    subtype = self.access(mark, hiding)
                else:
                    subtype = self.mark(mark, hiding, aliased=aliased)
                default = self.default(parts[1], subtype, hiding) if len(parts) == 2 else ()
                formals.extend(Formal(name, mode, subtype, default, aliased) for name in new)
                names.update(new)
            items = items[end+1:]
        if kind == 'function' and items[:1] == ('return',):
            return kind, tuple(formals), self.mark(items[1:], enclosing | names)
        if kind == 'procedure' and not items:
            return kind, tuple(formals), ''
        raise UnsupportedProfile()

    def profile(self, items):
        if len(items) < 2 or items[0] not in ('procedure', 'function') or not identifier(items[1]):
            return None
        try:
            _, formals, result = self.callable(items[0], items[2:], set(), nested=False)
        except (UnsupportedProfile, EnhancementError):
            return None
        return Profile(formals, result)


class Scope:
    """Narrow evidence over the existing source inventory, never a USE resolver."""

    def __init__(self, spec, body, ancestors, sources, header, implementation, resolve):
        self.spec, self.body, self.sources = spec, body, sources
        self.header, self.implementation, self.resolve = header, implementation, resolve
        self.chain = [spec, *ancestors]
        self.units = [*self.chain, body] if implementation else self.chain
        self.complete = all(u is not None for u in self.units)
        self.libraries = set()
        for unit in self.units:
            if unit is None:
                continue
            for name in unit.with_names | {unit.name}:
                parts = name.split('.')
                self.libraries.update('.'.join(parts[:i]) for i in range(1, len(parts)+1))

    def possible_library(self, name):
        return {key for key in (name, *(u.name + '.' + name for u in self.chain if u))
                if key in self.libraries}

    def owned_type(self, unit, member, position):
        declarations = unit.direct.get(member, ())
        eligible = [b for b in declarations if b.public and b.kind in ('type', 'subtype')]
        if len(eligible) != 1 or (position is not None and eligible[0].position >= position):
            return False
        primary = eligible[0]
        # A single private completion of a visible partial view is not a
        # competing name. Do not conflate two independent same-kind bindings.
        return len(declarations) == 1 or (len(declarations) == 2 and primary.partial_type and
               not declarations[1].public and declarations[1].kind == 'type')

    def mark(self, items, *, constant_at=None):
        if not self.complete:
            return None
        identity = self.resolve(items)
        if identity is None:
            return None
        root = items[0]
        owner, _, member = identity.rpartition('.')
        libraries = self.possible_library(root)
        if len(items) == 1:
            if libraries:
                return None
            if any(b.kind == 'literal' for unit in self.units for b in unit.direct.get(root, ())):
                return None
        else:
            if libraries - {root} or any(root in unit.direct for unit in self.units):
                return None
            if owner not in ('standard', *(u.name for u in self.chain)):
                if owner not in self.spec.public_withs or identity in self.libraries:
                    return None
        if owner == 'standard':
            return identity
        if owner in self.sources:
            unit = self.sources[owner]
            position = (constant_at if constant_at is not None else
                        self.header.position if not self.implementation else None)
            if unit is None or not self.owned_type(unit, member, position if unit is self.spec else None):
                return None
        elif constant_at is not None and owner == self.spec.name:
            return None
        return identity

    def default(self, name, subtype):
        if not self.complete or self.possible_library(name):
            return None
        owners = [(unit, binding) for unit in self.units for binding in unit.direct.get(name, ())]
        if name in ('true', 'false') and subtype == 'standard.boolean':
            return ('standard-literal', name) if not owners else None
        if len(owners) != 1:
            return None
        (unit, binding), = owners
        if (unit is not self.spec or not binding.public or
                (not self.implementation and binding.position >= self.header.position)):
            return None
        # RM 8.4(10): a use-visible homograph cannot replace an immediately
        # scoped declaration. For an enum literal, the already resolved expected
        # type is required; we never seek out a name supplied only by USE.
        if binding.kind == 'literal' and subtype == unit.name + '.' + binding.mark[0]:
            return ('enumeration-literal', subtype, name)
        if (binding.kind == 'object' and binding.mark and
                not any(name in pragma[1:] for pragma in unit.pragmas
                        if pragma[0] in ('import', 'interface', 'interface_name')) and
                self.mark(binding.mark, constant_at=binding.position) == subtype):
            return ('constant', unit.name, name)
        return None

    def profile(self, *, allow_aliased=False):
        return Binder(self.mark, self.default, allow_aliased=allow_aliased,
                      resolve_aliased=self.aliased_mark).profile(self.header.profile)

    def aliased_mark(self, items):
        return self.mark(items)