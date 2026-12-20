#!/usr/bin/env python3
"""Compiler-backed qualification of qualified character literals (GNATDOC-PUBLICATION-005).

In `Character'('A')` the apostrophe after a name is a tick and `'('` alone is
not a character literal. GNAT decides which public declarations each
specification has, independently of the enhancer; GNATdoc's own entity list
is a second, independent inventory. Every one of them must be published with
its own anchor, source line, search entry and a body link or an explicit
omission reason. Parts:

gnat        every unit of `tests/character-literal-fixtures/site` compiles with
            each compiler (`--also-gcc` adds more) as Ada 2022 and Ada 2012;
            the units of the `ada2005` site also as Ada 2005
gnatdoc     with `--gnatdoc`, GNATdoc reproduces the committed pages
site        pinned (schema 2), enhanced and verified, twice with equal bytes, in
            each applicable language mode with the same destinations; the
            default (RM 2022) mode, which reserves `parallel`, must reject
inventory   GNAT's public declarations of each specification against GNATdoc's
            entity list and the published source view, search index and pages
links       GNAT confirms every published body link
tampering   published output changed after publication: verification rejects
cases       `cases.json`: changed sources, decided by GNAT and the enhancer,
            and changed pages (synthetic, not GNATdoc output)
browser     with `--browser`, every link and search in Chromium, with and
            without JavaScript, and the Back to API journeys

Nothing outside the new workspace is written. Writes `qualification.json`.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import html
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.pipeline import enhance, verify

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/character-literal-fixtures'
SOURCES = FIXTURES / 'site/source/src'
# GNAT's classified public declarations of the site (see `compiler_inventory`).
INVENTORY = FIXTURES / 'gnat-inventory.json'
GNATDOC_VERSION = 'GNATdoc 26.0.0 (20260415)'
GNATDOC_SHA256 = 'd256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5'
PROJECT = ('project Character_Literal_Fixture is\n   for Source_Dirs use ("src");\n'
           '   for Object_Dir use "obj";\nend Character_Literal_Fixture;\n')
# Each site: its units, the GNAT switches that accept all of them, and the
# language modes it is published in. The default mode must reject both.
SITES = {
    'site': {'units': None, 'switches': ('-gnat2022', '-gnat2012'), 'modes': ('gnat2022', 'gnat2012')},
    'ada2005': {'units': ('character_defaults', 'parallel_literals', 'some_literals'),
                'switches': ('-gnat2005', '-gnat2012', '-gnat2022'), 'modes': ('gnat2005', 'gnat2012', 'gnat2022')},
}
DEFAULT_REJECTION = 'a reserved word in this language mode'
# 52U14*Mark 52>20 2|80b14 ...: line, kind, column, level, name, rest.
ENTITY = re.compile(r'(\d+)(\S)(\d+)([* ])([^\s{<(\[=]+)(.*)')
REFERENCE = re.compile(r'(?:(\d+)\|)?(\d+)([^\d\s|])(\d+)')
# GNAT cross-reference entity letters (lib-xref.ads).
TYPES = set('ABCDEFHIMOPRST') | {'h'}
OBJECTS = set('abcdefimoprst')
CALLABLES = {'U': 'procedure', 'V': 'function', 'x': 'procedure', 'y': 'function'}
OTHERS = {'X': 'exception', 'u': 'generic subprogram', 'v': 'generic subprogram', 'n': 'enumeration literal',
          'K': 'package', 'k': 'generic package', 'N': 'named number'}
# Supported GNATdoc 26 entity categories; constants and the rest are not searched.
SUPPORTED = {'Simple Types', 'Array Types', 'Record Types', 'Interface Types', 'Tagged Types', 'Access Types',
             'Subtypes', 'Subprograms'}
# Body omissions that say why a body that GNAT has is not linked.
UNSUPPORTED_BODY = {'unsupported-or-unresolved-profile', 'unsupported-or-nonconformant-body-profile'}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}


def script(name: str):
    sys.path.insert(0, str(ROOT / 'scripts'))
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PIN = script('pin_source_view')
LINKS = script('check_body_links_with_gnat')


def configuration(packages: list[str], mode: str | None) -> str:
    return ('schema_version = 1\nproject = "Character literal fixture"\n[gnatdoc]\nversion = "26.0.0"\n[sources]\n'
            f'directories = ["src"]\npackages = {json.dumps(packages)}\ncomment_style = "leading"\n'
            + (f'language_mode = "{mode}"\n' if mode else '') +
            '[navigation]\nmode = "packages"\n[search]\nschema_version = 1\nmode = "documentation"\n'
            '[presentation]\ntheme = true\nsyntax_highlighting = true\ntype_links = true\n')


def destinations(site: Path) -> list[list]:
    view = json.loads((site / 'api/presentation.json').read_text(encoding='utf-8'))['source_view']
    return [[e['kind'], e['name'], e['line'], e['anchor'], e.get('body_line'), e.get('body_omission')]
            for unit in view['files'] for e in unit['declarations']]


def publish(source: Path, pristine: Path, mode: str | None, work: Path) -> dict:
    """Pin, enhance and verify one site with schema-2 source browsing."""
    root = work / 'root'
    shutil.copytree(source, root / 'src')
    site = work / 'site'
    shutil.copytree(pristine, site)
    packages = sorted(html.unescape(re.findall(r'<h1>([^<]+)</h1>', p.read_text(encoding='utf-8'))[0])
                      for p in (pristine / 'api').glob('*.html') if p.name != 'index.html')
    text = configuration(packages, mode)
    (root / 'plain.toml').write_text(text, encoding='utf-8')
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            PIN.pin(root, 'plain.toml', site, root / 'native-bodies.json', 2)
        (root / 'enhance.toml').write_text(
            text + '[source_view]\nschema_version = 2\nmode = "public-specifications-and-bodies"\n'
            'native_manifest = "native-bodies.json"\n'
            f'native_manifest_sha256 = "{sha((root / "native-bodies.json").read_bytes())}"\n', encoding='utf-8')
        config = load(root, 'enhance.toml')
        enhance(config, site)
        verify(config, site)
    except EnhancementError as error:
        return {'outcome': 'reject', 'reason': str(error)}
    first = tree(site)
    enhance(config, site)
    return {'outcome': 'accept', 'idempotent': first == tree(site),
            'output_sha256': sha(json.dumps(first, sort_keys=True).encode()), 'destinations': destinations(site)}


def xref(ali: str) -> list[dict]:
    """Every entity of one ALI file with its references."""
    files = [line.split('\t')[0][2:].split(' ')[0] for line in ali.splitlines() if line.startswith('D ')]
    result, current = [], None
    for line in re.sub(r'\n\. ', ' ', ali).splitlines():
        if line.startswith('X '):
            current = line.split(' ')[2]
            continue
        match = ENTITY.match(line) if current else None
        if not match:
            continue
        rest = match[6]
        renaming = rest.startswith('=')
        instance = re.match(r'(?:\{[^}]*\}|<[^>\s]*>|\([^)]*\))*\[', rest) is not None
        rest = re.sub(r'\{[^}]*\}|\[[^\]]*\]|\([^)]*\)|<[^>\s]*>|=\d+:\d+', ' ', rest)
        where, refs = current, []
        for token in rest.split():
            ref = REFERENCE.fullmatch(token)
            if ref:
                if ref[1]:
                    where = files[int(ref[1]) - 1]
                refs.append((where, int(ref[2]), ref[3], int(ref[4])))
        result.append({'file': current, 'line': int(match[1]), 'kind': match[2], 'column': int(match[3]),
                       'public': match[4] == '*', 'name': match[5], 'renaming': renaming, 'instance': instance,
                       'refs': refs})
    return result


def compiler_inventory(source: Path, alis: dict[str, str]) -> dict[str, list[dict]]:
    """GNAT's public declarations of each specification, classified.

    Library-level visible entities (marked `*`) of the unit's own ALI file,
    without record components (inside a record type's declaration, which GNAT
    ends with an `e` reference) and parameters (never marked). The keyword
    before the defining name is read at GNAT's location.
    """
    result = {}
    for ali, text in sorted(alis.items()):
        spec = Path(ali).stem + '.ads'
        if not (source / spec).is_file():
            continue
        lines = (source / spec).read_text(encoding='utf-8').splitlines()
        package = re.search(r'(?im)^package\s+([\w.]+)', '\n'.join(lines))[1]
        entities = [e for e in xref(text) if e['file'] == spec and e['public']]
        # A private type (completed: `c`) has its components in the private part.
        records = [(e['line'], next((r[1] for r in e['refs'] if r[0] == spec and r[2] == 'e'), e['line']))
                   for e in entities if e['kind'] == 'R' and not any(r[2] == 'c' for r in e['refs'])]
        rows = []
        for e in entities:
            if e['name'] == package.rpartition('.')[2] and e['kind'] == 'K':
                continue
            if any(first < e['line'] <= last for first, last in records):
                continue  # A record component.
            before = lines[e['line'] - 1][:e['column'] - 1]
            after = lines[e['line'] - 1][e['column'] - 1 + len(e['name']):]
            keyword = (re.findall(r'[A-Za-z_]+', before) or [''])[-1].lower()
            body = [(f, line) for f, line, kind, _ in e['refs'] if kind == 'b' and f.endswith('.adb')]
            row = {'name': e['name'], 'line': e['line'], 'column': e['column'], 'letter': e['kind'],
                   'body': list(body[0]) if len(body) == 1 else None}
            if e['name'].startswith('"'):
                row |= {'category': 'operator', 'expected': False}
            elif e['kind'] in CALLABLES and e['instance']:
                row |= {'category': 'generic instance', 'expected': False}
            elif e['kind'] in CALLABLES:
                row |= {'category': 'renaming' if e['renaming'] else
                        'abstract' if e['kind'] in 'xy' else 'subprogram',
                        'expected': True, 'kind': CALLABLES[e['kind']], 'keyword': keyword}
            elif e['kind'] in TYPES:
                row |= {'category': keyword, 'expected': True, 'kind': keyword, 'keyword': keyword}
            elif e['kind'] in OBJECTS:
                constant = re.match(r'\s*:\s*constant\b', after, re.I) is not None
                row |= {'category': 'constant' if constant else 'variable', 'expected': constant, 'kind': 'constant'}
            else:
                row |= {'category': OTHERS.get(e['kind'], 'unknown ' + e['kind']), 'expected': False}
            rows.append(row)
        result[package] = sorted(rows, key=lambda r: (r['line'], r['column']))
    return result


def native_inventory(pristine: Path) -> dict[str, dict]:
    """GNATdoc's own entity list of each package page: category -> names."""
    result = {}
    for page in sorted((pristine / 'api').glob('*.html')):
        text = page.read_text(encoding='utf-8')
        heading = re.search(r'<h1>([^<]+)</h1>', text)
        if not heading:
            continue
        region = text[text.index('<h2>Entities</h2>'):text.index('<h2>Description</h2>')]
        categories = {}
        for block in re.finditer(r'<h3>([^<]+)</h3><ul>(.*?)</ul>', region):
            categories[html.unescape(block[1])] = [html.unescape(n) for n in re.findall(r'<a [^>]*>([^<]+)</a>',
                                                                                         block[2])]
        result[html.unescape(heading[1])] = {'page': page.name, 'categories': categories}
    return result


