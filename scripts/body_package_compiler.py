"""Exact compiler occurrences for both profile sites (no enhancer imports)."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re

from compare_release_016_017 import require


COORD = r'(?:(\d+)\|)?(\d+)([A-Za-z+*])?(\d*)'
REFS = re.compile(r'\s(?:(\d+)\|)?(\d+)([a-z<>=^])(\d+)(?:\[(?:(\d+)\|)?(\d+)\])?(?=\s|$)')
TOKEN = re.compile(r'--[^\n]*|"(?:""|[^"\n])*"|\'[^\n]\'|[0-9][0-9_]*\.[0-9][0-9_]*|\w+|:=|=>|[^\s]')
STANDARD = {'boolean', 'character', 'wide_character', 'wide_wide_character', 'string', 'wide_string',
            'wide_wide_string', 'integer', 'natural', 'positive', 'short_integer', 'short_short_integer',
            'long_integer', 'long_long_integer', 'long_long_long_integer', 'float', 'short_float', 'long_float',
            'long_long_float', 'duration'}


@dataclass(frozen=True)
class Entity:
    name: str
    kind: str
    tail: str
    definition: tuple
    refs: tuple


class CrossReferences:
    def __init__(self, ali, paths, *, quoted_names=False):
        text = ali.read_text()
        deps = re.findall(r'^D (\S+)\s+\S+\s+\S+(?:\s+(\S+)%[sb])?', text, re.M)
        self.deps = [f for f, _ in deps]
        self.units = {f: unit for f, unit in deps}
        self.paths = paths
        self.entities = {}
        self.occurrences = {}
        sections = re.split(r'^X (\d+) (\S+)\n', text, flags=re.M)
        for index, source, part in zip(sections[1::3], sections[2::3], sections[3::3]):
            require(self.file(index) == source, 'inconsistent compiler source dependency')
            name_pattern = r'"[^"\n]+"|[^\s{(<\[=+]+' if quoted_names else r'[^\s{(<\[=+]+'
            for m in re.finditer(r'^(\d+)([A-Za-z])(\d+)[ *]('+name_pattern+r')([^\n]*(?:\n\.[^\n]*)*)',
                                 part, re.M):
                line, kind, col, name, tail = m.groups()
                current = source
                refs = []
                for ref in REFS.finditer(tail):
                    if ref[1]:
                        current = self.file(ref[1])
                    instance = (self.file(ref[5]) if ref[5] else current, int(ref[6])) if ref[6] else None
                    refs.append(((current, int(ref[2]), int(ref[4])), ref[3], instance))
                definition = source, int(line), int(col)
                entity = Entity(name.lower(), kind, tail, definition, tuple(refs))
                self.entities[definition] = entity
                for position, role, instance in refs:
                    if role == 'r':
                        self.occurrences.setdefault(position, []).append((entity, instance))

    def file(self, number):
        return self.deps[int(number)-1]

    def check_token(self, position, name):
        filename, line, column = position
        path = self.paths[filename]
        text = path.read_text().splitlines()
        require(0 < line <= len(text) and column > 0 and re.match(re.escape(name)+r'(?!\w)',
                text[line-1][column-1:], re.I), f'wrong defining/occurrence token: {position} {name}')

    def entity(self, position, name):
        item = self.entities.get(position)
        require(item is not None and item.name == name.lower(), f'missing compiler definition {position}: {name}')
        self.check_token(position, name)
        return item

    def occurrence(self, token, *, codes=None):
        spelling, position = token
        rows = [(item, instance) for item, instance in self.occurrences.get(position, ())
                if item.name == spelling and (codes is None or item.kind in codes)]
        require(len(rows) == 1, f'expected exact compiler occurrence at {position}: {spelling}, got {rows}')
        return rows[0]

    def qualifier(self, token):
        entity, _ = self.occurrence(token, codes='Kk')
        definition = entity.definition
        self.check_token(definition, entity.name)
        alias = re.match(r'=(\d+):(\d+)', entity.tail)
        instance = re.match(r'\[(?:(\d+)\|)?(\d+)\]', entity.tail)
        record = dict(occurrence=token[1], declaration=definition, unit=self.units[definition[0]])
        if alias:
            pos = definition[0], int(alias[1]), int(alias[2])
            rows = [target for target, inst in self.occurrences.get(pos, ()) if target.kind in 'Kk' and inst is None]
            require(len(rows) == 1, f'no independent target of package renaming {definition}')
            self.check_token(rows[0].definition, rows[0].name)
            record.update(renaming_target=rows[0].definition, target_occurrence=pos,
                          target_unit=self.units[rows[0].definition[0]])
        if instance:
            record['generic'] = self.file(instance[1]) if instance[1] else definition[0], int(instance[2])
        return record

    def terminal_package(self, record):
        """Compiler oracle only: unsupported aliases still have real identities."""
        seen = set()
        while 'renaming_target' in record:
            target = record['renaming_target']
            require(target not in seen, 'cyclic compiler renaming references')
            seen.add(target)
            record = self.qualifier((self.entities[target].name, record['target_occurrence']))
        return record['declaration']

    def mark(self, selected, descriptor, *, descriptor_file=None):
        member, position = selected[-1]
        # Standard occurrences are often absent. The specification entity's
        # typed descriptor and the identical explicit source spelling (or the
        # single Standard selector) are checked at both conformant sites.
        if descriptor in STANDARD:
            require(member == descriptor and tuple(t for t, _ in selected[:-1]) in ((), ('standard',)),
                    f'wrong Standard subtype spelling at {position}')
            return ('standard', descriptor), dict(occurrence=position, spelling=member, descriptor=descriptor,
                                                  evidence='Standard descriptor + source + GNAT full conformance')
        entity, instance = self.occurrence(selected[-1])
        definition = entity.definition
        self.check_token(definition, entity.name)
        qualifiers = [self.qualifier(token) for token in selected[:-1]]
        if qualifiers:
            last = qualifiers[-1]
            if instance is None:
                owner = self.terminal_package(last)
                require(owner[0] == definition[0], f'compiler qualifier/member ownership mismatch: {position}')
            else:
                require(last['declaration'][:2] == instance and 'generic' in last and
                        last['generic'][0] == definition[0], f'wrong compiler instance ownership at {position}')
        if descriptor:
            ref = re.fullmatch(COORD+r'(?:\[(?:(\d+)\|)?(\d+)\])?', descriptor)
            require(ref is not None and ref[3] and ref[4], f'unhandled GNAT subtype descriptor: {descriptor}')
            default_file = descriptor_file or position[0]
            desc_file = self.file(ref[1]) if ref[1] else default_file
            desc_instance = (self.file(ref[5]) if ref[5] else default_file, int(ref[6])) if ref[6] else None
            require((desc_file, int(ref[2]), int(ref[4])) == definition and instance == desc_instance,
                    f'compiler occurrence differs from subtype descriptor at {position}: {descriptor}, {definition}, {instance}')
        return (definition, instance), dict(occurrence=position, definition=definition, instance=instance,
                                            declaring_unit=self.units[definition[0]], qualifiers=qualifiers,
                                            descriptor=descriptor, evidence='GNAT type occurrence')


def tokens(path, *, offset=1):
    for line, text in enumerate(path.read_text().splitlines(), 1):
        if line >= offset:
            for hit in TOKEN.finditer(text):
                if hit[0].startswith('--'):
                    break
                word = hit[0]
                yield (word if word.startswith(('"', "'")) else word.lower()), (path.name, line, hit.start()+1)


@dataclass(frozen=True)
class Formal:
    defining_token: tuple
    mode: tuple
    subtype: tuple
    default: str | None
    aliased: bool

    @property
    def designation(self):
        return self.defining_token[0], self.mode, self.default, self.aliased


class Callable:
    """Strict fixture/audit reader; fails closed on unsupported profile syntax."""
    def __init__(self, path, position, name):
        self.stream = iter(tokens(path, offset=position[1]))
        self.advance()
        previous = None
        while self.token[1] != position:
            require(self.word and self.token[1][1:] < position[1:], f'missing callable token: {position}')
            previous = self.word
            self.advance()
        require(previous in {'procedure', 'function'}, f'not a defining callable token: {position}')
        self.kind = previous
        self.take(name.lower())
        self.formals, self.result = self.profile()
        require(self.word in {';', 'is', 'with'}, f'incomplete compiler-oracle profile at {position}')
        self.form = 'declaration'
        if self.word == 'is':
            self.form = 'expression-function' if self.advance()[0] == '(' else 'ordinary-body'

    def advance(self):
        self.token = next(self.stream, ('', ()))
        self.word = self.token[0]
        return self.token

    def take(self, word=None):
        token = self.token
        require(token[0] and (word is None or token[0] == word), f'expected {word}: {token}')
        self.advance()
        return token

    def identifier(self):
        require(re.fullmatch(r'[a-z][a-z0-9_]*', self.word), f'expected identifier: {self.token}')
        return self.take()

    def subtype(self):
        if self.word in ('not', 'access'):
            nonnull = self.word == 'not'
            if nonnull:
                self.take('not'); self.take('null')
            self.take('access')
            protected = self.word == 'protected'
            if protected:
                self.take()
            kind, _ = self.take()
            require(kind in ('procedure', 'function'), 'unqualified anonymous access construct')
            formal, result = self.profile()
            return ('access', kind, nonnull, protected, formal, result)
        parts = [self.identifier()]
        while self.word == '.':
            self.take(); parts.append(self.identifier())
        cls = self.word == "'"
        if cls:
            self.take(); self.take('class')
        return 'mark', cls, parts

    def profile(self):
        formals = []
        if self.word == '(':
            self.take()
            while True:
                names = [self.identifier()]
                while self.word == ',':
                    self.take(); names.append(self.identifier())
                self.take(':')
                aliased = self.word == 'aliased'
                if aliased:
                    self.take('aliased')
                mode = []
                if self.word == 'in':
                    mode.append(self.take('in')[0])
                if self.word == 'out':
                    mode.append(self.take()[0])
                mark = self.subtype()
                require(mark[0] == 'mark' or not (aliased or mode), 'invalid anonymous access designation')
                default = None
                if self.word == ':=':
                    self.take(); default = self.take()[0]
                formals.extend(Formal(name, tuple(mode or ['in']), mark, default, aliased) for name in names)
                if self.word != ';':
                    break
                self.take()
            self.take(')')
        result = None
        if self.word == 'return':
            self.take(); result = self.subtype()
        return formals, result


def descriptor(entity):
    match = re.match(r'([<{(])([^>})]+)[>})]', entity.tail) if entity is not None else None
    return match[2] if match else None


def profiles(ali, spec_position, body_position, name):
    """Audit all components in source order and require a full GNAT completion."""
    spec = ali.entity(spec_position, name)
    ali.check_token(body_position, name)
    require(spec.kind in ('U', 'V') and [p for p, role, _ in spec.refs if role == 'b'] == [body_position],
            f'wrong GNAT callable completion: {spec_position}')
    sites = [Callable(ali.paths[p[0]], p, name) for p in (spec_position, body_position)]
    kind = {'U': 'procedure', 'V': 'function'}[spec.kind]
    require(all(site.kind == kind for site in sites), 'wrong defining callable kind')

    def compare(a, b, decl=None):
        require(a[0] == b[0], f'different subtype constructs: {a}, {b}')
        if a[0] == 'access':
            require(a[:4] == b[:4], 'wrong callback designation')
            return dict(designation=a[:4], formals=formals(a[4], b[4], nested=True),
                        result=result(a[5], b[5], decl))
        require(a[1] == b[1], 'wrong class-wide designation')
        ref = descriptor(decl)
        identity, left = ali.mark(a[2], ref, descriptor_file=decl.definition[0] if decl else None)
        other, right = ali.mark(b[2], ref if ref in STANDARD else None)
        require(identity == other, f'specification and body type identity differ: {left}, {right}')
        return dict(class_wide=a[1], specification=left, implementation=right)

    def formals(a, b, *, nested=False):
        require(len(a) == len(b), 'different formal counts')
        rows = []
        for left, right in zip(a, b):
            require(left.designation == right.designation, 'different formal profile')
            name1, p1 = left.defining_token
            _, p2 = right.defining_token
            formal = ali.entity(p1, name1)
            if not nested:
                require(any(p == p1 and role in '<>=^' for p, role, _ in spec.refs), 'formal not owned by callable')
            rows.append(dict(name=name1, mode=left.mode, default=left.default, aliased=left.aliased,
                             specification_formal=p1, implementation_formal=p2,
                             subtype=compare(left.subtype, right.subtype, formal)))
        return rows

    def result(a, b, decl):
        require((a is None) == (b is None), 'different result presence')
        return compare(a, b, decl) if a is not None else None

    return dict(form=sites[1].form, formals=formals(*(site.formals for site in sites)),
                result=result(*(site.result for site in sites), spec))


def helper_profile(ali, position, name):
    """Audit a body-only procedure independently of any completion relation."""
    helper = ali.entity(position, name)
    # GNAT may emit a self-reference for a body that declares its own entity.
    require(helper.kind == 'U' and not any(role == 'b' and dest != position for dest, role, _ in helper.refs),
            f'expected a body-only procedure definition: {position}')
    site = Callable(ali.paths[position[0]], position, name)
    require(site.kind == 'procedure' and site.form == 'ordinary-body' and site.result is None,
            'expected a procedure body')
    rows = []
    for formal in site.formals:
        spelling, coordinate = formal.defining_token
        item = ali.entity(coordinate, spelling)
        require(any(p == coordinate and role in '<>=^' for p, role, _ in helper.refs),
                'formal not owned by helper')
        require(formal.subtype[0] == 'mark', 'unsupported helper formal subtype construct')
        _, evidence = ali.mark(formal.subtype[2], descriptor(item), descriptor_file=position[0])
        rows.append(dict(name=spelling, formal=coordinate, mode=formal.mode, aliased=formal.aliased,
                         default=formal.default, class_wide=formal.subtype[1], subtype=evidence))
    return dict(declaration=position, form=site.form, formals=rows, result=None)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()