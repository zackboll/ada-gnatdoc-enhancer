#!/usr/bin/env python3
"""Incremental publication probe for a consumer's GNAT projects.

Writes an abstract GNAT project that `with`s the named projects (optionally
excluding some from documentation), runs GNATdoc 26.0.0 with the release
options, writes a minimal enhancer configuration listing exactly the
packages GNATdoc rendered, audits every source declaration against the
native sections, and runs `enhance` and `verify` (optionally with schema-1 or
schema-2 source browsing pinned for that output). If pinning fails, the site
is enhanced without source browsing: `pin_rc` and `source_view_schema` (the
schema in effect, or null) say so. The engine is selected with
`--engine-src` (a `src` directory) or, if omitted, the interpreter's
installed package.

Everything is written under `--output` and `<source-root>/build/probes`,
which must be an ignored build directory of a disposable export: the probe
never modifies tracked consumer files. A probe is evidence of what one
engine does with one rendering, not a publication of the consumer.

`--language-mode` states the GNAT mode the consumer compiles with, as
`sources.language_mode`. Engines before GNATDOC-PUBLICATION-003 reject it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

GNATDOC_VERSION = 'GNATdoc 26.0.0 (20260415)'
AUDIT = r'''
import html, json, sys
from pathlib import Path
from ada_gnatdoc_enhancer import __file__ as module, __version__
from ada_gnatdoc_enhancer.inventory import _one, direct_callables
from ada_gnatdoc_enhancer.native_html import HEADING, SECTION
from ada_gnatdoc_enhancer.profiles import reconcile
# Engines before GNATDOC-PUBLICATION-004 do not take the declaring package.
owner = 'owner' in __import__('inspect').signature(reconcile).parameters
root, api, dirs, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].split(','), sys.argv[4:]
source = {}
for d in dirs:
    for p in sorted((root / d).rglob('*.ads')):
        pkg = _one(p, *mode)
        if pkg: source[pkg.name.lower()] = pkg
packages = {}
for page in sorted(api.glob('*.html')):
    if page.name == 'index.html': continue
    text = page.read_text(encoding='utf-8')
    name = html.unescape(HEADING.findall(text)[0])
    pkg = source.get(name.lower())
    if pkg is None:
        packages[name] = {'error': 'no public source package'}; continue
    sections = [(m[1] or m[2], html.unescape(m[3]), html.unescape(m[4])) for m in SECTION.finditer(text)]
    rules, failures = {}, []
    for decl in pkg.declarations:
        found = [(a, p.rule) for a, n, c in sections if n.lower() == decl.name.lower()
                 for p in [reconcile(decl.signature, c, direct_callables(pkg), *([pkg.reserved] if mode else []),
                                   **({'owner': pkg.name} if owner else {}))] if p]
        if len(found) == 1:
            rules[found[0][1]] = rules.get(found[0][1], 0) + 1
        else:
            failures.append({'name': decl.name, 'kind': decl.kind, 'line': decl.source_line,
                             'status': 'ambiguous' if found else 'unmatched',
                             'native_candidates': [c for _, n, c in sections if n.lower() == decl.name.lower()]})
    packages[pkg.name] = {'declarations': len(pkg.declarations), 'native_sections': len(sections),
                          'rules': rules, 'failures': failures}
print(json.dumps({'engine_version': __version__, 'engine_module': module, 'packages': packages}))
'''


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source-root', type=Path, required=True, help='disposable consumer export')
    ap.add_argument('--name', required=True)
    ap.add_argument('--with', dest='withs', action='append', required=True, help='project file under the source root')
    ap.add_argument('--exclude', action='append', default=[], help='project file excluded from documentation')
    ap.add_argument('--gpr-path', action='append', default=[], help='GPR_PROJECT_PATH entry')
    ap.add_argument('--gnatdoc', required=True)
    ap.add_argument('--python', default=sys.executable)
    ap.add_argument('--engine-src', type=Path, help='enhancer src directory; default: installed package')
    ap.add_argument('--source-view', type=int, nargs='?', const=2, choices=(1, 2),
                    help='pin evidence of this schema (default 2) and enable source browsing')
    ap.add_argument('--language-mode', help='sources.language_mode of the configuration, for example gnat2022')
    ap.add_argument('--output', type=Path, required=True)
    a = ap.parse_args()
    root = a.source_root.resolve()
    out = a.output.resolve() / a.name
    if out.exists():
        ap.error(f'output exists: {out}')
    out.mkdir(parents=True)
    probe = root / 'build' / 'probes' / a.name
    shutil.rmtree(probe, ignore_errors=True)
    probe.mkdir(parents=True)
    binary = Path(a.gnatdoc)
    version = subprocess.run([str(binary), '--version'], capture_output=True, text=True)
    record = {'probe': a.name, 'with': a.withs, 'excluded': [Path(e).name for e in a.exclude],
              'gnatdoc': (version.stdout + version.stderr).strip(), 'gnatdoc_sha256': sha(binary.read_bytes())}
    if record['gnatdoc'] != GNATDOC_VERSION:
        raise SystemExit(f"unqualified GNATdoc: {record['gnatdoc']}")
    withs = '\n'.join(f'with "{(root / w).as_posix()}";' for w in a.withs)
    excluded = ', '.join(f'"{Path(e).resolve().as_posix()}"' for e in a.exclude)
    doc = (f'\n   package Documentation is\n      for Excluded_Project_Files use ({excluded});\n'
           '   end Documentation;') if a.exclude else ''
    (probe / 'probe.gpr').write_text(f'{withs}\n\nabstract project Probe is\n   for Source_Dirs use ();{doc}\nend Probe;\n')
    env = dict(os.environ)
    env['GPR_PROJECT_PATH'] = ':'.join(a.gpr_path)
    pristine = out / 'pristine'
    run = subprocess.run([str(binary), '-P', str(probe / 'probe.gpr'), '--backend', 'html', '--generate', 'public',
                          '--style', 'leading', '-O', str(pristine / 'api')], cwd=root, env=env,
                         capture_output=True, text=True, timeout=1800)
    (out / 'gnatdoc.log').write_text(run.stdout + run.stderr)
    record['gnatdoc_rc'] = run.returncode
    if run.returncode:
        print(json.dumps(record)); return 1
    record['pristine_sha256'] = {p.relative_to(pristine).as_posix(): sha(p.read_bytes())
                                 for p in sorted(pristine.rglob('*')) if p.is_file()}
    packages = sorted(re.findall(r'<h1>([^<]+)</h1>', p.read_text(encoding='utf-8'))[0]
                      for p in (pristine / 'api').glob('*.html') if p.name != 'index.html')
    # Source directories: those holding a specification of a rendered package.
    wanted = {p.lower() for p in packages}
    dirs = sorted({p.parent.relative_to(root).as_posix() for p in root.rglob('*.ads')
                   if 'build' not in p.relative_to(root).parts and
                   p.stem.replace('-', '.').lower() in wanted})
    record.update(packages=packages, source_dirs=dirs)
    config = (f'schema_version = 1\nproject = "Probe {a.name}"\n\n[gnatdoc]\nversion = "26.0.0"\n\n[sources]\n'
              f'directories = {json.dumps(dirs)}\npackages = {json.dumps(packages)}\ncomment_style = "leading"\n'
              + (f'language_mode = {json.dumps(a.language_mode)}\n' if a.language_mode else '') + '\n'
              '[navigation]\nmode = "packages"\n\n[search]\nschema_version = 1\nmode = "documentation"\n\n'
              '[presentation]\ntheme = true\nsyntax_highlighting = true\ntype_links = true\n')
    (probe / 'enhance.toml').write_text(config)
    clean = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME')}
    if a.engine_src:
        clean['PYTHONPATH'] = str(a.engine_src.resolve())
    flags = ['-B'] if a.engine_src else ['-I', '-B']

    def engine(*args, script=None):
        command = [a.python, *flags, *(['-c', script] if script else ['-m', 'ada_gnatdoc_enhancer']), *args]
        return subprocess.run(command, cwd=out, env=clean, capture_output=True, text=True, timeout=3600)

    audit = engine(str(root), str(pristine / 'api'), ','.join(dirs), *([a.language_mode] if a.language_mode else []),
                   script=AUDIT)
    record['audit'] = json.loads(audit.stdout) if audit.returncode == 0 else {'error': audit.stderr[-500:]}
    relative = os.path.relpath(probe / 'enhance.toml', root)
    record['source_view_schema'] = None
    record['language_mode'] = a.language_mode
    if a.source_view:
        pin = Path(__file__).resolve().parent / 'pin_source_view.py'
        manifest = probe / 'native-bodies.json'
        pinned = subprocess.run([a.python, *flags, str(pin), '--source-root', str(root), '--config', relative,
                                 '--site', str(pristine), '--output', str(manifest), '--schema-version', str(a.source_view)],
                                cwd=out, env=clean, capture_output=True, text=True, timeout=3600)
        record['pin_rc'] = pinned.returncode
        if pinned.returncode:
            record['pin_tail'] = (pinned.stdout + pinned.stderr).strip().splitlines()[-1:]
        else:
            mode = 'public-specifications' + ('-and-bodies' if a.source_view == 2 else '')
            record['source_view_schema'] = a.source_view
            config += (f'\n[source_view]\nschema_version = {a.source_view}\nmode = "{mode}"\n'
                       f'native_manifest = "{os.path.relpath(manifest, root)}"\n'
                       f'native_manifest_sha256 = "{sha(manifest.read_bytes())}"\n')
            (probe / 'enhance.toml').write_text(config)
    site = out / 'site'
    shutil.copytree(pristine, site)
    result = engine('enhance', '--config', relative, '--source-root', str(root), '--site', str(site))
    record['enhance_rc'] = result.returncode
    record['enhance_tail'] = (result.stderr or '').strip().splitlines()[-1:]
    if result.returncode == 0:
        result = engine('verify', '--config', relative, '--source-root', str(root), '--site', str(site))
        record['verify_rc'] = result.returncode
        record['verify_tail'] = (result.stderr or '').strip().splitlines()[-1:]
        manifest = site / 'api' / 'presentation.json'
        if result.returncode == 0 and record['source_view_schema'] == 2 and manifest.exists():
            view = json.loads(manifest.read_text(encoding='utf-8')).get('source_view', {})
            omissions = {}
            for unit in view.get('files', []):
                for item in unit['declarations']:
                    if item['kind'] in ('procedure', 'function'):
                        key = item.get('body_omission', 'linked')
                        omissions[key] = omissions.get(key, 0) + 1
            record['callable_body_links'] = omissions
    (out / 'probe.json').write_text(json.dumps(record, indent=1, sort_keys=True) + '\n')
    print(json.dumps({k: record[k] for k in record if k not in ('audit', 'pristine_sha256')}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