def bodies(source: Path, alis: dict[str, str]) -> dict[tuple[str, int], tuple[str, int]]:
    """(specification, line) -> GNAT's body (file, line), for every entity with one body."""
    result = {}
    for text in alis.values():
        for e in xref(text):
            found = [(f, line) for f, line, kind, _ in e['refs'] if kind == 'b' and f.endswith('.adb')]
            if e['file'].endswith('.ads') and len(found) == 1 and (source / found[0][0]).is_file():
                result[e['file'], e['line']] = found[0]
    return result


def committed(packages) -> dict[str, list[dict]]:
    """The recorded GNAT inventory of the named packages."""
    data = json.loads(INVENTORY.read_text(encoding='utf-8'))
    return {name: data[name] for name in packages if name in data}


def coverage(base: Path, source: Path, compiler: dict[str, list[dict]], pristine: Path) -> dict:
    """Every public declaration GNAT reports: published, or omitted for a stated reason."""
    site = base / 'site/api'
    view = json.loads((site / 'presentation.json').read_text(encoding='utf-8'))['source_view']
    search = json.loads((site / 'gnatdoc-search-index.json').read_text(encoding='utf-8'))['records']
    native = native_inventory(pristine)
    compiler = json.loads(json.dumps(compiler))
    units = {Path(u['source']).name: u for u in view['files']}
    body_pages = {Path(b['source']).name: b['page'] for b in view['bodies']}
    anchors = Counter(e['anchor'] for u in view['files'] for e in u['declarations'])
    packages, problems = {}, []
    for package, rows in sorted(compiler.items()):
        spec = next(n for n, u in units.items() if u['package'] == package)
        unit = units[spec]
        page = native[package]['page']
        text = (site / page).read_text(encoding='utf-8')
        published = {(e['name'].rpartition('.')[2].lower(), e['line']): e for e in unit['declarations']
                     if e['name'] != package}
        counts = Counter()
        # GNAT against GNATdoc: the same names, kind by kind.
        listed = Counter(n.lower() for c, names in native[package]['categories'].items() if c in SUPPORTED
                         for n in names if not n.startswith('"'))
        generic = Counter(r['name'].lower() for r in rows if r['category'] in ('generic subprogram',))
        expected_names = Counter(r['name'].lower() for r in rows if r['expected'] and r['kind'] != 'constant')
        native_agrees = listed - generic == expected_names
        if not native_agrees:
            problems.append(f'{package}: GNAT {sorted(expected_names.elements())}, GNATdoc '
                            f'{sorted((listed - generic).elements())}')
        constants = native[package]['categories'].get('Constants', [])
        for row in rows:
            key = (row['name'].lower(), row['line'])
            entry = published.pop(key, None)
            where = f"{package}.{row['name']} line {row['line']}"
            counts['public'] += 1
            if not row['expected']:
                counts['not inventoried: ' + row['category']] += 1
                if entry is not None:
                    problems.append(f'{where}: a {row["category"]} is published')
                continue
            counts['expected'] += 1
            if entry is None:
                if row['category'] == 'constant' and row['name'] in constants and not flat(source / spec):
                    # Constants are published only in flat packages (docs/source-browsing.md).
                    counts['explicit omission: constant outside a flat package'] += 1
                    row['omission'] = 'constant outside a flat package'
                else:
                    counts['unexpected omission'] += 1
                    problems.append(f'{where}: not published')
                continue
            counts['published'] += 1
            checks = {'kind': entry['kind'] == row['kind'],
                      'own anchor': bool(re.fullmatch(r'[a-f0-9]{64}', entry['anchor'] or '')) and
                                    anchors[entry['anchor']] == 1 and
                                    re.search(rf'<h4 id={entry["anchor"]}>([^<]+)</h4>', text) is not None and
                                    re.search(rf'<h4 id={entry["anchor"]}>([^<]+)</h4>', text)[1].lower() ==
                                    row['name'].lower()}
            at = text.find(f'<h4 id={entry["anchor"]}>')
            section = text[at:text.find('</pre>', at)] if at >= 0 else ''
            views = re.findall(r'<a class="view-source" target="_top" href="([^"]+)">([^<]+)</a>', section)
            specification = (unit['page'].removeprefix('api/') + f'#L{row["line"]}', 'View specification')
            checks['specification link'] = views[:1] == [specification]
            counts['specification links'] += checks['specification link']
            records = [r for r in search if r['href'] == f'{page}#{entry["anchor"]}']
            if row['kind'] == 'constant':
                # Constants are not indexed (docs/documentation-search.md).
                checks['not searched'] = not records
            else:
                checks['one search entry'] = len(records) == 1 and records[0]['name'] == f'{package}.{row["name"]}'
                counts['search entries'] += checks['one search entry']
            if row['kind'] in ('function', 'procedure'):
                omission = entry.get('body_omission')
                checks['GNAT keyword'] = row['keyword'] in ('procedure', 'function') and row['keyword'] == row['kind']
                checks['body link or omission reason'] = ('body_line' in entry) != bool(omission)
                counts['unresolved'] += not checks['body link or omission reason']
                if 'body_line' in entry:
                    body = (body_pages[Path(row['body'][0]).name].removeprefix('api/') + f'#L{entry["body_line"]}',
                            'View body') if row['body'] else None
                    checks['body link is GNAT\'s body'] = (row['body'] is not None and
                                                          entry['body_line'] == row['body'][1] and
                                                          views[1:] == [body])
                    counts['body links'] += checks['body link is GNAT\'s body']
                elif row['body'] is None:
                    want = {'renaming': {'specification-renaming'}, 'abstract': {'specification-abstract'}}.get(
                        row['category'], {'specification-null', 'specification-expression'})
                    checks['omission names the missing body'] = omission in want and views[1:] == []
                    counts['explicit omission: ' + str(omission)] += 1
                else:
                    checks['omission of an existing body is explicit'] = omission in UNSUPPORTED_BODY and views[1:] == []
                    counts['explicit omission: ' + str(omission)] += 1
            elif row['kind'] != 'constant':
                checks['no body link'] = views[1:] == [] and 'body_line' not in entry
            row['published'] = {k: entry.get(k) for k in ('anchor', 'line', 'body_line', 'body_omission')}
            row['checks'] = checks
            problems += [f'{where}: {name}' for name, ok in checks.items() if not ok]
        problems += [f'{package}.{name} line {line}: published, not a GNAT public declaration'
                     for name, line in published]
        packages[package] = {'counts': dict(sorted(counts.items())), 'native_agrees': native_agrees,
                             'declarations': rows}
    totals = Counter()
    for item in packages.values():
        totals.update(item['counts'])
    return {'packages': packages, 'totals': dict(sorted(totals.items())), 'problems': problems,
            'result': 'pass' if packages and not problems and totals['published'] else 'fail'}


