"""Assemble the tracked results.json summary from disposable workspace evidence."""
import hashlib
import json
import os
from pathlib import Path

W = Path(os.environ['BODY003_WORKSPACE'])
OUT = Path(__file__).resolve().parents[1]
IDS = {'enclosing-abbreviation': 'E1', 'package-renaming': 'E2', 'literal-defaults': 'E3', 'name-defaults': 'E4',
       'class-wide': 'E5', 'access-subprogram': 'E6', 'aliased': 'E7', 'local-instance': 'E8',
       'use-visibility': 'E9', 'conformance-exclusion': 'E10'}


def load(name):
    return json.loads((W/name).read_bytes())


def sha(path):
    return hashlib.sha256((W/path).read_bytes()).hexdigest()


ext, proj, ret, retc = load('extensions.json'), load('projection.json'), load('retained.json'), load('retained-compiler.json')
tc, exposure, base = load('typecheck.json'), load('exposure.json'), load('baseline.json')['summary']
results = dict(
    schema=1,
    identities=dict(
        release=dict(tag='v0.1.9', commit='39198ef71aa15b1b237c26742cd2bcf98d1ba008',
                     tree='706f983f337fbb53949f264e2bad897f836d0610',
                     wheel_sha256=sha('release/ada_gnatdoc_enhancer-0.1.9-py3-none-any.whl'),
                     sdist_sha256=sha('release/ada_gnatdoc_enhancer-0.1.9.tar.gz'),
                     wheel_content_equals_release_tree_src=True),
        mel=dict(commit='e108396b95d3d8515618fd34087cb31632f47a70', tree='6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027'),
        tools=dict(gnat='GNAT 16.1.0', gnatmake='GNATMAKE 16.1.0', gprbuild='GPRBUILD 26.0.0 (2026-04-15)',
                   gnatdoc='GNATdoc 26.0.0 (20260415)', python='3.13.16'),
        independent_auditor=dict(source='MEL docs/tools at e108396 plus the retained BODY-002 expression overlay',
                                 body_profiles_sha256=sha('auditors/body_profiles.py'))),
    baseline=dict(callables=base['callables'], direct=base['direct'], omissions=base['omissions'],
                  overload_destinations=base['overload_destinations'],
                  independent_disagreements=base['disagreements'], ordinary=403, expression=591,
                  reasons=base['reasons'], official_presentation_sha256=base['presentation_sha256']),
    single_extension={IDS[k]: dict(name=k, added=v['added'], shadow_regressions=v['shadow_regressions'])
                      for k, v in ext['single'].items()},
    leave_one_out={IDS[k]: v for k, v in ext['leave_one_out'].items()},
    tiers={t: dict(flags=[IDS[f] for f in v['flags']], added=v['added'], direct=v['direct'], omissions=v['omissions'],
                   shadow_regressions=v['shadow_regressions'],
                   forms={f: sum(1 for a in v['additions'] if a['form'] == f) for f in ('body', 'expression')},
                   publication={k: proj[t][k] for k in (
                       'files', 'changed_files', 'unchanged_files', 'transitions', 'official_manifest_sha256',
                       'candidate_manifest_sha256', 'official_tree_sha256', 'candidate_tree_sha256')})
           for t, v in ext['tiers'].items()},
    gnat_type_identity=dict(references_checked=tc['checked'], project_external=tc['external'],
                            mismatches=len(tc['mismatches'])),
    rule_exposure=exposure,
    retained_fixtures={k: dict(callables=v['callables'], released_links=v['released_links'],
                               candidates=v['candidate_additions'], shadow_regressions=v['shadow_regressions'],
                               compiler_confirmed=retc[k]['confirmed'],
                               sources_identical_to_compiled_revision=retc[k]['sources_identical'],
                               released_reasons=v['released_reasons']) for k, v in ret.items()},
    t4_changed_files=dict(proj['T4']['changed']))
(OUT/'results.json').write_text(json.dumps(results, indent=1, sort_keys=True) + '\n')
print('results.json written')
