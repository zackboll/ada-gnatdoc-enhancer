"""GNATDOC-BODY-003 research prototype -- NOT production code.

Imports the released v0.1.9 modules read-only and never patches them. It
re-implements ``body_destinations.reconcile`` with opt-in extension flags so the
effect of each proposed rule can be measured. With no flags it must reproduce
the released result exactly (checked by ``research.py`` on every input).

Every extension is a *fallback*: it is consulted only where the released
resolver returns ``None``, so an identity the release already establishes can
never change. ``additive`` then merges the extended result into the released
result under the BODY-002 R1 compatibility contract.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import re

from ada_gnatdoc_enhancer import body_destinations as released
from ada_gnatdoc_enhancer.body_inventory import Unsupported, Walker
from ada_gnatdoc_enhancer.profiles import closing, identifier, type_mark

EXTENSIONS = (
    'literal-defaults',        # E3: string and decimal real literal defaults
    'name-defaults',           # E4: spec-owned constants/enumeration literals, Standard True/False
    'class-wide',              # E5: T'Class subtype marks
    'access-subprogram',       # E6: [not null] access procedure/function formals
    'aliased',                 # E7: explicitly aliased formals (part of conformance)
    'package-renaming',        # E2: R.M where `package R renames <library unit>`
    'local-instance',          # E8: I.M where I is a generic instance owned by the spec
    'enclosing-abbreviation',  # E1: IR.M inside AMS.MEL.* where IR denotes a visible library unit
    'use-visibility',          # E9: bare M made use-visible by exactly one enumerable USE
    'conformance-exclusion',   # E10: drop candidates whose names/modes/defaults cannot conform
)
STANDARD_NAMES = released.STANDARD | frozenset('''true false ascii standard constraint_error
program_error storage_error tasking_error numeric_error long_long_long_integer
universal_integer universal_real'''.split())
REAL = re.compile(r'[0-9]+(?:_[0-9]+)*\.[0-9]+(?:_[0-9]+)*(?:e[+-]?[0-9]+(?:_[0-9]+)*)?\Z')
INTEGER = re.compile(r'[0-9]+(?:_[0-9]+)*\Z')


@dataclass
class Facts:
    """Additional unit-level lexical facts. Nested regions contribute nothing."""
    renamings: dict = field(default_factory=lambda: defaultdict(list))  # R -> [(line, public, target)]
    instances: dict = field(default_factory=lambda: defaultdict(list))  # I -> [(line, public)]
    constants: dict = field(default_factory=lambda: defaultdict(list))  # N -> [(line, public)]
    literals: dict = field(default_factory=lambda: defaultdict(list))   # L -> [(type, line, public)]
    uses: list = field(default_factory=list)          # (line, public, kind, names)
    private_withs: set = field(default_factory=set)
    limited_withs: set = field(default_factory=set)


def _split(items, delimiter):
    out, part = [], []
    for item in items:
        if item == delimiter:
            out.append(part); part = []
        else:
            part.append(item)
    out.append(part)
    return out


class FactWalker(Walker):
    """The released walker, recording extra facts. The Unit it builds is unchanged."""

    def __init__(self, text):
        super().__init__(text)
        self.facts = Facts()

    def context(self):
        start = self.at
        result = super().context()
        words = list(self.words[start:self.at])
        public, private, limited = set(), set(), set()
        for i, word in enumerate(words):
            if word == 'with':
                end = words.index(';', i)
                names = {''.join(p) for p in _split(words[i+1:end], ',')}
                prefix = words[max(i-2, 0):i]
                if 'limited' in prefix:
                    limited |= names
                elif prefix[-1:] == ['private']:
                    private |= names
                else:
                    public |= names
            elif word == 'use' and (i == 0 or words[i-1] == ';'):
                self._use(words, i, self.lines[start+i], True)
        self.facts.private_withs = private - public
        self.facts.limited_withs = limited
        return result

    def _use(self, words, i, line, public):
        end = words.index(';', i)
        if words[i+1:i+3] == ['all', 'type']:
            kind, skip = 'all-type', 3
        elif words[i+1:i+2] == ['type']:
            kind, skip = 'type', 2
        else:
            kind, skip = 'package', 1
        names = tuple(''.join(p) for p in _split(words[i+skip:end], ','))
        self.facts.uses.append((line, public, kind, names))

    def declaration(self, unit, public, generic=False):
        start = self.at
        super().declaration(unit, public, generic)
        if unit is None or generic:
            return
        words = list(self.words[start:self.at]); line = self.lines[start]; facts = self.facts
        if words[:1] == ['use']:
            self._use(words, 0, line, public)
        elif words[:1] == ['package'] and len(words) > 3:
            if words[2] == 'renames':
                facts.renamings[words[1]].append((line, public, tuple(words[3:-1])))
            elif words[2:4] == ['is', 'new']:
                facts.instances[words[1]].append((line, public))
        elif words[:1] == ['type'] and words[2:4] == ['is', '('] and words[-2:] == [')', ';']:
            members = words[4:-2]
            if all(identifier(t) if i % 2 == 0 else t == ',' for i, t in enumerate(members)):
                for literal in members[::2]:
                    facts.literals[literal].append((words[1], line, public))
        elif words and identifier(words[0]) and ':' in words:
            colon = words.index(':')
            if words[colon+1:colon+2] == ['constant']:
                for name in words[:colon:2]:
                    facts.constants[name].append((line, public))


def parse(text, *, body):
    """Return (Unit, Facts), or (None, None) exactly where released parse_unit fails."""
    try:
        walker = FactWalker(text)
        return walker.unit(body), walker.facts
    except (Unsupported, RecursionError):
        return None, None


class Scope:
    """Lexical environment of one package: spec, ancestors, optional body, facts."""

    def __init__(self, key, units, facts, body=None, body_facts=None, flags=()):
        unknown = set(flags) - set(EXTENSIONS)
        if unknown:
            raise ValueError('unknown extension: ' + ', '.join(sorted(unknown)))
        self.key, self.units, self.facts = key, units, facts
        self.spec, self.own = units[key], facts[key]
        self.body, self.body_facts, self.flags = body, body_facts, frozenset(flags)
        parts = key.split('.')
        self.prefixes = ['.'.join(parts[:i]) for i in range(len(parts), -1, -1)]
        self.ancestor_keys = self.prefixes[1:-1]
        self.ancestors = [units.get(k) for k in self.ancestor_keys]

    def in_view(self, implementation):
        """(unit, facts) for spec, ancestors and, for implementations, the body."""
        pairs = [(self.spec, self.own)]
        pairs += [(self.units.get(k), self.facts.get(k)) for k in self.ancestor_keys]
        if implementation:
            pairs.append((self.body, self.body_facts))
        return pairs

    def complete(self, implementation):
        return all(u is not None and f is not None for u, f in self.in_view(implementation))

    def declared(self, name, implementation):
        """Any package-level declaration of `name` in view, regardless of position."""
        return [(u, f) for u, f in self.in_view(implementation)
                if name in u.bindings or name in f.literals or name in f.constants]

    def libraries(self, implementation, private_part=False):
        """(definite, possible) library unit names (RM 10.1.2, 10.1.6).

        definite: self/ancestors, own public WITHs (private WITHs only in a body or
        private part), ancestors' public WITHs and, in a body, the body's WITHs.
        possible additionally contains every private/limited/body WITH in view.
        Each WITH implicitly mentions all of its parent units.
        """
        definite = set(self.prefixes[:-1]); possible = set(definite)
        for unit, facts in self.in_view(implementation):
            if unit is None or facts is None:
                continue
            possible |= unit.contexts | facts.limited_withs
            if unit is self.body:
                definite |= unit.contexts
            elif unit is self.spec and (implementation or private_part):
                definite |= unit.contexts
            else:
                definite |= unit.contexts - facts.private_withs
        for group in (definite, possible):
            for name in list(group):
                parts = name.split('.')
                group.update('.'.join(parts[:i]) for i in range(1, len(parts)))
        return definite, possible

    def library_root(self, first, implementation, private_part=False):
        """Unique library unit denoted by a leading simple name (RM 8.3 hiding).

        Every enclosing region (self, ancestors, root) that could make `first`
        denote a library unit counts, including private/limited/body WITHs. Any
        package-level declaration of `first` in view rejects (no hiding analysis).
        """
        if first in STANDARD_NAMES or not self.complete(implementation) or \
                self.declared(first, implementation):
            return None
        definite, possible = self.libraries(implementation, private_part)
        found = {(p + '.' if p else '') + first for p in self.prefixes}
        found &= possible
        if len(found) != 1:
            return None
        (name,) = found
        if name != first and 'enclosing-abbreviation' not in self.flags:
            return None
        return name if name in definite else None

    def owned_type(self, owner, member, line, implementation):
        """Canonical owner.member when owner is a project unit with a public type."""
        unit = self.units.get(owner)
        if unit is None or self.facts.get(owner) is None:
            return None
        if unit.bindings.get(member, set()) - {'type', 'subtype'} or member not in unit.public_types:
            return None
        if member in self.facts[owner].literals or member in self.facts[owner].constants:
            return None
        if unit is self.spec and not implementation and unit.public_types[member] >= line:
            return None
        return owner + '.' + member

    def renaming(self, name, line, implementation):
        """E2: `package R renames L;` declared once, directly, before use."""
        if 'package-renaming' not in self.flags or not self.complete(implementation):
            return None
        owners = self.declared(name, implementation)
        if len(owners) != 1:
            return None
        unit, facts = owners[0]
        if unit is not self.spec and unit is not self.body:
            return None
        entries = facts.renamings.get(name, [])
        if unit.bindings.get(name) != {'package'} or len(entries) != 1 or facts.instances.get(name):
            return None
        where, public, target = entries[0]
        if where >= line and (unit is self.body or not implementation):
            return None
        if unit is self.spec and not implementation and not public:
            return None
        if not type_mark(target):
            return None
        names = list(target[::2])
        first = self.library_root(names[0], implementation, private_part=not public)
        if first is None:
            return None
        full = '.'.join([first, *names[1:]])
        definite, _ = self.libraries(implementation, private_part=not public)
        return full if full in definite else None

    def instance(self, name, line, implementation):
        """E8: generic instance declared once in the spec's visible part."""
        if 'local-instance' not in self.flags or not self.complete(implementation):
            return None
        owners = self.declared(name, implementation)
        if len(owners) != 1 or owners[0][0] is not self.spec:
            return None
        entries = self.own.instances.get(name, [])
        if self.spec.bindings.get(name) != {'package'} or len(entries) != 1 or self.own.renamings.get(name):
            return None
        where, public = entries[0]
        if not public or (not implementation and where >= line):
            return None
        return self.spec.name + '.' + name

    def selected(self, parts, line, implementation):
        """Canonical identity of a selected type mark P.Q...T, or None."""
        names = list(parts[::2])
        first, rest = names[0], names[1:]
        prefix = self.renaming(first, line, implementation)
        if prefix is None:
            local = self.instance(first, line, implementation)
            if local is not None:
                return local + '.' + '.'.join(rest) if len(rest) == 1 else None
            prefix = self.library_root(first, implementation)
        if prefix is None:
            return None
        owner = '.'.join([prefix, *rest[:-1]]); member = rest[-1]
        definite, possible = self.libraries(implementation)
        if owner not in definite or owner + '.' + member in possible:
            return None
        if owner in self.units:
            return self.owned_type(owner, member, line, implementation)
        return owner + '.' + member

    # -- E9: use-clause visibility ------------------------------------------
    def package_key(self, name, line, implementation):
        """Library unit named by a USE clause (full, abbreviated or renamed)."""
        names = name.split('.')
        prefix = self.renaming(names[0], line, implementation)
        if prefix is None:
            prefix = self.library_root(names[0], implementation)
        if prefix is None:
            return None
        full = '.'.join([prefix, *names[1:]])
        return full if full in self.libraries(implementation)[0] else None

    def use_visible(self, name, line, implementation):
        """Bare type mark supplied by exactly one enumerable, applicable USE clause.

        Rejects if: the name is in Standard or declared anywhere in view; any
        library unit of that name could be directly visible; any USE package
        clause in view (own, context, ancestor, body) cannot be enumerated from
        a parsed project specification; more or fewer than one used package
        declares it; or the supplier is not a public type of that package.
        """
        if 'use-visibility' not in self.flags or name in STANDARD_NAMES:
            return None
        if not self.complete(implementation) or self.declared(name, implementation):
            return None
        definite, possible = self.libraries(implementation)
        if any((p + '.' if p else '') + name in possible or (p + '.' if p else '') + name in self.units
               for p in self.prefixes):
            return None
        suppliers = set(); applicable = set()
        for unit, facts in self.in_view(implementation):
            for where, public, kind, names in facts.uses:
                if kind == 'all-type':
                    # USE ALL TYPE makes enumeration literals and other primitives
                    # use-visible (RM 8.4(8.1)); this rule does not enumerate them.
                    return None
                if kind != 'package':
                    continue
                applies = (unit is self.spec and (implementation or (public and where < line))) or \
                          (unit is self.body and implementation and where < line)
                for written in names:
                    key = self.package_key(written, where, implementation)
                    if key is None or key not in self.units or key not in self.facts:
                        return None
                    target, target_facts = self.units[key], self.facts[key]
                    if target is None or target_facts is None:
                        return None
                    # A used package's child units are also declared immediately
                    # within its region (RM 10.1.1); any child of this name conflicts.
                    if key + '.' + name in possible or key + '.' + name in self.units:
                        return None
                    if name in target.bindings or name in target_facts.literals or \
                            name in target_facts.constants:
                        suppliers.add(key)
                        if applies:
                            applicable.add(key)
        if len(suppliers) != 1 or suppliers != applicable:
            return None
        (key,) = suppliers
        return self.owned_type(key, name, line, True)


