#!/usr/bin/env python3
"""Compiler-backed qualification of language-version-dependent names.

GNAT decides which words are names in a language mode and where each body is.
The pinned GNATdoc 26.0.0 release binary supplies the native pages. Parts:

words      every reserved word of the engine as a function name, in each GNAT
           mode, must match `tests/language-fixtures/words.json` and the
           engine's word lists (`--also-gcc` repeats this with more compilers)
positions  the version-dependent words, an ordinary name and a word reserved
           in every mode, in each naming position: what GNAT accepts the
           engine must accept, and the engine may accept nothing that GNAT
           rejects except in the positions listed as unchecked
uses       the same words after their declaration, mainly before a tick, where
           the lexer must know a name to tell a qualified expression from a
           character literal
sites      both fixture sites, in each mode that permits them: GNATdoc
           reproduces the committed pages, the site is pinned (schema 2),
           enhanced and verified twice with equal bytes, GNAT confirms every
           body link, and a copy with an ordinary name has the same links
reserved   the same sites where the word is reserved are rejected
cases      `cases.json`: version pragmas, real syntax and reserved names

Without `--gnatdoc` the committed and derived pages are used as they are and
the checks that need GNATdoc are left out; the report then says so.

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
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

from ada_gnatdoc_enhancer.body_inventory import parse_unit
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.language import MODES, RESERVED, check_names, reserved_words
from ada_gnatdoc_enhancer.pipeline import enhance, verify

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/language-fixtures'
GNATDOC_VERSION = 'GNATdoc 26.0.0 (20260415)'
GNATDOC_SHA256 = 'd256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5'
SITES = {'parallel': ('gnat2012', 'gnat2022'), 'some': ('gnat2005',)}
COMPILER_MODES = ('gnat83', 'gnat95', 'gnat2005', 'gnat2012', 'gnat2022')
PROJECT = ('project Language_Fixture is\n   for Source_Dirs use ("src");\n'
           '   for Object_Dir use "obj";\nend Language_Fixture;\n')
# One declaration per naming position. {} is the word. Each is a package body
# (or specification) whose only questionable name is that word.
POSITIONS = {
    'function': 'function {} return Integer is begin return 1; end {};',
    'procedure': 'procedure {} (X : Integer) is begin null; end {};',
    'formal': 'procedure P ({} : Integer) is begin null; end P;',
    'formal-list': 'procedure P (A, {} : Integer) is begin null; end P;',
    'type': 'type {} is range 0 .. 9;',
    'subtype': 'subtype {} is Integer;',
    'literal': 'type T is (A, {}, B);',
    'object': '{} : Integer := 1;',
    'object-list': 'A, {}, B : Integer := 1;',
    'constant': '{} : constant Integer := 1;',
    'exception': '{} : exception;',
    'component': 'type T is record {} : Integer; end record;',
    'discriminant': 'type T ({} : Boolean) is null record;',
    'package': 'package {} is X : Integer; end {};',
    'package-renaming': 'package {} renames Standard;',
    'function-renaming': 'function F (X : Integer) return Integer is begin return X; end F; '
                         'function {} (X : Integer) return Integer renames F;',
    'generic-type': 'generic type {} is private; package G is X : Integer; end G;',
    'generic-object': 'generic {} : Integer; package G is X : Integer; end G;',
    'loop-name': 'procedure P is begin {} : loop exit {}; end loop {}; end P;',
    'block-name': 'procedure P is begin {} : declare X : Integer; begin X := 1; end {}; end P;',
    'local-object': 'procedure P is {} : Integer := 1; begin {} := {} + 1; end P;',
    'label': 'procedure P is begin <<{}>> null; end P;',
    'loop-parameter': 'procedure P is begin for {} in 1 .. 2 loop null; end loop; end P;',
    'task': 'task {}; task body {} is begin null; end {};',
    'entry': 'task T is entry {}; end T; task body T is begin accept {}; end T;',
}
# The word after its declaration. A tick after a name is never the start of a
# character literal; after a reserved word it is. Most of these depend on it.
USES = {
    'qualified-letter': "type {} is ('A', 'B'); X : {} := {}'('A');",
    'qualified-open-parenthesis': "type {} is ('(', ')'); X : {} := {}'('(');",
    'qualified-close-parenthesis': "type {} is ('(', ')'); X : {} := {}'(')');",
    'qualified-semicolon': "type {} is (';', ','); X : {} := {}'(';');",
    'qualified-quotation-mark': "type {} is ('\"', 'A'); X : {} := {}'('\"'); S : String := \"A\";",
    'qualified-apostrophe': "type {} is (''', 'A'); X : {} := {}'(''');",
    'qualified-space': "type {} is (' ', 'A'); X : {} := {}'(' ');",
    'qualified-name': "type {} is (A, B); X : {} := {}'(A);",
    'qualified-aggregate': "type {} is array (1 .. 2) of Character; X : {} := {}'('A', 'B');",
    'qualified-string': "type {} is array (Positive range <>) of Character; X : {} (1 .. 2) := {}'(\"A'\");",
    'qualified-selected': "type {} is ('A', 'B'); X : {} := Probe.{}'('A');",
    'qualified-next-line': "type {} is ('A', 'B'); X : {} := {}\n   '('A');",
    'qualified-after-comment': "type {} is ('A', 'B'); X : {} := {} --  it's\n   '('A');",
    'qualified-choices': "type {} is ('A', 'B'); procedure P (X : {}) is begin case X is when {}'('A') | {}'('B') => null; "
                         'end case; end P;',
    'qualified-range': "type {} is ('A', 'B'); subtype S is {} range {}'('A') .. {}'('B');",
    'allocator': "type {} is ('A', 'B'); type Ref is access {}; X : Ref := new {}'('A');",
    'attribute': "type {} is ('A', 'B'); X : {} := {}'First; N : Integer := {}'Pos ({}'('B'));",
    'attribute-function': "type {} is ('A', 'B'); function F (X : {}) return {} is begin return {}'Succ (X); end F;",
    'conversion': "type {} is ('A', 'B'); type T is new {}; X : T := T ({}'('A'));",
    'default-value': "type {} is ('A', 'B'); procedure P (X : {} := {}'('A')) is begin null; end P;",
    'call': 'function {} (X : Character) return Character is begin return X; end {}; '
            "function F return Character is begin return {} ('A'); end F;",
}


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


def compile_unit(gcc: str, mode: str, folder: Path, file: str) -> dict:
    run = subprocess.run([gcc, '-c', '-gnatc', '-' + mode, file], cwd=folder, capture_output=True, text=True, timeout=300)
    errors = [line for line in run.stderr.splitlines() if 'error:' in line]
    return {'rc': run.returncode, 'errors': errors[:2]}


def words(gcc: str, work: Path) -> dict[str, list[str]]:
    """The engine's reserved words that GNAT accepts as a function name, by mode."""
    def probe(job):
        mode, word = job
        folder = work / mode / word
        folder.mkdir(parents=True)
        (folder / 'probe.ads').write_text(f'package Probe is\n   function {word} (X : Integer) return Integer;\nend Probe;\n')
        result = compile_unit(gcc, mode, folder, 'probe.ads')
        # A rejection must be about the word, or it is a fault of this tool.
        if result['rc'] and not any('probe.ads:2:' in line for line in result['errors']):
            raise SystemExit(f'compiler fault for {job}: {result}')
        return mode, word, result['rc'] == 0
    with ThreadPoolExecutor(16) as pool:
        results = list(pool.map(probe, product(COMPILER_MODES, sorted(RESERVED | {'ordinary'}))))
    if not all(ok for _, word, ok in results if word == 'ordinary'):
        raise SystemExit('the ordinary control name was rejected')
    return {mode: [w for m, w, ok in results if m == mode and ok and w != 'ordinary'] for mode in COMPILER_MODES}


