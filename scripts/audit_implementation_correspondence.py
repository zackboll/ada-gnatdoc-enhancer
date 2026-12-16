#!/usr/bin/env python3
"""Independent GNAT correspondence audit of every immutable MEL callable.

The authority is a fresh export of the pinned MEL source, compiled here with
GNAT, and the pristine native GNATdoc pages. Enhancer metadata never selects
an expected destination. Each published configuration (official v0.1.9,
frozen BODY-004A/B/C and the BODY-005 authorized and unpinned publications)
is audited against that compiler ledger. Every destination must be the
compiler's completion, and every omission must be explained. The frozen
BODY-003 inventory supplies the research rule attribution, which is
cross-checked here against the stage that first published each destination.
"""
import argparse
from collections import Counter
import hashlib
import html
import io
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import tarfile

from body_package_compiler import CrossReferences, profiles
from compare_release_016_017 import require
from qualify_body_package_mel import runtime_sources
from qualify_source_view import SourceText

REPOSITORY = Path(__file__).resolve().parents[1]
MEL, MEL_TREE = 'e108396b95d3d8515618fd34087cb31632f47a70', '6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027'
OMISSIONS = REPOSITORY/'research/gnatdoc-body-003/omissions.json'
OMISSIONS_SHA256 = '9f55cf9d0b87ae87ae4b81b91c1967dc6c067574e9a45577824d30310828f04e'
MANIFEST = 'api/presentation.json'
NATIVE_MANIFEST = 'docs/gnatdoc-body-native.json'
SECTION = re.compile(r'<h4 id=(?:"([a-f0-9]{64})"|([a-f0-9]{64}))>([^<]+)</h4>\s*'
                     r'<pre class=ada-code-snippet><code>(.*?)</code></pre>', re.S)
PRIVATE_UNITS = ('ams-mel_c_api', 'ams-mel-ir-capability_conversion')
STAGES = ('official', 'a', 'b', 'c', 'body005')
STAGE_NAMES = dict(official='v0.1.9', a='BODY-004A', b='BODY-004B', c='BODY-004C', body005='BODY-005')
# Minimal research rule sets admitted by each stage (BODY-003 matrix.json tiers).
STAGE_RULES = dict(a={'E3', 'E4', 'E5', 'E6'}, b={'E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E8'},
                   c={'E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E7', 'E8'},
                   body005={'E1', 'E2', 'E3', 'E4', 'E5', 'E6', 'E7', 'E8', 'E9'})
EXPECTED = dict(callables=1108, ordinary=470, expression=637, verified=1107, omissions=1, implementations=1107,
                official=994, a=1040, b=1091, c=1093, body005=1107, unpinned=1105)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=1, ensure_ascii=False)+'\n')


def files(root):
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}


def export(repository, work):
    """Fresh export of the immutable MEL Ada sources and project context."""
    git = lambda *args: subprocess.check_output(['git', '-C', str(repository), *args])
    require(git('rev-parse', MEL+'^{tree}').decode().strip() == MEL_TREE, 'wrong immutable MEL tree')
    source = work/'mel'
    with tarfile.open(fileobj=io.BytesIO(git('archive', MEL, 'ada/src'))) as archive:
        for entry in archive:
            require(entry.isfile() or entry.isdir(), 'unexpected MEL archive member')
            archive.extract(entry, source, filter='data')
    expected = {n: sha(git('show', MEL+':'+n)) for n in git('ls-tree', '-r', '--name-only', MEL, 'ada/src').decode().split()}
    require({k: v for k, v in files(source).items() if k.startswith('ada/src/')} == expected,
            'export differs from immutable MEL')
    return source, expected


