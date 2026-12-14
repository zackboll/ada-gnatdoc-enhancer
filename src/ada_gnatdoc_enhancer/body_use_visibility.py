"""E9: declaration-time evidence for bare marks, not general Ada name lookup."""
from dataclasses import dataclass

from .body_package_resolution import PackageScope, prefixes


# Also block Standard identifiers that the historical subtype binder does not
# resolve. These are not candidate types and never supply positive evidence.
# GNAT's target-dependent Long_Long_Long_Integer is directly visible where
# provided; it hides a homonymous declaration made visible only by USE.
STANDARD_SHADOWS = frozenset('''standard true false constraint_error numeric_error program_error
    storage_error tasking_error universal_integer universal_real universal_fixed universal_access
    root_integer root_real root_fixed long_long_long_integer'''.split())


@dataclass(frozen=True)
class UseWitness:
    region: str
    body: bool
    context: bool
    line: int
    written: str
    package: str
    member: str
    declaration_line: int


class UseScope(PackageScope):
    """Only direct, ordinary library-package declarative regions are modeled.

    A clause is bound in its own region, with its own context and preceding
    declarations. Its target is not re-resolved when inherited by a child or
    used by a completion. Bound names can still be vetoed at the callable.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.witnesses = {}
        self.used = self.used_packages() if self.complete and not any(u.generic for u in self.units) else None

    def regions(self, site):
        return (self.body, *self.chain) if site is self.body else tuple(
            u for u in self.chain if site.name == u.name or site.name.startswith(u.name+'.'))

    def visible(self, site, position, *, context=False, public=True):
        regions = self.regions(site)
        possible = set(prefixes(site.name)) if not context else set()
        definite = possible.copy()
        for unit in regions:
            if context and unit is not site:
                continue
            for clause in unit.with_clauses:
                if context and clause.position >= position:
                    continue
                paths = prefixes(clause.name)
                possible.update(paths)
                if not clause.limited and (not clause.private or not context and (site.body or not public)):
                    definite.update(paths)
        return possible, definite

    def direct_conflict(self, units, name, site, position, *, public):
        for unit in units:
            def in_scope(at, published):
                return (unit is not site or at < position) and (published or site.body or not public)

            if any(in_scope(b.position, b.public) for b in unit.direct.get(name, ())):
                return True
            if any(in_scope(at, published) and self.implicit_conflict(unit, at, published, definition, name)
                   for at, published, definition in unit.derivations):
                return True
        return False

    def implicit_conflict(self, unit, at, published, definition, name):
        # An opaque base can introduce an implicit homograph. The RM defines
        # the named primitives of this predefined base (7.6). Admit that
        # precise parent only, with no interface progenitor.
        base = ('ada', '.', 'finalization', '.', 'limited_controlled')
        if definition[:5] != base or definition[5:7] not in (('with', 'record'), ('with', 'null')):
            return True
        possible, definite = self.visible(unit, at, public=published)
        return (name in {'initialize', 'finalize'} or 'ada.finalization' not in definite or
                any(p in self.sources for p in ('ada', 'ada.finalization')) or
                'ada.finalization.limited_controlled' in possible or
                any('ada' in u.direct or u.name+'.ada' in possible for u in self.regions(unit)))

    def candidates(self, site, root):
        return {root, *(p+'.'+root for p in prefixes(site.name))}

    def target(self, unit, clause, written):
        root, dot, rest = written.partition('.')
        possible, definite = self.visible(unit, clause.position, context=clause.context, public=clause.public)
        roots = ({root} if clause.context else self.candidates(unit, root)) & possible
        if (len(roots) != 1 or root in self.standard or root in STANDARD_SHADOWS or
                not clause.context and self.direct_conflict(self.regions(unit), root, unit, clause.position,
                                                            public=clause.public)):
            return None
        owner = next(iter(roots)) + dot + rest
        if owner not in definite or owner in {u.name for u in self.regions(unit)}:
            return None
        path = prefixes(owner)
        for i, key in enumerate(path):
            package = self.sources.get(key)
            if package is None or package.generic or package.name != key or (
                    i+1 < len(path) and path[i+1].rsplit('.', 1)[1] in package.direct):
                return None
        return owner

    def used_packages(self):
        found = {}
        for unit in self.regions(self.site):
            for clause in unit.use_clauses:
                if clause.kind == 'type':
                    continue
                if not clause.public and not self.implementation:
                    continue
                if clause.kind != 'package' or unit is self.site and clause.position >= self.header.position:
                    return None
                for written in clause.names:
                    owner = self.target(unit, clause, written)
                    if owner is None:
                        return None
                    found.setdefault(owner, []).append((unit, clause, written))
        return found

    def mark(self, items, *, constant_at=None):
        identity = super().mark(items, constant_at=constant_at)
        if identity is not None:
            if isinstance(identity, str):
                owner, _, _ = identity.rpartition('.')
                if owner != 'standard' and self.sources.get(owner) is None:
                    return None  # no opaque selected type facts in an E9 proof
            return identity
        if constant_at is not None or len(items) != 1 or not self.used:
            return None
        name, = items
        position, site = self.header.position, self.site
        possible, _ = self.visible(site, position, public=self.header.public)
        if (name in self.standard or name in STANDARD_SHADOWS or
                self.candidates(site, name) & (possible | self.sources.keys()) or
                self.direct_conflict(self.regions(site), name, site, position, public=self.header.public)):
            return None
        owners = []
        for owner in self.used:
            unit = self.sources[owner]
            child = owner+'.'+name
            if (child in possible or child in self.sources or any(unit is u for u in self.regions(site)) or any(
                    published for _, published, _ in unit.derivations)):
                return None
            if name in unit.direct:
                owners.append(owner)
        if len(owners) != 1:
            return None
        owner, = owners
        unit = self.sources[owner]
        if not self.owned_type(unit, name, None) or not any(b.public and b.kind == 'type' and not b.partial_type
                                                          for b in unit.direct[name]):
            return None
        self.witnesses[name] = tuple(UseWitness(u.name, u.body, c.context, c.line, written,
                                               owner, name, unit.public_types[name])
                                     for u, c, written in self.used[owner])
        return owner+'.'+name

    def aliased_mark(self, items):
        # E9 cannot use supplemental private-child evidence, even indirectly
        # to exclude a competing explicitly aliased profile.
        return self.mark(items)