def positions(gcc: str, work: Path, fragments: dict[str, str]) -> dict:
    """GNAT and engine decisions for each word, place in a package body and mode."""
    def probe(job):
        mode, word, position = job
        text = 'package body Probe is\n   ' + fragments[position].replace('{}', word) + '\nend Probe;\n'
        folder = work / mode / position / word
        folder.mkdir(parents=True)
        (folder / 'probe.ads').write_text('package Probe is\n   pragma Elaborate_Body;\nend Probe;\n')
        (folder / 'probe.adb').write_text(text)
        legal = compile_unit(gcc, mode, folder, 'probe.adb')['rc'] == 0
        reserved = reserved_words(text, mode)
        try:
            check_names(text, reserved, 'probe.adb')
            accepted = parse_unit(text, body=True, reserved=reserved) is not None
        except EnhancementError:
            accepted = False
        return job, legal, accepted
    names = ('ordinary', 'parallel', 'some', 'interface', 'overriding', 'synchronized', 'begin')
    with ThreadPoolExecutor(16) as pool:
        results = list(pool.map(probe, product(sorted(MODES), names, fragments)))
    if not all(legal for (_, word, _), legal, _ in results if word == 'ordinary'):
        raise SystemExit('a position is illegal for an ordinary name')
    # What the engine does not support for any name is not about this word.
    unsupported = {(mode, position) for (mode, word, position), _, accepted in results if word == 'ordinary' and not accepted}
    return {'checked': len(results),
            'gnat_accepts': sum(legal for _, legal, _ in results),
            'unsupported_for_every_name': sorted({position for _, position in unsupported}),
            'refused_though_legal': [list(job) for job, legal, accepted in results
                                     if legal and not accepted and (job[0], job[2]) not in unsupported],
            'accepted_though_illegal': [list(job) for job, legal, accepted in results if accepted and not legal]}