def _flagged_selected(scope, parts, line, implementation):
    """Scope.selected, but only when an enabled extension supplied the prefix."""
    first = parts[0]
    used = (scope.renaming(first, line, implementation) is not None or
            scope.instance(first, line, implementation) is not None)
    if not used:
        root = scope.library_root(first, implementation)
        used = root is not None and root != first
    return scope.selected(parts, line, implementation) if used else None


def resolver(scope, line, implementation):
    """Released resolver first; extensions only replace its None results."""
    base = released.resolver(scope.spec, scope.body, scope.ancestors, line,
                             implementation=implementation)

    def resolve(parts):
        value = base(parts)
        if value is not None or not type_mark(parts):
            return value
        if len(parts) == 1:
            return scope.use_visible(parts[0], line, implementation)
        return _flagged_selected(scope, parts, line, implementation)
    return resolve


# -- profile grammar -----------------------------------------------------------
MODES = (('in', 'out'), ('in',), ('out',))


def _top_split(items, delimiter):
    out, start, depth = [], 0, 0
    for i, token in enumerate(items):
        depth += (token == '(') - (token == ')')
        if token == delimiter and depth == 0:
            out.append(items[start:i]); start = i + 1
    out.append(items[start:])
    return out


def _names(ids):
    return ids and len(ids) % 2 == 1 and all(
        identifier(t) if i % 2 == 0 else t == ',' for i, t in enumerate(ids))