def compile_mel(source, work):
    """Independent compile-only GNAT pass over every unit (no enhancer input)."""
    version = subprocess.check_output(['gnatmake', '--version'], text=True).splitlines()[0]
    require(version == 'GNATMAKE 16.1.0', 'qualification requires GNATMAKE 16.1.0: '+version)
    obj = work/'compiled'; obj.mkdir()
    units = sorted((source/'ada/src').glob('*.ad?'))
    env = {k: v for k, v in os.environ.items() if k not in {'ADA_INCLUDE_PATH', 'ADA_OBJECTS_PATH',
                                                            'GPR_PROJECT_PATH', 'GCC_EXEC_PREFIX', 'COMPILER_PATH'}}
    command = ['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', '-I'+str(source/'ada/src'), *map(str, units)]
    result = subprocess.run(command, cwd=obj, env=env, capture_output=True, text=True)
    (work/'compiler.log').write_text(' '.join(command[:6])+' <'+str(len(units))+' units>\n'+result.stdout+result.stderr)
    require(result.returncode == 0, 'immutable MEL did not compile')
    alis = {p.name: sha(p.read_bytes()) for p in sorted(obj.glob('*.ali'))}
    recorded = [*command[:5], '-I<export>/ada/src', '<export>/ada/src/*.ad? ('+str(len(units))+' units)']
    return obj, dict(gnatmake=version, command=recorded, ali_sha256=alis)


def native_callables(native):
    rows = []
    for page in sorted((native/'api').glob('*.html')):
        text = page.read_text()
        headings = re.findall(r'<h1>([^<]+)</h1>', text)
        for match in SECTION.finditer(text):
            code = html.unescape(re.sub(r'<[^>]+>', '', match[4])).strip()
            if code.split()[0] in ('function', 'procedure'):
                require(len(headings) == 1, 'callable outside one native package page')
                rows.append(dict(package=headings[0], anchor=match[1] or match[2], name=match[3], kind=code.split()[0],
                                 page='api/'+page.name, snippet=code))
    require(len({r['anchor'] for r in rows}) == len(rows), 'duplicate native callable anchors')
    return rows


def normalized(text):
    text = re.sub(r'--[^\n]*', '', text)
    return ' '.join(re.sub(r'\s*([();:,])\s*', r' \1 ', text).split()).lower()


def compiler_ledger(source, obj, natives):
    """Map each native anchor to exactly one GNAT defining token and completion."""
    paths = {p.name: p for root in (runtime_sources(), source/'ada/src') for p in root.glob('*.ad?')}
    specs, alis = {}, {}
    for ali in sorted(obj.glob('*.ali')):
        text = ali.read_text()
        for unit, name in re.findall(r'^U (\S+)%s\s+(\S+)', text, re.M):
            specs[unit] = name
            alis.setdefault(unit, ali)
        for unit, _ in re.findall(r'^U (\S+)%b\s+(\S+)', text, re.M):
            alis[unit] = ali
    readers, used, rows = {}, set(), []
    for native in natives:
        unit = native['package'].lower()
        spec_file, ali_path = specs[unit], alis[unit]
        ali = readers.get(ali_path) or readers.setdefault(ali_path, CrossReferences(ali_path, paths))
        lines = paths[spec_file].read_text().splitlines()
        snippet = normalized(native['snippet'])
        found = [(d, e) for d, e in ali.entities.items()
                 if d[0] == spec_file and e.kind in 'UV' and e.name == native['name'].lower() and
                 normalized('\n'.join(lines[d[1]-1:d[1]+60])).startswith(snippet)]
        require(len(found) == 1, 'native callable is not one compiler declaration: '+native['anchor'])
        (definition, entity), = found
        require(definition not in used, 'two native anchors map to one declaration')
        used.add(definition)
        require({'U': 'procedure', 'V': 'function'}[entity.kind] == native['kind'], 'callable kind differs')
        ali.check_token(definition, native['name'])
        bodies = [position for position, role, _ in entity.refs if role == 'b']
        row = dict(native, qualified=native['package']+'.'+native['name'], ali=ali_path.name,
                   ali_sha256=sha(ali_path.read_bytes()),
                   specification=('ada/src/'+spec_file, *definition[1:]))
        del row['snippet']
        if bodies:
            require(len(bodies) == 1, 'multiple compiler completions')
            audit = profiles(ali, definition, bodies[0], native['name'])
            row.update(implementation=('ada/src/'+bodies[0][0], *bodies[0][1:]), classification=audit['form'],
                       compiler_confirmed=True, components=components(audit))
        else:
            renamed = re.match(r'=(\d+):(\d+)', entity.tail)
            header = normalized('\n'.join(lines[definition[1]-1:definition[1]+5]))
            require(renamed and ' renames ' in ' '+header+' ', 'callable without completion is not a renaming')
            row.update(implementation=None, classification='renaming-as-declaration', compiler_confirmed=True,
                       renamed_entity=(spec_file, int(renamed[1]), int(renamed[2])), components=None)
        rows.append(row)
    return rows


