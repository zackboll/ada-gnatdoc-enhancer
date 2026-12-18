#!/usr/bin/env python3
"""Compiler-backed qualification of subprogram renamings (GNATDOC-PUBLICATION-004).

GNATdoc 26.0.0 renders a subprogram renaming as its specification only. The
enhancer reconciles that rendering with the source; it never says which
subprogram another package's name denotes, and links nothing to it. GNAT
decides what the renaming denotes, independently of the enhancer. Parts:

gnat        every unit of `tests/renaming-fixtures/site` compiles with each
            compiler (`--also-gcc` adds more)
gnatdoc     with `--gnatdoc`, GNATdoc reproduces the committed pages
site        pinned (schema 2), enhanced and verified, twice with equal bytes,
            in the GNAT 2022 and the default language mode with the same links
links       GNAT confirms every published body link
targets     for every renaming in a specification, GNAT's cross-reference names
            the renamed declaration; it must be the one in `targets.json`, and
            the enhancer's own claim (only for this package's subprograms)
            must be GNAT's
navigation  each renaming keeps its own anchor, has only its specification
            link, no body or target link, its own search entry and its own
            highlighted source line; renamings-as-body get no body link
cases       `cases.json`: changed sources, decided by GNAT and the enhancer,
            and changed pages (synthetic, not GNATdoc output); where both
            accept a changed source, its renamings are checked as `targets`
browser     with `--browser`, every link and search in Chromium, with and
            without JavaScript (`check_source_navigation_browser.py`)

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
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/renaming-fixtures'
SITE = FIXTURES / 'site'
GNATDOC_VERSION = 'GNATdoc 26.0.0 (20260415)'
GNATDOC_SHA256 = 'd256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5'
PROJECT = ('project Renaming_Fixture is\n   for Source_Dirs use ("src");\n'
           '   for Object_Dir use "obj";\nend Renaming_Fixture;\n')
# 15V13*Own=15:56{10|19R12} 12|4r76 ...: line, kind, column, level, name, rest.
ENTITY = re.compile(r'(\d+)(\S)(\d+)[* ]([^\s{<(\[=]+)(.*)')
REFERENCE = re.compile(r'(?:(\d+)\|)?(\d+)([^\d\s|])(\d+)')
RENAMING = re.compile(r'\brenames\b', re.I)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}


def script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PIN = script('pin_source_view')
LINKS = script('check_body_links_with_gnat')


def configuration(packages: list[str], mode: str | None) -> str:
    return ('schema_version = 1\nproject = "Renaming fixture"\n[gnatdoc]\nversion = "26.0.0"\n[sources]\n'
            f'directories = ["src"]\npackages = {json.dumps(packages)}\ncomment_style = "leading"\n'
            + (f'language_mode = "{mode}"\n' if mode else '') +
            '[navigation]\nmode = "packages"\n[search]\nschema_version = 1\nmode = "documentation"\n'
            '[presentation]\ntheme = true\nsyntax_highlighting = true\ntype_links = true\n')


def destinations(site: Path) -> list[list]:
    view = json.loads((site / 'api/presentation.json').read_text(encoding='utf-8'))['source_view']
    return [[e['kind'], e['name'], e['line'], e.get('body_line'), e.get('body_omission')]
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
        # The engine's own record of each projection, from the native pages.
        profiles = snapshot(load(root, 'plain.toml'), pristine).profile_matches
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
            'output_sha256': sha(json.dumps(first, sort_keys=True).encode()), 'destinations': destinations(site),
            'profiles': [{k: p[k] for k in ('package', 'name', 'line', 'anchor', 'rule', 'omitted_source_tokens',
                                            'source_target')} for p in profiles]}


def xref(ali: str) -> list[dict]:
    """Every entity of one ALI file with its renamed reference and references."""
    files = [line.split('\t')[0][2:].split(' ')[0] for line in ali.splitlines() if line.startswith('D ')]
    result, current = [], None
    for line in re.sub(r'\n\. ', ' ', ali).splitlines():
        if line.startswith('X '):
            current = line.split(' ')[2]
            continue
        match = ENTITY.match(line) if current else None
        if not match:
            continue
        rest = match[5]
        renamed = re.match(r'=(\d+):(\d+)', rest)
        # Type, instance and overriding references are not references of the entity.
        rest = re.sub(r'\{[^}]*\}|\[[^\]]*\]|\([^)]*\)|<[^>\s]*>', ' ', rest[renamed.end() if renamed else 0:])
        where, refs = current, []
        for token in rest.split():
            ref = REFERENCE.fullmatch(token)
            if ref:
                if ref[1]:
                    where = files[int(ref[1]) - 1]
                refs.append((where, int(ref[2]), ref[3], int(ref[4])))
        result.append({'file': current, 'line': int(match[1]), 'kind': match[2], 'column': int(match[3]),
                       'name': match[4], 'renamed': (int(renamed[1]), int(renamed[2])) if renamed else None,
                       'refs': refs})
    return result


def renamed_entities(entities: list[dict]) -> dict[tuple[str, int, str], dict | None]:
    """(file, line, name) of each subprogram renaming -> the entity GNAT says it denotes."""
    result = {}
    for e in entities:
        if e['renamed'] is None or e['kind'] not in 'VU':
            continue
        at = (e['file'], *e['renamed'])
        found = [t for t in entities if any((f, line, col) == at for f, line, _, col in t['refs'])]
        result[e['file'], e['line'], e['name'].lower()] = found[0] if len(found) == 1 else None
    return result


def declaration(text: str, line: int) -> str:
    """The subprogram specification that starts on `line`, as one line."""
    code = re.sub(r'--[^\n]*', '', '\n'.join(text.splitlines()[line - 1:]))
    depth = 0
    for at, char in enumerate(code):
        depth += char == '('
        depth -= char == ')'
        if not depth and char == ';':
            code = code[:at]
            break
    flat = ' '.join(code.split())
    flat = re.split(r'\s+(?:with|is|renames)\s', ' ' + flat + ' ', maxsplit=1, flags=re.I)[0].strip()
    return re.sub(r'\(\s+', '(', re.sub(r'\s+\)', ')', flat))


class Qualifier:
    def __init__(self, gcc: str, gnatdoc: str | None, work: Path):
        self.gcc, self.gnatdoc, self.work = gcc, gnatdoc, work

    def compile(self, source: Path, name: str, gcc: str | None = None) -> dict:
        """Each unit with `-gnatc`. Returns the ALI files of the specifications."""
        folder = self.work / 'gnat' / name
        folder.mkdir(parents=True)
        units, alis = {}, {}
        # A body's ALI file covers its specification too, so bodies come last.
        for path in sorted(source.iterdir(), key=lambda p: (p.suffix == '.adb', p.name)):
            run = subprocess.run([gcc or self.gcc, '-c', '-gnatc', '-gnat2022', '-I' + str(source), str(path)],
                                 cwd=folder, capture_output=True, text=True, timeout=600)
            units[path.name] = {'rc': run.returncode, 'errors': [line.replace(str(source) + '/', '') for line in
                                                         run.stderr.splitlines() if 'error:' in line]}
        for ali in sorted(folder.glob('*.ali')):
            alis[ali.name] = ali.read_text(encoding='utf-8')
        return {'outcome': 'reject' if any(u['rc'] for u in units.values()) else 'accept', 'units': len(units),
                'exit_status': {n: u['rc'] for n, u in units.items()},
                'errors': {n: u['errors'] for n, u in units.items() if u['rc']}, 'alis': alis}

    def render(self, source: Path, name: str) -> Path:
        folder = self.work / 'gnatdoc' / name
        shutil.copytree(source, folder / 'src')
        (folder / 'obj').mkdir()
        (folder / 'renaming_fixture.gpr').write_text(PROJECT, encoding='utf-8')
        run = subprocess.run([self.gnatdoc, '-P', 'renaming_fixture.gpr', '--backend', 'html', '--generate', 'public',
                              '--style', 'leading', '-O', str(folder / 'site/api')], cwd=folder,
                             capture_output=True, text=True, timeout=600)
        if run.returncode:
            raise SystemExit(f'GNATdoc failed for {name}: {run.stderr[-400:]}')
        return folder / 'site'

    def runtime(self, name: str, gcc: str | None = None) -> Path:
        """A runtime unit of the compiler that wrote the cross-reference."""
        folder = subprocess.run([gcc or self.gcc, '-print-file-name=adainclude'], capture_output=True, text=True,
                                check=True).stdout.strip()
        return Path(folder) / name

    def targets(self, source: Path, alis: dict[str, str], profiles: list[dict], gcc: str | None = None,
                extra: dict | None = None) -> dict:
        """GNAT's renamed declaration of every renaming, against `targets.json` and the engine.

        `extra` adds the renamings of a case. One marked `limit` is a
        subprogram of the declaring package that its renamed name reaches
        another way (a package renaming): the engine claims nothing for it.
        """
        expected = json.loads((FIXTURES / 'targets.json').read_text(encoding='utf-8')) | (extra or {})
        claims = {(p['package'], p['line']): p for p in profiles if 'renaming' in p['rule']}
        found = {}
        for ali, text in alis.items():
            # Only the unit's own ALI file has every reference of its declarations.
            for (file, line, name), target in renamed_entities(xref(text)).items():
                if (source / file).is_file() and file.endswith('.ads') and Path(file).stem == Path(ali).stem:
                    found[file, line, name] = target
        rows, problems = {}, []
        for (file, line, name), target in sorted(found.items()):
            text = (source / file).read_text(encoding='utf-8')
            unit = re.search(r'(?im)^package\s+([\w.]+)', text)[1]
            key = f'{unit}.{declaration(text, line).split()[1]}'
            if target is None:
                problems.append(f'{key}: GNAT names no unique renamed entity')
                continue
            path = source / target['file']
            path = path if path.is_file() else self.runtime(target['file'], gcc)
            row = {'line': line, 'target_file': target['file'], 'target_line': target['line'],
                   'target': declaration(path.read_text(encoding='utf-8'), target['line']),
                   'runtime': not (source / target['file']).is_file()}
            # The engine's record keeps the line of the leading comment; match by the declaration's own line.
            claim = [p for (package, _), p in claims.items() if package == unit and p['name'].lower() ==
                     key.rpartition('.')[2].lower()]
            row['engine_rule'] = claim[0]['rule'] if len(claim) == 1 else None
            row['engine_claim'] = claim[0]['source_target'] if len(claim) == 1 else 'missing'
            want = expected.get(key)
            limit = bool(want and want.get('limit'))
            want = want and {k: v for k, v in want.items() if k != 'limit'}
            if want is None or {k: row[k] for k in want} != want:
                problems.append(f'{key}: expected {want}, GNAT {row}')
            if row['engine_claim'] == 'missing':
                problems.append(f'{key}: no projection of the engine')
            elif row['engine_claim'] is not None:
                # The engine claims only a subprogram of the declaring package: it must be GNAT's.
                local = re.search(r'(?im)^\s*(?:procedure|function)\s+' + re.escape(row['engine_claim'].rpartition('.')[2])
                                  + r'\b', text)
                same = (target['file'] == file and target['name'].lower() == row['engine_claim'].rpartition('.')[2] and
                        local is not None and text.count('\n', 0, local.start()) + 1 == target['line'])
                row['engine_claim_is_gnat_target'] = same
                if not same:
                    problems.append(f'{key}: engine claims {row["engine_claim"]}, GNAT {target["file"]}:{target["line"]}')
            elif target['file'] == file and row['engine_rule'] != 'subprogram-renaming-profile':
                if not limit:
                    problems.append(f'{key}: a subprogram of the same package without the same-package rule')
                row['limit'] = limit
            rows[key] = row
        missing = sorted(set(expected) - set(rows))
        return {'renamings': rows, 'missing': missing, 'problems': problems,
                'result': 'pass' if rows and not problems and not missing else 'fail'}

    def navigation(self, base: Path, source: Path, bodies: dict[str, str] | None) -> dict:
        """Own anchor, specification link only, own search entry and source line, no target link.

        `bodies` maps names to the text of GNAT's body of them; without it the
        renamings-as-body are not compared with the compiler.
        """
        site = base / 'site/api'
        view = json.loads((site / 'presentation.json').read_text(encoding='utf-8'))['source_view']
        search = json.loads((site / 'gnatdoc-search-index.json').read_text(encoding='utf-8'))['records']
        pages = {}
        for page in site.glob('*.html'):
            text = page.read_text(encoding='utf-8')
            heading = re.search(r'<h1>([^<]+)</h1>', text)
            if heading:
                pages[html.unescape(heading[1])] = (page.name, text)
        types = {m[1] for _, text in pages.values()
                 for m in re.finditer(r'<h4 id=([a-f0-9]{64})>[^<]*</h4>(?:<a [^>]*>[^<]*</a>)*'
                                      r'<pre class=ada-code-snippet><code>(?:<[^>]+>)*\s*(?:type|subtype)\b', text)}
        rows, problems = {}, []
        for unit in view['files']:
            text = (source / Path(unit['source']).name).read_text(encoding='utf-8')
            lines = text.splitlines()
            for entry in unit['declarations']:
                if entry['kind'] not in ('function', 'procedure'):
                    continue
                own = lines[entry['line'] - 1]
                full = re.sub(r'--[^\n]*', '', '\n'.join(lines[entry['line'] - 1:]))
                full = full[:full.index(';')]
                if not RENAMING.search(full) and entry.get('body_omission') != 'implementation-renaming':
                    continue
                name = entry['name']
                package = name.rpartition('.')[0]
                page, page_text = pages[package]
                at = page_text.index(f'<h4 id={entry["anchor"]}>')
                section = page_text[at:page_text.index('</pre>', at)]
                views = re.findall(r'<a class="view-source" target="_top" href="([^"]+)">([^<]+)</a>', section)
                code = section[section.index('<code>'):]
                links = re.findall(r'<a ([^>]*)>', code)
                records = [r for r in search if r['href'] == f'{page}#{entry["anchor"]}']
                source_page = (site / unit['page'].removeprefix('api/')).read_text(encoding='utf-8')
                line_html = re.search(rf'<span class="source-line" id="L{entry["line"]}">(.*?)(?=<span class="source-line" |</code>)',
                                      source_page, re.S)[1]
                row = {'line': entry['line'], 'anchor': entry['anchor'], 'body_omission': entry.get('body_omission'),
                       'views': views, 'snippet_links': len(links), 'search_records': len(records)}
                checks = {
                    'own heading': re.match(r'<h4 id=[a-f0-9]{64}>([^<]+)</h4>', section)[1].lower() ==
                                   name.rpartition('.')[2].lower(),
                    'specification link only': views == [(unit['page'].removeprefix('api/') + f'#L{entry["line"]}',
                                                           'View specification')],
                    'no body link': 'body_line' not in entry,
                    'snippet links only types': all('class="type-reference"' in a and
                                                    re.search(r'#([a-f0-9]{64})"', a)[1] in types for a in links),
                    'one search record': len(records) == 1 and records[0]['name'] == name,
                    'source line declares it': name.rpartition('.')[2].lower() in own.lower(),
                    'source line links nothing else': re.findall(r'<a [^>]*>', line_html) ==
                        [f'<a class="source-line-number" href="#L{entry["line"]}" aria-label="Line {entry["line"]}">'],
                    'keywords highlighted': all(f'<span class="ada-keyword">{w.lower()}</span>' in line_html.lower()
                                                for w in re.findall(r'(?i)\b(function|procedure|return|renames)\b',
                                                                    own))}
                if entry.get('body_omission') == 'implementation-renaming' and bodies is not None:
                    # GNAT's body of this declaration is a renaming-as-body, not linked.
                    where = bodies.get(name.rpartition('.')[2].lower())
                    checks['GNAT body is a renaming-as-body'] = where is not None and RENAMING.search(where) is not None
                row['checks'] = checks
                problems += [f'{name} line {entry["line"]}: {k}' for k, ok in checks.items() if not ok]
                rows[f'{name}@{entry["line"]}'] = row
        return {'declarations': rows, 'problems': problems,
                'result': 'pass' if rows and not problems else 'fail'}

    def site(self, browser: bool) -> dict:
        source, pristine = SITE / 'source/src', SITE / 'pristine'
        entry = {'gnat': self.compile(source, 'site')}
        alis = entry['gnat'].pop('alis')
        if self.gnatdoc:
            entry['gnatdoc_reproduces_committed_pages'] = tree(self.render(source, 'site')) == tree(pristine)
        first = publish(source, pristine, 'gnat2022', self.work / 'enhancer/site')
        second = publish(source, pristine, 'gnat2022', self.work / 'enhancer/site-second')
        default = publish(source, pristine, None, self.work / 'enhancer/site-default')
        entry['publication'] = {k: v for k, v in first.items() if k != 'profiles'}
        entry['second_copy_equal'] = first == second
        entry['default_mode_same_links'] = default.get('destinations') == first.get('destinations')
        if first['outcome'] != 'accept':
            return entry | {'result': 'fail'}
        base = self.work / 'enhancer/site'
        entry['gnat_links'] = LINKS.check(base / 'site', base / 'root', [str(base / 'root/src')], 'gnat2022',
                                          self.work / 'links/site', self.gcc)
        bodies = {}
        for text in alis.values():
            for e in xref(text):
                for file, line, kind, _ in e['refs']:
                    if kind == 'b' and file.endswith('.adb') and (source / file).is_file():
                        code = re.sub(r'--[^\n]*', '', '\n'.join(
                            (source / file).read_text(encoding='utf-8').splitlines()[line - 1:]))
                        bodies[e['name'].lower()] = code[:code.index(';')]
        entry['targets'] = self.targets(source, alis, first['profiles'])
        entry['navigation'] = self.navigation(base, source, bodies)
        if browser:
            navigation = script('check_source_navigation_browser')
            entry['browser'] = navigation.run(base / 'root', base / 'site')
        ok = (entry['gnat']['outcome'] == 'accept' and first['idempotent'] and entry['second_copy_equal'] and
              entry['default_mode_same_links'] and entry['gnat_links']['result'] == 'pass' and
              entry['gnat_links']['linked'] > 0 and entry['targets']['result'] == 'pass' and
              entry['navigation']['result'] == 'pass' and
              (not browser or entry['browser']['status'] == 'pass') and
              entry.get('gnatdoc_reproduces_committed_pages', True))
        return entry | {'result': 'pass' if ok else 'fail'}

    def case(self, case: dict) -> dict:
        source = case_source(case, self.work / 'sources' / case['id'])
        entry = {'note': case['note'], 'synthetic': bool(case.get('pages'))}
        gnat = self.compile(source, case['id'])
        alis = gnat.pop('alis')
        entry['gnat'] = gnat
        pristine = case_pages(case, self.work / 'derived' / case['id'])
        pages = True
        if self.gnatdoc and not case.get('pages'):
            # GNATdoc renders all of these, whether or not GNAT accepts them.
            committed, pristine = pristine, self.render(source, case['id'])
            entry['committed_pages_equal_gnatdoc'] = pages = tree(committed) == tree(pristine)
        result = publish(source, pristine, 'gnat2022', self.work / 'enhancer' / case['id'])
        entry['enhancer'] = {k: v for k, v in result.items() if k not in ('destinations', 'profiles')}
        if result['outcome'] == 'accept' and case.get('declaration'):
            package, _, name = case['declaration'].rpartition('.')
            entry['enhancer']['profile'] = [p for p in result['profiles']
                                            if p['package'] == package and p['name'] == name]
        ok = gnat['outcome'] == case['gnat'] and judged(case, result) and pages
        if gnat['outcome'] == 'accept' and result['outcome'] == 'accept' and not case.get('pages'):
            # Every claim of an accepted source is GNAT's target, as for the site.
            entry['targets'] = self.targets(source, alis, result['profiles'], extra=case.get('targets'))
            ok = ok and entry['targets']['result'] == 'pass'
        entry['result'] = 'pass' if ok else 'fail'
        return entry


def case_source(case: dict, folder: Path) -> Path:
    """The site's sources with the recorded changes and added units."""
    folder.mkdir(parents=True)
    for path in sorted((SITE / 'source/src').iterdir()):
        text = path.read_text(encoding='utf-8')
        for edit in case.get('edits', ()):
            if edit['file'] == path.name:
                if text.count(edit['old']) != 1:
                    raise SystemExit(f"{case['id']}: edit is not unique in {path.name}")
                text = text.replace(edit['old'], edit['new'])
        (folder / path.name).write_text(text, encoding='utf-8')
    for name, text in case.get('add', {}).items():
        (folder / name).write_text(text, encoding='utf-8')
    return folder


