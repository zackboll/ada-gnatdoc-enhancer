"""Explain every released omission using the official v0.1.9 internals (read-only).

Released modules are imported, never patched. Every omitted callable is replayed
through body_destinations.profile/resolver; a mirror of the resolver's branches
names the exact failing type mark or default. GNAT ALI body references (from the
independent MEL auditor) supply the compiler destination for every omission.
"""
import os
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

import body_source_inventory as own
import body_profiles as aud

from ada_gnatdoc_enhancer import body_destinations as bd
from ada_gnatdoc_enhancer.body_inventory import parse_unit
from ada_gnatdoc_enhancer.profiles import callable_profile, closing, type_mark

W = Path(os.environ['BODY003_WORKSPACE'])
root = W/'mel/source'
base = json.loads((W/'baseline.json').read_bytes())
specs, bodies = own.inventory(root)
units = {k: parse_unit(s.raw.decode(), body=False) for k, s in specs.items()}
bunits = {k: parse_unit(b.raw.decode(), body=True) for k, b in bodies.items()}
scans = {s.path: aud.scan(s) for s in (*specs.values(), *bodies.values())}
MODES = (('in', 'out'), ('in',), ('out',))


def ali(key):
    src = bodies.get(key) or specs[key]
    return (W/'mel/compiled'/(Path(src.path).stem + '.ali')).read_text()


def ancestors(key):
    parts = key.split('.')
    return [units.get('.'.join(parts[:i])) for i in range(len(parts)-1, 0, -1)]


def groups_of(items):
    end = closing(items, 2); start = 3; depth = 0; groups = []
    for i in range(3, end):
        if items[i] == '(':
            depth += 1
        elif items[i] == ')':
            depth -= 1
        elif items[i] == ';' and depth == 0:
            groups.append(items[start:i]); start = i + 1
    groups.append(items[start:end])
    return groups, end


def split_mode(rest):
    for m in MODES:
        if rest[:len(m)] == m:
            return ' '.join(m), rest[len(m):]
    return 'in', rest


def default_class(default):
    if len(default) == 1 and re.fullmatch(r'[0-9]+(?:_[0-9]+)*', default[0]):
        return 'integer-literal'
    if len(default) == 1 and default[0].startswith('"'):
        return 'string-literal'
    if len(default) == 1 and re.fullmatch(r'[0-9][0-9_]*\.[0-9_]+(e[+-]?[0-9_]+)?', default[0]):
        return 'real-literal'
    if len(default) == 1 and default[0] in ('true', 'false'):
        return 'boolean-name'
    if len(default) == 1 and default[0] == 'null':
        return 'null-literal'
    if type_mark(default):
        return 'name'
    return 'expression'


def explain_mark(parts, spec, body, anc, line, implementation, formals):
    """Mirror of the released resolver branches: (resolved, failure reason)."""
    if not parts:
        return None, 'empty-mark'
    if parts[0] in formals:
        return None, 'mark-root-is-formal-name'
    if not type_mark(parts):
        return None, 'not-a-type-mark:' + ' '.join(parts)
    resolved = bd.resolver(spec, body, anc, line, implementation=implementation)(parts)
    if resolved is not None:
        return resolved, None
    chain = [spec, *anc]
    name = '.'.join(parts[::2]); first = parts[0]
    shadow = body.bindings if implementation else {}
    if first in shadow:
        return None, 'body-shadow:%s(%s)' % (first, ','.join(sorted(shadow[first])))
    if len(parts) == 1:
        for unit in chain:
            if unit is None:
                return None, 'missing-ancestor-unit'
            if first not in unit.bindings:
                continue
            kinds = unit.bindings[first]
            if not kinds <= {'type', 'subtype'}:
                return None, 'bare-binding-not-type:%s@%s(%s)' % (first, unit.name, ','.join(sorted(kinds)))
            if first not in unit.public_types:
                return None, 'bare-private-type:%s@%s' % (first, unit.name)
            return None, 'bare-type-declared-later:%s@%s' % (first, unit.name)
        return None, 'bare-unknown-or-use-visible:' + first
    if any(u is None for u in chain):
        return None, 'missing-ancestor-unit'
    blockers = [u for u in chain if first in u.bindings]
    if blockers:
        u = blockers[0]
        return None, 'selected-root-locally-bound:%s@%s(%s)' % (first, u.name, ','.join(sorted(u.bindings[first])))
    owner, _, member = name.rpartition('.')
    for unit in chain:
        if unit.name == owner:
            return None, 'selected-owned-member-not-public-type:' + name
    def library(context):
        paths = [p for p in context if owner == p or owner.startswith(p + '.')]
        return max(paths, key=len, default=None)
    lib = library(spec.contexts)
    if lib != owner:
        return None, 'selected-owner-not-withed:%s(longest-with=%s)' % (owner, lib)
    return None, 'selected-body-with-longer-prefix:' + name