def components(audit):
    """Separate compiler-proven type identity from Standard spelling equivalence."""
    out = []

    def visit(role, value):
        if value is None:
            return
        if 'designation' in value:
            out.append(dict(role=role, identity='anonymous-access-to-subprogram'))
            for formal in value['formals']:
                visit(role+'.'+formal['name'], formal['subtype'])
            visit(role+'.result', value['result'])
            return
        left, right = value['specification'], value['implementation']
        if left['evidence'] == right['evidence'] == 'GNAT type occurrence':
            kind = 'compiler-verified-type-identity'
            require(left['definition'] == right['definition'], 'type identity differs')
        else:
            require(left['evidence'].startswith('Standard descriptor') and left['evidence'] == right['evidence'],
                    'unclassified type evidence')
            kind = 'standard-descriptor-and-spelling-equivalence'
        out.append(dict(role=role, identity=kind, class_wide=value['class_wide'],
                        definition=left.get('definition') or left.get('descriptor')))

    for formal in audit['formals']:
        visit('formal.'+formal['name'], formal['subtype'])
    visit('result', audit['result'])
    return out


def published(label, site):
    """Published callable declarations by native anchor; each anchor must be declared exactly once."""
    data = read(site/MANIFEST)['source_view']
    entries = [dict(e, source=f['source']) for f in data['files'] for e in f['declarations']
               if e['kind'] in ('function', 'procedure')]
    # Reject duplicates before keying: a later entry must never mask conflicting evidence in an earlier one.
    duplicates = sorted(a for a, n in Counter(e['anchor'] for e in entries).items() if n > 1)
    require(not duplicates, label+': duplicate published callable anchors: '+repr(duplicates[:5]))
    return {e['anchor']: e for e in entries}


def audit_publication(label, site, ledger):
    """Every published destination equals GNAT; every omission is explained."""
    entries = published(label, site)
    require(set(entries) == {r['anchor'] for r in ledger}, label+': callable inventory differs from native pages')
    linked, omissions, incorrect = {}, {}, []
    for row in ledger:
        entry = entries[row['anchor']]
        require((entry['source'], entry['line']) == tuple(row['specification'][:2]), label+': specification differs')
        if 'body_line' in entry:
            actual = (entry['body_source'], entry['body_line'])
            if row['implementation'] is None or actual != tuple(row['implementation'][:2]):
                incorrect.append(row['anchor'])
            linked[row['anchor']] = actual
        else:
            omissions[row['anchor']] = entry['body_omission']
    require(not incorrect, label+': incorrect implementation destinations: '+repr(incorrect))
    return linked, omissions


def page_links(site, ledger, linked):
    """Exact native and reciprocal source navigation in the published bytes."""
    rows = {}
    for row in ledger:
        spec = row['specification']
        text = (site/row['page']).read_text()
        found = re.findall(r'<h4 id=(?:"'+row['anchor']+'"|'+row['anchor']+r')>[^<]+</h4>((?:\s*<a class="view-source"'
                           r' target="_top" href="[^"]+">[^<]+</a>)*)', text)
        require(len(found) == 1, 'native declaration anchor not preserved exactly once: '+row['anchor'])
        links = re.findall(r'href="([^"]+)">([^<]+)</a>', found[0])
        expected = [('source/'+spec[0]+'.html#L'+str(spec[1]), 'View specification')]
        if row['anchor'] in linked:
            body = row['implementation']
            expected.append(('source/'+body[0]+'.html#L'+str(body[1]), 'View body'))
            for side, here, there, label in (('spec', spec, body, 'View body'), ('body', body, spec, 'View specification')):
                page = site/('api/source/'+here[0]+'.html')
                href = posixpath.relpath(there[0], posixpath.dirname(here[0]))+'.html#L'+str(there[1])
                row_html = ('<li><a href="#L'+str(here[1])+'">'+html.escape(row['qualified'], quote=False)+' (line '+
                            str(here[1])+')</a> — <a href="'+href+'">'+label+' at line '+str(there[1])+'</a></li>')
                rows.setdefault(page, Counter())[row_html] += 1
        require(links == expected, 'native implementation/specification navigation differs: '+row['anchor'])
    for page, expected in rows.items():
        actual = Counter(re.findall(r'<li><a href="#L\d+">[^<]+ \(line \d+\)</a> — <a href="[^"]+">View '
                                    r'(?:body|specification) at line \d+</a></li>', page.read_text()))
        require(actual == expected, 'reciprocal navigation rows differ: '+page.name)
    return sum(sum(c.values()) for c in rows.values())


