#!/usr/bin/env python3
"""GNATDOC-PUBLICATION-002: compare the enumeration replay with GNATdoc itself.

Generates enumerations whose comments, blank lines, separators and lengths
vary (every placement of comments above literals 9 and later for 9 to 15
literals, plus seeded random layouts), has GNAT check them and the pinned
GNATdoc 26.0.0 render them, and then requires for every declaration:

* the replayed lines (`abbreviated_lines`) equal GNATdoc's lines, also for
  layouts whose rendering is not supported;
* the outcome follows from GNATdoc's text alone: a complete or validly
  abbreviated declaration keeps its existing rule, lone comma lines between
  literal 8 and the ellipsis give the lone-comma rule with that number, and
  any other text is rejected;
* a lone-comma rendering is accepted for another layout of the same literals
  only if GNATdoc renders both layouts with the same lines.

The expected outcome is computed here from text, without the enhancer's
tokenizer. Nothing outside the new workspace is written. Writes `survey.json`.
"""
from __future__ import annotations

import argparse
import html
import itertools
import json
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

from ada_gnatdoc_enhancer.inventory import public_declarations
from ada_gnatdoc_enhancer.native_html import SECTION
from ada_gnatdoc_enhancer.profiles import abbreviated_lines, reconcile
from qualify_declaration_markers import GNATDOC_SHA256, GNATDOC_VERSION, sha

LONE = 'enumeration-first-eight-last-lone-commas'
VALID = 'enumeration-first-eight-last'
# What separates a literal from the one before it: (after the comma, above the literal).
BREAKS = {
    'same line': None,
    'new line': ('', []),
    'comment': ('', ['--  Doc.']),
    'two comments': ('', ['--  Doc,', '--  more – «text», with commas;']),
    'blank line': ('', ['']),
    'spaces': ('', ['   @']),
    'trailing comment': ('  --  Tail, with ) and ;', []),
    'trailing comment and comment': ('  --  Tail.', ['--  Doc.']),
    'comment and blank line': ('', ['--  Doc.', '']),
    'trailing space': (' @', []),
    'trailing space and comment': ('  @', ['--  Doc.']),
}
COMMAS = {'attached': ',', 'spaced': '  ,', 'below': '\n      ,', 'below comment': '  --  Note.\n      ,'}


def layout(name: str, breaks: list[str], commas: list[str]) -> str:
    """Ada text of one enumeration; `breaks[i]` precedes literal i + 1."""
    text = f'   type {name} is ('
    for i, kind in enumerate(breaks):
        if BREAKS[kind] is None:
            text += ' ' if i else ''
        else:
            tail, above = BREAKS[kind]
            text += tail + '\n' + ''.join(('      ' + line if line else '') + '\n' for line in above) + '      '
        text += f'L{i + 1}' + (COMMAS[commas[i]] if i + 1 < len(breaks) else ');')
    return text.replace('@', '')


def layouts(seed: int, count: int) -> dict[str, tuple[int, str]]:
    result = {}
    for size in range(9, 16):
        for places in itertools.product((False, True), repeat=max(size - 8, 0)):
            name = f'S{size}_' + ''.join('C' if p else 'N' for p in places)
            breaks = ['comment'] * 8 + ['comment' if p else 'new line' for p in places]
            result[name] = (size, layout(name, breaks, ['attached'] * size))
    rng = random.Random(seed)
    for i in range(count):
        size = rng.randint(9, 24)
        kinds = rng.sample(sorted(BREAKS), rng.randint(1, 4))
        style = rng.choice([['attached']] * 5 + [['spaced'], ['attached', 'spaced'], ['attached', 'below'],
                                                 ['attached', 'below comment']])
        name = f'R{i}'
        breaks = [rng.choice(kinds) for _ in range(size)]
        if breaks[0] == 'same line' and rng.random() < 0.5:
            breaks[0] = 'new line'
        result[name] = (size, layout(name, breaks, [rng.choice(style) for _ in range(size)]))
    return result