def analyse(items, spec, body, anc, line, implementation):
    out = dict(grammar=None, formals=[], result=None)
    if callable_profile(items) != len(items):
        out['grammar'] = 'callable-profile-rejected'
        if items[2:3] == ('(',):
            groups, _ = groups_of(items)
            for g in groups:
                if ':' not in g:
                    out['formals'].append(dict(group=' '.join(g), issue='no-colon')); continue
                _, rest = split_mode(g[g.index(':')+1:])
                if ':=' in rest:
                    rest = rest[:rest.index(':=')]
                if not type_mark(rest):
                    out['formals'].append(dict(group=' '.join(g), issue='unsupported-subtype-indication:' + ' '.join(rest)))
        return out
    names = set(); at = 2
    if items[2:3] == ('(',):
        groups, end = groups_of(items); at = end + 1
        for g in groups:
            colon = g.index(':')
            mode, rest = split_mode(g[colon+1:])
            default = None; dclass = None
            if ':=' in rest:
                s = rest.index(':='); default = rest[s+1:]; rest = rest[:s]
                dclass = default_class(default)
            resolved, why = explain_mark(rest, spec, body, anc, line, implementation, names)
            for n in g[:colon:2]:
                names.add(n)
                out['formals'].append(dict(name=n, mode=mode, mark='.'.join(rest[::2]), resolved=resolved,
                                           issue=why, default=' '.join(default) if default else None,
                                           default_class=dclass))
    if items[0] == 'function':
        mark = items[at+1:]
        resolved, why = explain_mark(mark, spec, body, anc, line, implementation, names)
        out['result'] = dict(mark='.'.join(mark[::2]), resolved=resolved, issue=why)
    return out


def declaration_text(src, line):
    """Source text from the defining line to the first top-level ';' or ' is'."""
    from ada_gnatdoc_enhancer.source_lexer import tokenize
    text = '\n'.join(src.raw.decode().splitlines()[line - 1:])
    out = []; depth = 0
    for token in tokenize(text):
        if token.kind == 'comment':
            continue
        out.append(' ' if token.kind == 'space' else token.text)
        word = token.text.lower()
        depth += (word == '(') - (word == ')')
        if depth == 0 and (word == ';' or (word == 'is' and token.kind == 'keyword')):
            break
    return re.sub(r'\s+', ' ', ''.join(out)).strip()


inventory = []
by_key = defaultdict(list)
for r in base['rows']:
    by_key[r['package'].lower()].append(r)
for key, rows in sorted(by_key.items()):
    spec_unit = units[key]; body_unit = bunits.get(key); anc = ancestors(key)
    spec_src = specs[key]; body_src = bodies.get(key)
    refs = own.xrefs(ali(key), spec_src, body_src) if body_src else {}
    spec_scan = scans[spec_src.path][0]
    body_scan = scans[body_src.path][0] if body_src else []
    for r in rows:
        reason = r['official']['body_omission']
        if not reason:
            continue
        short = r['name'].rsplit('.', 1)[1].lower()
        (h,) = [h for h in spec_unit.headers if h.kind == r['kind'] and h.name == short and h.line == r['line']]
        candidates = []
        for b in (body_unit.headers if body_unit else []):
            if (b.kind, b.name) != (h.kind, h.name):
                continue
            prof = bd.profile(b.profile, bd.resolver(spec_unit, body_unit, anc, b.line, implementation=True))
            candidates.append(dict(line=b.line, form=b.form, publication_form=b.publication_form,
                                   declaration=declaration_text(body_src, b.line),
                                   resolved_profile=None if prof is None else dict(formals=prof.formals, result=prof.result),
                                   diagnostics=analyse(b.profile, spec_unit, body_unit, anc, b.line, True)))
        (sh,) = [s for s in spec_scan if s.kind == r['kind'] and s.name == short and s.line == r['line']]
        compiler = []
        for line, col in refs.get((*sh.defining, r['kind'], short), []):
            match = [b for b in body_scan if b.defining == (line, col)]
            compiler.append(dict(line=line, column=col, auditor_form=match[0].form if match else None,
                                 enhancer_form=next((b.form for b in (body_unit.headers if body_unit else [])
                                                     if b.line == line and b.name == short), None)))
        expected = bd.profile(h.profile, bd.resolver(spec_unit, body_unit, anc, h.line, implementation=False))
        inventory.append(dict(
            package=r['package'], kind=r['kind'], name=r['name'].rsplit('.', 1)[1], anchor=r['anchor'],
            specification=r['spec'], line=r['line'], defining_column=sh.defining[1],
            declaration=declaration_text(spec_src, h.line), released_omission=reason, spec_form=h.form,
            spec_resolved=None if expected is None else dict(formals=expected.formals, result=expected.result),
            spec_profile=analyse(h.profile, spec_unit, body_unit, anc, h.line, False),
            body=body_src.path if body_src else None, candidates=candidates, compiler_destinations=compiler))

(W/'diagnostics.json').write_text(json.dumps(inventory, indent=1) + '\n')
print(len(inventory), Counter(i['released_omission'] for i in inventory))
print('compiler destinations per omission', Counter(len(i['compiler_destinations']) for i in inventory))
