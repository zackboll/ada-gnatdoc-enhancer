#!/usr/bin/env python3
"""Qualify the v0.1.12 candidate against both independent v0.1.11 authorities.

Authorities: the independently acquired official v0.1.11 wheel and frozen merged
main (``release_0112_authorities``). The candidate is the repository, a clean
checkout whose engine this process imports; its runtime tree must equal frozen
main apart from the two version lines.

retained   every retained disabled profile (17): version-only against both
supported  character literals and nested generic packages (schemas 0, 1, 2) and
           the schema-1 generic instances: version-only against both
matrices   the reduced authentic fixed-matrix fixtures, consecutive imports
           included: version-only against frozen main; official v0.1.11 rejects
           their records, and every difference from its publication without them
           is proven by GNAT's cross-reference (``compare_matrices``)
upgrade    a schema-1 matrix record moved to schema 2: official schema-1
           publication against the candidate's schema-2 publication
authentic  with --corpus: the same contract on compiled consumer corpora
controls   resealed and structural mutations of real outputs must be rejected
           by the stated rule; an infrastructure failure is never a detection

Writes ``release-compatibility.json``. Candidate bytes never authorize a delta.
Requires GNAT on PATH for the matrix cross-reference.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib

from compare_release_0111_0112 import (ANCHOR, CANDIDATE, INDEX, INSTANCE_LINK, MANIFEST, NAVIGATION, Oracle,
                                       compare, compare_matrices, require)
from qualify_release_0110_0111 import (ENGINE, PROFILES, character_inputs, expect, nested_inputs, profiles, reseal,
                                       sha, tree)
from release_0112_authorities import (FROZEN, OFFICIAL_SDIST, RELEASED, TREE, check_candidate, check_engine,
                                      check_frozen, check_runtime, render)


SCRIPTS = Path(__file__).resolve().parent
FLOAT32 = 'opencv.core.float32_matx3x3'
COPY = 'OpenCV.Core.Float32_Matx3x3_Conversions'
# The official v0.1.11 rejection of a schema-2 record.
REJECTION = 'empty/invalid generic qualification inventory'
# Minimal element owners, only so that GNAT can resolve the reduced fixtures' type marks.
STUBS = {
    'opencv.ads': 'with Interfaces;\npackage OpenCV is\n   pragma Pure;\n' + ''.join(
        f'   subtype {name} is Interfaces.{actual};\n' for name, actual in (
            ('UInt8_Value', 'Unsigned_8'), ('Int8_Value', 'Integer_8'), ('UInt16_Value', 'Unsigned_16'),
            ('Int16_Value', 'Integer_16'), ('Int32_Value', 'Integer_32'), ('Float32_Value', 'IEEE_Float_32'),
            ('Float64_Value', 'IEEE_Float_64'))) + 'end OpenCV;\n',
    'opencv-core.ads': ('package OpenCV.Core is\n   pragma Preelaborate;\n   type Float16_Value is private;\n'
                        '   type Mat is null record;\nprivate\n   type Float16_Value is mod 2 ** 16;\n'
                        'end OpenCV.Core;\n'),
}


def subject(repository, frozen):
    """Bind the qualification to its subject and authorities before anything is rendered."""
    check_engine(repository)
    check_frozen(frozen)
    runtime = check_runtime(frozen, repository)
    inputs = check_candidate(repository)
    return dict(candidate_version=CANDIDATE, released_version=RELEASED,
                frozen_main=dict(commit=FROZEN, tree=TREE), runtime=runtime, runtime_inputs=inputs)


def retained(repository, workspace, frozen, official):
    for label, engine in (('official', {'official': official}), ('feature-main', {'frozen': frozen})):
        render(f'\nimport sys; sys.path.insert(0, {str(SCRIPTS)!r}); from pathlib import Path\n'
               'from qualify_release_0110_0111 import profiles\n'
               f'profiles(Path({str(repository)!r}), Path({str(workspace)!r}), {label!r})\n', workspace, **engine)
    reports = profiles(repository, workspace, 'release-0112')
    results = {}
    for name in reports:
        for profile in PROFILES:
            published = workspace/'release-0112'/name/profile
            baselines = {'official': workspace/'official'/name/profile,
                         'frozen': workspace/'feature-main'/name/profile}
            require(all(p.is_dir() == published.is_dir() for p in baselines.values()), 'profile inventory differs')
            if published.is_dir():
                results[f'{name}/{profile}'] = {a: compare(p, published, authority=a, schema=0)['changed_files']
                                                for a, p in baselines.items()}
    require(len(results) == 17, 'incorrect retained profile count: %d' % len(results))
    require(all(c == [MANIFEST] for r in results.values() for c in r.values()),
            'retained delta beyond the version line')
    return results


def publish(who, engines, repository, root, config, pristine, site, schema, pin_script):
    """Publish one input with one engine and record whether it accepted it."""
    report = root/f'{site.name}.json'
    if who == 'candidate':
        namespace = {}
        exec(ENGINE, namespace)
        namespace['publish'](root, config, pristine, site, schema, repository/'scripts/pin_source_view.py', report)
    else:
        script = Path(engines[who]['frozen'])/'scripts/pin_source_view.py' if who == 'frozen' else pin_script
        render(ENGINE + f'publish({str(root)!r}, {config!r}, {str(pristine)!r}, {str(site)!r}, {schema}, '
               f'{str(script)!r}, {str(report)!r})\n', site.parent, **engines[who])
    return json.loads(report.read_text())


def extract_official_sdist(sdist, workspace):
    require(sha(Path(sdist).read_bytes()) == OFFICIAL_SDIST, 'not the official v0.1.11 sdist')
    target = workspace/'official-sdist'
    with tarfile.open(sdist) as archive:
        archive.extractall(target, filter='data')
    return target/f'ada_gnatdoc_enhancer-{RELEASED}'/'scripts/pin_source_view.py'


def supported_inputs(repository, workspace, frozen, engines, pin_script):
    """Inputs v0.1.11 already publishes: version-only against both authorities, identical pins."""
    sites = {**character_inputs(repository, frozen), **nested_inputs(repository)}
    results = {}
    for label, (source, pristine, config, _) in sites.items():
        for schema in (0, 1, 2):
            work = workspace/'supported'/f'{label}-{schema}'
            roots = {}
            for who in ('candidate', 'official', 'frozen'):
                root = roots[who] = work/who
                shutil.copytree(source, root/'src')
                (root/'project.toml').write_text(config)
                shutil.copytree(pristine, root/'site')
                outcome = publish(who, engines, repository, root, 'project.toml', pristine, root/'site', schema,
                                  pin_script)
                require(outcome['outcome'] == 'accept', f'{label}/{schema}: {who} rejected: {outcome}')
            results[f'{label}/{schema}'] = parity(roots, schema, label)
    # The schema-1 generic instances: the released import reading is retained.
    work = workspace/'supported/instances-schema1'
    roots = {}
    for who in ('candidate', 'official', 'frozen'):
        root = roots[who] = work/who
        shutil.copytree(repository/'tests/real-fixtures/generic-core', root)
        shutil.move(root/'pristine', root/'native')
        instance_settings(root)
        shutil.copytree(root/'native', root/'site')
        outcome = publish(who, engines, repository, root, 'enhancer.toml', root/'native', root/'site', 0, pin_script)
        require(outcome['outcome'] == 'accept', f'instances-schema1: {who} rejected: {outcome}')
    results['instances-schema1/0'] = parity(roots, 0, 'instances-schema1')
    return results


def parity(roots, schema, label):
    result = {}
    for authority in ('official', 'frozen'):
        if schema:
            require((roots[authority]/f'pin-{schema}.json').read_bytes() ==
                    (roots['candidate']/f'pin-{schema}.json').read_bytes(), f'{label}/{schema}: pin differs')
        result[authority] = compare(roots[authority]/'site', roots['candidate']/'site',
                                    authority=authority, schema=schema)['changed_files']
    return result


def instance_settings(root):
    """Enable incoming instance references on the reduced generic fixture."""
    path = root/'enhancer.toml'
    text = path.read_text().replace('directories = ["source"]\n',
                                    'directories = ["source"]\n\n[navigation]\nmode = "packages"\n'
                                    'symbol_bookmarks = true\ndefault_package = "OpenCV.Core"\n\n'
                                    '[presentation]\ntype_links = true\n')
    path.write_text(text + 'incoming_references = true\n')


def matrix_corpus(repository, root, *, schema):
    """The reduced authentic fixtures of the fixed-matrix tests, assembled as one corpus.

    Schema 1 keeps the historical record; schema 2 adds the other three matrices
    and the consecutive-import package.
    """
    sys.path.insert(0, str(repository/'tests'))
    from test_fixed_matrices import ACCESSOR_PAGE, DOUBLE_PAGE, FOUR

    from ada_gnatdoc_enhancer.qualification import hashes
    from ada_gnatdoc_enhancer.util import digest, sorted_json

    fixtures = repository/'tests/real-fixtures'
    shutil.copytree(fixtures/'generic-core', root)
    shutil.move(root/'pristine', root/'native')
    if schema == 2:
        record = json.loads((root/'qualification.json').read_bytes())
        record['schema_version'] = 2
        record['instances'][FLOAT32]['mat_conversion'] = COPY
        pages = {'opencv.core.float64_matx3x3': ('Float64', DOUBLE_PAGE, 3),
                 **{key: (element, page, 4) for key, (element, page) in FOUR.items()}}
        links = ''
        for key, (element, page, size) in pages.items():
            name = f'OpenCV.Core.{element}_Matx{size}x{size}'
            spec = key.replace('.', '-') + '.ads'
            shutil.copyfile(fixtures/'fixed-matrices'/spec, root/'source'/spec)
            shutil.copyfile(fixtures/'fixed-matrices'/page, root/'native/api'/page)
            record['instances'][key] = dict(
                package=name, template='opencv.core.fixed_matrices', element_type=element + '_Value',
                element_owner='opencv', dimensions=[size, size], mat_conversion=None)
            links += f'<li><a href={page} target=document-content>{name}</a>'
        shutil.copyfile(fixtures/'fixed-matrices/opencv-core-accessor.ads', root/'source/opencv-core-accessor.ads')
        shutil.copyfile(fixtures/'fixed-matrices'/ACCESSOR_PAGE, root/'native/api'/ACCESSOR_PAGE)
        links += f'<li><a href={ACCESSOR_PAGE} target=document-content>OpenCV.Core.Accessor</a>'
        index = root/'native/api/index.html'
        anchor = '>OpenCV.Core.Float32_Matx3x3</a>'
        index.write_text(index.read_text().replace(anchor, anchor + links, 1))
        record['source_sha256'] = {'source/' + p.name: digest(p.read_bytes())
                                   for p in sorted((root/'source').iterdir())}
        record['native_sha256'] = hashes(root/'native')
        (root/'qualification.json').write_text(sorted_json(record))
    instance_settings(root)
    text = (root/'enhancer.toml').read_text()
    text = re.sub(r'sha256 = "[0-9a-f]{64}"', f'sha256 = "{sha((root/"qualification.json").read_bytes())}"', text)
    (root/'enhancer.toml').write_text(text)
    (root/'plain.toml').write_text(without_instances(text))


def without_instances(text):
    plain = re.sub(r'\[generic_instances\]\n(?:[^\[\n].*\n)*\n?', '', text)
    require(plain != text and '[generic_instances]' not in plain, 'generic instance settings not removed')
    return plain


def compiled_oracle(source, work):
    """GNAT's cross-reference of the reduced fixtures, with stub element owners."""
    work.mkdir(parents=True)
    for path in sorted(source.glob('*.ads')):
        (work/path.name).write_text(STUBS.get(path.name, path.read_text(encoding='utf-8')), encoding='utf-8')
    subprocess.run(['gnatmake', '-q', '-f', '-c', '-gnatc', '-gnat2022', *sorted(p.name for p in work.glob('*.ads'))],
                   cwd=work, check=True)
    return Oracle.compiled(source, work)