class Grammar:
    """Extended lexical profile parser. Malformed or unsupported syntax -> None."""

    def __init__(self, scope, line, implementation, resolve):
        self.scope, self.line, self.implementation, self.resolve = scope, line, implementation, resolve
        self.flags = scope.flags

    def mark(self, parts, names):
        """(ok, identity). ok=False for unsupported syntax; identity None = unresolved."""
        if type_mark(parts):
            return True, (None if parts[0] in names else self.resolve(parts))
        if 'class-wide' in self.flags and parts[-1:] == ("'class",) and type_mark(parts[:-1]):
            base = None if parts[0] in names else self.resolve(parts[:-1])
            return True, (None if base is None else base + "'class")
        return False, None

    def access(self, rest, names):
        """E6: [not null] access [protected] procedure|function [(...)] [return T]."""
        if 'access-subprogram' not in self.flags:
            return False, None
        at = 0; prefix = []
        if rest[:2] == ('not', 'null'):
            prefix.append('not null'); at = 2
        if rest[at:at+1] != ('access',):
            return False, None
        at += 1
        if rest[at:at+1] == ('protected',):
            prefix.append('protected'); at += 1
        kind = rest[at:at+1]
        if kind not in (('procedure',), ('function',)):
            return False, None
        at += 1; nested = []; inner = set(names)
        if rest[at:at+1] == ('(',):
            end = closing(rest, at)
            for group in _top_split(rest[at+1:end], ';'):
                if ':' not in group:
                    return False, None
                colon = group.index(':'); ids = group[:colon]; tail = group[colon+1:]
                if not _names(ids) or ':=' in tail:
                    return False, None
                mode = 'in'
                for m in MODES:
                    if tail[:len(m)] == m:
                        mode = ' '.join(m); tail = tail[len(m):]; break
                if not type_mark(tail):
                    return False, None
                subtype = None if tail[0] in inner else self.resolve(tail)
                for name in ids[::2]:
                    if name in inner - names:
                        return False, None
                    inner.add(name); nested.append((name, mode, subtype))
            at = end + 1
        result = ''
        if kind == ('function',):
            if rest[at:at+1] != ('return',) or not type_mark(rest[at+1:]):
                return False, None
            result = None if rest[at+1] in inner else self.resolve(rest[at+1:])
            at = len(rest)
        if at != len(rest):
            return False, None
        if result is None or any(s is None for _, _, s in nested):
            return True, None
        text = ' '.join(prefix + ['access', kind[0]]) + '(' + ';'.join(
            '%s:%s:%s' % f for f in nested) + ')' + ('->' + result if result else '')
        return True, text

    def default(self, tokens, subtype, names):
        """Canonical default identity, '?' when unsupported/unresolved (RM 6.3.1(19-21)).

        Same-spelling literals and names denoting the same declaration only.
        No operators, aggregates, calls, attributes or qualified expressions.
        """
        if len(tokens) != 1:
            return ('?',)
        token = tokens[0]
        if INTEGER.fullmatch(token):
            return (token,)                                   # released rule, unchanged
        if 'literal-defaults' in self.flags:
            if token.startswith('"') and token.endswith('"') and len(token) >= 2:
                return ('string', token)
            if REAL.fullmatch(token):
                return ('real', token)
        if 'name-defaults' in self.flags and identifier(token) and token not in names and subtype:
            denoted = self.scope.default_name(token, subtype, self.line, self.implementation)
            if denoted is not None:
                return ('name', denoted)
        return ('?',)

    def profile(self, items):
        """Extended released.profile: same Profile shape, more admitted syntax."""
        if len(items) < 2 or items[0] not in ('procedure', 'function') or not identifier(items[1]):
            return None
        formals = []; names = set(); at = 2
        if items[at:at+1] == ('(',):
            end = closing(items, at)
            for group in _top_split(items[at+1:end], ';'):
                if ':' not in group:
                    return None
                colon = group.index(':'); ids = group[:colon]; rest = group[colon+1:]
                if not _names(ids):
                    return None
                default = ()
                if ':=' in rest:
                    split = rest.index(':='); default = rest[split+1:]; rest = rest[:split]
                    if not default:
                        return None
                aliased = rest[:1] == ('aliased',)
                if aliased:
                    if 'aliased' not in self.flags:
                        return None
                    rest = rest[1:]
                mode = 'in'
                for m in MODES:
                    if rest[:len(m)] == m:
                        mode = ' '.join(m); rest = rest[len(m):]; break
                ok, subtype = self.mark(rest, names)
                if not ok:
                    ok, subtype = self.access(rest, names)
                    if not ok:
                        return None
                if default:
                    default = self.default(default, subtype, names)
                if aliased:
                    mode = 'aliased ' + mode
                for name in ids[::2]:
                    if name in names:
                        return None
                    names.add(name)
                    formals.append((name, mode, subtype, default))
            at = end + 1
        result = ''
        if items[0] == 'function':
            if items[at:at+1] != ('return',):
                return None
            ok, result = self.mark(items[at+1:], names)
            if not ok:
                return None
        elif at != len(items):
            return None
        return released.Profile(tuple(formals), result)