def expectation(name: str, size: int, code: str) -> tuple[str | None, int]:
    """Rule and number of lone commas, from the rendered text alone."""
    squeeze = lambda text: ''.join(text.split())
    literals = [f'L{i}' for i in range(1, size + 1)]
    if size <= 10:
        return ('exact', 0) if squeeze(code) == f"type{name}is({','.join(literals)});" else (None, 0)
    expected = f"type{name}is({','.join(literals[:8] + ['…'] + literals[-1:])});"
    if squeeze(code) == expected:
        return VALID, 0
    lines = [squeeze(line) for line in code.split('\n') if line.strip()]
    stray = lines.count(',')
    if stray and ',' in lines:
        first = lines.index(',')
        if (lines[first:first + stray] == [','] * stray and lines[first - 1].endswith('L8,') and
                lines[first + stray].startswith('…,') and
                ''.join(line for line in lines if line != ',') == expected):
            return LONE, stray
    return None, 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--gnatdoc', type=Path, required=True, help='GNATdoc 26.0.0 (20260415) release binary')
    parser.add_argument('--gcc', default='gcc', help='GNAT gcc driver')
    parser.add_argument('--seed', type=int, default=2)
    parser.add_argument('--random', type=int, default=1000, help='number of random layouts')
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    if args.workspace.exists():
        parser.error('workspace must be new')
    work = args.workspace.resolve()
    (work / 'src').mkdir(parents=True)
    probe = subprocess.run([str(args.gnatdoc), '--version'], capture_output=True, text=True)
    version = (probe.stdout + probe.stderr).strip()
    if version != GNATDOC_VERSION or sha(args.gnatdoc.read_bytes()) != GNATDOC_SHA256:
        raise SystemExit(f'unqualified GNATdoc: {version}')
    chosen = layouts(args.seed, args.random)
    source = 'package Layouts is\n\n' + '\n\n'.join(text for _, text in chosen.values()) + '\n\nend Layouts;\n'
    (work / 'src/layouts.ads').write_text(source, encoding='utf-8')
    (work / 'layouts.gpr').write_text('project Layouts is\n   for Source_Dirs use ("src");\nend Layouts;\n')
    compiled = subprocess.run([args.gcc, '-c', '-gnatc', '-gnat2022', '-gnatW8', 'src/layouts.ads'], cwd=work,
                              capture_output=True, text=True, timeout=600)
    if compiled.returncode:
        raise SystemExit('GNAT rejected the generated package:\n' + compiled.stderr[-2000:])
    rendered = subprocess.run([str(args.gnatdoc), '-P', 'layouts.gpr', '--backend', 'html', '--generate', 'public',
                               '--style', 'leading', '-O', str(work / 'api')], cwd=work,
                              capture_output=True, text=True, timeout=1800)
    if rendered.returncode:
        raise SystemExit('GNATdoc failed:\n' + rendered.stderr[-2000:])
    native = {}
    for path in sorted((work / 'api').glob('*.html')):
        for match in SECTION.finditer(path.read_text(encoding='utf-8')):
            native[html.unescape(match[3])] = html.unescape(match[4])
    declarations = {d.name: d.signature for d in public_declarations(source)}
    if not (set(native) == set(declarations) == set(chosen)):
        raise SystemExit('generated, inventoried and rendered declarations differ')
    strip = lambda code: [line.strip() for line in code.split('\n') if line.strip()]
    outcomes, counts, problems = Counter(), Counter(), []
    for name, (size, _) in chosen.items():
        rule, commas = expectation(name, size, native[name])
        found = reconcile(declarations[name], native[name])
        outcomes[rule or 'rejected'] += 1
        if rule == LONE:
            counts[f'{size - 10} deleted, {commas} lone'] += 1
        if (found.rule, found.lone_commas) != (rule, commas) if found else rule is not None:
            problems.append({'layout': name, 'problem': 'outcome', 'expected': [rule, commas], 'found': repr(found)})
        if size > 10 and abbreviated_lines(declarations[name]) != strip(native[name]):
            problems.append({'layout': name, 'problem': 'replay differs from GNATdoc'})
    # Every lone-comma page against every other layout of the same literals.
    pairs = accepted = 0
    for size in range(11, 25):
        names = [name for name in chosen if chosen[name][0] == size]
        lines = {name: [line.replace(name, 'T') for line in strip(native[name])] for name in names}
        for page in names:
            if expectation(page, size, native[page])[0] != LONE:
                continue
            for name in names:
                found = reconcile(declarations[name], native[page].replace(page, name))
                pairs += 1
                accepted += found is not None
                if (found is not None) != (lines[name] == lines[page]):
                    problems.append({'layout': name, 'page': page, 'problem': 'cross outcome'})
    report = {'gnatdoc': version, 'gnatdoc_sha256': GNATDOC_SHA256, 'seed': args.seed, 'layouts': len(chosen),
              'source_sha256': sha(source.encode()), 'outcomes': dict(sorted(outcomes.items())),
              'lone_comma_counts': dict(sorted(counts.items(), key=lambda item: [int(x) for x in item[0].split() if x.isdigit()])),
              'cross_pairs': pairs, 'cross_pairs_accepted': accepted, 'problems': problems,
              'result': 'pass' if not problems and all(outcomes[r] for r in ('exact', VALID, LONE, 'rejected')) else 'fail'}
    (work / 'survey.json').write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({**report, 'problems': problems[:10]}, indent=1, ensure_ascii=False))
    return 0 if report['result'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