def official_router(engines, workspace, *, search):
    """The instance router of the official v0.1.11 installation for this configuration."""
    target = workspace/f'official-router-{int(search)}.js'
    render('from pathlib import Path\nfrom ada_gnatdoc_enhancer.search import runtime\n'
           'from ada_gnatdoc_enhancer.theme import asset\n'
           "value = asset('gnatdoc-instance-navigation.js')\n"
           f'Path({str(target)!r}).write_bytes(runtime(value) if {search!r} else value)\n',
           workspace, **engines['official'])
    return target.read_bytes()


def matrices(repository, workspace, engines, pin_script):
    """The reduced fixed-matrix corpora against both authorities."""
    results, roots = {}, {}
    for label, schema in (('fixed-matrices', 2), ('float32-matrix', 1)):
        work = workspace/'matrices'/label
        matrix_corpus(repository, work/'corpus', schema=schema)
        for who, config, site in (('candidate', 'enhancer.toml', 'candidate'), ('frozen', 'enhancer.toml', 'frozen'),
                                  ('official', 'plain.toml', 'official-plain'),
                                  ('official', 'enhancer.toml', 'official-record')):
            root = work/'corpus'
            shutil.copytree(root/'native', work/site)
            outcome = publish(who, engines, repository, root, config, root/'native', work/site, 0, pin_script)
            roots[label, site] = work/site
            if (label, site) == ('fixed-matrices', 'official-record'):
                require(outcome == dict(outcome='reject', reason=REJECTION) and
                        tree(work/site) == tree(root/'native'),
                        f'official v0.1.11 rejection of schema 2 not reproduced: {outcome}')
            else:
                require(outcome['outcome'] == 'accept', f'{label}/{site}: {who} rejected: {outcome}')
    oracles = {label: compiled_oracle(workspace/'matrices'/label/'corpus/source', workspace/'matrices'/label/'gnat')
               for label in ('fixed-matrices', 'float32-matrix')}
    router = official_router(engines, workspace, search=False)
    for label, oracle in oracles.items():
        candidate = roots[label, 'candidate']
        results[label] = dict(
            frozen=compare(roots[label, 'frozen'], candidate, authority='frozen', schema=0)['changed_files'],
            official_without_instances=compare_matrices(roots[label, 'official-plain'], candidate, oracle=oracle,
                                                        navigation=router))
    # Schema 1 is accepted by v0.1.11: the same record stays version-only, and moving it to
    # schema 2 may only add what the compiler proves.
    results['float32-matrix']['official'] = compare(
        roots['float32-matrix', 'official-record'], roots['float32-matrix', 'candidate'],
        authority='official', schema=0)['changed_files']
    upgraded = workspace/'matrices/upgrade'
    matrix_corpus(repository, upgraded/'corpus', schema=1)
    root = upgraded/'corpus'
    record = json.loads((root/'qualification.json').read_bytes())
    record['schema_version'] = 2
    record['instances'][FLOAT32]['mat_conversion'] = COPY
    before = sha((root/'qualification.json').read_bytes())
    (root/'qualification.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')
    settings = root/'enhancer.toml'
    settings.write_text(settings.read_text().replace(before, sha((root/'qualification.json').read_bytes())))
    shutil.copytree(root/'native', upgraded/'candidate')
    outcome = publish('candidate', engines, repository, root, 'enhancer.toml', root/'native', upgraded/'candidate', 0,
                      pin_script)
    require(outcome['outcome'] == 'accept', f'schema-2 upgrade rejected: {outcome}')
    baseline = roots['float32-matrix', 'official-record']
    results['upgrade-schema1-to-schema2'] = compare_matrices(
        baseline, upgraded/'candidate', oracle=oracles['float32-matrix'],
        navigation=(baseline/NAVIGATION).read_bytes())
    return results, roots, oracles


