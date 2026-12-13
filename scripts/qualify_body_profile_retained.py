#!/usr/bin/env python3
"""Compare retained authentic BODY-004A publications with official v0.1.9."""
import argparse
import json
from pathlib import Path
import shutil

from ada_gnatdoc_enhancer.util import digest, sorted_json
from body_profile_compiler import Ali, check_token
from compare_release_016_017 import require
from qualify_body_navigation import BASELINE, MANIFEST, commands_overlay
from qualify_body_profile_conformance import check_official, publications

COUNTS = {'mel': 928, 'commands': 939, 'core': 240}
FIXTURE = Path(__file__).resolve().parents[1]/'tests/real-fixtures/body-navigation'


def oracle(root, compiler, rows):
    result = {}
    for row in rows:
        spec, sl, sc, name, body, bl, bc = row
        a, b = Path(spec).name, Path(body).name
        require((root/spec).read_bytes() == (compiler/'src'/a).read_bytes() and
                (root/body).read_bytes() == (compiler/'src'/b).read_bytes(), f'compiler source differs: {spec}')
        check_token(root, (spec, sl, sc), name)
        check_token(root, (body, bl, bc), name)
        Ali(compiler/'obj'/(Path(body).stem+'.ali')).completion((a, sl, sc), (b, bl, bc), name)
        require((spec, sl) not in result, 'duplicate retained oracle declaration')
        result[spec, sl] = bl
    return result


def qualify(python, workspace, compiler, names):
    workspace.mkdir(parents=True, exist_ok=False)
    identity = check_official(python, workspace, FIXTURE.parents[2])
    provenance = json.loads((FIXTURE/'provenance.json').read_bytes())
    evidence = json.loads((FIXTURE/'profile-004a-destinations.json').read_bytes())
    reports = {}
    for name in names:
        kind = 'mel' if name == 'commands' else name
        fixture = FIXTURE.parent/('search-'+kind)
        for path, sha in json.loads((fixture/'provenance.json').read_bytes())['files'].items():
            require(digest((fixture/path).read_bytes()) == sha, 'baseline fixture fingerprint mismatch')
        work = workspace/name
        root = work/'authority'; shutil.copytree(fixture/'authority', root)
        pristine = work/'pristine'; shutil.copytree(fixture/'pristine', pristine)
        for path, sha in provenance[kind]['source_files'].items():
            raw = (FIXTURE/kind/'authority'/path).read_bytes()
            require(digest(raw) == sha, 'body acquisition fingerprint mismatch')
            (root/path).write_bytes(raw)
        if name == 'commands':
            commands_overlay(FIXTURE, root, pristine, provenance[name])
        rows = evidence[name]
        independent = oracle(root, compiler/name, rows) if compiler else {(s, l): b for s, l, _, _, _, b, _ in rows}
        require(len(independent) == len(rows), 'incomplete retained destination map')
        comparisons, old, new = publications(python, root, BASELINE[kind], pristine, work, independent)
        base, final = (json.loads((site/MANIFEST).read_bytes()) for site in (old, new))
        require(base['counts']['body_operation_links'] == COUNTS[name] and
                final['counts']['body_operation_links'] == COUNTS[name]+len(independent), 'retained count changed')
        reports[name] = dict(comparisons=comparisons, released=COUNTS[name], additions=len(independent),
                             compiler_replay=compiler is not None, idempotent=True, rebuild_identical=True)
        print(name, reports[name]['released'], '+', reports[name]['additions'], flush=True)
    (workspace/'body-profile-retained.json').write_text(sorted_json(dict(release=identity, fixtures=reports)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--official-python', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--compiler', type=Path, help='Independent compiler evidence: {mel,commands,core}/{src,obj}')
    parser.add_argument('--fixture', choices=tuple(COUNTS), action='append')
    args = parser.parse_args()
    qualify(args.official_python.absolute(), args.workspace.resolve(), args.compiler, args.fixture or COUNTS)