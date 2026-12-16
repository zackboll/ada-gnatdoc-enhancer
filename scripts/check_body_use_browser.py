#!/usr/bin/env python3
"""Exercise all compiler-authorized E9 MEL links and their reciprocal links."""
import argparse
from pathlib import Path
import shutil

from compare_release_016_017 import require
from qualify_body_aliased_formals import fingerprint, read
from qualify_body_navigation import MANIFEST, browser


def run(candidate, work):
    work.mkdir(parents=True)
    site = work/'candidate'
    shutil.copytree(candidate/'candidate-2', site)
    shutil.copytree(candidate/'source', work/'candidate-authority')
    summary = read(candidate/'qualification.json')
    require(fingerprint(site) == summary['comparisons']['2']['candidate_sha256'], 'E9 browser publication changed')
    rows = read(candidate/'compiler-ledger.json')['destinations']
    require(len(rows) == 14 and len({r['anchor'] for r in rows}) == 14, 'incomplete E9 journey authority')
    data = read(site/MANIFEST)
    specs = {f['source']: f for f in data['source_view']['files']}
    bodies = {f['source']: f for f in data['source_view']['bodies']}
    journeys = []
    for row in rows:
        sf, sl, sc = row['specification']; bf, bl, bc = row['implementation']
        package = row['package']
        api, = [path for path, html in data['original_api_html'].items() if '<h1>'+package+'</h1>' in html]
        header = (candidate/'source'/bf).read_text().splitlines()[bl-1].strip()
        journeys.append(dict(api=api, package=package, symbol=row['name'], anchor=row['anchor'],
                             spec=specs[sf]['page'], body=bodies[bf]['page'], spec_line=sl, body_line=bl,
                             spec_column=sc, body_column=bc, profile=header,
                             expression=row['profile']['form'] == 'expression-function'))
    browser(work, {'candidate': dict(source_view=data['source_view'], journeys=journeys)},
            strict_http=True, exact_tokens=True)
    output = read(work/'body-browser.json')
    require(len(output['journeys']) == 14*8 and len(output['token_checks']) == 14*8*2 and
            len(output['checks']) == len(bodies)*8, 'incomplete E9 browser coverage')
    key = lambda row: (row['anchor'], row['width'], row['theme'], row['javascript'])
    replacements = output['replaced_restorations']
    require(len({key(r) for r in replacements}) == len(replacements) and
            {key(r) for r in replacements} <= {key(j) for j in output['journeys'] if j['search']},
            'a history replacement was not corroborated by a completed search journey')
    require(not any(output[k] for k in ('runtime_errors', 'external_requests', 'http_errors', 'failed_requests')),
            'E9 browser recorded failed/unexpected requests or runtime errors')
    ledger = read(work/'restoration-ledger.json')
    require(ledger['back_actions'] == sum(j['search'] for j in output['journeys']) and
            ledger['unmatched_failures'] == 0 and
            ledger['observed_failures'] == ledger['correlated_cancellations'] == len(replacements),
            'every observed history-restoration cancellation must be correlated by raw CDP evidence')
    return ledger


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'workspace'):
        parser.add_argument('--'+name, required=True, type=Path)
    args = parser.parse_args()
    run(args.candidate.resolve(), args.workspace.resolve())