def authentic(repository, workspace, frozen, engines, pin_script, corpora):
    """Compiled consumer corpora: a staged input, its pristine site and GNAT's objects.

    Each corpus directory holds ``input`` (qualify_fixed_matrices.stage output),
    ``pristine``, ``core/src`` and ``core/obj/development``.
    """
    from ada_gnatdoc_enhancer.config import load
    from ada_gnatdoc_enhancer.qualification import identities, preserve_native

    results = {}
    for name, corpus in sorted(corpora.items()):
        work = workspace/'authentic'/name
        pristine = corpus/'pristine'
        root = work/'input'
        shutil.copytree(corpus/'input', root)
        text = (root/'enhancer.toml').read_text()
        (root/'plain.toml').write_text(without_instances(text))
        sites = {'candidate': ('candidate', 'enhancer.toml'), 'repeated': ('candidate', 'enhancer.toml'),
                 'reconstructed': ('candidate', 'enhancer.toml'), 'frozen': ('frozen', 'enhancer.toml'),
                 'official-plain': ('official', 'plain.toml')}
        for site, (who, config) in sites.items():
            shutil.copytree(pristine, work/site)
            outcome = publish(who, engines, repository, root, config, pristine, work/site, 0, pin_script)
            require(outcome['outcome'] == 'accept', f'{name}/{site}: {who} rejected: {outcome}')
        outcome = publish('candidate', engines, repository, root, 'enhancer.toml', pristine, work/'repeated', 0,
                          pin_script)
        require(outcome['outcome'] == 'accept', f'{name}: repeated enhancement rejected: {outcome}')
        require(tree(work/'candidate') == tree(work/'repeated') == tree(work/'reconstructed'),
                f'{name}: publication is not idempotent and reproducible')
        manifest = json.loads((work/'candidate'/MANIFEST).read_bytes())
        schema = manifest.get('source_view', {}).get('schema_version', 0)
        search = 'search' in tomllib.loads(text)
        oracle = Oracle.compiled(corpus/'core/src', corpus/'core/obj/development')
        results[name] = dict(
            frozen=compare(work/'frozen', work/'candidate', authority='frozen', schema=schema)['changed_files'],
            official_without_instances=compare_matrices(
                work/'official-plain', work/'candidate', oracle=oracle,
                navigation=official_router(engines, work, search=search)),
            native=preserve_native(identities(pristine), work/'candidate',
                                   config=load(root, 'enhancer.toml'), pristine=pristine),
            linked_types=manifest['counts']['linked_types'])
    return results