def source_fidelity(site, source):
    view = read(site/MANIFEST)['source_view']
    pages = 0
    for record in view['files'] + view['bodies']:
        raw = (source/record['source']).read_bytes()
        parsed = SourceText((site/record['page']).read_text())
        require(parsed.text.encode() == raw and record['sha256'] == sha(raw) and
                parsed.anchors == [f'L{i}' for i in range(1, record['lines']+1)], 'published source text differs')
        pages += 1
    return pages


def supplemental_isolation(authorized, unpinned, official, source, natives):
    """Supplemental evidence changes only the two compiler-proven Close links."""
    a, b = files(authorized), files(unpinned)
    require(set(a) == set(b), 'supplemental evidence changed the publication inventory')
    changed = sorted(n for n in a if a[n] != b[n])
    image = [n['page'] for n in natives if n['package'] == 'AMS.MEL.IR.Image'][0]
    require(changed == sorted([MANIFEST, image, 'api/source/ada/src/ams-mel-ir-image.ads.html',
                               'api/source/ada/src/ams-mel-ir-image.adb.html']),
            'unauthorized supplemental publication delta: '+repr(changed))
    for name in a:
        require(not any(unit in name for unit in PRIVATE_UNITS), 'private unit published: '+name)
    index = 'api/gnatdoc-search-index.json'
    require(a[index] == b[index] == files(official)[index], 'supplemental evidence changed search indexing')
    records = read(authorized/index)['records']
    names = [needle for unit in PRIVATE_UNITS for needle in (unit+'.ads', unit.replace('-', '.'))]
    private = [r for r in records if r.get('kind') != 'guide' and any(n in json.dumps(r).lower() for n in names)]
    # Authored guides that already discuss a private file in prose are not declarations or source entries.
    require(not private, 'private unit indexed as a declaration or source entry')
    left, right = read(authorized/MANIFEST), read(unpinned/MANIFEST)
    view, other = left['source_view'], right['source_view']
    require(view['native_evidence'] == other['native_evidence'] and 'supplemental_evidence' not in other and
            view['files'][0].keys() == other['files'][0].keys() and
            [f['source'] for f in view['files']] == [f['source'] for f in other['files']] and
            [f['source'] for f in view['bodies']] == [f['source'] for f in other['bodies']],
            'supplemental evidence changed native admission or source eligibility')
    require(left['original_api_html'] == right['original_api_html'], 'supplemental evidence changed native admission')
    native = read(source/NATIVE_MANIFEST)
    require(set(native) == {'schema_version', 'mode', 'files', 'sources', 'bodies'} and
            not any(unit in p for unit in PRIVATE_UNITS for p in (*native['sources'], *native['bodies'])),
            'historical five-field native manifest changed or admits a private unit')
    pin = read(source/view['supplemental_evidence']['manifest'])
    require(set(pin) == {'schema_version', 'native_manifest_sha256', 'private_children'} and
            pin['native_manifest_sha256'] == view['native_evidence']['native_manifest_sha256'] and
            sha((source/view['supplemental_evidence']['manifest']).read_bytes()) == view['supplemental_evidence']['sha256'],
            'supplemental evidence contract differs')
    return dict(changed_files=changed, search_index_identical=True, native_evidence_identical=True,
                native_manifest_fields=sorted(native), supplemental_fields=sorted(pin),
                private_children=sorted(pin['private_children']), private_units_published=0)