def flat(spec: Path) -> bool:
    """Whether the public part declares only flat declarations (no nested or generic scope)."""
    text = re.sub(r'--[^\n]*', '', spec.read_text(encoding='utf-8'))
    public = re.split(r'(?im)^\s*private\b', text, maxsplit=1)[0]
    return re.search(r'(?i)\b(generic|task|protected|begin|declare)\b|\bpackage\b(?![\s\S]*\bpackage\b)',
                     public[re.search(r'(?im)^package\s', public).end():]) is None


def tampering(base: Path) -> dict:
    """Published output changed after publication: verification must reject each change."""
    site = base / 'site'
    config = load(base / 'root', 'enhance.toml')
    view = json.loads((site / 'api/presentation.json').read_text(encoding='utf-8'))
    unit = next(u for u in view['source_view']['files'] if u['package'] == 'Qualified_Literals')
    entry = next((e for e in unit['declarations'] if e['name'] == 'Qualified_Literals.Put_Open'), None)
    later = next((e for e in unit['declarations'] if e['name'] == 'Qualified_Literals.Last'), None)
    if entry is None or later is None or 'body_line' not in later:
        return {'changes': {}, 'result': 'fail', 'reason': 'Put_Open or the body link of Last is not published'}
    page = next(p for p in (site / 'api').glob('*.html') if '<h1>Qualified_Literals</h1>' in p.read_text())
    spec_link = f'href="{unit["page"].removeprefix("api/")}#L{entry["line"]}">View specification</a>'
    body_link = f'#L{later["body_line"]}">View body</a>'

    def search_without(text):
        data = json.loads(text)
        data['records'] = [r for r in data['records'] if r['name'] != entry['name']]
        return json.dumps(data, separators=(',', ':'))

    def view_without(text):
        data = json.loads(text)
        for item in data['source_view']['files']:
            item['declarations'] = [d for d in item['declarations'] if d['name'] != later['name']]
        return json.dumps(data, sort_keys=True)

    changes = {
        'search entry removed': ('api/gnatdoc-search-index.json', search_without),
        'specification link removed': (page.relative_to(site).as_posix(),
                                       lambda t: re.sub(r'<a class="view-source" target="_top" ' + re.escape(spec_link),
                                                        '', t, count=1)),
        'specification line changed': (page.relative_to(site).as_posix(),
                                       lambda t: t.replace(spec_link, spec_link.replace(
                                           f'#L{entry["line"]}"', f'#L{entry["line"] + 1}"'), 1)),
        'body line changed': (page.relative_to(site).as_posix(),
                              lambda t: t.replace(body_link, f'#L{later["body_line"] + 1}">View body</a>', 1)),
        'declaration removed from the source view': ('api/presentation.json', view_without),
    }
    results = {}
    for label, (name, change) in changes.items():
        path = site / name
        before = path.read_text(encoding='utf-8')
        after = change(before)
        try:
            if after == before:
                results[label] = {'outcome': 'not applied', 'result': 'fail'}
                continue
            path.write_text(after, encoding='utf-8')
            verify(config, site)
            results[label] = {'outcome': 'accept', 'result': 'fail'}
        except EnhancementError as error:
            results[label] = {'outcome': 'reject', 'reason': str(error)[:300], 'result': 'pass'}
        finally:
            path.write_text(before, encoding='utf-8')
    verify(config, site)
    return {'changes': results, 'result': 'pass' if all(r['result'] == 'pass' for r in results.values()) else 'fail'}


