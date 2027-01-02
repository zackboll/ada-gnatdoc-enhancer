"""Reviewed, compiler-derived completions within the schema-2 source boundary."""
import json
import re

from .errors import EnhancementError
from .generic_scopes import Scopes
from .inventory import Declaration
from .profiles import reconcile
from .source_lexer import tokenize
from .source_view import owned, unique
from .util import digest, require


def evidence(root, options):
    from .body_sources import path_name
    pin = options.get('generic_implementations')
    if pin is None:
        return {}
    require(options['schema_version'] == 2 and isinstance(pin, dict) and set(pin) == {'manifest', 'sha256'},
            'generic implementation evidence requires a schema-2 pin')
    path_name(root, pin['manifest'])
    raw = owned(root, pin['manifest']).read_bytes()
    require(pin['sha256'] == digest(raw), 'generic implementation evidence hash mismatch')
    try:
        data = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, UnicodeError) as error:
        raise EnhancementError('invalid generic implementation evidence JSON') from error
    require(isinstance(data, dict) and set(data) == {'schema_version', 'native_manifest_sha256', 'operations'}
            and type(data['schema_version']) is int and data['schema_version'] == 1
            and data['native_manifest_sha256'] == options['native_manifest_sha256']
            and isinstance(data['operations'], dict) and data['operations'], 'invalid or stale generic evidence')
    positions = set()
    for anchor, row in data['operations'].items():
        require(re.fullmatch('[a-f0-9]{64}', anchor) and isinstance(row, dict)
                and set(row) == {'owner', 'spec', 'body'}, 'invalid generic implementation record')
        require(isinstance(row['owner'], str) and re.fullmatch(r'[a-z]\w*(?:\.[a-z]\w*)*', row['owner']),
                'invalid generic implementation owner')
        for kind in ('spec', 'body'):
            pos = row[kind]
            require(isinstance(pos, list) and len(pos) == 2 and all(type(i) is int and i > 0 for i in pos),
                    'invalid generic implementation coordinate')
        require((row['owner'], *row['spec']) not in positions, 'duplicate generic declaration evidence')
        positions.add((row['owner'], *row['spec']))
    return data['operations']


def point(text, unit, header, reserved):
    for t in tokenize(text[unit.offsets[header.position]:], reserved):
        if t.text.lower() == header.name:
            # GNAT's defining position for an operator points inside the quote.
            off = unit.offsets[header.position] + t.start + header.name.startswith('"')
            return text.count('\n', 0, off)+1, off-text.rfind('\n', 0, off)
        if t.text in ('(', ';'):
            break
    return None


def matching_profile(spec, body, implementation):
    # Compiler verification is necessary, but a reviewed coordinate cannot
    # redirect to a different overload just because its name is the same.
    left, right = spec.profile, body.profile
    if left == right:
        return True  # Complete token profile, including named defaults.
    # A narrow projection of a direct body-local subtype of a selected result
    # mark. All parameters, their defaults and the rest of the profile must
    # still be identical. Independent GNAT evidence is required in both cases.
    if spec.kind != 'function' or 'return' not in left or 'return' not in right:
        return False
    a, b = len(left)-1-left[::-1].index('return'), len(right)-1-right[::-1].index('return')
    if a != b or left[:a] != right[:b] or len(right[b+1:]) != 1:
        return False
    bindings = [d for d in implementation.direct.get(right[-1], ()) if d.position < body.position]
    if len(bindings) != 1 or bindings[0].kind != 'subtype':
        return False
    base = bindings[0].mark
    return (len(base) >= 3 and base == left[a+1:] and
            not any(d.position < body.position for d in implementation.direct.get(base[0], ())))


