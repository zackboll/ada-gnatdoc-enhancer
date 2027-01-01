"""Boundary evidence for a single ordinary Ada library package.

This walker recognizes a deliberately limited grammar. It never searches past
an unknown boundary for a plausible END or a same-named subprogram. Tokens in
delimited expressions and literals cannot open or close declaration scopes.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .language import RESERVED, lexeme
from .profiles import enumeration, identifier, type_mark
from .source_lexer import tokenize

CONTRACT_ASPECTS = frozenset(('pre', 'post', 'global', 'depends'))
EXPRESSION_ASPECTS = CONTRACT_ASPECTS | {'refined_post'}
# Declaration/statement syntax is not evidence of an ordinary expression.
# In particular, a balanced Ada 2022 declare expression can be skipped, but
# must not supply an implementation destination in this subset.
EXPRESSION_SCOPE = frozenset('''; : := declare begin end function procedure package
    generic pragma task protected separate renames type subtype entry use return
    private overriding abort accept delay exit goto requeue select terminate while'''.split())


class Unsupported(ValueError):
    """The lexical scope or unit form could not be established."""


@dataclass(frozen=True)
class Header:
    kind: str
    name: str
    line: int
    profile: tuple[str, ...]
    form: str
    public: bool
    # A bounded expression that v0.1.8 inventoried as an expression. Its
    # stricter internal form is not a new publication omission reason.
    released_expression: bool = False
    position: int = 0

    @property
    def publication_form(self):
        return 'expression' if self.released_expression else self.form


@dataclass(frozen=True)
class WithClause:
    name: str
    private: bool
    limited: bool
    position: int = 0


@dataclass(frozen=True)
class UseClause:
    position: int
    line: int
    context: bool
    public: bool
    kind: str
    names: tuple[str, ...]


@dataclass(frozen=True)
class PackageReference:
    form: str
    target: str


@dataclass(frozen=True)
class Binding:
    """Direct declarations only; positions are token ordinals within a unit."""

    kind: str
    position: int
    public: bool
    mark: tuple[str, ...] = ()  # typed constant, or declaring enumeration type
    partial_type: bool = False
    package_reference: PackageReference | None = None


@dataclass
class Unit:
    name: str
    line: int
    body: bool
    contexts: set[str] = field(default_factory=set)
    headers: list[Header] = field(default_factory=list)
    # Direct bindings, including private names; no nested declarations leak.
    bindings: dict[str, set[str]] = field(default_factory=dict)
    public_types: dict[str, int] = field(default_factory=dict)
    pragmas: list[tuple[str, ...]] = field(default_factory=list)
    # Supplemental facts are not used by released correspondence or native
    # admission. Keep multiplicity and include private declarations as blockers.
    direct: dict[str, list[Binding]] = field(default_factory=dict)
    with_names: set[str] = field(default_factory=set)
    public_withs: set[str] = field(default_factory=set)
    with_clauses: list[WithClause] = field(default_factory=list)
    generic: bool = False
    use_clauses: list[UseClause] = field(default_factory=list)
    derivations: list[tuple[int, bool, tuple[str, ...]]] = field(default_factory=list)
    offsets: list[int] = field(default_factory=list)
    nested: dict[str, list[Unit]] = field(default_factory=dict)


class Walker:
    def __init__(self, text, reserved=RESERVED):
        self.words = []; self.lines = []; self.offsets = []; self.pairs = {}
        self.with_names = set(); self.public_withs = set()
        self.with_clauses = []
        self.context_uses = []
        line = 1; stack = []; self.balanced = True
        for token in tokenize(text, reserved):
            if token.kind not in ('space', 'comment'):
                word = (token.text if token.kind in ('string', 'character') else
                        lexeme(token.text.lower(), reserved))
                i = len(self.words)
                if word in ('(', '['):
                    stack.append((word, i))
                elif word in (')', ']'):
                    if stack and stack[-1][0] == {')': '(', ']': '['}[word]:
                        self.pairs[stack.pop()[1]] = i
                    else:
                        self.balanced = False
                if token.kind == 'plain':
                    self.balanced = False
                self.words.append(word); self.lines.append(line)
                self.offsets.append(token.start)
            line += token.text.count('\n')
        self.balanced &= not stack
        self.words.append('')
        self.at = 0

    @staticmethod
    def need(ok):
        if not ok:
            raise Unsupported('unsupported or unbalanced Ada scope')

    @property
    def word(self):
        return self.words[self.at]

    def take(self, word):
        if self.word != word:
            return False
        self.at += 1
        return True

    def expect(self, word):
        self.need(self.take(word))

    def name(self, *, operator=False):
        start = self.at
        if operator and self.word.startswith('"'):
            self.at += 1
        else:
            self.need(identifier(self.word)); self.at += 1
            while self.take('.'):
                self.need(identifier(self.word)); self.at += 1
        return ''.join(self.words[start:self.at])

    def scan(self, stops, *, forbidden=()):
        """Scan a flat clause, skipping only checked bracket/parenthesis pairs."""
        while self.word not in stops:
            self.need(self.word and self.word not in forbidden)
            self.need(self.word not in ('(', '[') or self.at in self.pairs)
            self.at = self.pairs.get(self.at, self.at) + 1

    def statement(self):
        self.scan({';'}, forbidden={'begin', 'end', 'declare'})
        self.at += 1

    def aspects(self):
        """Consume complete top-level associations; do not hide Import etc."""
        supported = True
        end = {'is', 'renames', ';'}
        while True:
            supported &= self.name() in CONTRACT_ASPECTS
            if self.take('=>'):
                self.scan(end | {','}, forbidden={'begin', 'end', 'declare'})
            if not self.take(','):
                self.need(self.word in end)
                return supported

    def expression_completion(self):
        """RM 6.8: one bounded parenthesized payload, optional aspects, then ;.

        Check tokens at *all* depths. Literal tokens never equal delimiters
        or scope words. Do not scan for a semicolon past the closing pair.
        Unsupported but delimited payloads remain candidates for ambiguity.
        """
        end = self.pairs[self.at]
        expression_ok = self.expression_payload(self.at + 1, end)
        self.at = end + 1
        aspects_ok = True
        if self.take('with'):
            names = set()
            while True:
                name = self.name()
                aspects_ok &= name in EXPRESSION_ASPECTS and name not in names
                names.add(name)
                if self.take("'class"):
                    aspects_ok = False
                if self.take('=>'):
                    start = self.at
                    self.scan({';', ','}, forbidden=EXPRESSION_SCOPE | {'is', 'with', 'for'})
                    self.need(start < self.at)
                    aspects_ok &= self.expression_payload(start, self.at)
                else:
                    # A bare aspect is not evidence of a contract definition.
                    aspects_ok = False
                if not self.take(','):
                    break
        self.expect(';')
        if not expression_ok:
            return 'expression-boundary'
        return 'expression' if aspects_ok else 'aspects'

    def expression_payload(self, start, end):
        # Lexical shape only, not expression parsing or type checking. Empty
        # parentheses cannot be a call or aggregate; [] can be an aggregate.
        return start < end and all(
            self.words[i] not in EXPRESSION_SCOPE and
            not (self.words[i] == '(' and self.pairs[i] == i + 1)
            for i in range(start, end))

    def use_clause(self, start, *, context, public):
        # The historical walker accepts any bounded USE. Record unsupported
        # spellings as blockers instead of changing historical admission.
        end = self.at
        items = self.words[start+1:end-1]
        if items[:2] == ['all', 'type']:
            kind, names = 'all-type', ()
        elif items[:1] == ['type']:
            kind, names = 'type', ()  # only operator symbols become visible
        else:
            kind, names = 'package', []
            self.at = start + 1
            try:
                while True:
                    names.append(self.name())
                    if not self.take(','):
                        break
                self.need(self.at == end - 1)
            except Unsupported:
                kind, names = 'unsupported', ()
            finally:
                self.at = end
        return UseClause(start, self.lines[start], context, public, kind, tuple(names))

    def context(self):
        contexts = set()
        while True:
            if self.word in ('use', 'pragma'):
                start = self.at
                self.statement()
                if self.words[start] == 'use':
                    self.context_uses.append(self.use_clause(start, context=True, public=True))
                continue
            start = self.at
            limited = self.take('limited')
            private = self.take('private')
            if not self.take('with'):
                self.at = start
                return contexts
            while True:
                name = self.name()
                self.with_names.add(name)
                self.with_clauses.append(WithClause(name, private, limited, start))
                if not limited:
                    contexts.add(name)
                    if not private:
                        self.public_withs.add(name)
                if not self.take(','):
                    break
            self.expect(';')

    def unit(self, body, *, generic_template=False, private_library=False):
        self.at = 0
        self.need(self.balanced)
        contexts = self.context()
        if generic_template:
            self.expect('generic')
            self.generic_formals()
        if private_library:
            self.expect('private')
        line = self.lines[self.at] if self.word else 0
        self.expect('package')
        if body:
            self.expect('body')
        name = self.name()
        if self.take('with'):
            self.scan({'is'}, forbidden={';', 'begin', 'end', 'declare'})
        self.expect('is')
        self.need(self.word not in ('new', 'separate'))
        unit = Unit(name, line, body, contexts, with_names=self.with_names,
                    public_withs=self.public_withs, with_clauses=self.with_clauses,
                    generic=generic_template, use_clauses=self.context_uses.copy(), offsets=self.offsets)
        self.region(name, body, unit=unit)
        self.need(not self.word)
        return unit

    def close(self, name):
        self.expect('end')
        if self.word != ';':
            self.need(self.name(operator=True) in (name, name.rsplit('.', 1)[-1]))
        self.expect(';')

    def region(self, name, body, *, unit=None, executable=False):
        public = not body
        while self.word not in ('end', 'begin'):
            if not body and self.take('private'):
                self.need(public); public = False
            else:
                self.declaration(unit, public)
        if self.take('begin'):
            self.need(body)
            self.handled_sequence()
        else:
            self.need(not executable)
        self.close(name)

    def generic_formals(self):
        while self.word in ('with', 'use', 'type') or identifier(self.word):
            # Formal type/object and WITH package/subprogram declarations.
            self.statement()

    def package_reference(self, form, start):
        """Recognize only a selected name and (for an instance) opaque actuals."""
        end = self.at
        self.at = start
        try:
            target = self.name()
            if form == 'instance' and self.word == '(':
                self.at = self.pairs[self.at] + 1
            return PackageReference(form, target) if self.at == end - 1 else None
        except Unsupported:
            return None
        finally:
            self.at = end

    def declaration(self, unit, public, generic=False):
        start = self.at
        if self.take('generic'):
            self.need(not generic)
            self.generic_formals()
            self.need(self.word in ('package', 'procedure', 'function'))
            self.declaration(unit, public, generic=True)
            return
        if self.take('not'):
            self.expect('overriding')
        else:
            self.take('overriding')
        head = self.at; kind = self.word
        if kind in ('package', 'task', 'protected', 'function', 'procedure', 'entry'):
            self.at += 1
            body = self.take('body')
            self.need(not body or kind in ('package', 'task', 'protected'))
            if kind in ('task', 'protected'):
                self.take('type')
            name = self.name(operator=kind == 'function')
            self.need('.' not in name or name.startswith('"'))
            self.scan({'is', 'renames', ';', 'with', 'when'},
                      forbidden={'begin', 'end', 'declare'})
            profile = tuple(self.words[head:self.at])
            leading_aspects = self.take('with')
            unsupported_aspects = leading_aspects and not self.aspects()
            released_expression = False
            target_at = None
            if kind == 'entry' and self.take('when'):
                self.scan({'is'}, forbidden={';', 'begin', 'end', 'declare'})
                body = True
            if self.take('is'):
                form = {'new': 'instance', 'separate': 'separate', 'abstract': 'abstract',
                        'null': 'null', '(': 'expression'}.get(self.word, 'body' if
                             body or kind in ('function', 'procedure') else 'scope')
                if form in ('body', 'scope'):
                    child = None
                    if unit is not None and kind == 'package':
                        child = Unit(name, self.lines[head], body, generic=generic, offsets=self.offsets)
                        unit.nested.setdefault(name, []).append(child)
                    self.region(name, form == 'body', unit=child, executable=kind in (
                        'function', 'procedure', 'task', 'entry'))
                elif form == 'expression':
                    self.need(kind == 'function')
                    form = self.expression_completion()
                    released_expression = not generic and not unsupported_aspects
                    # Only trailing aspects belong to RM 6.8 syntax.
                    unsupported_aspects |= leading_aspects
                else:
                    if form == 'instance':
                        target_at = self.at + 1  # skip NEW
                    self.statement()
            elif self.take('renames'):
                form = 'renaming'; target_at = self.at; self.statement()
            else:
                form = 'declaration'; self.expect(';')
            if unit is not None:
                if kind in ('function', 'procedure'):
                    unit.headers.append(Header(kind, name, self.lines[start], profile,
                                               'generic' if generic else 'aspects' if unsupported_aspects else form,
                                                 public, released_expression, start))
                reference = None
                if (kind == 'package' and target_at is not None and not generic and not body and
                        not leading_aspects and profile == ('package', name)):
                    reference = self.package_reference(form, target_at)
                self.bind(unit, name, kind, start, public, package_reference=reference)
            return
        self.need(not generic and start == head)
        if kind in ('use', 'pragma', 'for'):
            if kind == 'for':
                self.scan({';', 'record'}, forbidden={'begin', 'end', 'declare'})
                if self.word == 'record':
                    self.record(representation=True)
                self.expect(';')
            else:
                self.statement()
                if kind == 'pragma' and unit is not None:
                    unit.pragmas.append(tuple(self.words[start+1:self.at-1]))
                elif kind == 'use' and unit is not None:
                    unit.use_clauses.append(self.use_clause(start, context=False, public=public))
            return
        if kind in ('type', 'subtype'):
            self.at += 1
            name = self.name()
            tail = self.at
            if unit is not None:
                if public:
                    unit.public_types.setdefault(name, self.lines[start])
            self.scan({';', 'record'}, forbidden={'begin', 'end', 'declare'})
            if self.word == 'record':
                if self.words[self.at-1] == 'null':
                    self.at += 1
                else:
                    self.record()
                self.scan({';'}, forbidden={'begin', 'end', 'declare'})
            self.expect(';')
            if unit is not None:
                words = tuple(self.words[tail:self.at-1])
                partial = kind == 'type' and ('is' not in words or words[-1:] == ('private',))
                base = words[1:] if kind == 'subtype' and words[:1] == ('is',) else ()
                self.bind(unit, name, kind, start, public, partial_type=partial,
                          mark=base if type_mark(base) else ())
                if kind == 'type' and 'is' in words:
                    definition = words[words.index('is')+1:]
                    # Derived types can implicitly declare inherited primitives.
                    # Preserve only enough syntax for a separate E9 veto.
                    i = 0
                    while definition[i:i+1] in (('abstract',), ('limited',), ('synchronized',)):
                        i += 1
                    if definition[i:i+1] == ('new',):
                        unit.derivations.append((start, public, definition[i+1:]))
                    elif definition[i:i+2] == ('interface', 'and') or definition[i:i+3] in (
                            ('task', 'interface', 'and'), ('protected', 'interface', 'and')):
                        unit.derivations.append((start, public, ()))
                # Aspect-bearing enumerations still introduce literal names.
                # The checked closing parenthesis bounds the literal list;
                # representation clauses and record components do not leak.
                enum = ()
                if self.words[tail:tail+2] == ['is', '(']:
                    end = self.pairs[tail+1] + 1
                    if self.words[end] in (';', 'with'):
                        enum = enumeration(tuple(self.words[start:end]) + (';',)) or ()
                for literal in enum:
                    if identifier(literal):
                        self.fact(unit, literal, Binding('literal', start, public, (name,)))
            return
        # Object/number/exception declarations: require the defining-name list
        # and colon, rather than skipping arbitrary unknown scope openers.
        names = []
        while True:
            self.need(identifier(self.word))
            names.append(self.word)
            self.at += 1
            if not self.take(','):
                break
        self.expect(':')
        tail = self.at
        self.statement()
        if unit is not None:
            # A full typed constant declaration (not a number, deferred
            # constant, import, or renaming). Its initializer is not evaluated.
            mark = ()
            if self.words[tail] == 'constant':
                stops = []
                i = tail + 1
                while i < self.at - 1:
                    if self.words[i] in (':=', 'renames', 'with'):
                        stops.append(i)
                    i = self.pairs.get(i, i) + 1
                if len(stops) == 1 and self.words[stops[0]] == ':=' and stops[0] < self.at - 2:
                    parts = tuple(self.words[tail+1:stops[0]])
                    if type_mark(parts):
                        mark = parts
            for name in names:
                self.bind(unit, name, 'object', start, public, mark=mark)

    @staticmethod
    def fact(unit, name, binding):
        unit.direct.setdefault(name, []).append(binding)

    def bind(self, unit, name, kind, position, public, **details):
        unit.bindings.setdefault(name, set()).add(kind)
        self.fact(unit, name, Binding(kind, position, public, **details))

    def record(self, *, representation=False):
        self.expect('record')
        variants = 0
        while True:
            self.scan({'end', 'case'}, forbidden={'begin', 'declare'})
            if self.take('case'):
                self.need(not representation); variants += 1
            else:
                self.expect('end')
                if self.take('record'):
                    self.need(variants == 0)
                    return
                self.expect('case'); self.expect(';')
                variants -= 1; self.need(variants >= 0)

    def condition(self):
        while True:
            self.scan({'then'}, forbidden={';', 'begin', 'end', 'declare'})
            self.at += 1
            if self.words[self.at-2] != 'and':
                return

    def handled_sequence(self):
        self.sequence({'end', 'exception'})
        if self.take('exception'):
            self.expect_handler()

    def expect_handler(self):
        self.need(self.word == 'when')
        while self.take('when'):
            self.scan({'=>'}, forbidden={';', 'end', 'begin', 'declare'})
            self.at += 1
            self.sequence({'when', 'end'})

    def sequence(self, stops):
        while self.word not in stops:
            self.need(self.word not in ('', 'end', 'else', 'elsif', 'exception', 'when'))
            if self.take('<<'):
                self.name(); self.expect('>>'); continue
            name = ''
            if identifier(self.word) and self.words[self.at+1] == ':':
                name = self.name(); self.expect(':')
                self.need(self.word in ('declare', 'begin', 'loop', 'while', 'for'))
            if self.take('declare'):
                self.region(name, True, executable=True)
            elif self.take('begin'):
                self.handled_sequence(); self.close(name)
            elif self.take('if'):
                self.condition(); self.sequence({'end', 'elsif', 'else'})
                while self.take('elsif'):
                    self.condition(); self.sequence({'end', 'elsif', 'else'})
                if self.take('else'):
                    self.sequence({'end'})
                self.expect('end'); self.expect('if'); self.expect(';')
            elif self.take('case'):
                self.scan({'is'}, forbidden={';', 'begin', 'end', 'declare'})
                self.at += 1; self.expect_handler()
                self.expect('end'); self.expect('case'); self.expect(';')
            elif self.word in ('loop', 'for', 'while'):
                self.scan({'loop'}, forbidden={';', 'begin', 'end', 'declare'})
                self.at += 1; self.sequence({'end'})
                self.expect('end'); self.expect('loop')
                if self.word != ';':
                    self.need(name and self.name() == name)
                self.expect(';')
            elif self.word in ('return', 'accept'):
                kind = self.word
                self.scan({'do', ';'}, forbidden={'begin', 'end', 'declare'})
                if self.take('do'):
                    self.handled_sequence(); self.expect('end')
                    if kind == 'return':
                        self.expect('return')
                    elif self.word != ';':
                        self.name()
                self.expect(';')
            else:
                self.need(self.word != 'select')
                self.statement()


def package_header(text, *, body, reserved=RESERVED):
    """Recognize the first library declaration, not any subsequent text match."""
    try:
        walker = Walker(text, reserved)
        walker.context()
        walker.expect('package')
        if body:
            walker.expect('body')
        name = walker.name()
        if body:
            # Register the claim even if its tail is malformed. A selected
            # package cannot evade inventory by breaking a delimiter later.
            return name
        if walker.take('with'):
            walker.scan({'is'}, forbidden={';', 'begin', 'end', 'declare'})
        walker.expect('is')
        walker.need(walker.word not in ('new', 'separate'))
        return name
    except (Unsupported, RecursionError):
        return None


def parse_unit(text, *, body, reserved=RESERVED):
    try:
        return Walker(text, reserved).unit(body)
    except (Unsupported, RecursionError):
        return None


def parse_generic_template(text, reserved=RESERVED):
    """Supplemental member evidence only; never admit a generic unit as a body owner."""
    try:
        return Walker(text, reserved).unit(False, generic_template=True)
    except (Unsupported, RecursionError):
        return None


def parse_library_reference(text, reserved=RESERVED):
    """Context and selected target of a library instantiation or renaming."""
    try:
        walker = Walker(text, reserved)
        walker.need(walker.balanced)
        contexts = walker.context()
        line = walker.lines[walker.at]
        walker.expect('package')
        name = walker.name()
        if walker.take('renames'):
            form = 'renaming'
        else:
            walker.expect('is')
            walker.expect('new')
            form = 'instance'
        start = walker.at
        walker.statement()
        ref = walker.package_reference(form, start)
        walker.need(ref is not None and not walker.word)
        return Unit(name, line, False, contexts, with_names=walker.with_names,
                    public_withs=walker.public_withs, with_clauses=walker.with_clauses,
                    use_clauses=walker.context_uses.copy(), offsets=walker.offsets), ref, walker.offsets[start]
    except (Unsupported, IndexError, RecursionError):
        return None


def parse_private_library(text, reserved=RESERVED):
    """Supplemental type evidence only; never an owner of published sources."""
    try:
        return Walker(text, reserved).unit(False, private_library=True)
    except (Unsupported, RecursionError):
        return None


def private_library_claim(text, reserved=RESERVED):
    """Recognize competing private library names even with unsupported tails."""
    try:
        walker = Walker(text, reserved)
        walker.context()
        walker.expect('private')
        if walker.take('generic'):
            walker.generic_formals()
        walker.need(walker.word in ('package', 'procedure', 'function'))
        walker.at += 1
        return walker.name()
    except (Unsupported, RecursionError):
        return None