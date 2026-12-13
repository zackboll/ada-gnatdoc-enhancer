#!/usr/bin/env python3
"""Chromium journeys on an independently qualified BODY-004B MEL publication."""
import argparse
import json
from pathlib import Path
import shutil

from ada_gnatdoc_enhancer.util import digest
from compare_release_016_017 import require
from qualify_body_navigation import MANIFEST, browser


def run(replay, work):
    work.mkdir(parents=True)
    ledger = json.loads((replay/'compiler-ledger.json').read_bytes())['destinations']
    prior = json.loads((replay/'authorized-destinations.json').read_bytes())
    official = json.loads((replay/'official-identity.json').read_bytes())['calls']
    qualification = json.loads((replay/'body-package-mel.json').read_bytes())
    site = work/'candidate'
    shutil.copytree(replay/'candidate-2', site)
    shutil.copytree(replay/'source', work/'candidate-authority')
    data = json.loads((site/MANIFEST).read_bytes())
    hashes = qualification['comparisons']['2']['frozen']['candidate_sha256']
    require(hashes == {f.relative_to(site).as_posix(): digest(f.read_bytes()) for f in site.rglob('*') if f.is_file()},
            'browser input is not the qualified candidate publication')
    spec = {f['source']: f for f in data['source_view']['files']}
    bodies = {b['source']: b for b in data['source_view']['bodies']}
    new = {(r['package'], r['name'], r['specification'][1]): r for r in ledger}
    selected = []
    # Pick an enclosing-name expression, a body renaming, one instance
    # ordinary and expression, and two overloads of the same name.
    for name in ('Status_At', 'As_Channel', 'Submit_BIT_Clear_Faults', 'Create_Ambiguity_Group'):
        selected.append(next(r for r in ledger if r['name'] == name))
    overloads = [r for r in new.values() if r['package'] == 'AMS.MEL.Status' and r['name'] == 'Component_ID']
    require(len(overloads) >= 2, 'missing compiler-qualified overload controls')
    selected.extend(overloads[:2]); selected.append(prior[0])
    old = next(e for e in official.values() if e['kind'] == 'procedure' and 'body_line' in e)
    selected.append(dict(name=old['name'].rsplit('.', 1)[1], anchor=old['anchor'],
                         specification=(old['source'], old['line']), implementation=(old['body_source'], old['body_line'])))
    journeys = []
    for row in selected:
        sf, sl, *_ = row['specification']; bf, bl, *_ = row['implementation']
        package = spec[sf]['package']
        native = next(path for path, raw in data['original_api_html'].items() if '<h1>'+package+'</h1>' in raw)
        header = (replay/'source'/bf).read_text().splitlines()[bl-1].strip()
        journeys.append(dict(api=native, package=package, symbol=row['name'], anchor=row['anchor'],
                             spec=spec[sf]['page'], body=bodies[bf]['page'], spec_line=sl, body_line=bl,
                             expression=row.get('profile', {}).get('form') == 'expression-function', profile=header))
    browser(work, {'candidate': dict(source_view=data['source_view'], journeys=journeys)}, strict_http=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    a = parser.parse_args()
    run(a.replay.resolve(), a.workspace.resolve())