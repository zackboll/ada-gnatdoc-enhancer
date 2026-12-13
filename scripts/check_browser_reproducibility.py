#!/usr/bin/env python3
"""Reproduce the historical API index capture, or qualify its full legacy matrix."""
from __future__ import annotations

import argparse
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess

from browser_capture import (CAPTURE_BACKEND, capture, compare, environment, launch_options, new_context,
                             require, serve, sha, write_json)


FROZEN = {
    'baseline': '3907fa14d13a407128bebe5f7172cd0ff4f47b28dcdee9f2e0a37ba8f82741b6',
    'candidate': 'ebc2ef63bb4a0ddc7f8dc78e49074e3c73ffea1949b3bae82f30c3d66182c29b',
}
PAGES = ('index.html', 'guides/typed-access-guide.html', 'api/index.html')
CONTROLS = {
    'radius': 'border-top-right-radius: 5px !important; border-bottom-right-radius: 5px !important',
    'border': 'border-right-color: #607080 !important',
    'layout': 'width: calc(100% - 3px) !important',
    'text': None,
}


def manifest(root):
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), f'unexpected publication entry: {path}')
        if path.is_file():
            result[path.relative_to(root).as_posix()] = sha(path.read_bytes())
    return result


def frozen_inputs(workspace):
    authority = json.loads((workspace/'release-compatibility.json').read_bytes())['core-search']['site']['official']
    inputs = {}
    for side, digest in FROZEN.items():
        actual = manifest(workspace/side/'core-search/site')
        require(actual == authority[f'{side}_sha256'], f'{side}: publication differs from authority file list')
        require(sha(json.dumps(actual, sort_keys=True, separators=(',', ':')).encode()) == digest,
                f'{side}: publication differs from archived full fingerprint')
        inputs[side] = actual
    return inputs


def plan(mode):
    sequence = []

    def add(process, arrangement, sides, width, theme, js, relative='api/index.html', *, equal=True, shared=False):
        sequence.append(dict(id=f'{len(sequence):03d}', process=process, arrangement=arrangement,
                             sides=sides, width=width, theme=theme, javascript=js,
                             page=relative, equal=equal, shared=shared))

    # Three fresh processes; distribute both actual orders equally per theme.
    # Diagnostic rounds keep the same sequence when changing one parameter.
    for process in range(3):
        for theme in ('light', 'dark'):
            for i in range(10 if mode == 'qualification' else 4):
                sides = ['baseline', 'candidate'][::1 if i % 2 == 0 else -1]
                add(process, 'actual', sides, 390, theme, True)
            add(process, 'same-url', ['baseline', 'baseline'], 390, theme, True, shared=True)
            add(process, 'same-url-fresh-contexts', ['baseline', 'baseline'], 390, theme, True)
            add(process, 'independent-copies', ['baseline', 'copy'], 390, theme, True)
    if mode == 'qualification':
        for process in (3, 4):
            for width, theme, js, relative in product((1280, 390), ('light', 'dark'), (True, False), PAGES):
                sides = ['baseline', 'candidate'][::1 if process == 3 else -1]
                add(process, 'matrix', sides, width, theme, js, relative)
        for theme, control in product(('light', 'dark'), CONTROLS):
            add(5, control, ['baseline', control], 390, theme, True, equal=False)
    return sequence