class Qualifier:
    def __init__(self, gcc: str, gnatdoc: str | None, work: Path):
        self.gcc, self.gnatdoc, self.work = gcc, gnatdoc, work

    def compile(self, source: Path, name: str, switch: str = '-gnat2022', gcc: str | None = None) -> dict:
        """Each unit with `-gnatc`. Returns the ALI files (bodies last: theirs cover the specification)."""
        folder = self.work / 'gnat' / name
        folder.mkdir(parents=True)
        units = {}
        for path in sorted(source.iterdir(), key=lambda p: (p.suffix == '.adb', p.name)):
            run = subprocess.run([gcc or self.gcc, '-c', '-gnatc', switch, '-I' + str(source), str(path)],
                                 cwd=folder, capture_output=True, text=True, timeout=600)
            units[path.name] = {'rc': run.returncode, 'errors': [line.replace(str(source) + '/', '') for line in
                                                         run.stderr.splitlines() if 'error:' in line]}
        alis = {ali.name: ali.read_text(encoding='utf-8') for ali in sorted(folder.glob('*.ali'))}
        return {'outcome': 'reject' if any(u['rc'] for u in units.values()) else 'accept', 'units': len(units),
                'exit_status': {n: u['rc'] for n, u in units.items()},
                'errors': {n: u['errors'] for n, u in units.items() if u['rc']}, 'alis': alis}

    def render(self, source: Path, name: str) -> Path:
        folder = self.work / 'gnatdoc' / name
        shutil.copytree(source, folder / 'src')
        (folder / 'obj').mkdir()
        (folder / 'character_literal_fixture.gpr').write_text(PROJECT, encoding='utf-8')
        run = subprocess.run([self.gnatdoc, '-P', 'character_literal_fixture.gpr', '--backend', 'html', '--generate',
                              'public', '--style', 'leading', '-O', str(folder / 'site/api')], cwd=folder,
                             capture_output=True, text=True, timeout=600)
        if run.returncode:
            raise SystemExit(f'GNATdoc failed for {name}: {run.stderr[-400:]}')
        return folder / 'site'

    def site(self, name: str, browser: bool) -> dict:
        setting = SITES[name]
        source = units(setting['units'], self.work / 'sources' / name)
        pristine = FIXTURES / name / 'pristine'
        entry = {'units': sorted(p.name for p in source.iterdir())}
        alis = None
        entry['gnat'] = {}
        for switch in setting['switches']:
            result = self.compile(source, f'{name}{switch}', switch)
            alis = alis or result['alis']
            entry['gnat'][switch] = {k: v for k, v in result.items() if k != 'alis'}
        if self.gnatdoc:
            entry['gnatdoc_reproduces_committed_pages'] = tree(self.render(source, name)) == tree(pristine)
        published = {mode: publish(source, pristine, mode, self.work / 'enhancer' / f'{name}-{mode}')
                     for mode in setting['modes']}
        first_mode = setting['modes'][0]
        first = published[first_mode]
        second = publish(source, pristine, first_mode, self.work / 'enhancer' / f'{name}-{first_mode}-second')
        default = publish(source, pristine, None, self.work / 'enhancer' / f'{name}-default')
        entry['publication'] = {mode: {k: v for k, v in r.items() if k != 'destinations'} for mode, r in published.items()}
        entry['second_copy_equal'] = first == second
        entry['modes_same_destinations'] = all(r.get('destinations') == first.get('destinations') and
                                               r['outcome'] == 'accept' for r in published.values())
        entry['default_mode'] = default if default['outcome'] == 'reject' else {'outcome': 'accept'}
        entry['default_mode_rejects'] = (default['outcome'] == 'reject' and DEFAULT_REJECTION in default['reason'])
        if first['outcome'] != 'accept':
            return entry | {'result': 'fail'}
        base = self.work / 'enhancer' / f'{name}-{first_mode}'
        inventory = compiler_inventory(source, alis)
        entry['committed_inventory_is_gnat'] = inventory == committed(inventory) and len(inventory) == len(
            list((pristine / 'api').glob('*.html'))) - 1
        entry['coverage'] = coverage(base, source, inventory, pristine)
        entry['gnat_links'] = LINKS.check(base / 'site', base / 'root', [str(base / 'root/src')], first_mode,
                                          self.work / 'links' / name, self.gcc)
        if name == 'site':
            entry['tampering'] = tampering(base)
        if browser:
            navigation = script('check_source_navigation_browser')
            entry['browser'] = navigation.run(base / 'root', base / 'site')
            entry['browser']['failures'] = entry['browser']['failures'][:20]
            returns = script('qualify_source_return')
            pin = 'native-bodies.json'
            expected = returns.authority(base / 'root', pristine, pin, sha((base / 'root' / pin).read_bytes()))
            entry['return_browser'] = returns.browser(base / 'site', expected, self.work / 'browser' / f'{name}.json')
            entry['return_coverage'] = returns.coverage(base / 'site', base / 'root', expected)
        ok = (all(g['outcome'] == 'accept' for g in entry['gnat'].values()) and first['idempotent'] and
              entry['second_copy_equal'] and entry['modes_same_destinations'] and entry['default_mode_rejects'] and
              entry['committed_inventory_is_gnat'] and
              entry['coverage']['result'] == 'pass' and entry['gnat_links']['result'] == 'pass' and
              entry['gnat_links']['linked'] > 0 and entry.get('tampering', {'result': 'pass'})['result'] == 'pass' and
              (not browser or (entry['browser']['status'] == 'pass' and not entry['return_browser']['failures'] and
                               entry['return_coverage']['missing_backlinks'] == 0 and
                               entry['return_coverage']['invalid_backlinks'] == 0)) and
              entry.get('gnatdoc_reproduces_committed_pages', True))
        return entry | {'result': 'pass' if ok else 'fail'}

    def case(self, case: dict) -> dict:
        source = case_source(case, self.work / 'sources' / ('case-' + case['id']))
        entry = {'note': case['note'], 'synthetic': bool(case.get('pages'))}
        gnat = self.compile(source, 'case-' + case['id'])
        alis = gnat.pop('alis')
        entry['gnat'] = gnat
        pristine = case_pages(case, self.work / 'derived' / case['id'])
        pages = True
        if self.gnatdoc and not case.get('pages'):
            # GNATdoc renders all of these, whether or not GNAT accepts them.
            committed, pristine = pristine, self.render(source, 'case-' + case['id'])
            entry['committed_pages_equal_gnatdoc'] = pages = tree(committed) == tree(pristine)
        result = publish(source, pristine, case.get('mode', 'gnat2022'), self.work / 'enhancer' / ('case-' + case['id']))
        entry['enhancer'] = {k: v for k, v in result.items() if k != 'destinations'}
        ok = gnat['outcome'] == case['gnat'] and pages and (
            result['outcome'] == 'reject' and case['enhancer'] == 'reject' and case['reason'] in result['reason'] or
            result['outcome'] == 'accept' and case['enhancer'] == 'accept')
        if ok and result['outcome'] == 'accept' and gnat['outcome'] == 'accept':
            # An accepted change is held to the same coverage as the site.
            entry['coverage'] = coverage(self.work / 'enhancer' / ('case-' + case['id']), source,
                                         compiler_inventory(source, alis), pristine)
            ok = entry['coverage']['result'] == 'pass'
        entry['result'] = 'pass' if ok else 'fail'
        return entry