def controls(repository, workspace, frozen, roots, oracles):
    """Mutations of real outputs, each rejected by the rule it breaks."""
    found = {}
    work = workspace/'controls'
    old = workspace/'feature-main/core/site'
    new = workspace/'release-0112/core/site'

    def mutated(label, source, change):
        target = work/label
        shutil.copytree(source, target)
        change(target)
        return target

    def first_page(site):
        return next(p for p in sorted((site/'api').glob('*.html')) if p.name != 'index.html')

    def edit(path, before, after):
        raw = path.read_bytes()
        require(before in raw, 'control precondition failed: '+str(path))
        path.write_bytes(raw.replace(before, after, 1))

    version = b'"enhancer_version": "0.1.12"'
    for label, message, change in (
            ('missing-file', 'publication file inventory changed', lambda s: first_page(s).unlink()),
            ('added-file', 'publication file inventory changed', lambda s: (s/'api/extra.html').write_bytes(b'')),
            ('unrelated-output-change-resealed', 'unclassified v0.1.12 publication delta',
             lambda s: (edit(first_page(s), b'</h1>', b' </h1>'), reseal(s))),
            ('manipulated-manifest-counts', 'unclassified v0.1.12 publication delta',
             lambda s: edit(s/MANIFEST, b'"public_packages": ', b'"public_packages": 1')),
            ('stale-manifest-version', 'unexpected baseline/candidate version',
             lambda s: edit(s/MANIFEST, version, b'"enhancer_version": "0.1.11"')),
            ('noncanonical-manifest', 'unclassified v0.1.12 publication delta',
             lambda s: edit(s/MANIFEST, version, b'"enhancer_version":"0.1.12"'))):
        target = mutated(label, new, change)
        expect(label, message, lambda: compare(old, target, authority='frozen', schema=0), found)

    baseline = roots['fixed-matrices', 'official-plain']
    published = roots['fixed-matrices', 'candidate']
    oracle = oracles['fixed-matrices']
    router = (workspace/'official-router-0.js').read_bytes()
    sys.path.insert(0, str(repository/'tests'))
    from test_fixed_matrices import ACCESSOR_PAGE, DOUBLE_PAGE, IMPORTABLE

    accessor = 'api/' + ACCESSOR_PAGE
    text = (published/accessor).read_text()
    single = IMPORTABLE[4][2]
    link = next(m[0] for m in INSTANCE_LINK.finditer(text) if m[1].startswith(single))
    summary = 'api/' + single

    def page(name, before, after):
        return lambda s: (edit(s/name, before.encode(), after.encode()), reseal(s))

    matrix_cases = (
        ('duplicated-link', 'unclassified v0.1.12 publication delta', page(accessor, link, link + link)),
        ('dropped-link', 'instance links are not those GNAT resolves',
         page(accessor, link, link.partition('>')[2].rpartition('<')[0].replace(
             '.', '<span class="ada-operator">.</span>'))),
        ('fabricated-link', 'instance link outside a declaration',
         page(accessor, 'Accepts the Float32_Matx3x3 value',
              'Accepts the ' + link.partition('>')[0] + '>Float32_Matx3x3</a> value')),
        ('swapped-precision', 'wrong instance destination', page(accessor, link, link.replace(single, DOUBLE_PAGE))),
        ('wrong-identity', 'instance links are not those GNAT resolves',
         page(accessor, link, link.replace('float32_matx3x3', 'float64_matx3x3'))),
        ('changed-declaration-text', 'unclassified v0.1.12 publication delta',
         page(accessor, 'Use_Float32_Matx3x3', 'Use_Float32_Matx3x9')),
        ('swapped-summary-template', 'instance summary is not the one the sources determine',
         lambda s: (edit(s/summary, b'Instantiated Members', b'Instantiated Member'), reseal(s))),
        ('moved-copy-ownership', 'instance summary is not the one the sources determine',
         page('api/' + DOUBLE_PAGE, '</section>',
              '<p>The separate <a href="' + single + '">' + COPY + '</a> package copies.</p></section>')),
        ('altered-index-metadata', 'index differs beyond the verified instance metadata',
         page(INDEX, single + '#' + ANCHOR, DOUBLE_PAGE + '#' + ANCHOR)),
        ('altered-router', 'navigation is not the official v0.1.11 instance router',
         lambda s: (edit(s/NAVIGATION, b'function', b'function  '), reseal(s))),
        ('altered-asset', 'unclassified v0.1.12 publication delta',
         lambda s: (edit(s/'api/gnatdoc.css', b'{', b'{ '), reseal(s))),
        ('inflated-link-count', 'manifest counts are not those of the verified publication',
         lambda s: edit(s/MANIFEST, b'"linked_types": ', b'"linked_types": 1')))
    for label, message, change in matrix_cases:
        target = mutated(label, published, change)
        expect(label, message,
               lambda: compare_matrices(baseline, target, oracle=oracle, navigation=router), found)
    # A link the official v0.1.11 schema-1 publication had may never be lost.
    released = roots['float32-matrix', 'official-record']
    target = mutated('lost-released-link', roots['float32-matrix', 'candidate'], lambda s: None)
    donor = next((p, m[0]) for p in sorted((released/'api').glob('*.html'))
                 for m in INSTANCE_LINK.finditer(p.read_text()))
    relative = donor[0].relative_to(released).as_posix()
    edit(target/relative, donor[1].encode(),
         donor[1].partition('>')[2].rpartition('<')[0].replace('.', '<span class="ada-operator">.</span>').encode())
    reseal(target)
    expect('lost-released-link', 'instance links are not those GNAT resolves',
           lambda: compare_matrices(released, target, oracle=oracles['float32-matrix'],
                                    navigation=(released/NAVIGATION).read_bytes()), found)
    found.update(runtime_controls(repository, work/'runtime', frozen))
    return found