def attribute(ledger, stages, research):
    """First publishing stage and research rule set for every destination."""
    by_anchor = {r['anchor']: r for r in research['omissions']}
    for row in ledger:
        anchor = row['anchor']
        first = next((s for s in STAGES if anchor in stages[s][0]), None)
        row['introduced'] = STAGE_NAMES[first] if first else None
        old = by_anchor.get(anchor)
        require((first == 'official') == (old is None), 'released destination/omission inventory differs')
        if first == 'official':
            row['rule'] = dict(ordinary='released ordinary-body resolver (v0.1.8)',
                               expression='BODY-002 expression-function resolution (v0.1.9)')[
                'ordinary' if row['classification'] == 'ordinary-body' else 'expression']
            continue
        require(old['released_omission'] == stages['official'][1][anchor], 'research released omission differs')
        row['released_omission'] = old['released_omission']
        row['research_root_cause'] = old['root_cause']
        if first is None:
            require(old['root_cause'] == 'C10' and row['classification'] == 'renaming-as-declaration',
                    'unexplained final omission')
            row['rule'] = 'none: renaming-as-declaration has no implementation body'
            row['omission'] = stages['body005'][1][anchor]
            continue
        compiler = old['compiler']
        require((compiler['body'], compiler['line'], compiler['column'], compiler['form']) ==
                (*row['implementation'], row['classification']), 'research and fresh GNAT completions differ')
        sets = [set(rules) for rules in old['required_extensions'] if set(rules) <= STAGE_RULES[first]]
        previous = STAGES[STAGES.index(first)-1]
        require(sets and (previous == 'official' or not any(s <= STAGE_RULES[previous] for s in sets)),
                'destination introduced by a stage that does not admit its research rule set: '+anchor)
        row['rule'] = sorted(min(sets, key=lambda s: (len(s), sorted(s))))
    return ledger


def distinct_identities(ledger):
    """Distinct compiler identities, not merely row counts, for the pinned MEL corpus.

    Every native anchor and specification defining token occurs once, and every
    implementation defining token belongs to exactly one callable.
    """
    identities = dict(anchors=len({r['anchor'] for r in ledger}),
                      specifications=len({tuple(r['specification']) for r in ledger}),
                      implementations=len({tuple(r['implementation']) for r in ledger if r['implementation']}))
    require(len(ledger) == EXPECTED['callables'] and
            identities == dict(anchors=EXPECTED['callables'], specifications=EXPECTED['callables'],
                               implementations=EXPECTED['implementations']),
            'callable identities are not distinct: '+repr(dict(identities, rows=len(ledger))))
    return identities


def summarize(ledger, stages, unpinned):
    count = Counter(r['classification'] for r in ledger)
    introduced = Counter(r['introduced'] for r in ledger)
    official = stages['official'][0]
    final = stages['body005'][0]
    require(all(final.get(a) == d for a, d in official.items()), 'an official v0.1.9 destination changed')
    for earlier, later in zip(STAGES, STAGES[1:]):
        require(all(stages[later][0].get(a) == d for a, d in stages[earlier][0].items()),
                f'{STAGE_NAMES[later]} displaced a {STAGE_NAMES[earlier]} destination')
    identities = Counter(c['identity'] for r in ledger for c in r['components'] or ())
    result = dict(callables=len(ledger), ordinary=count['ordinary-body'], expression=count['expression-function'],
                  renaming=count['renaming-as-declaration'],
                  verified=len(final), omissions=len(ledger)-len(final),
                  unpinned=len(unpinned[0]), unpinned_omissions=dict(Counter(unpinned[1].values())),
                  stages={STAGE_NAMES[s]: len(stages[s][0]) for s in STAGES},
                  introduced={k or 'omitted': v for k, v in sorted(introduced.items(), key=lambda i: str(i[0]))},
                  official_preserved=len(official), additions=len(final)-len(official),
                  type_components=dict(identities))
    expected = dict(callables=EXPECTED['callables'], ordinary=EXPECTED['ordinary'], expression=EXPECTED['expression'],
                    verified=EXPECTED['verified'], omissions=EXPECTED['omissions'], unpinned=EXPECTED['unpinned'])
    require({k: result[k] for k in expected} == expected, 'unexpected immutable MEL coverage: '+repr(result))
    distinct_identities(ledger)
    require({k: len(stages[k][0]) for k in STAGES} == {k: EXPECTED[k] for k in STAGES}, 'unexpected stage coverage')
    close = sorted(a for a, reason in unpinned[1].items() if reason == 'ambiguous-body-candidates')
    require(len(close) == 2 and all(next(r for r in ledger if r['anchor'] == a)['name'] == 'Close' for a in close) and
            {r['anchor'] for r in ledger if r['introduced'] == 'BODY-004C'} == set(close),
            'the two E7 Close overloads are not exactly the supplemental-dependent destinations')
    return result


