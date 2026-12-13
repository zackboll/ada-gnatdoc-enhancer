#!/usr/bin/env python3
"""Compile the shipped BODY-004A controls and check both profile sites."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from body_profile_compiler import Ali, check_token
from compare_release_016_017 import require

FIXTURE = Path(__file__).resolve().parents[1]/'tests/fixtures/body-profile-conformance'
SPEC = 'profile_conformance.ads'
BODY = 'profile_conformance.adb'
ROWS = (
    (8, 14, 'Literals', 49, 14), (9, 14, 'Named', 43, 14), (10, 14, 'Class_Wide', 39, 14),
    (11, 14, 'Visit', 35, 14), (12, 14, 'Visit', 31, 14), (13, 14, 'Object_Access', 27, 14),
    (14, 14, 'Respelling', 23, 14), (15, 14, 'Scientific', 19, 14), (16, 14, 'Deferred', 15, 14),
    (17, 14, 'Selected', 11, 14), (18, 13, 'Ordinary', 7, 13), (19, 13, 'Expression_Body', 6, 13),
)
ADDED = frozenset((8, 9, 10, 11, 12))


def compile_fixture(workspace):
    workspace.mkdir(parents=True, exist_ok=False)
    compiler = subprocess.check_output(['gnatmake', '--version'], text=True).splitlines()[0]
    subprocess.run(['gnatmake', '-q', '-gnat2022', '-gnatc', '-c', str(FIXTURE/BODY)], cwd=workspace, check=True)
    ali = Ali(workspace/'profile_conformance.ali')
    (workspace/'profile_conformance-check.ali').write_bytes((workspace/'profile_conformance.ali').read_bytes())
    for s, sc, name, b, bc in ROWS:
        spec, body = (SPEC, s, sc), (BODY, b, bc)
        check_token(FIXTURE, spec, name); check_token(FIXTURE, body, name)
        ali.completion(spec, body, name)

    item = (SPEC, 2, 9); other = (SPEC, 3, 9); mode = (SPEC, 4, 9)
    for position, name in ((item, 'Item'), (other, 'Other_Item'), (mode, 'Mode')):
        check_token(FIXTURE, position, name)
    ali.mark((SPEC, 10, 26), 'Value', item, delimiters='<>')
    ali.uses(item, 'Item', (SPEC, 10, 34), (BODY, 39, 54), (SPEC, 11, 72), (BODY, 35, 72))
    ali.uses(other, 'Other_Item', (SPEC, 12, 65), (BODY, 31, 65))
    ali.uses(mode, 'Mode', (SPEC, 12, 101), (BODY, 31, 101), (SPEC, 9, 93), (BODY, 43, 93))
    ali.uses((SPEC, 4, 18), 'Automatic', (SPEC, 9, 101), (BODY, 43, 101))
    ali.uses((SPEC, 5, 4), 'Default_Count', (SPEC, 9, 40), (BODY, 43, 40))
    check_token(FIXTURE, (SPEC, 4, 18), 'Automatic')
    check_token(FIXTURE, (SPEC, 5, 4), 'Default_Count')
    ali.mark((SPEC, 12, 21), 'Action', mode, delimiters='()')
    for file, line, column, expected in ((SPEC, 11, 78, item), (BODY, 35, 78, item),
                                         (SPEC, 12, 77, other), (BODY, 31, 77, other)):
        ali.mark((file, line, 57), 'Value', expected)
        ali.mark((file, line, column), 'Count', 'integer')
    for line, column, name, expected in ((8, 24, 'Label', 'string'), (8, 50, 'Gain', 'float'),
                                         (9, 21, 'Count', 'integer'), (9, 55, 'Enabled', 'boolean'),
                                         (9, 83, 'Setting', mode)):
        ali.mark((SPEC, line, column), name, expected)

    # Recompile altered copies, never the inputs used for publication. A
    # mismatch in the callback result or in class-wide designation must not
    # be accepted as the declared completion even if the name is unchanged.
    mutations = workspace/'negative'; mutations.mkdir()
    sources = {p.name: p.read_text() for p in FIXTURE.iterdir() if p.suffix in ('.ads', '.adb')}
    for name, source in sources.items():
        (mutations/name).write_text(source)
    negative = {}
    for label, old, new in (('callback-result', 'return Mode) is', 'return Boolean) is'),
                            ('callback-formal', 'in out Item; Count', 'in out Other_Item; Count'),
                            ('class-wide', "Profile_Conformance.Item'Class", 'Profile_Conformance.Item')):
        require(sources[BODY].count(old) == 1, 'wrong compiler mutation preimage')
        (mutations/BODY).write_text(sources[BODY].replace(old, new))
        outcome = subprocess.run(['gnatmake', '-q', '-f', '-gnat2022', '-gnatc', '-c', BODY],
                                 cwd=mutations, capture_output=True, text=True)
        log = outcome.stdout + outcome.stderr
        require(outcome.returncode != 0 and any(s in log for s in ('missing body', 'not fully conformant',
                                                                  'not type conformant')),
                'compiler accepted mutation or failed for wrong reason: '+label+'\n'+log)
        (mutations/(label+'.log')).write_text(log)
        negative[label] = 'rejected'

    # Standard does not emit cross-reference occurrences for most of its
    # declarations. Execute an independent client to distinguish the standard
    # False, the public constant, and the enum literal from the USE suppliers.
    driver = workspace/'profile_probe.adb'
    driver.write_text('''with Profile_Conformance;
procedure Profile_Probe is
begin
   Profile_Conformance.Named;
end Profile_Probe;
''')
    subprocess.run(['gnatmake', '-q', '-gnat2022', '-I'+str(FIXTURE), str(driver)], cwd=workspace, check=True)
    subprocess.run([str(workspace/'profile_probe')], cwd=workspace, check=True)
    evidence = dict(compiler=compiler, defining_tokens=ROWS, standard_default_control='compiled and executed',
                    invalid_completions=negative,
                    source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in FIXTURE.iterdir()
                                   if p.suffix in ('.ads', '.adb')},
                    additions=[[f'src/{SPEC}', s, b] for s, _, _, b, _ in ROWS if s in ADDED])
    (workspace/'compiler.json').write_text(json.dumps(evidence, indent=2)+'\n')
    require(len(evidence['additions']) == 5, 'incomplete compiler fixture oracle')
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workspace', type=Path)
    args = parser.parse_args()
    compile_fixture(args.workspace.resolve())