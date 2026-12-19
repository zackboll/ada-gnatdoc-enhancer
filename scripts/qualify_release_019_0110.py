#!/usr/bin/env python3
"""Qualify retained disabled-browsing profiles against both v0.1.9 engines.

The official v0.1.9 wheel and frozen feature-complete main reconstruct every
profile independently; the candidate must differ only in the exact release
version line. The optional previous (REL-022-R1) frozen main is a third,
independent historical authority with the same version-only requirement.

Without --release-candidate, the repository must be the pinned v0.1.10 release
candidate, whose runtime tree must equal frozen main apart from its two version
lines. With --release-candidate, the repository is a later revision of main,
qualified as that candidate's successor: its runtime delta from the candidate
must be exactly the reviewed classification, and its profiles meet the same
version-only requirement. In both modes the engine in this process must be the
repository's own source tree.
"""
import argparse
import json
from pathlib import Path

from compare_release_019_0110 import compare, require
from release_0110_authorities import (CANDIDATE, PREVIOUS, PREVIOUS_TREE, RELEASE, RELEASE_TREE, SUCCESSORS,
                                      check_engine, check_frozen, check_release, check_runtime, check_successor,
                                      render)


def profiles(repository, workspace, variant):
    from qualify_release_014_015 import run
    from qualify_release_017_018 import run_extra_profiles

    reports = run(repository, workspace, variant)
    run_extra_profiles(repository, workspace, variant, reports)
    return reports


def subject(repository, frozen, release=None):
    """Bind the qualification to its subject before anything is rendered."""
    check_frozen(frozen)
    identity = {'release_candidate': {'commit': RELEASE, 'tree': RELEASE_TREE}}
    if release is None:
        check_release(repository)
        check_runtime(frozen, repository)
        return {'mode': 'release-candidate', **identity}
    check_release(release)
    check_runtime(frozen, release)
    check_successor(release, repository)
    return {'mode': 'successor', **identity,
            'classified_runtime_changes': {change: sorted(files) for change, files in SUCCESSORS}}


def qualify(repository, workspace, frozen, official, previous=None, release=None):
    from ada_gnatdoc_enhancer import __version__

    require(__version__ == CANDIDATE, 'wrong candidate version')
    check_engine(repository)
    identity = subject(repository, frozen, release)
    engines = {'baseline': {'official': official}, 'feature-main': {'frozen': frozen}}
    if previous is not None:
        check_frozen(previous, PREVIOUS, PREVIOUS_TREE)
        engines['previous-main'] = {'frozen': previous}
    workspace.mkdir(parents=True, exist_ok=False)
    (workspace/'subject.json').write_text(json.dumps(identity, indent=2, sort_keys=True)+'\n')
    for authority, engine in engines.items():
        code = (f'\nimport sys; sys.path.insert(0, {str(Path(__file__).resolve().parent)!r}); '
                'from qualify_release_019_0110 import profiles; from pathlib import Path; '
                f'profiles(Path({str(repository)!r}), Path({str(workspace)!r}), {authority!r})')
        render(code, workspace, **engine)

    # The predecessor helper's "candidate" variant runs its own historical
    # comparison. Use another name, then expose the conventional layout.
    reports = profiles(repository, workspace, 'release-0110')
    (workspace/'release-0110').rename(workspace/'candidate')
    results = {}
    for name in reports:
        results[name] = {}
        for profile in ('site', 'enabled', 'none', 'symbol'):
            suffix = Path(name)/profile
            published = workspace/'candidate'/suffix
            baselines = [('official', 'official', workspace/'baseline'/suffix),
                         ('frozen', 'frozen', workspace/'feature-main'/suffix)]
            if previous is not None:
                baselines.append(('previous', 'frozen', workspace/'previous-main'/suffix))
            require(all(p.is_dir() == published.is_dir() for _, _, p in baselines), 'profile inventory differs')
            if published.is_dir():
                results[name][profile] = {label: compare(p, published, authority=authority, schema=0)
                                          for label, authority, p in baselines}
    (workspace/'release-compatibility.json').write_text(json.dumps(results, indent=2, sort_keys=True)+'\n')
    print(f'{identity["mode"]}: {sum(map(len, results.values()))} complete profiles: version-only against '
          f'{len(engines)} authorities', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('repository', 'workspace', 'frozen-main', 'official-python'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--previous-main', type=Path,
                        help='optional REL-022-R1 frozen main, replayed as an independent historical authority')
    parser.add_argument('--release-candidate', type=Path,
                        help='clean checkout of the pinned v0.1.10 release candidate; qualifies --repository '
                             'as its successor')
    args = parser.parse_args()
    qualify(args.repository.resolve(), args.workspace.resolve(), args.frozen_main.resolve(),
            args.official_python.absolute(), args.previous_main.resolve() if args.previous_main else None,
            args.release_candidate.resolve() if args.release_candidate else None)
