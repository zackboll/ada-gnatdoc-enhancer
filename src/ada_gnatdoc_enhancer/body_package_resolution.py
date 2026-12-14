"""Bounded library and package-prefix evidence for BODY-004B profiles only."""
from __future__ import annotations

from dataclasses import dataclass

from .body_profiles import InstanceMember, Scope


# Language-defined type declarations (RM A.18.2 and A.18.11), not an
# inference from actuals or from the member spelling of some other instance.
LANGUAGE_GENERICS = {
    'ada.containers.vectors': frozenset({'vector'}),
    'ada.containers.indefinite_vectors': frozenset({'vector'}),
}


def prefixes(name):
    parts = name.split('.')
    return tuple('.'.join(parts[:i]) for i in range(1, len(parts) + 1))


@dataclass(frozen=True)
class LibraryVisibility:
    possible: frozenset[str]
    nonlimited: frozenset[str]


class PackageScope(Scope):
    def __init__(self, *args, standard, rules):
        super().__init__(*args)
        self.standard = standard
        self.rules = rules
        self.used_rules = set()
        self.site = self.body if self.implementation else self.spec
        self.visibility = {False: self.library_visibility(False), True: self.library_visibility(True)}

    def library_visibility(self, implementation):
        definite = set(prefixes(self.spec.name))
        possible = set(definite)
        units = [*self.chain, self.body] if implementation else self.chain
        for unit in units:
            if unit is None:
                continue
            for clause in unit.with_clauses:
                names = prefixes(clause.name)
                possible.update(names)
                if not clause.limited and (not clause.private or implementation and unit is self.spec):
                    definite.update(names)
        return LibraryVisibility(frozenset(possible), frozenset(definite))

    def bindings_before(self, name, site, position):
        units = [*self.chain, self.body] if site is self.body else self.chain
        return [(unit, b) for unit in units for b in unit.direct.get(name, ())
                if unit is not site or b.position < position]

    def roots(self, root, visibility):
        return {name for name in (root, *(unit.name + '.' + root for unit in self.chain))
                if name in visibility.possible}

    def library(self, name, site, position, *, allow_generic=False):
        """Select one library path without resolving any renaming or instance."""
        root, dot, tail = name.partition('.')
        visibility = self.visibility[site is self.body]
        roots = self.roots(root, visibility)
        if (root in self.standard or root == 'standard' or len(roots) != 1 or
                self.bindings_before(root, site, position)):
            return None
        (prefix,) = roots
        if prefix != root and 'E1' not in self.rules:
            return None
        owner = prefix + dot + tail
        if owner not in visibility.nonlimited:
            return None
        # Do not follow a selected component through a nested declaration or
        # an unparsed parent. Only language-defined generic paths have explicit
        # evidence independent of the source inventory.
        intrinsic = allow_generic and owner in LANGUAGE_GENERICS and owner not in self.sources
        path = prefixes(owner)
        for parent, child in zip(path, path[1:]):
            unit = self.sources.get(parent)
            if unit is None:
                if not intrinsic or parent in self.sources:
                    return None
            elif unit.generic or unit.name != parent or child.rsplit('.', 1)[1] in unit.direct:
                return None
        unit = self.sources.get(owner)
        if intrinsic or unit is not None and unit.name == owner and unit.generic == allow_generic:
            return owner
        return None

    def library_type(self, owner, member):
        unit = self.sources[owner]
        if owner + '.' + member in self.visibility[self.implementation].possible:
            return None
        position = self.header.position if unit is self.site else None
        if self.implementation and unit is self.spec and any(
                    b.position < self.header.position for b in self.body.direct.get(member, ())):
            return None
        if self.owned_type(unit, member, position):
            return owner + '.' + member
        return None

    def aliased_mark(self, items):
        identity = self.mark(items)
        if identity is not None or 'E2' not in self.rules or not self.complete or not self.implementation or len(items) != 3:
            return identity
        # A private child may supply subtype evidence only through a direct
        # body alias. Do not add it to public or historical type resolution.
        alias, _, member = items
        owners = self.bindings_before(alias, self.body, self.header.position)
        if len(owners) != 1 or owners[0][0] is not self.body:
            return None
        binding = owners[0][1]
        ref = binding.package_reference
        if ref is None or ref.form != 'renaming':
            return None
        child = ref.target
        parent, _, _ = child.rpartition('.')
        unit = getattr(self.sources, 'private_libraries', {}).get(child)
        if (unit is None or not parent or not self.spec.name.startswith(parent+'.') or
                self.roots(alias, self.visibility[True]) - {child}):
            return None
        # RM 10.1.2: the body of a public descendant can see the private
        # child through a nonlimited WITH or its own spec's PRIVATE WITH.
        if not any(c.name == child and not c.limited and (site is self.spec or not c.private)
                   for site in (self.spec, self.body) for c in site.with_clauses):
            return None
        path = prefixes(child)
        visibility = self.visibility[True]
        if (self.roots(path[0], visibility) != {path[0]} or
                self.bindings_before(path[0], self.body, binding.position) or
                child+'.'+member in visibility.possible):
            return None
        for prefix, selected in zip(path, path[1:]):
            owner = self.sources.get(prefix)
            if owner is None or owner.generic or selected.rsplit('.', 1)[1] in owner.direct:
                return None
        # A subtype declaration may denote the same Ada type as a public
        # formal. Only an actual type declaration establishes this witness.
        if not self.owned_type(unit, member, None) or not any(
                b.public and b.kind == 'type' for b in unit.direct[member]):
            return None
        self.used_rules.add('E2')
        return child+'.'+member

    def instance_member(self, unit, name, binding, member):
        if unit is not self.spec or not binding.public:
            return None
        target = self.library(binding.package_reference.target, unit, binding.position, allow_generic=True)
        if target is None:
            return None
        if target in self.sources:
            template = self.sources[target]
            if (not self.owned_type(template, member, None) or
                    not any(b.public and b.kind == 'type' for b in template.direct[member])):
                return None
        elif member not in LANGUAGE_GENERICS.get(target, ()):
            return None
        return InstanceMember(unit.name, name, binding.position, target, member)

    def mark(self, items, *, constant_at=None):
        # Do not extend the E4 default grammar or name evidence.
        if constant_at is not None or len(items) == 1 or items[0] == 'standard':
            return super().mark(items, constant_at=constant_at)
        if not self.complete:
            return None
        legacy = super().mark(items)
        owners = self.bindings_before(items[0], self.site, self.header.position)
        name = ''.join(items)
        package, _, member = name.rpartition('.')
        site_visibility = self.visibility[self.implementation]
        if owners:
            if len(items) != 3 or len(owners) != 1:
                return None
            (unit, binding), = owners
            ref = binding.package_reference
            if ref is None or unit is not self.body and (unit is not self.spec or not binding.public):
                return None
            roots = self.roots(package, site_visibility)
            if ref.form == 'renaming' and 'E2' in self.rules:
                owner = self.library(ref.target, unit, binding.position)
                # A direct alias may have the same name as its proven target,
                # but do not hide a different plausible library identity.
                if owner is not None and not roots - {owner}:
                    identity = self.library_type(owner, member)
                    if identity is not None:
                        self.used_rules.add('E2')
                        if ref.target != owner:
                            self.used_rules.add('E1')
                    return identity
            if ref.form == 'instance' and 'E8' in self.rules and not roots:
                identity = self.instance_member(unit, package, binding, member)
                if identity is not None:
                    self.used_rules.add('E8')
                return identity
            return None
        owner = self.library(package, self.site, self.header.position)
        if owner is not None:
            identity = self.library_type(owner, member)
            if owner != package and identity is not None:
                self.used_rules.add('E1')
            return identity
        # Preserve the old complete-spelling rule for unrelated external
        # marks. Never infer an external owner or type via E1/E2.
        if (legacy is not None and package not in self.sources and
                self.roots(items[0], site_visibility) == {items[0]} and
                package in site_visibility.nonlimited and name not in site_visibility.possible):
            return legacy
        return None