def runtime_controls(repository, work, frozen):
    """Committed copies of the candidate runtime with one unclassified change each."""
    from release_0110_authorities import check_inputs

    found = {}
    package = 'src/ada_gnatdoc_enhancer'

    def copy(label, change):
        root = work/label
        shutil.copytree(repository/package, root/package, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copyfile(repository/'pyproject.toml', root/'pyproject.toml')
        change(root)
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(root), '-c', 'user.name=control', '-c', 'user.email=control@invalid',
                        '-c', 'commit.gpgsign=false', 'commit', '-q', '-m', label], check=True)
        return root

    def append(name, data):
        return lambda r: (r/name).write_bytes((r/name).read_bytes() + data)

    check_runtime(frozen, copy('unchanged', lambda root: None))
    for label, message, change in (
            ('unclassified-runtime-change', f'unclassified runtime package delta: {package}/instance_references.py',
             append(package+'/instance_references.py', b'\n')),
            ('added-runtime-module', 'runtime package inventory changed',
             lambda r: (r/package/'extra.py').write_text('X = 1\n')),
            ('removed-runtime-module', 'runtime package inventory changed',
             lambda r: (r/package/'nested_packages.py').unlink()),
            ('version-not-advanced', 'unclassified runtime package delta: pyproject.toml',
             lambda r: (r/'pyproject.toml').write_text(
                 (r/'pyproject.toml').read_text().replace(CANDIDATE, RELEASED))),
            ('extra-version-change', f'unclassified runtime package delta: {package}/__init__.py',
             append(package+'/__init__.py', b'# 0.1.12\n'))):
        root = copy(label, change)
        expect(label, message, lambda: check_runtime(frozen, root), found)
    stale = copy('uncommitted-runtime-input', lambda root: None)
    (stale/package/'stray.py').write_text('X = 1\n')
    expect('uncommitted-runtime-input', 'unexpected runtime input', lambda: check_inputs(stale), found)
    return found


