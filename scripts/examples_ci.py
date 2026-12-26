#!/usr/bin/env python3
"""Transfer the immutable v0.1.10 replay and assemble examples-browser evidence."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


REPLAY_REPORT = 'release-compatibility.json'
# Byte-identical in the pre-split PR and main artifacts (51731544363 and
# 51724049011). It binds all 17 v0.1.10 publications to all three authorities.
REPLAY_REPORT_SHA = '3fa253fe6a5843dc3af264624672f66d089a4807e34d531ea58c7203d95488b7'
META = 'lane.json'
MODES = ('normal', 'optimized')
LANES = {
    'replay': ('release-0110-sites/release-compatibility.json', 'release-0110-sites/subject.json'),
    'legacy-chromium': ('example-evidence/*', 'capture-evidence/*.json', 'capture-evidence/*.png',
                        'example-sites/*.json', 'historical-example-sites/*.json'),
    'independent-chromium': ('verified-example-evidence/results.json',
                             'verified-example-evidence/*.png', 'source-block-browser/browser.json'),
    'retained-normal': ('nested-retained/qualification.json',),
    'retained-optimized': ('nested-retained-optimized/qualification.json',),
    **{f'successor-{mode}': (f'historical-0110-{mode}/successor/release-compatibility.json',
                             f'historical-0110-{mode}/successor/subject.json',
                             f'historical-0110-{mode}/nested-retained/qualification.json') for mode in MODES},
    **{f'current-{mode}': (f'release-0111-{mode}/release-compatibility.json',
                           f'release-0111-{mode}/subject.json') for mode in MODES},
}
# SHA-256 of sorted relative filenames (one per line), not of screenshots.
# Includes comparison JSON, screenshots and negative-control differences.
BROWSER_PATHS = {
    'capture-evidence': '46026a9ce7461411a4f50b5300bf257dd8b91dd80b8dc9cae4dd633c9a4ac26c',
    'example-evidence': '7dd55e7fc30ee1976c0e0ccf0b4cd0e2fa5a5772bed08404fc9b840d3af3244c',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def files(root):
    """Return relative regular files, rejecting links and special entries."""
    require(root.is_dir() and not root.is_symlink(), f'invalid directory: {root}')
    inventory = {}
    for path in root.rglob('*'):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), f'invalid member: {path}')
        if path.is_file():
            inventory[path.relative_to(root).as_posix()] = digest(path)
    return inventory


def replay_hashes(root):
    report = root / REPLAY_REPORT
    require(report.is_file() and not report.is_symlink() and digest(report) == REPLAY_REPORT_SHA,
            'v0.1.10 replay does not match the archived three-authority comparison')
    expected = {}
    for name, profiles in json.loads(report.read_bytes()).items():
        for profile, comparisons in profiles.items():
            for path, value in comparisons['official']['candidate_sha256'].items():
                expected[f'candidate/{name}/{profile}/{path}'] = value
    return {REPLAY_REPORT: REPLAY_REPORT_SHA, **expected}


def verify_replay(root):
    require(replay_hashes(root) == files(root), 'v0.1.10 replay has missing, extra or changed files')


def stage_replay(root, output):
    expected = replay_hashes(root)
    output.mkdir()
    # Copy only the published files. Candidate fixture inputs, native sources,
    # worktrees, environments and the other authorities are not transferred.
    for name in expected:
        source = root / name
        parents = source.relative_to(root).parents
        require(source.is_file() and not source.is_symlink()
                and not any((root / p).is_symlink() for p in parents), f'invalid replay input: {source}')
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    verify_replay(output)


def identity():
    # Different attempts of the same workflow run may legitimately contribute
    # artifacts when GitHub reruns only failed jobs. Run ID and checkout must match.
    head, tree = subprocess.check_output(['git', 'rev-parse', 'HEAD', 'HEAD^{tree}'], text=True).splitlines()
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], check=True)
    return dict(run=os.environ['GITHUB_RUN_ID'], head=head, tree=tree)


def collect(lane, root, output, subject):
    """Stage the old upload paths for one lane, including partial failure evidence."""
    output.mkdir()
    for pattern in LANES[lane]:
        for match in root.glob(pattern):
            for source in match.rglob('*') if match.is_dir() else (match,):
                require(not source.is_symlink(), f'invalid evidence: {source}')
                if source.is_dir():
                    continue
                require(source.is_file(), f'invalid evidence: {source}')
                destination = output / source.relative_to(root)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
    (output / META).write_text(json.dumps(dict(subject, lane=lane, files=files(output)), sort_keys=True) + '\n')


def validate_layout(lane, inventory):
    paths = set(inventory)
    if lane == 'legacy-chromium':
        for prefix, expected in BROWSER_PATHS.items():
            names = sorted(path.removeprefix(prefix + '/') for path in paths if path.startswith(prefix + '/'))
            require(sha(''.join(name + '\n' for name in names).encode()) == expected,
                    f'{prefix}: incomplete or unexpected browser evidence')
            paths.difference_update(f'{prefix}/{name}' for name in names)
        expected_paths = {f'example-sites/{name}.json'
                          for name in ('baseline', 'feature-main', 'release-019', 'release-compatibility')}
        expected_paths.update(f'historical-example-sites/{name}.json' for name in ('baseline', 'candidate', 'frozen'))
    elif lane == 'independent-chromium':
        expected_paths = {'source-block-browser/browser.json', 'verified-example-evidence/results.json'}
        expected_paths.update(f'verified-example-evidence/landing-{width}-{theme}-js{js}.png'
                              for width in (390, 1280) for theme in ('dark', 'light') for js in (0, 1))
    else:
        expected_paths = set(LANES[lane])
    require(paths == expected_paths, f'{lane}: missing {sorted(expected_paths - paths)}, extra {sorted(paths - expected_paths)}')


def combine(root, output, subject):
    require(root.is_dir() and not root.is_symlink(), 'missing examples evidence artifacts')
    require({path.name for path in root.iterdir()} == {f'examples-evidence-{lane}' for lane in LANES},
            'missing or extra examples qualification lanes')
    sources = {}
    for lane in LANES:
        folder = root / f'examples-evidence-{lane}'
        actual = files(folder)
        require(META in actual, f'{lane}: missing lane manifest')
        actual.pop(META)
        require(json.loads((folder / META).read_bytes()) == dict(subject, lane=lane, files=actual),
                f'{lane}: wrong identity or missing, extra or changed evidence')
        validate_layout(lane, actual)
        for name in actual:
            source = folder / name
            require(name not in sources, f'duplicate evidence: {name}')
            if source.suffix == '.json':
                require(isinstance(json.loads(source.read_bytes()), (dict, list)), f'invalid JSON evidence: {source}')
            sources[name] = source
    output.mkdir()
    for name, source in sources.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    print(f'Assembled {len(sources)} original evidence files from {len(LANES)} qualification lanes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('collect', 'combine', 'stage-replay', 'verify-replay'):
        command = commands.add_parser(name)
        if name == 'collect':
            command.add_argument('lane', choices=LANES)
        command.add_argument('root', type=Path)
        if name != 'verify-replay':
            command.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.command == 'collect':
        collect(args.lane, args.root, args.output, identity())
    elif args.command == 'combine':
        combine(args.root, args.output, identity())
    elif args.command == 'stage-replay':
        stage_replay(args.root, args.output)
    else:
        verify_replay(args.root)


if __name__ == '__main__':
    main()