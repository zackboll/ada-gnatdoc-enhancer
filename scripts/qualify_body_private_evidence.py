"""End-to-end R1 input authorization with an Ada private-child fixture."""
import shutil
import subprocess
from dataclasses import replace
from json import dumps

from ada_gnatdoc_enhancer import __version__
from ada_gnatdoc_enhancer.body_destinations import AMBIGUOUS
from ada_gnatdoc_enhancer.config import load
from ada_gnatdoc_enhancer.errors import EnhancementError
from ada_gnatdoc_enhancer.pipeline import enhance, verify
from ada_gnatdoc_enhancer.util import digest, sorted_json
from body_package_compiler import CrossReferences, helper_profile, profiles, sha
from compare_body_aliased_formals import compare
from compare_release_016_017 import require
from pin_source_view import pin_supplemental
from qualify_body_aliased_formals import (MANIFEST, REPOSITORY, audit_distinct, calls, expect_rejection, fingerprint,
                                          fixture_acquisition, options_for, read, reconciliation)
from qualify_body_package_mel import render


FIXTURE = REPOSITORY/'tests/fixtures/body-private-evidence'
PRIVATE = 'src/library-secret.ads'
SPEC, BODY = 'library-leases.ads', 'library-leases.adb'
PIN = 'private-dependencies.json'
CONFIG = '''schema_version = 1
project = "Private child evidence qualification"
[sources]
directories = ["src"]
packages = ["Library", "Library.Leases"]
[search]
schema_version = 1
mode = "documentation"
'''


def with_pin(config, options, supplemental=None):
    text = config + '\n[source_view]\n'
    text += ''.join(f'{k} = {dumps(v)}\n' for k, v in options.items())
    if supplemental is not None:
        text += '\n[source_view.supplemental_evidence]\n'
        text += ''.join(f'{k} = "{v}"\n' for k, v in supplemental.items())
    return text


def compile_private(work, source=FIXTURE):
    work.mkdir()
    command = ['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', str(source/BODY)]
    result = subprocess.run(command, cwd=work, capture_output=True, text=True)
    (work/'compiler.log').write_text(repr(command)+'\n'+result.stdout+result.stderr)
    require(result.returncode == 0, 'private-child fixture did not compile')
    paths = {p.name: p for p in source.glob('*.ad?')}
    ali = CrossReferences(work/'library-leases.ali', paths)
    blocker = helper_profile(ali, (BODY, 4, 14), 'Close')
    rows = []
    for spec, body, type_line, name in ((7, 14, 4, 'frame_lease'), (8, 9, 5, 'navigation_request')):
        record = profiles(ali, (SPEC, spec, 14), (BODY, body, 14), 'Close')
        row = dict(anchor=digest(str(spec).encode()), name='Close', specification=('src/'+SPEC, spec, 14),
                   implementation=('src/'+BODY, body, 14), omission=AMBIGUOUS[1], profile=record, blocker=blocker,
                   spec_identity='library.leases.'+name)
        audit_distinct(row, (SPEC, type_line, 9), ('library-secret.ads', 3, 9), ('library-secret.ads', 1, 25))
        rows.append(row)
    report = dict(destinations=rows, source_sha256={n: sha(p) for n, p in paths.items()},
                  ali_sha256=sha(work/'library-leases.ali'))
    (work/'ledger.json').write_text(sorted_json(report))
    return report


def reject(operation, reason):
    try:
        operation()
    except EnhancementError as error:
        require(reason in str(error), 'unexpected private evidence rejection: '+str(error))
        return str(error)
    raise ValueError('accepted invalid private evidence: '+reason)