def direct_callable(unit, text, header, pkg):
    """Find the exact native snippet source for identifier and operator headers."""
    offset = unit.offsets[header.position]
    if pkg.source != text:
        return None
    depth = 0
    for token in tokenize(text[offset:], pkg.reserved):
        if token.text in ('(', '['):
            depth += 1
        elif token.text in (')', ']'):
            depth -= 1
        elif token.text == ';' and depth == 0:
            return Declaration(header.kind, header.name, text[offset:offset+token.end], header.line,
                               header.line, False, offset)
    return None


def scope_pairs(source, units, bodies):
    """Associate only direct package scopes of the same authorized library pair."""
    def pairs(owner, spec, impl, body):
        yield owner, spec, impl, body
        for name, children in sorted(spec.nested.items()):
            completions = impl.nested.get(name, ())
            if len(children) != 1 or len(completions) != 1:
                continue
            declared, complete = children[0], completions[0]
            if declared.name != name or complete.name != name or not declared.generic or not complete.body:
                continue
            child_owner = owner+'.'+declared.name
            child = source.get(child_owner)
            if (child is not None and child.name.lower() == child_owner and child.parent == owner and
                    child.package_line == declared.line):
                yield from pairs(child_owner, declared, complete, body)

    for key, body in sorted(bodies.items()):
        spec = units.get(key)
        pkg = source.get(key)
        if (spec is not None and not spec.body and body.unit.body and spec.name == body.unit.name == key and
                pkg is not None and pkg.parent is None and pkg.name.lower() == spec.name):
            yield from pairs(spec.name, spec, body.unit, body)


def candidates(source, native, units, bodies):
    """Yield exact native declaration/header pairs, independent of compiler claims."""
    scopes = Scopes(source)
    for owner, spec, impl, body in scope_pairs(source, units, bodies):
        pkg = source[owner]
        for h in spec.headers:
            if not h.public or h.form != 'declaration':
                continue
            decl = direct_callable(spec, pkg.source, h, pkg)
            if decl is None:
                continue
            sections = [s for s in native.pages[owner].sections if s.name.lower() == h.name and
                        reconcile(decl.signature, s.code, reserved=pkg.reserved, owner=owner) is not None]
            if len(sections) != 1:
                continue
            generic = spec.generic or pkg.parent is not None
            if not generic:
                # The extension does not replace ordinary correspondence; admit
                # wrappers only if their own profiles select a nested concrete instance.
                parts = [match.replace(' ', '') for match in re.findall(r'\b[a-z]\w*(?: \. [a-z]\w*)+',
                                                                       ' '.join(h.profile))]
                if not any(has_nested_instance(scopes.member(mark, pkg, decl.token_offset)) for mark in parts):
                    continue
            yield owner, decl, sections[0], h, spec, impl, body


def has_nested_instance(member):
    return member and any(h.name and h.reference.form == 'instance' for h in member.hops)


def verified(source, native, units, bodies, operations):
    """Return only authorized, unambiguous native-to-body mappings."""
    result = {}
    occupied = set()
    for owner, decl, section, header, spec, impl, body in candidates(source, native, units, bodies):
        row = operations.get(section.anchor)
        if row is None:
            continue
        pkg = source[owner]
        require(section.anchor not in result and row['owner'] == owner and
                point(pkg.source, spec, header, pkg.reserved) == tuple(row['spec']),
                'wrong generic declaration identity: ' + section.anchor)
        text = body.raw.decode()
        matches = [h for h in impl.headers if h.kind == header.kind and h.name == header.name and
                   h.form in ('body', 'expression') and matching_profile(header, h, impl)]
        require(len(matches) == 1 and point(text, impl, matches[0], pkg.reserved) == tuple(row['body']),
                'wrong or ambiguous generic completion: ' + section.anchor)
        destination = body.name, matches[0].line
        require(destination not in occupied, 'duplicate generic implementation destination')
        occupied.add(destination)
        result[section.anchor] = (owner, decl, destination)
    require(result.keys() == operations.keys(), 'unowned, unpublishable or unauthorized generic evidence')
    return result