"""Independent GNAT ALI defining-token and occurrence reader for BODY-004A.

The oracle does not import any enhancer parser. ALI uses dependency numbers
relative to each X section and carries file state across continuation lines.
"""
from dataclasses import dataclass
import re

from compare_release_016_017 import require


@dataclass(frozen=True)
class Entity:
    name: str
    kind: str
    text: str
    references: tuple


class Ali:
    def __init__(self, path):
        text = path.read_text()
        self.deps = re.findall(r'^D (\S+)', text, re.M)
        self.entities = {}
        sections = re.split(r'^X (\d+) (\S+)\n', text, flags=re.M)
        for index, source, part in zip(sections[1::3], sections[2::3], sections[3::3]):
            require(self.deps[int(index)-1] == source, 'inconsistent ALI file index')
            for m in re.finditer(r'^(\d+)([A-Za-z])(\d+)[ *]([^\s{(<\[=+]+)([^\n]*(?:\n\.[^\n]*)*)',
                                 part, re.M):
                line, kind, column, name, tail = m.groups()
                current = source
                refs = []
                for ref in re.finditer(r'\s(?:(\d+)\|)?(\d+)([a-z<>=^])(\d+)(?=\s|$)', tail):
                    if ref[1]:
                        current = self.deps[int(ref[1])-1]
                    refs.append((current, int(ref[2]), int(ref[4]), ref[3]))
                self.entities[source, int(line), int(column)] = Entity(name, kind, tail, tuple(refs))

    def entity(self, position, name):
        value = self.entities.get(position)
        require(value is not None and value.name.casefold() == name.casefold(),
                f'compiler did not identify {name} at {position}')
        return value

    def mark(self, position, name, expected, *, delimiters='{}'):
        entity = self.entity(position, name)
        match = re.match(re.escape(delimiters[0]) + r'([^}\)>]+)' + re.escape(delimiters[1]), entity.text)
        require(match is not None, f'no compiler type reference for {position}: {entity.text}')
        ref = match[1]
        if isinstance(expected, str):
            got = ref
        else:
            m = re.fullmatch(r'(?:(\d+)\|)?(\d+)[A-Za-z+*](\d+)', ref)
            require(m is not None, f'unsupported compiler type reference: {ref}')
            got = self.deps[int(m[1])-1] if m[1] else position[0], int(m[2]), int(m[3])
        require(got == expected, f'wrong compiler type at {position}: {got!r}, expected {expected!r}')

    def uses(self, declaration, name, *occurrences):
        refs = self.entity(declaration, name).references
        require(all((*place, 'r') in refs for place in occurrences),
                f'compiler did not bind every reference {occurrences} to {declaration}: {refs}')

    def completion(self, source, implementation, name):
        entity = self.entity(source, name)
        refs = [r[:3] for r in entity.references if r[-1] == 'b']
        require(entity.kind in ('U', 'V') and refs == [implementation],
                f'wrong GNAT completion for {source}: {refs}, expected {implementation}')


def check_token(root, position, name):
    filename, line, column = position
    lines = (root/filename).read_text().splitlines()
    require(0 < line <= len(lines) and column > 0 and re.match(
        re.escape(name) + r'(?!\w)', lines[line-1][column-1:], re.I),
        f'no source token {name} at {position}')