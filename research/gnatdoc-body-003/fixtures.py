"""Compiler-backed BODY-003 fixture oracle (research only; GNAT is optional).

``expected.json`` pins, for every public callable of the generic fixtures:
the GNAT 16 defining-token destination, the official v0.1.9 result, and the
prototype result per extension. ``check()`` recomputes the lexical results;
``compiler()`` additionally recompiles and re-reads the ALI cross-references.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

from ada_gnatdoc_enhancer import body_destinations as released
from ada_gnatdoc_enhancer.body_inventory import parse_unit

import prototype as P


class OracleError(AssertionError):
    """Raised explicitly so checks also run under python -O."""


def require(condition, *detail):
    if not condition:
        raise OracleError(*detail)

HERE = Path(__file__).resolve().parent
SOURCES = HERE/'fixtures/src'
EXPECTED = HERE/'fixtures/expected.json'
PACKAGES = ('lib.pos', 'lib.neg', 'lib.opaque', 'lib.hide', 'lib.swap')


def filename(key, body):
    return key.replace('.', '-') + ('.adb' if body else '.ads')


def load():
    units, facts, bunits, bfacts = {}, {}, {}, {}
    for path in sorted(SOURCES.glob('*.ad[sb]')):
        text = path.read_text()
        body = path.suffix == '.adb'
        unit, fact = P.parse(text, body=body)
        require(unit == parse_unit(text, body=body), path.name)
        key = unit.name
        (bunits if body else units)[key] = unit
        (bfacts if body else facts)[key] = fact
    return units, facts, bunits, bfacts


def lexical():
    """Released and prototype results for every public callable, keyed name@line."""
    units, facts, bunits, bfacts = load()
    out = {}
    for key in PACKAGES:
        spec = units[key]
        decls = [(h.kind, h.name, h.line, '%s:%s@%d' % (key, h.name, h.line)) for h in spec.headers if h.public]
        native = [SimpleNamespace(declaration=SimpleNamespace(kind=k, name=n, source_line=l),
                                  section=SimpleNamespace(anchor=a)) for k, n, l, a in decls]
        base = released.reconcile(SimpleNamespace(name=key), native, spec, bunits[key], units)
        scope = P.Scope(key, units, facts, bunits[key], bfacts[key], ())
        plain, plain_reserved = P.reconcile(key, decls, scope)
        require(plain == base, key)
        for _, _, _, anchor in decls:
            out[anchor] = dict(released=list(base[anchor]), extensions={})
        for flag in ('all', *P.EXTENSIONS):
            flags = set(P.EXTENSIONS) if flag == 'all' else {flag}
            scope = P.Scope(key, units, facts, bunits[key], bfacts[key], flags)
            result, reserved = P.reconcile(key, decls, scope)
            merged, _ = P.additive(base, plain_reserved, result, reserved)
            for anchor in base:
                if merged[anchor] != base[anchor]:
                    out[anchor]['extensions'][flag] = merged[anchor][0]
    return out


def compiler():
    """Compile all fixtures (GNAT 2022, -gnatc) and read exact body references."""
    gnatmake = shutil.which('gnatmake')
    require(gnatmake, 'GNAT is required for the compiler oracle')
    with tempfile.TemporaryDirectory() as temp:
        sources = [str(p) for p in sorted(SOURCES.glob('*.adb'))]
        sources += [str(p) for p in sorted(SOURCES.glob('*.ads'))
                    if not (SOURCES/(p.stem + '.adb')).exists()]
        subprocess.run([gnatmake, '-q', '-gnat2022', '-gnatc', '-c', '-I' + str(SOURCES), *sources],
                       cwd=temp, check=True, capture_output=True)
        out = {}
        for key in PACKAGES:
            ali = (Path(temp)/(key.replace('.', '-') + '.ali')).read_text()
            deps = re.findall(r'^D (\S+)', ali, re.M)
            spec, body = filename(key, False), filename(key, True)
            require(deps.count(spec) == deps.count(body) == 1)
            body_index = deps.index(body) + 1
            part = ali.split('\nX %d %s\n' % (deps.index(spec) + 1, spec))[1].split('\nX ')[0]
            for m in re.finditer(r'^(\d+)([UV])(\d+)\*(\w+)([^\n]*)', part, re.M):
                line, kind, column, name, refs = m.groups()
                found = re.findall(r'\b%d\|(\d+)b(\d+)\b' % body_index, refs)
                anchor = '%s:%s@%s' % (key, name.lower(), line)
                out[anchor] = dict(kind='procedure' if kind == 'U' else 'function',
                                   column=int(column), body=[[int(a), int(b)] for a, b in found])
        return out


def check(expected=None):
    expected = expected or json.loads(EXPECTED.read_bytes())
    actual = lexical()
    require(actual.keys() == expected['callables'].keys(), 'callable inventory changed')
    for anchor, row in expected['callables'].items():
        require(actual[anchor]['released'] == row['released'], ('released', anchor))
        require(actual[anchor]['extensions'] == row['extensions'], ('prototype', anchor))
        for line in set(row['extensions'].values()):
            # Every prototype destination must be the compiler's, and only those.
            require([line] == [b[0] for b in row['gnat']['body']], ('compiler', anchor, line))
    return actual


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--write']:
        gnat = compiler(); lex = lexical()
        require(gnat.keys() == lex.keys(), (sorted(gnat), sorted(lex)))
        data = dict(note='Generated by fixtures.py --write; GNAT 16.1.0 -gnat2022 -gnatc.',
                    callables={a: dict(lex[a], gnat=gnat[a]) for a in sorted(lex)})
        check(data)
        EXPECTED.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n')
    elif sys.argv[1:] == ['--compiler']:
        expected = json.loads(EXPECTED.read_bytes())
        require({a: r['gnat'] for a, r in expected['callables'].items()} == compiler())
        check(expected); print('compiler and lexical oracle agree')
    else:
        check(); print('lexical oracle agrees')