def stale_pin_controls(workspace):
    """A pin changed after review, and a carried-over v0.1.11 manifest, are refused without mutation."""
    from ada_gnatdoc_enhancer.config import load
    from ada_gnatdoc_enhancer.pipeline import verify

    found = {}
    source = workspace/'supported/character-literals-2/candidate'
    root = workspace/'controls/stale-pin'
    shutil.copytree(source, root)
    data = json.loads((root/'site'/MANIFEST).read_bytes())['source_view']['native_evidence']
    pin = root/data['native_manifest']
    pin.write_bytes(pin.read_bytes().replace(b'}', b' }', 1))
    text = (root/'project.toml').read_text() + ''.join(
        f'\n[source_view]\nschema_version = 2\nmode = "{data["mode"]}"\nnative_manifest = "{pin.name}"\n'
        f'native_manifest_sha256 = "{data["native_manifest_sha256"]}"\n')
    (root/'pinned.toml').write_text(text)
    before = tree(root/'site')
    expect('stale-native-pin', 'native source-view evidence hash mismatch', lambda: load(root, 'pinned.toml'), found)
    carried = workspace/'controls/carried-manifest'
    shutil.copytree(workspace/'supported/character-literals-0/candidate', carried)
    (carried/'site'/MANIFEST).write_bytes(
        (workspace/'supported/character-literals-0/official/site'/MANIFEST).read_bytes())
    config = load(carried, 'project.toml')
    published = tree(carried/'site')
    expect('carried-v0111-manifest', 'presentation schema/tool/project mismatch',
           lambda: verify(config, carried/'site'), found)
    require(tree(root/'site') == before and tree(carried/'site') == published, 'a rejected control mutated output')
    return found