def case_pages(case: dict, folder: Path) -> Path:
    """The site's pages for one case.

    A changed source has the pages that GNATdoc renders for it differently,
    committed under `cases/<id>`. Recorded page edits are synthetic: they
    are not GNATdoc output.
    """
    shutil.copytree(SITE / 'pristine', folder)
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


def judged(case: dict, result: dict) -> bool:
    """Whether the engine's result is the recorded one, for the recorded reason."""
    if case['enhancer'] == 'reject':
        return result['outcome'] == 'reject' and case['reason'] in result['reason']
    if result['outcome'] != 'accept':
        return False
    if case.get('declaration'):
        package, _, name = case['declaration'].rpartition('.')
        found = [p for p in result['profiles'] if p['package'] == package and p['name'] == name]
        return len(found) == 1 and found[0]['rule'] == case['rule'] and found[0]['source_target'] == case.get('claim')
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--gcc', default='gcc')
    parser.add_argument('--also-gcc', action='append', default=[], help='another GNAT that must compile the site')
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
        result = qualifier.compile(SITE / 'source/src', 'compiler-' + str(len(compilers)), gcc)
        result['targets'] = qualifier.targets(SITE / 'source/src', result.pop('alis'), [], gcc)['renamings']
        compilers[version] = result
    report = {'gnatdoc': args.gnatdoc and GNATDOC_VERSION, 'fixture_sha256': tree(FIXTURES),
              'commands': {'compile': 'gcc -c -gnatc -gnat2022 -I<src> <unit> (each unit; bodies last)',
                           'render': 'gnatdoc -P renaming_fixture.gpr --backend html --generate public --style leading '
                                     '-O site/api'},
              'compilers': {v: {'outcome': r['outcome'], 'exit_status': r['exit_status'], 'errors': r['errors'],
                                'targets': {k: {f: t[f] for f in ('target_file', 'target')} for k, t in r['targets'].items()}}
                            for v, r in compilers.items()}}
    report['site'] = qualifier.site(args.browser)
    report['cases'] = {}
    for case in json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8')):
        report['cases'][case['id']] = qualifier.case(case)
    first = next(iter(compilers.values()))['targets']
    report['compilers_agree'] = all({k: (t['target_file'], t['target']) for k, t in r['targets'].items()} ==
                                    {k: (t['target_file'], t['target']) for k, t in first.items()}
                                    for r in compilers.values())
    ok = (all(r['outcome'] == 'accept' for r in compilers.values()) and report['compilers_agree'] and
          report['site']['result'] == 'pass' and all(c['result'] == 'pass' for c in report['cases'].values()))
    report['result'] = 'pass' if ok else 'fail'
    (work / 'qualification.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'result': report['result'], 'site': report['site']['result'],
                      'compilers': {v: r['outcome'] for v, r in compilers.items()},
                      'compilers_agree': report['compilers_agree'],
                      'cases': {k: v['result'] for k, v in report['cases'].items()}}, indent=1))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