def configuration(packages: list[str], mode: str | None) -> str:
    return ('schema_version = 1\nproject = "Language fixture"\n[gnatdoc]\nversion = "26.0.0"\n[sources]\n'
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
    packages = sorted(re.findall(r'<h1>([^<]+)</h1>', p.read_text(encoding='utf-8'))[0]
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


class Qualifier:
    def __init__(self, gcc: str, gnatdoc: str | None, work: Path):
        self.gcc, self.gnatdoc, self.work = gcc, gnatdoc, work

    def compile(self, source: Path, mode: str, name: str) -> dict:
        folder = self.work / 'gnat' / name
        shutil.copytree(source, folder)
        units = {p.name: compile_unit(self.gcc, mode, folder, p.name) for p in sorted(source.iterdir())}
        return {'outcome': 'reject' if any(u['rc'] for u in units.values()) else 'accept', 'units': len(units),
                'errors': {n: u['errors'] for n, u in units.items() if u['rc']}}

    def render(self, source: Path, name: str) -> Path:
        folder = self.work / 'gnatdoc' / name
        shutil.copytree(source, folder / 'src')
        (folder / 'obj').mkdir()
        (folder / 'language_fixture.gpr').write_text(PROJECT, encoding='utf-8')
        run = subprocess.run([self.gnatdoc, '-P', 'language_fixture.gpr', '--backend', 'html', '--generate', 'public',
                              '--style', 'leading', '-O', str(folder / 'site/api')], cwd=folder,
                             capture_output=True, text=True, timeout=600)
        if run.returncode:
            raise SystemExit(f'GNATdoc failed for {name}: {run.stderr[-400:]}')
        return folder / 'site'

    def replaced(self, source: Path, name: str, old: str, new: str) -> Path:
        """A copy of a site with the word replaced everywhere, file names included."""
        folder = self.work / 'sources' / name
        folder.mkdir(parents=True)
        for path in sorted(source.iterdir()):
            text = path.read_text(encoding='utf-8')
            for change in (str.lower, str.capitalize, str.upper):
                text = text.replace(change(old), change(new))
            (folder / path.name.replace(old, new)).write_text(text, encoding='utf-8')
        return folder

    def site(self, name: str, mode: str) -> dict:
        label = f'{name}-{mode}'
        source, pristine = FIXTURES / name / 'source/src', FIXTURES / name / 'pristine'
        entry = {'gnat': self.compile(source, mode, label)}
        if self.gnatdoc:
            entry['gnatdoc_reproduces_committed_pages'] = tree(self.render(source, label)) == tree(pristine)
        first = publish(source, pristine, mode, self.work / 'enhancer' / label)
        second = publish(source, pristine, mode, self.work / 'enhancer' / (label + '-second'))
        entry['publication'], entry['second_copy_equal'] = first, first == second
        if first['outcome'] != 'accept':
            return entry | {'result': 'fail'}
        base = self.work / 'enhancer' / label
        entry['gnat_links'] = LINKS.check(base / 'site', base / 'root', [str(base / 'root/src')], mode,
                                          self.work / 'links' / label, self.gcc)
        ok = (entry['gnat']['outcome'] == 'accept' and first['idempotent'] and entry['second_copy_equal'] and
              entry['gnat_links']['result'] == 'pass' and entry['gnat_links']['linked'] > 0)
        if not self.gnatdoc:
            return entry | {'result': 'pass' if ok else 'fail'}
        # An ordinary name in the same places, without any language setting.
        neutral = {'parallel': 'parallax', 'some': 'sort'}[name]
        copy = self.replaced(source, label + '-neutral', name, neutral)
        other = publish(copy, self.render(copy, label + '-neutral'), None, self.work / 'enhancer' / (label + '-neutral'))
        renamed = [[kind, re.sub(neutral, lambda m: m[0][0] + name[1:] if m[0][1:].islower() else name.upper(), n, flags=re.I),
                    *rest] for kind, n, *rest in other.get('destinations', ())]
        entry['ordinary_name_has_the_same_links'] = (
            sorted((d[1].lower(), str(d)) for d in renamed) == sorted((d[1].lower(), str(d)) for d in first['destinations']))
        entry['result'] = 'pass' if (ok and entry['gnatdoc_reproduces_committed_pages'] and
                                     entry['ordinary_name_has_the_same_links']) else 'fail'
        return entry

    def rejected(self, name: str, mode: str | None) -> dict:
        """A mode that reserves the word. `None` is the engine's default, the Ada 2022 list."""
        label = f'{name}-{mode or "default"}-reserved'
        source = FIXTURES / name / 'source/src'
        gnat = self.compile(source, mode or 'gnat2022', label)
        result = publish(source, FIXTURES / name / 'pristine', mode, self.work / 'enhancer' / label)
        # GNAT does not reserve PARALLEL in any mode; the default does, as RM 2.9 says.
        expected = 'accept' if name == 'parallel' else 'reject'
        return {'gnat': gnat, 'enhancer': result,
                'result': 'pass' if result['outcome'] == 'reject' and gnat['outcome'] == expected else 'fail'}

    def case(self, case: dict) -> dict:
        source = case_source(case, self.work / 'sources' / case['id'])
        entry = {'note': case['note'], 'mode': case['mode'], 'gnat': self.compile(source, case['mode'], case['id'])}
        pristine = case_pages(case, self.work / 'derived' / case['id'], source)
        pages = True
        if self.gnatdoc:
            # GNATdoc renders all of these, whether or not GNAT accepts them.
            derived, pristine = pristine, self.render(source, case['id'])
            entry['derived_pages_equal_gnatdoc'] = pages = tree(derived) == tree(pristine)
        result = publish(source, pristine, case['mode'], self.work / 'enhancer' / case['id'])
        entry['enhancer'] = {k: v for k, v in result.items() if k != 'destinations'}
        # Where the engine rejects, it does so before it reads a page.
        ok = (entry['gnat']['outcome'] == case['gnat'] and judged(case, result) and
              (case['enhancer'] == 'reject' or pages))
        entry['result'] = 'pass' if ok else 'fail'
        return entry


def case_source(case: dict, folder: Path) -> Path:
    """Write the sources of one case: a site with its recorded changes."""
    folder.mkdir(parents=True)
    for path in sorted((FIXTURES / case['site'] / 'source/src').iterdir()):
        text = path.read_text(encoding='utf-8')
        for edit in case.get('edits', ()):
            if edit['file'] == path.name:
                if text.count(edit['old']) != 1:
                    raise SystemExit(f"{case['id']}: edit is not unique in {path.name}")
                text = text.replace(edit['old'], edit['new'])
        pragma = case.get('pragma')
        if pragma and path.name in pragma.get('only', [path.name]) and path.name not in pragma.get('except', ()):
            text = f"pragma {pragma['version']};\n" + text
        (folder / path.name).write_text(text, encoding='utf-8')
    return folder


def case_pages(case: dict, folder: Path, source: Path) -> Path:
    """The committed pages with the changes that GNATdoc makes for one case."""
    shutil.copytree(FIXTURES / case['site'] / 'pristine', folder)
    for page in sorted((folder / 'api').glob('*.html')):
        text = changed = page.read_text(encoding='utf-8')
        for edit in case.get('edits', ()):
            changed = changed.replace(html.escape(edit['old'].strip(), quote=False), html.escape(edit['new'].strip(), quote=False))
        name = re.search('<h1>([^<]+)</h1>', text)
        unit = source / (name[1].lower().replace('.', '-') + '.ads') if name else None
        if unit and unit.is_file() and unit.read_text(encoding='utf-8').startswith('pragma '):
            # GNATdoc does not show the comment between the pragma and the package.
            changed = re.sub('(<h2>Description</h2>)<p>SPDX[^<]*', r'\1', changed)
        page.write_text(changed, encoding='utf-8')
    return folder


def judged(case: dict, result: dict) -> bool:
    """Whether the engine's result is the recorded one, for the recorded reason."""
    if case['enhancer'] == 'reject':
        return result['outcome'] == 'reject' and case['reason'] in result['reason']
    if result['outcome'] != 'accept':
        return False
    if case['enhancer'] == 'accept':
        return True
    return sorted(d[1] for d in result['destinations'] if d[4] == case['reason']) == sorted(case['omitted'])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--gnatdoc', help='GNATdoc 26.0.0 (20260415) release binary')
    parser.add_argument('--gcc', default='gcc', help='GNAT gcc driver')
    parser.add_argument('--also-gcc', action='append', default=[], help='another GNAT for the word matrix')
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
            raise SystemExit(f'unqualified GNATdoc: {version}')

    def compiler(gcc):
        return subprocess.run([gcc, '--version'], capture_output=True, text=True).stdout.splitlines()[0]
    report = {'gnat': compiler(args.gcc), 'gnatdoc': GNATDOC_VERSION if args.gnatdoc else 'not run',
              'gnatdoc_sha256': GNATDOC_SHA256 if args.gnatdoc else None,
              'fixture_sha256': tree(FIXTURES), 'words': {}, 'sites': {}, 'reserved': {}, 'cases': {}}
    failures = []
    committed = json.loads((FIXTURES / 'words.json').read_text(encoding='utf-8'))['accepted_as_names']
    for number, gcc in enumerate([args.gcc, *args.also_gcc]):
        found = words(gcc, work / 'words' / str(number))
        engine = all(MODES[mode] == RESERVED - set(found[mode]) for mode in MODES)
        ok = found == committed and engine
        report['words'][compiler(gcc)] = {'accepted_as_names': found, 'equals_engine_lists': engine, 'result': 'pass' if ok else 'fail'}
        if not ok:
            failures.append('words: ' + compiler(gcc))
    report['positions'] = positions(args.gcc, work / 'positions', POSITIONS)
    report['uses'] = positions(args.gcc, work / 'uses', USES)
    unchecked = {'loop-parameter'}
    if report['positions']['refused_though_legal'] or {p for _, _, p in report['positions']['accepted_though_illegal']} - unchecked:
        failures.append('positions')
    if any(report['uses'][k] for k in ('unsupported_for_every_name', 'refused_though_legal', 'accepted_though_illegal')):
        failures.append('uses')
    qualifier = Qualifier(args.gcc, args.gnatdoc, work)
    for name, modes in SITES.items():
        for mode in modes:
            report['sites'][f'{name}-{mode}'] = qualifier.site(name, mode)
        for mode in [None, *sorted(set(MODES) - set(modes))]:
            if name == 'some' or mode is None:
                report['reserved'][f'{name}-{mode or "default"}'] = qualifier.rejected(name, mode)
    for case in json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8')):
        report['cases'][case['id']] = qualifier.case(case)
    for part in ('sites', 'reserved', 'cases'):
        failures += [f'{part}: {name}' for name, entry in report[part].items() if entry['result'] != 'pass']
    report['result'], report['failures'] = 'fail' if failures else 'pass', failures
    (work / 'qualification.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'result': report['result'], 'failures': failures, 'gnatdoc': report['gnatdoc'],
                      'words': {k: v['result'] for k, v in report['words'].items()},
                      'positions': report['positions'], 'uses': report['uses'],
                      **{part: {k: v['result'] for k, v in report[part].items()} for part in ('sites', 'reserved', 'cases')}}, indent=1))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