def qualify(repository, workspace, frozen, official, official_sdist, corpora=None):
    identity = subject(repository, frozen)
    workspace.mkdir(parents=True, exist_ok=False)
    (workspace/'subject.json').write_text(json.dumps(identity, indent=2, sort_keys=True)+'\n')
    pin_script = extract_official_sdist(official_sdist, workspace)
    engines = {'official': {'official': official}, 'frozen': {'frozen': frozen}}
    report = dict(subject=identity, optimized=bool(sys.flags.optimize))
    report['retained'] = retained(repository, workspace, frozen, official)
    print(f'retained: {len(report["retained"])} profiles version-only against official v0.1.11 and frozen main',
          flush=True)
    report['supported'] = supported_inputs(repository, workspace, frozen, engines, pin_script)
    print(f'supported inputs: {len(report["supported"])} publications version-only against both', flush=True)
    report['matrices'], roots, oracles = matrices(repository, workspace, engines, pin_script)
    print(f'matrices: {len(report["matrices"])} contracts verified against GNAT', flush=True)
    if corpora:
        report['authentic'] = authentic(repository, workspace, frozen, engines, pin_script, corpora)
        print(f'authentic: {len(report["authentic"])} compiled corpora verified', flush=True)
    report['controls'] = controls(repository, workspace, frozen, roots, oracles)
    report['controls'].update(stale_pin_controls(workspace))
    print(f'controls: {len(report["controls"])} mutations rejected by their stated rule', flush=True)
    # The subject is re-checked after rendering: the qualification wrote nothing into it.
    require(subject(repository, frozen)['runtime'] == identity['runtime'], 'subject changed during qualification')
    check_candidate(repository)
    (workspace/'release-compatibility.json').write_text(json.dumps(report, indent=1, sort_keys=True)+'\n')
    print('RELEASE-0112-QUALIFIED', flush=True)


def corpus_argument(value):
    name, separator, path = value.partition('=')
    if not separator or not re.fullmatch('[a-z0-9-]+', name):
        raise argparse.ArgumentTypeError('expected NAME=DIRECTORY')
    return name, Path(path).resolve()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('repository', 'workspace', 'frozen-main', 'official-python', 'official-sdist'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--corpus', type=corpus_argument, action='append', default=[],
                        help='NAME=DIRECTORY of a compiled authentic matrix corpus')
    args = parser.parse_args()
    qualify(args.repository.resolve(), args.workspace.resolve(), args.frozen_main.resolve(),
            args.official_python.absolute(), args.official_sdist.resolve(), dict(args.corpus))
