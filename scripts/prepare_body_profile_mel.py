#!/usr/bin/env python3
"""Reconstruct the exact independent BODY-002 auditor overlay from pinned MEL."""
import argparse
from hashlib import sha256
import io
from pathlib import Path
import subprocess
import tarfile

from compare_release_016_017 import require

COMMIT = 'e108396b95d3d8515618fd34087cb31632f47a70'
TREE = '6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027'
BASE = 'd7b570ef849c2df506be2d2a1afc199c998348ba7cbf184ae1f2d2d1e37a874a'
OVERLAY = 'edd600ae5bd63494f94d62ec148013e4384e39e1a8a4342c5d0f2798c076f66c'


def checked_replace(text, old, new):
    require(text.count(old) == 1, 'independent auditor overlay preimage differs')
    return text.replace(old, new, 1)


def overlay(path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == BASE, 'incorrect pinned auditor preimage')
    text = checked_replace(raw.decode(), 'def scan(source):', '''def bounded_expression(values, opening):
    # Ada token spellings are already stripped of comments and string literals
    # retain their quotes. Validate paired delimiters and the terminator.
    pairs = {'(': ')', '[': ']'}
    stack = []
    for index in range(opening, len(values)):
        token = values[index]
        if token in pairs:
            stack.append(pairs[token])
        elif token in (')', ']'):
            if not stack or stack.pop() != token:
                return False
            if not stack:
                return index > opening + 1 and values[index+1:index+2] == [';']
        elif token == ';':
            return False
    return False


def scan(source):''')
    text = checked_replace(text, "        form = {';': 'declaration'", """        if form == 'expression' and is_body and bounded_expression(values, stop+1):
            form = 'bounded-expression'
        form = {';': 'declaration'""")
    text = checked_replace(text, "if dest.form in {'body', 'expression'}:",
                           "if dest.form in {'body', 'expression', 'bounded-expression'}:")
    text = checked_replace(text, "                if dest.form != 'body':", """                if dest.form == 'bounded-expression':
                    if actual == expected:
                        linked, reason = dest.line, None
                    else:
                        reason = 'implementation-expression'
                elif dest.form != 'body':""")
    data = text.encode()
    require(sha256(data).hexdigest() == OVERLAY, 'incorrect reconstructed independent auditor')
    path.write_bytes(data)


def prepare(repository, output):
    git = lambda *args: subprocess.check_output(['git', '-C', str(repository), *args])
    require(git('rev-parse', COMMIT+'^{tree}').decode().strip() == TREE, 'incorrect MEL input tree')
    output.mkdir(parents=True, exist_ok=False)
    raw = git('archive', COMMIT, 'docs/tools', 'scripts')
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for entry in archive:
            path = Path(entry.name)
            if entry.isfile() and path.suffix == '.py' and path.parent.as_posix() in ('docs/tools', 'scripts'):
                with (output/path.name).open('xb') as f:
                    f.write(archive.extractfile(entry).read())
    overlay(output/'body_profiles.py')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mel_repository', type=Path)
    parser.add_argument('auditor_output', type=Path)
    args = parser.parse_args()
    prepare(args.mel_repository, args.auditor_output)