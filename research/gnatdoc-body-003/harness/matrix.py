"""Root-cause and proposed-extension matrix (machine-readable), from measured evidence."""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path

W = Path(os.environ['BODY003_WORKSPACE'])
OUT = Path(__file__).resolve().parents[1]
inv = json.loads((OUT/'omissions.json').read_bytes())
res = json.loads((OUT/'results.json').read_bytes())
fixtures = json.loads((OUT/'fixtures/expected.json').read_bytes())['callables']

RULES = {
    'E1': dict(name='enclosing-abbreviation', construct='Selected name abbreviating an enclosing library unit (RM 8.3, 10.1.6)',
               restriction='Selected owner must be named in full by a specification WITH', complexity='medium',
               risk='medium: must count every possible library unit and any local declaration; requires E2 to stay additive',
               fixture='lib.pos:status@12'),
    'E2': dict(name='package-renaming', construct='Package renaming declaration as prefix (RM 8.5.3)',
               restriction='Locally bound root treated as possible shadowing', complexity='medium',
               risk='medium: rebinds many body headers; identity canonicalized to the library unit', fixture='lib.pos:last_report@14'),
    'E3': dict(name='literal-defaults', construct='String/real literal default_expression (RM 6.3.1(22))',
               restriction='Only integer literal defaults', complexity='low', risk='low: identical spelling only',
               fixture='lib.pos:open@16'),
    'E4': dict(name='name-defaults', construct='Default denoting a constant or enumeration literal (RM 6.3.1(21), 8.4(10))',
               restriction='Names never admitted as defaults', complexity='low',
               risk='low: own declarations or Standard only; any homograph in view rejects', fixture='lib.pos:configure@18'),
    'E5': dict(name='class-wide', construct="T'Class subtype mark (RM 3.9)", restriction="Not a type_mark",
               complexity='low', risk='low', fixture='lib.pos:describe@21'),
    'E6': dict(name='access-subprogram', construct='Anonymous access-to-subprogram parameter (RM 3.10, 6.3.1(18.4))',
               restriction='Profile grammar rejects', complexity='low',
               risk='low: compares null exclusion, protected, kind, nested names/modes/subtypes', fixture='lib.pos:visit@23'),
    'E7': dict(name='aliased', construct='Explicitly aliased parameter (RM 6.1, 6.3.1(16.2))',
               restriction='Profile grammar rejects; unparsed candidate overlaps all', complexity='low', risk='low',
               fixture='lib.pos:close@29'),
    'E8': dict(name='local-instance', construct='Member of a specification-owned generic instance (RM 12.3)',
               restriction='Instance root bound as non-type package', complexity='low',
               risk='low: visible-part instances of the same specification only', fixture='lib.pos:count@25'),
    'E9': dict(name='use-visibility', construct='USE package clause visibility (RM 8.4)',
               restriction='USE visibility never inferred', complexity='high',
               risk='high: requires complete enumeration of used packages; separate review required',
               fixture='lib.pos:check@27'),
    'E10': dict(name='conformance-exclusion', construct='Full conformance: names and modes (RM 6.3.1(16.2, 18.1))',
                restriction='Parsed candidates with different names/modes still overlap', complexity='low', risk='low',
                fixture='lib.pos:close@30'),
}
classes = defaultdict(list)
for r in inv['omissions']:
    classes[r['root_cause']].append(r)
matrix = []
for klass, rows in sorted(classes.items()):
    example = rows[0]
    rules = sorted({tuple(x) for r in rows for x in r['required_extensions']})
    matrix.append(dict(
        root_cause=klass, title=example['root_cause_title'], callables=len(rows),
        released_omissions=dict(Counter(r['released_omission'] for r in rows)),
        forms=dict(Counter(r['compiler']['form'] for r in rows if r['compiler'])),
        minimal_rule_sets=[list(x) for x in rules],
        representative=dict(package=example['package'], name=example['name'], specification=example['specification'],
                            line=example['line'], declaration=example['declaration'],
                            compiler=example['compiler'], internal_reason=example['internal_reason']),
        disposition=example['disposition']))
rules = {}
for rule, info in RULES.items():
    fx = fixtures[info['fixture']]
    rules[rule] = dict(info, alone=res['single_extension'][rule]['added'],
                       unique=res['leave_one_out'][rule],
                       fixture_compiler=fx['gnat'], fixture_released=fx['released'],
                       fixture_prototype=fx['extensions'].get(info['name']) or fx['extensions'].get('all'))
tiers = {t: dict(rules=v['flags'], added=v['added'], direct=v['direct'],
                 coverage=round(100 * v['direct'] / 1108, 2), omissions=v['omissions'])
         for t, v in res['tiers'].items()}
(OUT/'matrix.json').write_text(json.dumps(dict(schema=1, classes=matrix, rules=rules, tiers=tiers,
                                               recommended_body_004=['E5', 'E6', 'E3', 'E4', 'E1+E2+E8', 'E7', 'E10'],
                                               separate_review=['E9']), indent=1, ensure_ascii=False) + '\n')
print(len(matrix), 'classes;', {k: v['coverage'] for k, v in tiers.items()})
