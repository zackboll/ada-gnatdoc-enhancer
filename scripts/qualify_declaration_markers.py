#!/usr/bin/env python3
"""GNATDOC-PUBLICATION-001 compiler-backed declaration-marker qualification.

Uses GNAT and the pinned GNATdoc 26.0.0 release binary as independent
authorities for `tests/marker-fixtures`:

1. Every fixture source is checked by GNAT (`gcc -c -gnatc -gnat2022`) and its
   legality must equal `cases.json`.
2. GNATdoc regenerates the positive package in the workspace; the output
   must equal the committed pristine bytes.
3. The enhancer evaluates each variant against the committed original output
   and must reach the recorded outcome (accept or reject), and each legal
   variant against its own fresh GNATdoc output (accept, except unsupported
   forms, which must still be rejected). A case may also pin its own GNATdoc
   page (`native`) and the declaration that must be rejected
   (`own_rejection`).
4. The positive package runs through enhance, verify, idempotence and a
   second-copy determinism check.

Nothing outside the new workspace is written. Writes `qualification.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.native_html import snapshot
from ada_gnatdoc_enhancer.pipeline import enhance, verify

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests' / 'marker-fixtures'
GNATDOC_VERSION = 'GNATdoc 26.0.0 (20260415)'
GNATDOC_SHA256 = 'd256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5'
CONFIG = ('schema_version = 1\nproject = "Markers"\n[gnatdoc]\nversion = "26.0.0"\n[sources]\n'
          'directories = ["src"]\npackages = ["Markers"]\ncomment_style = "leading"\n'
          '[navigation]\nmode = "packages"\n[search]\nschema_version = 1\nmode = "documentation"\n'
          '[presentation]\ntheme = true\nsyntax_highlighting = true\ntype_links = true\n')
GPR = 'project Markers_Fixture is\n   for Source_Dirs use ("src");\n   for Object_Dir use "obj";\nend Markers_Fixture;\n'


PAGE = '0c72058cb79c9abed9c859cba6e54f8260baeda9dea1cd48620cc3aebee98a97.html'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}


def variant_text(case: dict) -> str:
    """The committed variant must be the positive file with its substitutions."""
    text = (FIXTURES / 'markers/source/src/markers.ads').read_text(encoding='utf-8')
    for item in case['substitutions']:
        if text.count(item['old']) != 1:
            raise SystemExit(f"{case['id']}: substitution is not unique")
        text = text.replace(item['old'], item['new'])
    committed = (FIXTURES / case['file']).read_text(encoding='utf-8')
    if committed != text:
        raise SystemExit(f"{case['id']}: committed variant differs from its recorded substitutions")
    return committed


def evaluate(source: str, pristine: Path, work: Path, *, publish: bool = False) -> dict:
    """Enhancer outcome for one Markers source against one native site."""
    root = work / 'root'
    (root / 'src').mkdir(parents=True)
    (root / 'src/markers.ads').write_text(source, encoding='utf-8')
    (root / 'enhance.toml').write_text(CONFIG, encoding='utf-8')
    site = work / 'site'
    shutil.copytree(pristine, site)
    config = load(root, 'enhance.toml')
    try:
        native = snapshot(config, site)
    except EnhancementError as exc:
        return {'outcome': 'reject', 'reason': str(exc)}
    result = {'outcome': 'accept', 'projections': [
        {'name': m['name'], 'line': m['line'], 'rule': m['rule'], 'anchor': m['anchor'],
         'omitted_source_tokens': m['omitted_source_tokens']} for m in native.profile_matches]}
    if publish:
        enhance(config, site)
        verify(config, site)
        first = tree(site)
        enhance(config, site)
        result['idempotent'] = first == tree(site)
        result['output_sha256'] = sha(json.dumps(first, sort_keys=True).encode())
    return result


def gnat(gcc: str, source: str, work: Path) -> dict:
    work.mkdir(parents=True)
    (work / 'markers.ads').write_text(source, encoding='utf-8')
    run = subprocess.run([gcc, '-c', '-gnatc', '-gnat2022', 'markers.ads'], cwd=work,
                         capture_output=True, text=True, timeout=300)
    return {'legal': run.returncode == 0, 'messages': [l for l in run.stderr.splitlines() if l.strip()][:5]}


def gnatdoc(binary: str, source: str, work: Path) -> Path:
    (work / 'src').mkdir(parents=True)
    (work / 'src/markers.ads').write_text(source, encoding='utf-8')
    (work / 'markers_fixture.gpr').write_text(GPR, encoding='utf-8')
    run = subprocess.run([binary, '-P', 'markers_fixture.gpr', '--backend', 'html', '--generate', 'public',
                          '--style', 'leading', '-O', str(work / 'site/api')], cwd=work,
                         capture_output=True, text=True, timeout=600)
    if run.returncode != 0:
        raise SystemExit(f'GNATdoc failed in {work}: {run.stderr[-400:]}')
    return work / 'site'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--gnatdoc', required=True, help='GNATdoc 26.0.0 (20260415) release binary')
    parser.add_argument('--gcc', default='gcc', help='GNAT gcc driver')
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    if args.workspace.exists():
        parser.error('workspace must be new')
    work = args.workspace.resolve()
    work.mkdir(parents=True)
    binary = Path(args.gnatdoc)
    probe = subprocess.run([str(binary), '--version'], capture_output=True, text=True)
    version = (probe.stdout + probe.stderr).strip()
    if version != GNATDOC_VERSION or sha(binary.read_bytes()) != GNATDOC_SHA256:
        raise SystemExit(f'unqualified GNATdoc: {version}')
    gcc_version = subprocess.run([args.gcc, '--version'], capture_output=True, text=True).stdout.splitlines()[0]
    cases = json.loads((FIXTURES / 'cases.json').read_text(encoding='utf-8'))
    positive = (FIXTURES / 'markers/source/src/markers.ads').read_text(encoding='utf-8')
    pristine = FIXTURES / 'markers/pristine'
    report = {'gnatdoc': version, 'gnatdoc_sha256': GNATDOC_SHA256, 'gnat': gcc_version,
              'fixture_sha256': tree(FIXTURES), 'cases': {}}
    failures = []
    # 1-2. Positive package: legal, and GNATdoc reproduces the committed bytes.
    legality = gnat(args.gcc, positive, work / 'gnat/positive')
    regenerated = gnatdoc(str(binary), positive, work / 'gnatdoc/positive')
    same = tree(regenerated) == tree(pristine)
    report['positive'] = {'gnat': legality, 'gnatdoc_reproduces_committed_output': same,
                          'publication': evaluate(positive, pristine, work / 'enhancer/positive-1', publish=True),
                          'second_copy': evaluate(positive, pristine, work / 'enhancer/positive-2', publish=True)}
    pos = report['positive']
    if not (legality['legal'] and same and pos['publication']['outcome'] == 'accept' and
            pos['publication']['idempotent'] and
            pos['publication']['output_sha256'] == pos['second_copy']['output_sha256']):
        failures.append('positive')
    # 3. Variants.
    for case in cases:
        source = variant_text(case)
        entry = {'kind': case['kind'], 'note': case['note']}
        entry['gnat'] = gnat(args.gcc, source, work / 'gnat' / case['id'])
        entry['against_original'] = evaluate(source, pristine, work / 'enhancer' / (case['id'] + '-original'))
        ok = (entry['gnat']['legal'] == case['gnat_legal'] and
              entry['against_original']['outcome'] == case['against_original'])
        if case['gnat_legal']:
            own = gnatdoc(str(binary), source, work / 'gnatdoc' / case['id'])
            entry['against_own_output'] = evaluate(source, own, work / 'enhancer' / (case['id'] + '-own'))
            expected_own = 'reject' if case['kind'] == 'unsupported' else 'accept'
            ok = ok and entry['against_own_output']['outcome'] == expected_own
            entry['own_output_equals_original'] = tree(own) == tree(pristine)
            if 'native' in case:
                entry['gnatdoc_reproduces_committed_page'] = (
                    (own / 'api' / PAGE).read_bytes() == (FIXTURES / case['native']).read_bytes())
                ok = ok and entry['gnatdoc_reproduces_committed_page']
            if 'own_rejection' in case:
                entry['rejected_declaration'] = case['own_rejection']
                ok = ok and f": {case['own_rejection']} at " in entry['against_own_output'].get('reason', '')
        entry['result'] = 'pass' if ok else 'fail'
        if not ok:
            failures.append(case['id'])
        report['cases'][case['id']] = entry
    report['result'] = 'pass' if not failures else 'fail'
    report['failures'] = failures
    (work / 'qualification.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'result': report['result'], 'failures': failures,
                      'cases': {k: v['result'] for k, v in report['cases'].items()}}, indent=1))
    return 0 if not failures else 1


if __name__ == '__main__':
    sys.exit(main())
