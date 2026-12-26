#!/usr/bin/env python3
"""Record, seal and aggregate the parallel source-view CI lanes (GNATDOC-CI-001).

``step`` runs one workflow step and records its text digest and exit status.
``seal`` collects a lane's evidence, also after a failure. ``aggregate`` accepts
only the complete pinned set of lanes, steps and evidence files for one source.
Standard library only: it runs before the enhancer is installed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

STEPS = 'source-view-steps.jsonl'
EVIDENCE = 'source-view-evidence'
PREFIX = 'source-view-lane-'

# SHA-256 of each step's exact text, in workflow order. Changing, dropping or
# reordering a qualification command requires a reviewed change here as well.
SETUP = (
    '3ae2542665b007aa305677b78d586b13de907dc799dcc41260df9b25beedf303',  # enhancer and Chromium
    'eaf77c87e65a640901032f66845752dcded0974985bcecfc6c18f4618c7cccd5',  # pinned authorities
    '3bd4e46555ecf2f8399562367671806a0c95736dd046bc3e28b8fc2661540d43',  # GNAT
)


def lane(count, names, steps, files):
    """``count`` and ``names`` (SHA-256 of the sorted list) pin the evidence inventory."""
    return dict(count=count, names=names, steps=steps, files=files)


LANES = {
    'compiler': lane(8, 'ae485667fe5716b1cb078c804594533ddfbd795a37d327ba9e65930a49deabcd', (
        'c222537bd7c35e5e3977cf40f6c0d4fe623bcc01fed37e3072178d656f72ca8c',  # expression controls
        '1cc5ae59888f5e8eb5b75f1e57a7161194f29169d491d2f3a4a71a4380fe001c',  # language modes
        'a5245e2534e95e7fefcfc27678edc386ff695e4d3cce91e814c3f57a57e369b4',  # renamings
        'c434ae4d0fb4fd43cff072cfd029fe2a5934650bc515d41604ae87bebe712c76',  # historical expressions
        '31b454093c575187b99f406359807ad80c2fa50279f279e99bd1fcb4f77c6ec4',  # published release expressions
        'cf51f65f0b900b8a83711b0d0c0d188aab4a46178c18853111f8a8ad5c36fc8d',  # security and mutations
    ), ('expression-compatibility*/expression-compatibility.json',
        'expression-candidate*/expression-compatibility.json')),
    'body': lane(655, 'dbc417eb69f71b1946787a2c6a4738f03bffd80da99a14f33a8170b88f535be4', (
        '42c15c6e36f86addf85855a157af568b98f969c102a5eeaac4aef93a61083cd0',  # BODY-004A
        'e066143ea002d15e3ff620643f99c96a6f175bd47eddbda3fd076a1d6b0d51fd',  # BODY-004B
        '294221c193b13464457ed304fd7bda7c444712303bf673e862cf0313db1e835c',  # BODY-004C
        'd10614a5b9a77d4a54f07739dd97459df2f5bfa25db437e1fa6bb31ec792ccad',  # frozen BODY-005
        '8834f1aa6c792ad4319f27c17f30c2be022efc882619e618f48a1d1bbcf1c449',  # candidate BODY-005
        '12347c9cd2ab130087c81deaeecc5ac2f0b5b526c3164cf72c881bc3d832c3fe',  # BODY-006
    ), ('body-package-fixture*/qualification.json',
        'body-package-fixture*/compiler/ledger.json',
        'body-004c-fixture*/qualification.json',
        'body-004c-fixture*/compiler/ledger.json',
        'body-004c-fixture*/compiler/*.ali',
        'body-004c-fixture*/compiler/*/compiler.log',
        'body-004c-fixture*/private-evidence/compiler*/ledger.json',
        'body-004c-fixture*/private-evidence/compiler*/*.ali',
        'body-004c-fixture*/private-evidence/compiler*/compiler.log',
        'body-004c-fixture*/private-evidence/authority/private-dependencies.json',
        'body-004c-fixture*/private-evidence/authority/project.toml',
        'body-005-fixture*/qualification.json',
        'body-005-fixture-candidate*/private-evidence.json',
        'body-005-fixture-candidate*/private-evidence/compiler/ledger.json',
        'body-005-fixture*/compiler/compiler-ledger.json',
        'body-005-fixture*/compiler/*/compiler.log',
        'body-005-fixture*/compiler/*/*.ali',
        'body-005-fixture*/compiler/standard-*/*.ad?',
        'body-005-fixture*/compiler-valid-mutation/compiler.log',
        'body-005-fixture*/authority/*.json',
        'body-005-fixture*/standard-*/qualification.json',
        'body-profile-conformance/body-profile-conformance.json',
        'body-profile-conformance/body-browser.json',
        'body-profile-conformance/compiler/compiler.json',
        'body-profile-conformance/compiler/*.ali',
        'body-profile-conformance-optimized/body-profile-conformance.json',
        'body-profile-retained/body-profile-retained.json')),
    'historical-view': lane(11, 'a9c8fd42939cb2b322af42c49d30dc368e76777cd16c9b07e288b1987a2d769e', (
        'ab8e5b84f8b6fe4d19624a94f7fedc8221df2697e8812cf05cb2b1064efc0e10',
    ), ('historical-source-view/publication.json', 'source-view/publication.json',
        'source-view/browser.json', 'source-view/*.png')),
    'release-view': lane(3, 'a20d9dd5814bfae048745371f769b27ca0833242e6b441b93ea29c51f6978c4c', (
        'c9e99009416cba01503a27daa6544264d7bcde2a6d55c0d8c99dcfd7516d9b63',
    ), ('release-019-source-view/publication.json', 'release-0110-source-view/publication.json',
        'release-0110-source-view/browser.json')),
    'candidate-view': lane(10, '552f812a1432ab56aca7aba3cb0500c208f0a87ea0f45491722b472409739640', (
        '6792c74e571db91e93d13f6bed476bf41f173d322df0fe2758e2e8b6128e055a',
    ), ('source-view-candidate/publication.json', 'source-view-candidate/browser.json',
        'source-view-candidate/*.png')),
    'release-return': lane(7, '5f2da4a0476c165c280495f8be76ed0b3047495b29a178ffcda276a9b58ac4f4', (
        '2e7d932969e019be6bdd4c50e99fe585dc93f38f469ca0ae18641ca1abed7ee5',
    ), ('release-0110-source-return/publication.json', 'release-0110-source-return/*/browser-*.json')),
    'candidate-return': lane(55, '87ab59639d28ebd7c6aff9d405a2441242300c30b0b79032503839b29626e1e6', (
        '7fe50e36a25a8ea196cb87b4d3d528ee056e71afbdfdb450982eeeb388ecc39e',
    ), ('source-return/publication.json', 'source-return/*/browser-*.json', 'source-return/*/browser-*.png')),
    'body-navigation': lane(2, 'fbe26dc9431625a04f33b0d272884bf40540a3ac9918e6668b92fb1fb09d78da', (
        '4f1baa68fd828bf30e4cb3bb731995056456d3fa1edeadb97fc82dc4a28a7630',
    ), ('body-navigation/body-publication.json', 'body-navigation/body-browser.json')),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def text_digest(text):
    return digest(text.strip().encode())


def names_digest(names):
    return digest(''.join(name+'\n' for name in sorted(names)).encode())


def git(*words):
    return subprocess.check_output(['git', *words], text=True).splitlines()


def step(script, temp):
    """Run a step as the default Actions shell does; an interrupted step leaves no record."""
    started = time.time()
    status = subprocess.run(['bash', '-e', str(script)]).returncode
    row = dict(sha256=text_digest(Path(script).read_text()), exit=status, seconds=round(time.time()-started, 1))
    with (temp/STEPS).open('a') as log:
        log.write(json.dumps(row)+'\n')
    return status if status >= 0 else 128-status


def seal(name, temp, commit, tree, run, modified):
    """Copy whatever evidence exists, so that a failed lane stays inspectable."""
    target = temp/EVIDENCE
    (target/'files').mkdir(parents=True)
    files = {}
    for pattern in LANES[name]['files']:
        for path in temp.glob(pattern):
            relative = path.relative_to(temp).as_posix()
            copy = target/'files'/relative
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, copy)
            files[relative] = digest(copy.read_bytes())
    log = temp/STEPS
    steps = [json.loads(row) for row in log.read_text().splitlines()] if log.exists() else []
    manifest = dict(lane=name, commit=commit, tree=tree, run=run, modified=modified, steps=steps, files=files)
    (target/'manifest.json').write_text(json.dumps(manifest, indent=1, sort_keys=True)+'\n')


def check_lane(name, root, commit, tree, run):
    spec = LANES[name]
    manifest = json.loads((root/'manifest.json').read_bytes())
    require(manifest['lane'] == name, name+': evidence belongs to another lane')
    require((manifest['commit'], manifest['tree']) == (commit, tree), name+': wrong source commit or tree')
    require(manifest['run'] == run, name+': evidence belongs to another workflow run')
    require(manifest['modified'] == [], name+': tracked source was modified')
    require([row['sha256'] for row in manifest['steps']] == [*SETUP, *spec['steps']],
            name+': missing, changed or reordered qualification step')
    require(all(row['exit'] == 0 for row in manifest['steps']), name+': failed qualification step')
    files = manifest['files']
    found = {p.relative_to(root/'files').as_posix(): p for p in (root/'files').rglob('*') if not p.is_dir()}
    require(found.keys() == files.keys(), name+': evidence files differ from the manifest')
    for pattern in spec['files']:
        require(any((root/'files').glob(pattern)), name+': missing evidence: '+pattern)
    require((len(files), names_digest(files)) == (spec['count'], spec['names']),
            f'{name}: evidence inventory differs from its pin ({len(files)} files, {spec["count"]} expected)')
    for relative, path in found.items():
        data = path.read_bytes()
        require(digest(data) == files[relative], name+': evidence bytes changed: '+relative)
        if path.suffix == '.json':
            try:
                value = json.loads(data)
            except ValueError as error:
                raise ValueError(name+': malformed evidence: '+relative) from error
            require(value, name+': empty evidence: '+relative)
        elif path.suffix == '.png':
            require(data.startswith(b'\x89PNG\r\n\x1a\n'), name+': malformed evidence: '+relative)
    return manifest


def aggregate(result, lanes, output, commit, tree, run):
    require(result == 'success', 'source-view lanes did not all succeed: '+repr(result))
    present = sorted(p.name for p in lanes.iterdir()) if lanes.is_dir() else []
    require(present == sorted(PREFIX+name for name in LANES), 'wrong set of lane artifacts: '+repr(present))
    manifests = {name: check_lane(name, lanes/(PREFIX+name), commit, tree, run) for name in LANES}
    # Same layout as the former single job's artifact, plus the lane manifests.
    (output/'lanes').mkdir(parents=True)
    for name, manifest in manifests.items():
        shutil.copytree(lanes/(PREFIX+name)/'files', output, dirs_exist_ok=True)
        (output/'lanes'/(name+'.json')).write_text(json.dumps(manifest, indent=1, sort_keys=True)+'\n')
        print(f'{name}: {len(manifest["steps"])} steps, {len(manifest["files"])} evidence files, '
              f'{sum(row["seconds"] for row in manifest["steps"]):.0f} s')
    total = sum(1 for p in output.rglob('*') if p.is_file()) - len(LANES)
    require(total == sum(spec['count'] for spec in LANES.values()), 'lanes retained overlapping evidence')
    print(f'SOURCE-VIEW-QUALIFIED {commit} {tree}: {len(LANES)} lanes, {total} evidence files')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('step').add_argument('script', type=Path)
    commands.add_parser('seal').add_argument('lane', choices=LANES)
    final = commands.add_parser('aggregate')
    final.add_argument('--result', required=True)
    final.add_argument('--commit', required=True)
    final.add_argument('--lanes', type=Path, required=True)
    final.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'step':
        return step(args.script, Path(os.environ['RUNNER_TEMP']))
    commit, tree = git('rev-parse', 'HEAD', 'HEAD^{tree}')
    run = os.environ['GITHUB_RUN_ID']
    if args.command == 'seal':
        seal(args.lane, Path(os.environ['RUNNER_TEMP']), commit, tree, run,
             git('status', '--porcelain', '--untracked-files=no'))
    else:
        require(commit == args.commit, 'aggregate checked out the wrong commit')
        aggregate(args.result, args.lanes, args.output, commit, tree, run)
    return 0


if __name__ == '__main__':
    sys.exit(main())
