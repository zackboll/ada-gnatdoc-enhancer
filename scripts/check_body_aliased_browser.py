#!/usr/bin/env python3
"""Exercise independently authorized BODY-004C MEL destinations in Chromium."""
import argparse
import json
from pathlib import Path
import shutil

from compare_release_016_017 import require
from qualify_body_aliased_formals import fingerprint, read
from qualify_body_navigation import MANIFEST, browser


def run(candidate, historical, work):
    work.mkdir(parents=True)
    site = work/'candidate'; shutil.copytree(candidate/'candidate-2', site)
    shutil.copytree(candidate/'source', work/'candidate-authority')
    data = read(site/MANIFEST)
    expected = read(candidate/'qualification.json')['comparisons']['2']['candidate_sha256']
    require(fingerprint(site) == expected, 'Chromium input differs from E7-qualified publication')
    additions = read(candidate/'compiler-ledger.json')['destinations']
    previous = read(historical/'compiler-ledger.json')['destinations']
    ordinary = next(r for r in previous if r['name'] == 'As_Channel')
    expression = next(r for r in previous if r['name'] == 'Status_At')
    specs = {f['source']: f for f in data['source_view']['files']}
    bodies = {f['source']: f for f in data['source_view']['bodies']}
    journeys = []
    for row in [*additions, ordinary, expression]:
        sf, sl, _ = row['specification']; bf, bl, _ = row['implementation']
        package = row['package']
        native, = [n for n, html in data['original_api_html'].items() if '<h1>'+package+'</h1>' in html]
        header = (candidate/'source'/bf).read_text().splitlines()[bl-1].strip()
        journeys.append(dict(api=native, package=package, symbol=row['name'], anchor=row['anchor'],
                             spec=specs[sf]['page'], body=bodies[bf]['page'], spec_line=sl, body_line=bl,
                             expression=row['profile']['form'] == 'expression-function', profile=header))
    require(len(additions) == 2 and all(r['name'] == 'Close' for r in additions), 'incomplete browser authority')
    browser(work, {'candidate': dict(source_view=data['source_view'], journeys=journeys)}, strict_http=True)
    result = json.loads((work/'body-browser.json').read_text())
    require(len(result['journeys']) == 32 and len(result['checks']) == 8*len(bodies), 'incomplete Chromium matrix')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'historical', 'workspace'):
        parser.add_argument('--'+name, type=Path, required=True)
    a = parser.parse_args()
    run(a.candidate.resolve(), a.historical.resolve(), a.workspace.resolve())