def units(names: tuple[str, ...] | None, folder: Path) -> Path:
    """The site's sources, or only the named units."""
    folder.mkdir(parents=True)
    for path in sorted(SOURCES.iterdir()):
        if names is None or path.stem in names:
            shutil.copy2(path, folder / path.name)
    return folder


def case_source(case: dict, folder: Path) -> Path:
    """The site's sources with the recorded changes."""
    folder.mkdir(parents=True)
    for path in sorted(SOURCES.iterdir()):
        text = path.read_text(encoding='utf-8')
        for edit in case.get('edits', ()):
            if edit['file'] == path.name:
                if text.count(edit['old']) != 1:
                    raise SystemExit(f"{case['id']}: edit is not unique in {path.name}")
                text = text.replace(edit['old'], edit['new'])
        (folder / path.name).write_text(text, encoding='utf-8')
    return folder


def case_pages(case: dict, folder: Path) -> Path:
    """The site's pages for one case.

    A changed source has the pages that GNATdoc renders for it, where they
    differ, committed under `cases/<id>`. Recorded page edits are synthetic:
    they are not GNATdoc output.
    """
    shutil.copytree(FIXTURES / 'site/pristine', folder)
    extra = FIXTURES / 'cases' / case['id']
    if extra.is_dir():
        shutil.copytree(extra, folder, dirs_exist_ok=True)
    for page in sorted((folder / 'api').glob('*.html')):
        text = page.read_text(encoding='utf-8')
        for edit in case.get('pages', ()):
            if f'<h1>{edit["package"]}</h1>' in text:
                if text.count(edit['old']) != 1:
                    raise SystemExit(f"{case['id']}: page edit is not unique")
                text = text.replace(edit['old'], edit['new'])
        page.write_text(text, encoding='utf-8')
    return folder


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--gcc', default='gcc')
    parser.add_argument('--also-gcc', action='append', default=[], help='another GNAT that must compile the sites')
    parser.add_argument('--gnatdoc', help='the pinned GNATdoc 26.0.0 release binary')
    parser.add_argument('--browser', action='store_true', help='also follow every link in Chromium')
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    if args.workspace.exists():
        parser.error('workspace must be new')
    work = args.workspace.resolve()
    work.mkdir(parents=True)
    if args.gnatdoc:
        probe = subprocess.run([args.gnatdoc, '--version'], capture_output=True, text=True)
        version = (probe.stdout + probe.stderr).strip()
        if version != GNATDOC_VERSION or sha(Path(args.gnatdoc).read_bytes()) != GNATDOC_SHA256:
            parser.error(f'not the pinned GNATdoc release binary: {version}')
    qualifier = Qualifier(args.gcc, args.gnatdoc, work)
    compilers = {}
    for gcc in [args.gcc, *args.also_gcc]:
        version = subprocess.run([gcc, '--version'], capture_output=True, text=True).stdout.splitlines()[0]
        result = {}
        for name, setting in SITES.items():
            source = units(setting['units'], work / 'sources' / f'compiler-{len(compilers)}-{name}')
            for switch in setting['switches']:
                run = qualifier.compile(source, f'compiler-{len(compilers)}-{name}{switch}', switch, gcc)
                inventory = compiler_inventory(source, run.pop('alis'))
                result[f'{name} {switch}'] = {'outcome': run['outcome'], 'exit_status': run['exit_status'],
                                              'errors': run['errors'],
                                              'committed_inventory': inventory == committed(inventory),
                                              'inventory': {p: [(r['name'], r['line'], r['category'])
                                                                for r in rows] for p, rows in inventory.items()}}
        compilers[version] = result
    report = {'gnatdoc': args.gnatdoc and GNATDOC_VERSION, 'fixture_sha256': tree(FIXTURES),
              'commands': {'compile': 'gcc -c -gnatc <switch> -I<src> <unit> (each unit; bodies last)',
                           'render': 'gnatdoc -P character_literal_fixture.gpr --backend html --generate public '
                                     '--style leading -O site/api'},
              'compilers': {v: {k: {f: r[f] for f in ('outcome', 'exit_status', 'errors', 'committed_inventory')}
                                for k, r in runs.items()}
                            for v, runs in compilers.items()}}
    inventories = [r['inventory'] for runs in compilers.values() for r in runs.values()]
    by_site = {}
    for runs in compilers.values():
        for key, r in runs.items():
            by_site.setdefault(key.split()[0], []).append(r['inventory'])
    report['compilers_agree'] = (all(all(i == group[0] for i in group) for group in by_site.values()) and
                                 all(r['committed_inventory'] for runs in compilers.values() for r in runs.values()))
    report['sites'] = {name: qualifier.site(name, args.browser) for name in SITES}
    report['cases'] = {}
    for case in json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8')):
        report['cases'][case['id']] = qualifier.case(case)
    ok = (all(r['outcome'] == 'accept' for runs in compilers.values() for r in runs.values()) and inventories and
          report['compilers_agree'] and all(s['result'] == 'pass' for s in report['sites'].values()) and
          all(c['result'] == 'pass' for c in report['cases'].values()))
    report['result'] = 'pass' if ok else 'fail'
    (work / 'qualification.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'result': report['result'],
                      'sites': {k: v['result'] for k, v in report['sites'].items()},
                      'coverage': {k: v.get('coverage', {}).get('totals') for k, v in report['sites'].items()},
                      'compilers': {v: {k: r['outcome'] for k, r in runs.items()} for v, runs in compilers.items()},
                      'compilers_agree': report['compilers_agree'],
                      'cases': {k: v['result'] for k, v in report['cases'].items()}}, indent=1))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