def qualify(work, interpreters=None, *, compiler=True, source_returns=False):
    work.mkdir()
    root = work/'authority'; shutil.copytree(FIXTURE, root/'src')
    config_file = root/'project.toml'; config_file.write_text(CONFIG)
    native = fixture_acquisition(work/'native', FIXTURE, [('Library', 'library.ads', ()),
        ('Library.Leases', SPEC, [(4, 4, 'Frame_Lease'), (5, 5, 'Navigation_Request'),
                                  (7, 7, 'Close'), (8, 8, 'Close'), (9, 9, 'Retained')])])
    expected = ((7, 14, 'frame_lease'), (8, 9, 'navigation_request'))
    # The independent compiler ledger authorizes qualification. The portable
    # runtime test uses only the explicitly stated fixture expectation.
    ledger = compile_private(work/'compiler') if compiler else None
    options = options_for(root, config_file.name, native, 2)
    pin = pin_supplemental(root, config_file.name, options['native_manifest'], options['native_manifest_sha256'],
                           root/PIN, [PRIVATE])
    original_pin = (root/PIN).read_bytes()
    published = {}
    for label, supplemental in (('historical', None), ('reviewed', pin), ('rebuilt', pin)):
        config_file.write_text(with_pin(CONFIG, options, supplemental))
        config = load(root, config_file.name)
        site = work/label; shutil.copytree(native, site)
        enhance(config, site); verify(config, site)
        published[label] = site
        manifest = read(site/MANIFEST)
        require(manifest['source_view'].get('supplemental_evidence') == supplemental and
                manifest['source_view']['native_evidence'] == options, 'incorrect publication evidence identity')
        for spec, body, _ in expected:
            row = calls(site)[digest(str(spec).encode())]
            require((row.get('body_line'), row.get('body_omission')) == ((body, None) if supplemental else AMBIGUOUS),
                    'incorrect private-dependent destination')
        require(all('library-secret' not in n and b'PRIVATE_DEPENDENCY_TEXT_MUST_NOT_BE_PUBLISHED' not in (site/n).read_bytes()
                    and b'Only_In_Secret' not in (site/n).read_bytes() for n in fingerprint(site)),
                'private declaration or source leaked into publication')
    require(fingerprint(published['reviewed']) == fingerprint(published['rebuilt']), 'authorized rebuild differs')
    config = load(root, config_file.name)
    prior = calls(published['historical'])
    stages = reconciliation(config, prior, prior, prior, ledger['destinations']) if compiler else {}
    comparisons = {}
    if interpreters:
        config_file.write_text(CONFIG)
        for schema in (0, 1, 2):
            opted = options if schema == 2 else options_for(root, config_file.name, native, schema)
            backlinks = None
            if source_returns:
                from qualify_source_return import configured_authority
                backlinks = configured_authority(root, native, opted)
            current = published['reviewed'] if schema == 2 else work/f'candidate-{schema}'
            if schema != 2:
                shutil.copytree(native, current)
                settings = replace(load(root, config_file.name), source_view=opted)
                enhance(settings, current); verify(settings, current)
            comparisons[schema] = {}
            for label, python in interpreters.items():
                prior_site = work/f'{label}-{schema}'; shutil.copytree(native, prior_site)
                render(python, work, root, config_file.name, opted, load(root, config_file.name), prior_site)
                comparisons[schema][label] = compare(prior_site, current, schema=schema,
                    authorized=ledger['destinations'] if schema == 2 else (), supplemental=pin if schema == 2 else None,
                    release=None if __version__ == '0.1.9' else __version__, backlinks=backlinks)
        forged_pin = dict(pin, sha256='0'*64)
        expect_rejection(lambda: compare(work/'b-2', published['reviewed'], schema=2,
                                         authorized=ledger['destinations'], supplemental=forged_pin,
                                         release=None if __version__ == '0.1.9' else __version__, backlinks=backlinks),
                         'unclassified BODY-004C publication delta', 'forged supplemental identity')

    protected = fingerprint(native) | {f'input/{n}': sha(root/n) for n in
                                       ('src/'+SPEC, 'src/'+BODY, 'src/library.ads', options['native_manifest'])}
    dependencies = root/PRIVATE; private_bytes = dependencies.read_bytes()
    duplicate = root/'src/duplicate.ads'
    pristine = work/'reject-site'; shutil.copytree(native, pristine)
    out = published['reviewed']; presentation = (out/MANIFEST).read_bytes()
    rejections = {}
    for label, reason in (
        ('changed-private-spec', 'source hash mismatch'), ('missing-private-spec', 'missing supplemental private-child'),
        ('duplicate-library-claim', 'duplicate supplemental private library claim'),
        ('duplicate-library-identity', 'duplicate supplemental private library identity'),
        ('wrong-library-owner', 'incorrect supplemental private library ownership'),
        ('wrong-file-digest', 'source hash mismatch'), ('stale-native-binding', 'stale native evidence binding'),
        ('stale-supplemental-manifest', 'evidence hash mismatch'), ('resealed-output', 'source hash mismatch')):
        data = read(root/PIN)
        if label in ('changed-private-spec', 'resealed-output'):
            dependencies.write_bytes(private_bytes.replace(b'type Handle is new Integer;', b'type Handle is new Long_Integer;'))
            if compiler and label == 'changed-private-spec':
                compile_private(work/'compiler-private-only-change', root/'src')
            if label == 'changed-private-spec':
                config_file.write_text(with_pin(CONFIG, options))
                verify(load(root, config_file.name), published['historical'])
        elif label == 'missing-private-spec':
            dependencies.unlink()
        elif label in ('duplicate-library-claim', 'duplicate-library-identity'):
            duplicate.write_bytes(private_bytes.replace(b'Library.Secret', b'LIBRARY.SECRET'))
            if label == 'duplicate-library-identity':
                data['private_children']['src/duplicate.ads'] = dict(package='library.secret', sha256=sha(duplicate))
        elif label == 'wrong-library-owner':
            data['private_children'][PRIVATE]['package'] = 'library.wrong'
        elif label == 'wrong-file-digest':
            data['private_children'][PRIVATE]['sha256'] = '0'*64
        elif label == 'stale-native-binding':
            data['native_manifest_sha256'] = '0'*64
        else:
            data['schema_version'] = 2
        raw = sorted_json(data).encode() if label in {
            'duplicate-library-identity', 'wrong-library-owner', 'wrong-file-digest',
            'stale-native-binding', 'stale-supplemental-manifest'} else original_pin
        (root/PIN).write_bytes(raw)
        selected = pin if label == 'stale-supplemental-manifest' else dict(pin, sha256=digest(raw))
        config_file.write_text(with_pin(CONFIG, options, selected))
        if label == 'resealed-output':
            forged = read(out/MANIFEST)
            data['private_children'][PRIVATE]['sha256'] = sha(dependencies)
            forged['source_view']['supplemental_evidence']['sha256'] = digest(sorted_json(data).encode())
            forged['output_sha256'] = {n: sha(out/n) for n in forged['output_sha256']}
            (out/MANIFEST).write_text(sorted_json(forged))
        rejections[label] = dict(enhance=reject(lambda: enhance(load(root, config_file.name), pristine), reason),
                                 verify=reject(lambda: verify(load(root, config_file.name), out), reason))
        require(fingerprint(pristine) == fingerprint(native) and protected == fingerprint(native) | {
            f'input/{n}': sha(root/n) for n in ('src/'+SPEC, 'src/'+BODY, 'src/library.ads', options['native_manifest'])},
            'private mutation changed protected native or public bytes')
        dependencies.write_bytes(private_bytes); duplicate.unlink(missing_ok=True)
        (root/PIN).write_bytes(original_pin); (out/MANIFEST).write_bytes(presentation)
    config_file.write_text(with_pin(CONFIG, options, pin))
    verify(load(root, config_file.name), out)
    return dict(pin=pin, protected_sha256=protected, rejections=rejections, reconciliation=stages,
                comparisons=comparisons)