def negative_controls(site, ledger, linked, work):
    """The auditor must reject forged destinations and navigation, even when resealed."""
    rows = {r['anchor']: r for r in ledger}
    ordinary = next(a for a in linked if rows[a]['classification'] == 'ordinary-body')
    renaming = next(r['anchor'] for r in ledger if r['implementation'] is None)
    overloads = Counter(r['qualified'] for r in ledger if r['anchor'] in linked)
    pair = [a for a in linked if overloads[rows[a]['qualified']] > 1 and
            rows[a]['implementation'][0] == rows[next(b for b in linked if b != a and
            rows[b]['qualified'] == rows[a]['qualified'])]['implementation'][0]][:2]

    def manifest(name, change):
        target = work/('control-'+name); (target/'api').mkdir(parents=True)
        data = read(site/MANIFEST)
        entries = {e['anchor']: e for f in data['source_view']['files'] for e in f['declarations']}
        change(entries, data)
        (target/MANIFEST).write_text(json.dumps(data))
        try:
            audit_publication(name, target, ledger)
        except ValueError as error:
            return str(error).split(':', 1)[1].strip()[:80]
        raise ValueError('auditor accepted forged control: '+name)

    def shift(entries, _):
        entries[ordinary]['body_line'] += 1

    def renamed(entries, _):
        entry = entries[renaming]
        entry.pop('body_omission')
        entry.update(body_source=rows[ordinary]['implementation'][0], body_line=rows[ordinary]['implementation'][1])

    def swap(entries, _):
        a, b = (entries[x] for x in pair)
        a['body_line'], b['body_line'] = b['body_line'], a['body_line']

    def dropped(entries, data):
        for f in data['source_view']['files']:
            f['declarations'] = [e for e in f['declarations'] if e['anchor'] != ordinary]

    def duplicated(entries, data):
        # A forged earlier entry followed by the authentic one must not be masked by keying on the anchor.
        authentic = entries[ordinary]
        owner, = [f for f in data['source_view']['files'] if any(e is authentic for e in f['declarations'])]
        at = next(i for i, e in enumerate(owner['declarations']) if e is authentic)
        owner['declarations'].insert(at, dict(authentic, body_line=authentic['body_line']+1))

    results = {name: manifest(name, change) for name, change in
               (('shifted-destination', shift), ('linked-renaming', renamed), ('swapped-overloads', swap),
                ('dropped-callable', dropped), ('duplicate-callable', duplicated))}
    target = work/'control-navigation'; shutil.copytree(site, target)
    row = rows[ordinary]
    page = target/row['page']
    body = 'source/'+row['implementation'][0]+'.html#L'
    text = page.read_text()
    require(text.count(body+str(row['implementation'][1])+'"') == 1, 'navigation control preimage missing')
    page.write_text(text.replace(body+str(row['implementation'][1])+'"', body+str(row['implementation'][1]+1)+'"'))
    try:
        page_links(target, ledger, linked)
    except ValueError as error:
        results['forged-native-body-link'] = str(error)[:80]
    else:
        raise ValueError('auditor accepted a forged native body link')
    for path in work.glob('control-*'):
        shutil.rmtree(path)
    require(len(pair) == 2 and len(results) == 6, 'incomplete auditor negative controls')
    return results


