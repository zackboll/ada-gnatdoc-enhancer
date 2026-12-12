"""Build the tracked machine-readable omission inventory from disposable evidence."""
import os
from collections import Counter
import hashlib
import json
from pathlib import Path

W = Path(os.environ['BODY003_WORKSPACE'])
OUT = Path(__file__).resolve().parents[1]
diag = json.loads((W/'diagnostics.json').read_bytes())
req = json.loads((W/'requirements.json').read_bytes())
ext = json.loads((W/'extensions.json').read_bytes())
root = W/'mel/source'

CLASSES = {
    ('enclosing-abbreviation',): ('C1', 'Selected type mark abbreviated through an enclosing library unit'),
    ('enclosing-abbreviation', 'package-renaming'): ('C1+C2', 'Package-renaming prefix whose library target is itself abbreviated'),
    ('package-renaming',): ('C2', 'Selected type mark through a local package renaming'),
    ('class-wide',): ('C3', "Class-wide subtype mark (T'Class)"),
    ('use-visibility',): ('C4', 'Bare type mark made directly visible by a USE package clause'),
    ('access-subprogram',): ('C5', 'Anonymous access-to-subprogram formal'),
    ('literal-defaults',): ('C6', 'String or real literal default'),
    ('name-defaults',): ('C7', 'Default naming a constant, enumeration literal or Standard Boolean literal'),
    ('local-instance',): ('C8', 'Member of a specification-owned generic package instance'),
    ('enclosing-abbreviation', 'local-instance'): ('C1+C8', 'Abbreviated mark and generic-instance member in one profile'),
    ('literal-defaults', 'name-defaults'): ('C6+C7', 'Literal and name defaults in one profile'),
    ('class-wide', 'name-defaults'): ('C3+C7', 'Class-wide mark and name default in one profile'),
    ('aliased',): ('C9', 'Body-only helper overload with an explicitly aliased formal blocks a unique match'),
}
EXTENSION_IDS = {'enclosing-abbreviation': 'E1', 'package-renaming': 'E2', 'literal-defaults': 'E3',
                 'name-defaults': 'E4', 'class-wide': 'E5', 'access-subprogram': 'E6', 'aliased': 'E7',
                 'local-instance': 'E8', 'use-visibility': 'E9', 'conformance-exclusion': 'E10'}


def spec_issues(p):
    out = []
    if p['grammar']:
        out += ['unsupported profile syntax: ' + f['issue'].split(':', 1)[1].strip()
                for f in p['formals'] if f.get('issue')]
        return out or ['unsupported profile syntax']
    for f in p['formals']:
        if f.get('issue'):
            out.append('formal %s: %s' % (f['name'], f['issue']))
        if f.get('default_class') not in (None, 'integer-literal'):
            out.append('formal %s: unsupported default %s (%s)' % (f['name'], f['default'], f['default_class']))
    if p['result'] and p['result']['issue']:
        out.append('result: ' + p['result']['issue'])
    return out


def candidate_issues(c):
    d = c['diagnostics']
    out = ['formal %s: %s' % (f.get('name', '?'), f['issue']) for f in d['formals'] if f.get('issue')]
    if d['result'] and d['result']['issue']:
        out.append('result: ' + d['result']['issue'])
    if d['grammar']:
        out.append('unsupported profile syntax')
    return out


rows = []; sha = {}
by_anchor = {a['anchor']: a for a in ext['tiers']['T4']['additions']}
FORMS = {'body': 'ordinary-body', 'expression': 'expression-function'}
for d in diag:
    path = d['specification']
    sha.setdefault(path, hashlib.sha256((root/path).read_bytes()).hexdigest())
    if d['body']:
        sha.setdefault(d['body'], hashlib.sha256((root/d['body']).read_bytes()).hexdigest())
    reason = d['released_omission']; compiler = d['compiler_destinations']
    if reason == 'unsupported-or-unresolved-profile':
        internal = spec_issues(d['spec_profile'])
    elif reason == 'specification-renaming':
        internal = ['specification is a subprogram renaming-as-declaration (RM 8.5.4); no completion exists']
    elif reason == 'ambiguous-body-candidates':
        internal = ['body candidate line %d unparsed (%s); an unparsed candidate overlaps every profile'
                    % (c['line'], '; '.join(candidate_issues(c)))
                    for c in d['candidates'] if c['resolved_profile'] is None]
    else:
        (c,) = [c for c in d['candidates'] if c['line'] == compiler[0]['line']]
        internal = ['body line %d: %s' % (c['line'], x) for x in candidate_issues(c)]
    sets = [tuple(sorted(s)) for s in req.get(d['anchor'], [])]
    if reason == 'specification-renaming':
        klass, title = 'C10', 'Specification renaming-as-declaration'
        required, disposition = [], 'retain-omission: renaming-as-declaration has no implementation body'
    else:
        primary = set(sets[0])
        key = ('aliased',) if 'aliased' in primary else next(k for k in CLASSES if set(k) == primary)
        klass, title = CLASSES[key]
        required = [[EXTENSION_IDS[x] for x in sorted(s, key=lambda f: int(EXTENSION_IDS[f][1:]))] for s in sets]
        disposition = 'recoverable-lexically'
    dest = compiler[0] if compiler else None
    add = by_anchor.get(d['anchor'])
    rows.append(dict(
        package=d['package'], kind=d['kind'], name=d['name'], anchor=d['anchor'],
        declaration=d['declaration'], specification=path, line=d['line'], defining_column=d['defining_column'],
        released_omission=reason, internal_reason=internal,
        compiler=None if dest is None else dict(body=d['body'], line=dest['line'], column=dest['column'],
                                                  form=FORMS[dest['enhancer_form']]),
        valid_ada=True, lexical_correspondence=add is not None,
        prototype_destination=None if add is None else add['body_line'],
        root_cause=klass, root_cause_title=title, required_extensions=required, disposition=disposition))
if len(rows) != 114 or sum(r['lexical_correspondence'] for r in rows) != 113:
    raise SystemExit('unexpected inventory size')
for r in rows:
    if r['lexical_correspondence'] and r['prototype_destination'] != r['compiler']['line']:
        raise SystemExit('prototype/compiler disagreement: ' + r['name'])
data = dict(
    schema=1,
    authority=dict(release='v0.1.9', commit='39198ef71aa15b1b237c26742cd2bcf98d1ba008',
                   tree='706f983f337fbb53949f264e2bad897f836d0610',
                   wheel_sha256='62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811'),
    input=dict(repository='zackboll/ams-gra-mel-bridge', commit='e108396b95d3d8515618fd34087cb31632f47a70',
               tree='6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027', compiler='GNAT 16.1.0 -gnat2022 -gnatc',
               gnatdoc='GNATdoc 26.0.0 (20260415)',
               note='Consumer sources are not copied; paths and SHA-256 identify the exact inputs.'),
    source_sha256=dict(sorted(sha.items())),
    counts=dict(omissions=len(rows), released=dict(Counter(r['released_omission'] for r in rows)),
                root_causes=dict(sorted(Counter(r['root_cause'] for r in rows).items())),
                forms=dict(Counter(r['compiler']['form'] for r in rows if r['compiler']))),
    omissions=sorted(rows, key=lambda r: (r['specification'], r['line'])))
(OUT/'omissions.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')
print(json.dumps(data['counts'], indent=1))
