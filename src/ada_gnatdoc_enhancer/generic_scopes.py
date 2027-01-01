"""Owned package paths for generic declaration and correspondence evidence.

Keep the selected declaration, the package hops and the template separate.
Following an instance to its template does not make template members native
declarations of the instance, or make two instances interchangeable.
"""
from __future__ import annotations

from dataclasses import dataclass

from .body_inventory import PackageReference, parse_library_reference
from .errors import EnhancementError
from .formal_packages import own_formals, scope_unit
from .nested_packages import scope_chain


@dataclass(frozen=True)
class Hop:
    owner: str
    name: str
    offset: int
    reference: PackageReference


@dataclass(frozen=True)
class Selection:
    owner: str
    name: str
    hops: tuple[Hop, ...]

    @property
    def identity(self):
        return self.owner + '.' + self.name


@dataclass(frozen=True)
class PackagePath:
    owner: str
    generic: bool
    hops: tuple[Hop, ...] = ()


class Scopes:
    def __init__(self, source):
        self.source = source
        self.units = {}
        self.library_refs = {}

    def unit(self, key):
        if key not in self.units:
            pkg = self.source[key]
            self.units[key] = pkg.scope or scope_unit(pkg.source, pkg.reserved)
            if self.units[key] is None and pkg.parent is None:
                parsed = parse_library_reference(pkg.source, pkg.reserved)
                if parsed and parsed[0].name == key:
                    unit, ref, offset = parsed
                    self.units[key] = unit
                    self.library_refs[key] = Hop(key, '', offset, ref)
        return self.units[key]

    def lexical(self, key, offset):
        chain = list(scope_chain(self.source[key], self.source))
        for pkg in chain:
            yield pkg.name.lower(), offset
            offset = pkg.scope_offset
        parent = chain[-1].name.lower().rpartition('.')[0]
        while parent:
            if parent not in self.source or self.source[parent].parent is not None:
                raise EnhancementError('unavailable ancestor scope: ' + parent)
            yield parent, None
            parent = parent.rpartition('.')[0]

    def bindings(self, key, name, before):
        pkg = self.source[key]
        unit = self.unit(key)
        if unit is None:
            raise EnhancementError('unavailable package scope: ' + key)
        return [(binding, pkg.scope_offset + unit.offsets[binding.position])
                for binding in unit.direct.get(name, ())
                if before is None or pkg.scope_offset + unit.offsets[binding.position] < before]

    def has_nested_package_reference(self, key):
        unit = self.unit(key)
        return unit is not None and any(b.public and b.package_reference for rows in unit.direct.values() for b in rows)

    def package(self, key, active):
        unit = self.unit(key)
        if not unit:
            return None
        hop = self.library_refs.get(key)
        if hop:
            return self.follow(hop, active)
        return PackagePath(key, unit.generic or self.source[key].parent is not None)

    def follow(self, hop, active):
        if hop in active:
            return None
        target = self.path(hop.reference.target.split('.'), hop.owner, hop.offset, (*active, hop))
        if target is None or target.generic != (hop.reference.form == 'instance'):
            return None
        return PackagePath(target.owner, False, (hop, *target.hops))

    def select(self, path, name, before, active):
        key = path.owner
        candidates = self.bindings(key, name, before)
        child = self.source.get(key + '.' + name)
        if len(candidates) != 1:
            return None
        binding, offset = candidates[0]
        if not binding.public or binding.kind != 'package':
            return None
        if binding.package_reference:
            resolved = self.follow(Hop(key, name, offset, binding.package_reference), active)
        elif child is not None and child.parent == key and child.scope_offset == offset:
            resolved = self.package(key + '.' + name, active)
        else:
            return None
        if resolved is None:
            return None
        return PackagePath(resolved.owner, resolved.generic, (*path.hops, *resolved.hops))

    def path(self, names, key, offset, active):
        root, *rest = names
        chain = list(self.lexical(key, offset))
        library = next(owner for owner, _ in chain if self.source[owner].parent is None)
        parsed = self.unit(library)
        if parsed is None:
            return None
        # A private/limited context clause cannot establish public visibility.
        possible = {c.name for c in parsed.with_clauses}
        imported = {c.name for c in parsed.with_clauses if not c.limited and not c.private}
        for owner, before in chain:
            bindings = self.bindings(owner, root, before)
            if bindings:
                if any(f.name == root for f in own_formals(self.source[owner])):
                    return None
                chosen = self.select(PackagePath(owner, False), root, before, active)
                return self.descend(chosen, rest, chain, active)
            if any(f.name == root for f in own_formals(self.source[owner])):
                return None  # FORMAL-001 owns resolution of formal packages.
            if owner.rsplit('.', 1)[-1] == root:
                # While resolving a library renaming/instantiation its own
                # name has not been declared yet.
                if owner != library or owner not in self.library_refs:
                    if self.source[owner].parent is None:
                        qualified = self.import_path(owner, rest, possible, imported, chain, active)
                        if qualified is not False:
                            return qualified
                    return self.descend(self.package(owner, active), rest, chain, active)
            if self.source[owner].parent is not None:
                continue
            candidate = owner + '.' + root
            # Relative child-unit names only through a visible enclosing unit;
            # use clauses and coincidentally equal suffixes grant nothing.
            relative = self.import_path(candidate, rest, possible, imported, chain, active)
            if relative is not False:
                return relative
        chosen = self.import_path(root, rest, possible, imported, chain, active)
        return chosen if chosen is not False else None

    def import_path(self, root, rest, possible, imported, chain, active):
        paths = [root]
        for item in rest:
            paths.append(paths[-1] + '.' + item)
        visible = next((i for i, name in reversed(list(enumerate(paths)))
                        if name in possible or any(i == 0 and p.startswith(name + '.') for p in possible)), None)
        if visible is None:
            return False  # No visible root in this lexical scope.
        owner = paths[visible]
        if owner not in self.source or self.source[owner].parent is not None:
            return None
        if owner not in imported and not (visible == 0 and any(p.startswith(owner + '.') for p in imported)):
            return None
        for p, child in zip(paths, paths[1:visible+1]):
            if p not in self.source or self.bindings(p, child.rsplit('.', 1)[-1], None):
                return None
        return self.descend(self.package(owner, active), rest[visible:], chain, active)

    def descend(self, chosen, rest, chain, active):
        cutoffs = dict(chain)
        for part in rest:
            if chosen is None or chosen.generic:
                return None
            chosen = self.select(chosen, part, cutoffs.get(chosen.owner), active)
        return chosen

    def member(self, mark, pkg, offset):
        key = pkg.name.lower()
        *prefix, name = mark.lower().split('.')
        if not prefix or offset is None:
            return None
        try:
            path = self.path(prefix, key, offset, ())
            if path is None or path.generic:
                return None
            member = self.source[path.owner].public_types.get(name)
            before = dict(self.lexical(key, offset)).get(path.owner)
            bindings = self.bindings(path.owner, name, before)
            if member is None or member.formal or sum(b.public for b, _ in bindings) != 1:
                return None
            return Selection(path.owner, name, path.hops)
        except (EnhancementError, RecursionError):
            return None