def run(args):
    work = args.workspace.resolve(); work.mkdir(parents=True)
    require(sha(OMISSIONS.read_bytes()) == OMISSIONS_SHA256, 'BODY-003 research inventory changed')
    research = read(OMISSIONS)
    source, exported = export(args.mel_repository.resolve(), work)
    for name, digest in research['source_sha256'].items():
        require(exported.get(name) == digest, 'research source identity differs: '+name)
    obj, toolchain = compile_mel(source, work)
    native = args.native.resolve()
    pristine = {p.relative_to(native).as_posix(): sha(p.read_bytes()) for p in (native/'api').glob('*') if p.is_file()}
    root = args.body005.resolve()/'source'
    # The schema-2 native pin is generated by the disposable export replay, not tracked by MEL.
    pin = read(root/NATIVE_MANIFEST)
    require(pin['files'] == pristine, 'pristine native input differs from the schema-2 native pin')
    require({k: v['sha256'] for k, v in {**pin['sources'], **pin['bodies']}.items()} ==
            {k: v for k, v in exported.items() if k in {**pin['sources'], **pin['bodies']}} and
            set(pin['sources']) | set(pin['bodies']) <= set(exported), 'native pin sources differ from immutable MEL')
    natives = native_callables(native)
    ledger = compiler_ledger(source, obj, natives)
    b, c, body005 = args.historical_b.resolve(), args.historical_c.resolve(), args.body005.resolve()
    sites = dict(official=b/'official-schema2', a=b/'frozen-2', b=b/'candidate-2', c=c/'candidate-2',
                 body005=body005/'candidate-2')
    for site in (*sites.values(), body005/'candidate-2-unpinned'):
        data = read(site/MANIFEST)
        require({k: html.encode() for k, html in data['original_api_html'].items()} ==
                {k: (native/k).read_bytes() for k in data['original_api_html']}, 'publication used other native pages')
    stages = {label: audit_publication(STAGE_NAMES[label], site, ledger) for label, site in sites.items()}
    unpinned = audit_publication('BODY-005 unpinned', body005/'candidate-2-unpinned', ledger)
    require(files(c/'without-private-evidence') == files(b/'candidate-2'),
            'frozen BODY-004C without supplemental evidence differs from frozen BODY-004B')
    attribute(ledger, stages, research)
    summary = summarize(ledger, stages, unpinned)
    navigation = {label: page_links(body005/name, ledger, linked) for label, name, linked in
                  (('authorized', 'candidate-2', stages['body005'][0]), ('unpinned', 'candidate-2-unpinned', unpinned[0]))}
    fidelity = {label: source_fidelity(body005/name, root) for label, name in
                (('authorized', 'candidate-2'), ('unpinned', 'candidate-2-unpinned'))}
    isolation = supplemental_isolation(body005/'candidate-2', body005/'candidate-2-unpinned', sites['official'],
                                       root, natives)
    controls = negative_controls(body005/'candidate-2', ledger, stages['body005'][0], work)
    report = dict(authority=dict(mel_commit=MEL, mel_tree=MEL_TREE, research_sha256=OMISSIONS_SHA256,
                                 native_files_sha256=sha(json.dumps(pristine, sort_keys=True).encode())),
                  toolchain=toolchain,
                  summary=summary, reciprocal_rows=navigation, source_pages_verified=fidelity,
                  supplemental=isolation, negative_controls=controls,
                  publication_inventory_sha256={STAGE_NAMES.get(k, k): sha(json.dumps(files(v), sort_keys=True).encode())
                                                for k, v in (*sites.items(),
                                                             ('BODY-005 unpinned', body005/'candidate-2-unpinned'))})
    write(work/'correspondence-ledger.json', dict(report, callables=ledger))
    write(work/'correspondence-summary.json', report)
    if args.publish:
        args.publish.mkdir(parents=True, exist_ok=True)
        # One line per callable keeps the tracked ledger reviewable; full components stay in the workspace.
        compact = [dict({k: v for k, v in row.items() if k not in ('ali_sha256', 'page', 'components')},
                        components=[[c['role'], c['identity'], c.get('definition')] for c in row['components'] or ()])
                   for row in ledger]
        head = dict({k: v for k, v in report.items() if k != 'toolchain'}, toolchain=dict(gnatmake=toolchain['gnatmake']),
                    component_fields=['role', 'identity', 'definition'], full_ledger_sha256=sha(
                        (work/'correspondence-ledger.json').read_bytes()))
        text = json.dumps(head, sort_keys=True, indent=1, ensure_ascii=False)[:-2]
        text += ',\n "callables": [\n' + ',\n'.join('  '+json.dumps(r, sort_keys=True, ensure_ascii=False)
                                                     for r in compact) + '\n ]\n}\n'
        json.loads(text)
        (args.publish/'callables.json').write_text(text)
    shutil.rmtree(work/'mel')
    print(json.dumps(summary, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('mel-repository', 'native', 'historical-b', 'historical-c', 'body005', 'workspace'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--publish', type=Path, help='write the compact per-callable ledger for the repository')
    run(parser.parse_args())