def _use_suppliers(self, name, line, implementation):
    """Packages in view whose USE clauses could supply `name`; None if not enumerable."""
    found = set()
    for unit, facts in self.in_view(implementation):
        for where, _, kind, names in facts.uses:
            if kind != 'package':
                continue
            for written in names:
                key = self.package_key(written, where, implementation)
                if key is None or key not in self.units or key not in self.facts:
                    return None
                target, target_facts = self.units[key], self.facts[key]
                if name in target.bindings or name in target_facts.literals or name in target_facts.constants:
                    found.add(key)
    return found


def _default_name(self, token, subtype, line, implementation):
    """E4: canonical declaration denoted by a single-identifier default, or None.

    Accepts only (a) Standard True/False for a Standard.Boolean formal, (b) a
    constant declared once in the spec's visible part, or (c) an enumeration
    literal declared once, in the spec, by the formal's own enumeration type.

    Each accepted declaration occurs immediately within a declarative region
    (Standard or the package itself) whose immediate scope encloses both the
    specification and the body. By RM 8.4(10) no USE clause can make a
    homograph use-visible there, and a non-homograph overload cannot satisfy
    the pinned expected type without making the (compiled) source ambiguous.
    Only a direct declaration in an enclosing region can hide it, so any other
    package-level declaration of the name in view, a formal of that name, or
    a library unit of that name rejects.
    """
    if not self.complete(implementation):
        return None
    owners = self.declared(token, implementation)
    _, possible = self.libraries(implementation)
    if any((p + '.' if p else '') + token in possible or (p + '.' if p else '') + token in self.units
           for p in self.prefixes):
        return None
    if token in ('true', 'false'):
        return 'standard.' + token if not owners and subtype == 'standard.boolean' else None
    if len(owners) != 1 or owners[0][0] is not self.spec:
        return None
    facts = self.own
    constants = facts.constants.get(token, []); literals = facts.literals.get(token, [])
    if constants and not literals and len(constants) == 1 and self.spec.bindings.get(token) == {'object'}:
        where, public = constants[0]
        if public and (implementation or where < line):
            return self.spec.name + '.' + token
        return None
    if literals and not constants and len(literals) == 1 and token not in self.spec.bindings:
        owner, where, public = literals[0]
        if public and (implementation or where < line) and subtype == self.spec.name + '.' + owner:
            return subtype + '.' + token
    return None


