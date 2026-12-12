"""GNAT type-identity cross-check for every prototype-recovered destination.

For each recovered callable, the ALI X-section of its specification gives, for
the subprogram entity and each formal, the type entity reference in {...} or
<...> (class-wide) as file|line+kind+column. The D table maps file numbers to
sources. We translate the prototype's canonical identity (e.g.
'ams.mel.ir.uci_id') into the declaring source unit and line (via parsed
units' public_types) and require agreement. Standard types appear as a bare
lowercase name in GNAT's ALI and must match 'standard.<name>'.
"""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
exec((Path(__file__).resolve().parent/'research.py').read_text().split("plain, plain_reserved = run(())")[0])

ext = json.loads((W/'extensions.json').read_bytes())
ALL = set(P.EXTENSIONS)
private_specs = {k: s for k, s in specs.items()}
unit_file = {k: Path(s.path).name for k, s in private_specs.items()}


def ali_for(key):
    src = bodies.get(key) or specs[key]
    return (W/'mel/compiled'/(Path(src.path).stem + '.ali')).read_text()


def entities(text, spec_file):
    deps = re.findall(r'^D (\S+)', text, re.M)
    spec_index = deps.index(spec_file) + 1
    part = text.split('\nX %d %s\n' % (spec_index, spec_file))[1].split('\nX ')[0]
    return deps, part


def typeref(ref, deps, current):
    """'19|25R9' -> ('ams-mel-ir.ads', 25); 'natural' -> ('standard', 'natural')."""
    if re.fullmatch(r'[a-z_]+', ref):
        return ('standard', ref)
    m = re.fullmatch(r'(?:(\d+)\|)?(\d+)[A-Za-z+*](\d+)', ref)
    if m is None:
        return ('unparsed', ref)
    file = deps[int(m[1]) - 1] if m[1] else current
    return (file, int(m[2]))


def canonical_location(identity):
    """'ams.mel.ir.uci_id' -> ('ams-mel-ir.ads', line) using parsed public types."""
    identity = identity.removesuffix("'class")
    owner, _, member = identity.rpartition('.')
    if owner == 'standard':
        return ('standard', member)
    if owner in units and units[owner] is not None and member in units[owner].public_types:
        return (unit_file[owner], units[owner].public_types[member])
    return ('external', identity)


def add_column(part, line):
    """Defining column of the unique callable entity declared at `line`."""
    cols = re.findall(r'^%d[UV](\d+)\*' % line, part, re.M)
    if len(cols) != 1:
        raise ValueError('ambiguous callable entity at line %d' % line)
    return int(cols[0])


checked = 0; skipped_external = 0; mismatches = []; external_ok = []; instance_members = []
for add in ext['tiers']['T4']['additions']:
    r = by_anchor[add['anchor']]; key = r['package'].lower()
    spec_file = Path(specs[key].path).name
    deps, part = entities(ali_for(key), spec_file)
    scope = P.Scope(key, units, facts, bunits[key], bfacts[key], ALL)
    short = r['name'].rsplit('.', 1)[1].lower()
    (h,) = [h for h in units[key].headers if h.line == r['line'] and h.name == short]
    profile = P.bind(scope, h, False)
    # Subprogram entity line (result type for functions).
    m = re.search(r'^%d([UV])%d\*\w+(?:\{([^}]+)\})?([^\n]*(?:\n\.[^\n]*)*)' % (r['line'], add_column(part, r['line'])),
                  part, re.M)
    expected = []
    if r['kind'] == 'function':
        expected.append((profile.result, m[2]))
    # This subprogram's own formals: GNAT lists them as line[>=^]col references.
    positions = re.findall(r'\s(\d+)[>=^](\d+)', m[3])
    if len(positions) != len(profile.formals):
        mismatches.append((r['name'], r['line'], 'formal count', len(positions), len(profile.formals)))
        continue
    for (name, mode, subtype, _), (line, col) in zip(profile.formals, positions):
        fm = re.search(r'^%s[a-z]%s (\w+)(?:\{([^}]+)\}|<([^>]+)>)?' % (line, col), part, re.M)
        if fm is None or fm[1].lower() != name:
            mismatches.append((r['name'], r['line'], 'formal name', name, fm[1] if fm else None))
            continue
        expected.append((subtype, fm[2] or fm[3]))
    for identity, ref in expected:
        if identity is None or ref is None or identity.startswith(('not null access', 'access')):
            continue  # access-to-subprogram formals carry no single type ref
        have = canonical_location(identity)
        got = typeref(ref, deps, spec_file)
        if have[0] == 'external':
            # Compare the declaring unit's name from the ALI D table.
            owner = identity.removesuffix("'class").rpartition('.')[0]
            unit = dict(re.findall(r'^D (\S+)\s+\S+ \S+ (\S+)%s', ali_for(key), re.M)).get(got[0])
            instance_owner = owner.rpartition('.')[0]
            if unit == owner:
                external_ok.append(identity)
            elif instance_owner in units and owner.rpartition('.')[2] in facts[instance_owner].instances:
                # GNAT writes Type{gen|line R col [instance-line]}: the bracket must be
                # the instance's own declaration line in the owning specification.
                inst_line = facts[instance_owner].instances[owner.rpartition('.')[2]][0][0]
                bracket = re.search(r'\[(?:(\d+)\|)?(\d+)\]', ref)
                inst_file = deps[int(bracket[1]) - 1] if bracket and bracket[1] else spec_file
                ok = bracket and int(bracket[2]) == inst_line and inst_file == unit_file[instance_owner]
                (instance_members if ok else mismatches).append((r['name'], identity, ref, inst_line))
            else:
                mismatches.append((r['name'], r['line'], identity, owner, unit))
            skipped_external += 1
            continue
        checked += 1
        if have != got:
            mismatches.append((r['name'], r['line'], identity, have, got))
print('type references checked:', checked, 'external (no project unit):', skipped_external)
print('external unit agreement:', len(external_ok), 'instance members (generic unit):', len(instance_members), sorted(set(instance_members))[:6])
print('mismatches:', len(mismatches))
for x in mismatches[:20]:
    print('  ', x)
(W/'typecheck.json').write_text(json.dumps(dict(checked=checked, external=skipped_external,
                                                mismatches=mismatches), indent=1) + '\n')
