#!/usr/bin/env python3
"""GNATDOC-PUBLICATION-001: prove previously supported publications unchanged.

Two engine source trees (for example merged `main` and the candidate, each a
`git archive` of `src`) enhance fresh copies of the same pinned pristine
GNATdoc output with the same interpreter. Every corpus must succeed with both
engines, verify with both, and produce the same file inventory and the same
bytes. The declaration-profile audit of each engine is recorded so that a
changed reconciliation cannot hide behind unchanged output.

The corpus file is JSON: a list of objects with `name`, `source_root`,
`config` (relative to `source_root`) and `pristine` (directory containing
`api/`). Relative paths are resolved against the corpus file. Inputs are
copied, never modified; their hashes are checked before and after.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AUDIT = r'''
import html, json, sys
from pathlib import Path
from ada_gnatdoc_enhancer import __version__
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.inventory import packages, direct_callables
from ada_gnatdoc_enhancer.native_html import HEADING, SECTION
from ada_gnatdoc_enhancer.profiles import reconcile
root, config_path, api = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
config = load(root, config_path)
pages = {}
for page in sorted(api.glob('*.html')):
    if page.name == 'index.html': continue
    text = page.read_text(encoding='utf-8')
    heading = HEADING.findall(text)
    if len(heading) == 1:
        pages[html.unescape(heading[0]).lower()] = [
            (m[1] or m[2], html.unescape(m[3]), html.unescape(m[4])) for m in SECTION.finditer(text)]
rules, rows = {}, []
for key, pkg in sorted(packages(config).items()):
    callables = direct_callables(pkg)
    for decl in pkg.declarations:
        found = [(a, p.rule, list(p.omitted_source_tokens), p.hidden_literals) for a, n, c in pages.get(key, [])
                 if n.lower() == decl.name.lower() for p in [reconcile(decl.signature, c, callables)] if p]
        rule = found[0][1] if len(found) == 1 else ('ambiguous' if found else 'unmatched')
        rules[rule] = rules.get(rule, 0) + 1
        rows.append([pkg.name, decl.name, decl.line, found])
print(json.dumps({'version': __version__, 'rules': rules,
                  'rows_sha256': __import__('hashlib').sha256(json.dumps(rows).encode()).hexdigest()}))
'''


def tree_hashes(root: Path) -> dict[str, str]:
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise SystemExit(f'symlink in {root}: {path}')
        if path.is_file():
            result[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def run(python: str, engine: Path, args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME')}
    env['PYTHONPATH'] = str(engine)
    return subprocess.run([python, '-B', *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=3600)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--python', required=True, help='interpreter used for both engines')
    parser.add_argument('--baseline', type=Path, required=True, help='baseline engine src directory')
    parser.add_argument('--candidate', type=Path, required=True, help='candidate engine src directory')
    parser.add_argument('--corpora', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    if args.workspace.exists():
        parser.error('workspace must be new')
    corpora = json.loads(args.corpora.read_text(encoding='utf-8'))
    base = args.corpora.resolve().parent
    work = args.workspace.resolve()
    work.mkdir(parents=True)
    report = {'baseline_engine': tree_hashes(args.baseline.resolve()),
              'candidate_engine': tree_hashes(args.candidate.resolve()), 'corpora': {}}
    report['baseline_engine_sha256'] = hashlib.sha256(json.dumps(report['baseline_engine'], sort_keys=True).encode()).hexdigest()
    report['candidate_engine_sha256'] = hashlib.sha256(json.dumps(report['candidate_engine'], sort_keys=True).encode()).hexdigest()
    del report['baseline_engine'], report['candidate_engine']
    failed = False
    for corpus in corpora:
        name = corpus['name']
        source = (base / corpus['source_root']).resolve()
        pristine = (base / corpus['pristine']).resolve()
        before = (tree_hashes(source), tree_hashes(pristine))
        entry = {'config': corpus['config'], 'pristine_files': len(before[1]),
                 'pristine_sha256': hashlib.sha256(json.dumps(before[1], sort_keys=True).encode()).hexdigest()}
        outputs = {}
        for label, engine in (('baseline', args.baseline.resolve()), ('candidate', args.candidate.resolve())):
            site = work / name / label
            shutil.copytree(pristine, site)
            audit = run(args.python, engine, ['-c', AUDIT, str(source), corpus['config'], str(pristine / 'api')], work)
            enhance = run(args.python, engine, ['-m', 'ada_gnatdoc_enhancer', 'enhance', '--config', corpus['config'],
                                                '--source-root', str(source), '--site', str(site)], work)
            verify = run(args.python, engine, ['-m', 'ada_gnatdoc_enhancer', 'verify', '--config', corpus['config'],
                                               '--source-root', str(source), '--site', str(site)], work)
            outputs[label] = tree_hashes(site)
            entry[label] = {'enhance_rc': enhance.returncode, 'verify_rc': verify.returncode,
                            'audit': json.loads(audit.stdout) if audit.returncode == 0 else audit.stderr[-400:],
                            'tail': (enhance.stderr or enhance.stdout)[-300:] if enhance.returncode else '',
                            'output_files': len(outputs[label]),
                            'output_sha256': hashlib.sha256(json.dumps(outputs[label], sort_keys=True).encode()).hexdigest()}
        same = outputs['baseline'] == outputs['candidate']
        entry['identical'] = same
        if not same:
            changed = sorted(k for k in outputs['baseline'].keys() | outputs['candidate'].keys()
                             if outputs['baseline'].get(k) != outputs['candidate'].get(k))
            entry['changed'] = changed[:50]
        entry['same_audit'] = entry['baseline']['audit'] == entry['candidate']['audit'] or (
            isinstance(entry['baseline']['audit'], dict) and isinstance(entry['candidate']['audit'], dict) and
            entry['baseline']['audit']['rules'] == entry['candidate']['audit']['rules'] and
            entry['baseline']['audit']['rows_sha256'] == entry['candidate']['audit']['rows_sha256'])
        entry['inputs_preserved'] = before == (tree_hashes(source), tree_hashes(pristine))
        ok = (same and entry['same_audit'] and entry['inputs_preserved'] and
              all(entry[k]['enhance_rc'] == 0 and entry[k]['verify_rc'] == 0 for k in ('baseline', 'candidate')))
        entry['result'] = 'pass' if ok else 'fail'
        failed |= not ok
        report['corpora'][name] = entry
        print(f"{name}: {entry['result']} ({entry['candidate']['output_files']} files)", file=sys.stderr)
    (work / 'comparison.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=1, sort_keys=True))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