def run(workspace, output, mode, procedure, backend):
    from playwright.sync_api import sync_playwright

    require(not output.is_relative_to(workspace), 'write diagnostic evidence outside the frozen workspace')
    inputs = frozen_inputs(workspace)
    output.mkdir(parents=True, exist_ok=False)
    sequence = plan(mode)
    options = launch_options(backend)
    git = subprocess.run(['git', '-C', str(Path(__file__).resolve().parent), 'rev-parse', 'HEAD', 'HEAD^{tree}'],
                         capture_output=True, text=True, timeout=10, check=True).stdout.splitlines()
    scripts = Path(__file__).resolve().parent
    source = {name: sha((scripts/name).read_bytes())
              for name in ('browser_capture.py', 'check_browser_reproducibility.py')}
    write_json(output/'plan.json', dict(procedure=procedure, options=options, head=git[0], tree=git[1],
                                       source=source, workspace=str(workspace), sequence=sequence, authority=FROZEN))
    write_json(output/'input-manifests.json', inputs)
    # Keep copies outside the archival workspace. Only disposable controls are edited.
    publications = output/'publications'
    publications.mkdir()
    for side in ['baseline', 'candidate', 'copy'] + (list(CONTROLS) if mode == 'qualification' else []):
        source = 'candidate' if side == 'candidate' else 'baseline'
        dest = publications/side/'core-search/site'
        shutil.copytree(workspace/source/'core-search/site', dest)
        require(manifest(dest) == inputs[source], f'copy fingerprint mismatch: {side}')
        if side in CONTROLS:
            page = dest/'api/index.html'
            original = page.read_text()
            if CONTROLS[side]:
                changed = original.replace('</head>', f'<style>#package-search {{{CONTROLS[side]}}}</style></head>', 1)
            else:
                changed = original.replace('>Search documentation<', '>Find documentation<', 1)
            require(original != changed, f'{side}: mutation did not apply')
            page.write_text(changed)
            changed_manifest = manifest(dest)
            require([name for name in changed_manifest if changed_manifest[name] != inputs[source][name]]
                    == ['api/index.html'], f'{side}: unexpected mutated files')
            write_json(output/f'{side}-control-manifest.json', changed_manifest)

    reports = []
    with serve(publications) as base, sync_playwright() as playwright:
        for process in sorted({case['process'] for case in sequence}):
            browser = playwright.chromium.launch(**options)
            try:
                write_json(output/f'environment-{process}.json', environment(browser, options))
                for case in (case for case in sequence if case['process'] == process):
                    results, order = [], []
                    settings = (case['width'], case['theme'], case['javascript'])
                    legacy = procedure == 'legacy'
                    context = None
                    try:
                        for i, side in enumerate(case['sides']):
                            if context is None:
                                context = new_context(browser, *settings, legacy=legacy)
                            identity = f"{case['id']}-{i}-{side}"
                            order.append(identity)
                            url = f"{base}/{side}/core-search/site/{case['page']}"
                            results.append(capture(context, url, output/f'{identity}.png', width=settings[0],
                                                   theme=settings[1], javascript=settings[2], identity=identity,
                                                   legacy=legacy))
                            if not case['shared']:
                                context.close()
                                context = None
                    finally:
                        if context is not None:
                            context.close()
                    report = compare(output, case['id'], results, order, equal=case['equal'])
                    if report['passed'] and case['arrangement'] == 'radius':
                        # A rejection elsewhere on the page is not evidence of
                        # sensitivity to the historical rounded-right border.
                        from PIL import Image

                        with Image.open(output/report['difference']['difference_image']) as difference:
                            if difference.crop((356, 86, 359, 115)).getbbox() is None:
                                report.update(passed=False, error='radius control missed the historical border pixels')
                                write_json(output/f"{case['id']}-comparison.json", report)
                    reports.append(dict(case, passed=report['passed'],
                                        screenshot_bytes_equal=report['screenshot_bytes_equal'],
                                        error=report.get('error'), difference=report.get('difference')))
                    write_json(output/'results.json', reports)
            finally:
                browser.close()
    require(len(reports) == len(sequence) and all(report['passed'] for report in reports),
            f'{sum(report["passed"] for report in reports)}/{len(sequence)} predetermined comparisons passed: {output}')
    print(f'{len(reports)}/{len(sequence)} predetermined comparisons passed: {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mode', choices=('diagnostic', 'qualification'), required=True)
    parser.add_argument('--procedure', choices=('legacy', 'ready'), default='ready')
    parser.add_argument('--backend', choices=('default', 'software', 'software-compositor', 'existing-surface',
                                              'single-raster-thread', 'no-partial-raster', 'single-threaded-compositor',
                                              'all-compositor-stages', 'no-skia-runtime-opts', 'full-chromium'),
                        default=CAPTURE_BACKEND)
    args = parser.parse_args()
    run(args.workspace.resolve(), args.output.resolve(), args.mode, args.procedure, args.backend)