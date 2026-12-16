#!/usr/bin/env python3
"""Compare every published body link with GNAT's own cross-reference.

Takes an enhanced schema-2 site and its source root. Compiles each published
package body with GNAT (`gcc -c -gnatc`) and reads from the ALI file where the
compiler placed the body (`b`) of each subprogram of the specification. Every
published link must name that line of that body. GNAT thus decides overloads
independently of the enhancer.

Omitted links are counted by reason, not judged: an omission is conservative.
Nothing outside the new workspace is written.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# 19V13*Parallel{9R9} 19>23 2|11s24 19b13 22l8 22t16
ENTITY = re.compile(r'(\d+)([VU])(\d+)[* ]([^\s{<(\[=]+)(.*)')
REFERENCE = re.compile(r'(?:(\d+)\|)?(\d+)([a-zA-Z<>=^])')


def subprograms(ali: str) -> dict[tuple[str, int, str], tuple[str, int]]:
    """(specification file, line, name) -> (body file, line), from one ALI file."""
    files = [line.split('\t')[0][2:].split(' ')[0] for line in ali.splitlines() if line.startswith('D ')]
    result = {}
    current = None
    text = re.sub(r'\n\. ', ' ', ali)
    for line in text.splitlines():
        if line.startswith('X '):
            current = line.split(' ')[2]
        elif current and (match := ENTITY.match(line)):
            where = current
            for number, at, kind in REFERENCE.findall(match[5]):
                if number:
                    where = files[int(number)-1]
                if kind == 'b':
                    result[current, int(match[1]), match[4].lower()] = where, int(at)
    return result


def check(site: Path, root: Path, includes: list[str], mode: str, work: Path, gcc: str) -> dict:
    view = json.loads((site / 'api/presentation.json').read_text(encoding='utf-8'))['source_view']
    body_of = {item['package']: item['source'] for item in view['bodies']}
    work.mkdir(parents=True)

    def compile_body(source):
        folder = work / re.sub(r'\W', '_', source)
        folder.mkdir()
        run = subprocess.run([gcc, '-c', '-gnatc', '-' + mode, *('-I' + i for i in includes), str(root / source)],
                             cwd=folder, capture_output=True, text=True, timeout=900)
        ali = folder / (Path(source).stem + '.ali')
        return source, run.returncode, run.stderr[-400:], ali.read_text(encoding='utf-8') if ali.is_file() else ''

    with ThreadPoolExecutor(8) as pool:
        compiled = {source: rest for source, *rest in pool.map(compile_body, sorted(body_of.values()))}
    result = {'bodies': len(compiled), 'mode': mode, 'linked': 0, 'agree': 0, 'omitted': Counter(),
              'compile_failures': {s: r[1] for s, r in compiled.items() if r[0]}, 'disagree': []}
    for unit in view['files']:
        source = body_of.get(unit['package'])
        bodies = subprograms(compiled[source][2]) if source else {}
        for entry in unit['declarations']:
            if entry['kind'] not in ('function', 'procedure'):
                continue
            if 'body_line' not in entry:
                result['omitted'][entry['body_omission']] += 1
                continue
            result['linked'] += 1
            name = entry['name'].rpartition('.')[2].lower()
            found = bodies.get((Path(unit['source']).name, entry['line'], name))
            if found == (Path(entry['body_source']).name, entry['body_line']):
                result['agree'] += 1
            else:
                result['disagree'].append({'name': entry['name'], 'line': entry['line'],
                                           'published': entry['body_line'], 'gnat': found})
    result['omitted'] = dict(sorted(result['omitted'].items()))
    result['result'] = 'pass' if result['linked'] == result['agree'] and not result['compile_failures'] else 'fail'
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--include', action='append', default=[], help='source directory for the compiler')
    parser.add_argument('--mode', default='gnat2022')
    parser.add_argument('--gcc', default='gcc')
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    if args.workspace.exists():
        parser.error('workspace must be new')
    result = check(args.site.resolve(), args.source_root.resolve(), [str(Path(i).resolve()) for i in args.include],
                   args.mode, args.workspace.resolve(), args.gcc)
    print(json.dumps(result, indent=1, sort_keys=True))
    return 0 if result['result'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