Scope.use_suppliers = _use_suppliers
Scope.default_name = _default_name


def bind(scope, header, implementation):
    """Released profile when it is complete; otherwise the extended grammar."""
    base = released.profile(header.profile, released.resolver(
        scope.spec, scope.body, scope.ancestors, header.line, implementation=implementation))
    if not scope.flags or (base is not None and base.resolved):
        return base
    grammar = Grammar(scope, header.line, implementation,
                      resolver(scope, header.line, implementation))
    extended = grammar.profile(header.profile)
    return extended if extended is not None else base


def excluded(scope, expected, candidate):
    """E10: a parsed body header that provably cannot fully conform (RM 6.3.1).

    Only lexically certain facts are used: equal formal counts but a different
    formal name sequence (18.1) or different modes/explicit aliasing (16.2).
    Unknown subtypes never exclude; an unparseable candidate (None) never does.
    """
    if 'conformance-exclusion' not in scope.flags or candidate is None:
        return False
    if len(candidate.formals) != len(expected.formals):
        return False
    return any(a[0] != b[0] or a[1] != b[1] for a, b in zip(expected.formals, candidate.formals))


def reconcile(pkg_name, declarations, scope, foreign_pragmas=True):
    """Re-implementation of released.reconcile with an extensible profile binder.

    `declarations` are (kind, name, source_line, anchor) tuples. With no flags
    the result is identical to the release (verified by research.py).
    """
    spec, implementation = scope.spec, scope.body
    if implementation is None:
        return {a: (None, 'no-qualified-package-body') for _, _, _, a in declarations}, set()
    spec_headers = defaultdict(list); spec_names = defaultdict(list); bodies = defaultdict(list)
    for h in spec.headers:
        spec_headers[h.kind, h.name, h.line].append(h)
        spec_names[h.kind, h.name].append((h, bind(scope, h, False)))
    for h in implementation.headers:
        bodies[h.kind, h.name].append((h, bind(scope, h, True)))
    foreign = {word for pragma in spec.pragmas + implementation.pragmas
               if pragma and pragma[0] in released.FOREIGN for word in pragma[1:]}
    result = {}; ordinary = defaultdict(list); expressions = defaultdict(list)
    for kind, name, source_line, anchor in declarations:
        key = (kind, name.lower()); found = spec_headers[(*key, source_line)]; line = None
        if len(found) != 1 or not found[0].public:
            reason = 'unsupported-declaration-scope'
        elif found[0].form != 'declaration':
            reason = 'specification-' + found[0].publication_form
        elif key[1] in foreign:
            reason = 'foreign-or-unsupported-convention'
        else:
            expected = bind(scope, found[0], False)
            if expected is None or not expected.resolved:
                reason = 'unsupported-or-unresolved-profile'
            elif any(h is not found[0] and released.may_overlap(expected, p) for h, p in spec_names[key]):
                reason = 'ambiguous-specification-candidates'
            else:
                plausible = [(h, p) for h, p in bodies[key] if released.may_overlap(expected, p)
                             and not excluded(scope, expected, p)]
                if len(plausible) > 1:
                    reason = 'ambiguous-body-candidates'
                elif not plausible:
                    reason = 'no-conformant-direct-body'
                else:
                    h, p = plausible[0]
                    if h.form != 'body':
                        reason = 'implementation-' + h.publication_form
                        if h.form == 'expression' and h.kind == 'function' and p == expected:
                            expressions[h.line].append(anchor)
                    elif p != expected:
                        reason = 'unsupported-or-nonconformant-body-profile'
                    else:
                        line, reason = h.line, None
                        ordinary[line].append(anchor)
        result[anchor] = line, reason
    for anchors in ordinary.values():
        if len(anchors) > 1:
            for anchor in anchors:
                result[anchor] = None, 'ambiguous-reverse-destination'
    for line, anchors in expressions.items():
        if line not in ordinary and len(anchors) == 1:
            result[anchors[0]] = line, None
    return result, set(ordinary)


def additive(released_result, released_reserved, extended_result, extended_reserved):
    """BODY-002 R1 contract: only unique new destinations replace omissions.

    A released link or omission is never otherwise altered. A new destination
    must not land on any line that the released reconciliation linked or
    reserved, nor on a line claimed by more than one anchor.
    """
    taken = {line for line, _ in released_result.values() if line} | set(released_reserved)
    claims = defaultdict(list)
    for anchor, (line, _) in extended_result.items():
        if line and released_result[anchor][0] is None:
            claims[line].append(anchor)
    merged = dict(released_result); added = {}
    for line, anchors in claims.items():
        if line not in taken and len(anchors) == 1:
            merged[anchors[0]] = line, None; added[anchors[0]] = line
    return merged, added
