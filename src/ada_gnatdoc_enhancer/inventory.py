"""Conservative source-owned public library-unit and declaration inventory.

A lexical scanner is NOT a complete Ada name resolver. Unsupported scopes must
remain unlinked rather than being guessed. GNATdoc-to-source declaration identity
is checked a second time against the actual rendered signature.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from .config import Config
from .errors import EnhancementError
from .language import RESERVED, check_names, reserved_words
from .source_lexer import malformed, tick_after_lexeme, tokenize
from .util import IDENT, QNAME, require

if TYPE_CHECKING:
    from .body_inventory import Unit

HEADER = re.compile(r"(?im)^\s*(private\s+)?package\s+(" + QNAME + r")\s+(is\b|renames\b)")
SUBPROGRAM = re.compile(r"(?im)^\s*(?:overriding\s+|not\s+overriding\s+)?(function|procedure)\s+("+IDENT+r")\b")
TYPE = re.compile(r"(?im)^\s*(type|subtype)\s+(" + IDENT + r")\b")


def mask_ada(text: str, comments=True, reserved=RESERVED) -> str:
    """Mask quoted literals and comments while preserving offsets and newlines.

    Literals are those of the source lexer, so the tick of an attribute or a
    qualified expression never starts a character literal: in
    Character'('A') only 'A' is masked. `reserved` is the file's own list.
    """
    out = list(text)
    for token in tokenize(text, reserved):
        if token.kind in ('string', 'character') or comments and token.kind == 'comment':
            out[token.start:token.end] = ' ' * (token.end - token.start)
    return ''.join(out)


TERM = re.compile(r'"(?:""|[^"])*"|\'[^\n]\'|[A-Za-z][A-Za-z0-9_]*|[0-9][A-Za-z0-9_#.]*(?:[Ee][+-]?[0-9]+)?|'
                  r':=|=>|/=|<=|>=|\.\.|\S')


def normalized(text: str, reserved=RESERVED) -> str:
    """Stable Ada identity with string/character literal bytes preserved."""
    # Strip comments without losing literals or differences in actual values.
    code=''.join(' ' if t.kind=='comment' else t.text for t in tokenize(text,reserved))
    terms=[];pos=0
    while match:=TERM.search(code,pos):
        term=match[0];pos=match.end()
        if len(term)==3 and term[0]=="'" and terms and tick_after_lexeme(terms[-1],reserved):
            # The tick of Character'('A'), with the same rule as the lexer.
            term="'";pos=match.start()+1
        terms.append(term)
    return ' '.join(t if t.startswith(('"',"'")) else t.lower() for t in terms)


def last_semicolon(masked: str, start: int) -> int:
    # A top-level record type contains semicolons, so its declaration ends at
    # END RECORD rather than the first component's semicolon.
    beginning=masked[start:]
    record=re.search(r'\bis\s+(?:tagged\s+|limited\s+)*record\b',beginning,re.I)
    before_first=masked.find(';',start)
    if record and (before_first<0 or start+record.start()<before_first):
        closer=re.search(r'\bend\s+record\b',masked[start:],re.I)
        if closer is None:raise EnhancementError('unterminated record type')
        # A record may carry aspects after END RECORD. Scan only the suffix
        # for its terminating semicolon; component semicolons are not endings.
        return last_semicolon(masked, start+closer.end())
    depth=0
    for pos in range(start,len(masked)):
        c=masked[pos]
        if c=='(':depth+=1
        elif c==')':depth=max(0,depth-1)
        elif c==';' and depth==0:return pos+1
    raise EnhancementError('incomplete Ada declaration')


def visible_prefix(raw: str, start: int, reserved=RESERVED) -> str:
    text = raw[start:]
    masked = mask_ada(text, reserved=reserved)
    cut = re.search(r"(?im)^\s*private\s*$", masked)
    return text[:cut.start()] if cut else text


def public_declarations(raw: str, reserved=RESERVED) -> list[Declaration]:
    """Compatibility view of the library specification's direct declarations."""
    return declaration_inventory(raw, reserved)[0]


def declaration_inventory(raw: str, reserved=RESERVED) -> tuple[list[Declaration], str | None]:
    """Direct visible declarations of the library specification, and why none
    is known when the walk fails (PUBLICATION-005)."""
    declarations, _, failure = walk_declarations(raw, reserved=reserved)
    return declarations, failure


@dataclass
class NestedScope:
    name: str
    parent: str
    line: int
    start: int
    end: int = 0
    declarations: list[Declaration] = field(default_factory=list)


def walk_declarations(raw: str, *, nested=False, reserved=RESERVED, excluded=None):
    """Inventory public declarations by their declaring scope.

    This is a declaration-boundary walker, not an Ada parser/name resolver.
    Literals/comments are masked with offsets intact. Nested specifications are
    walked to establish their closing boundary. Only a supported generic package
    declaration in a visible package region opens a new documented owner.
    Generic formals/templates and bodies are never promoted to the enclosing
    package. Unknown executable structure is not recovered by searching for END.
    Native profile reconciliation remains a separate, mandatory authority.
    Also returns why no declaration is known when the walk fails; whoever
    publishes must then not treat the empty list as the package's API.
    """
    masked = mask_ada(raw, reserved=reserved)
    header = HEADER.search(masked)
    body_header = re.search(r'(?im)^\s*(?:package\s+body|separate\b)', masked)
    if body_header and (header is None or body_header.start() < header.start()):
        return [], [], None
    if header is None or header[3].lower() != 'is':
        return [], [], None
    if re.match(r'\s*new\b', masked[header.end():], re.I):
        return [], [], None
    lex = list(re.finditer(r'[A-Za-z][A-Za-z0-9_]*|:=|=>|<>|\S', masked))
    words = [m[0].lower() for m in lex]
    size = len(words)
    result = []
    scopes = []
    nested_claim = False
    if excluded is None:
        excluded = {}
    historical_starts = {header.end() + m.end(): header.end() + m.start()
                         for pattern in (TYPE, SUBPROGRAM)
                         for m in pattern.finditer(masked[header.end():])}

    def need(condition):
        require(condition, 'unsupported or unbalanced Ada declaration scope')

    def statement(at):
        """End of one declaration, including record components and aspects."""
        delimiters = []
        records = 0
        for i in range(at, size):
            word = words[i]
            if word in ('(', '['): delimiters.append(word)
            elif word in (')', ']'):
                need(delimiters and delimiters.pop() == {')': '(', ']': '['}[word])
            elif not delimiters:
                if word == 'record' and (i == 0 or words[i-1] not in ('end', 'null')):
                    records += 1
                elif word == 'end' and words[i+1:i+2] == ['record']:
                    records -= 1; need(records >= 0)
                elif word == ';' and not records:
                    return i + 1
                elif word in ('begin', 'declare') or word == 'end' and not records:
                    need(False)
        need(False)

    def marker(at, end):
        depth = 0
        for i in range(at, end):
            if words[i] == '(': depth += 1
            elif words[i] == ')': depth -= 1
            elif not depth and words[i] in ('is', 'renames', ';'):
                return i
        need(False)

    def close(at, name):
        need(words[at:at+1] == ['end'])
        at += 1
        if words[at:at+1] != [';']:
            parts = name.lower().split('.')
            expected = [item for part in parts for item in (part, '.')][:-1]
            if words[at:at+len(expected)] == expected:
                at += len(expected)
            else:
                need(words[at:at+1] == parts[-1:])
                at += 1
        need(words[at:at+1] == [';'])
        return at + 1

    def executable(at, name):
        # Only structured statements with unambiguous keyword closers. A bare
        # block, DECLARE expression, accept body, etc. fails closed for now.
        stack = []
        i = at
        while i < size:
            word = words[i]
            if word == 'end':
                if not stack:
                    return close(i, name)
                need(words[i+1:i+2] == [stack.pop()])
                i += 2
                continue
            if word in ('if', 'case', 'loop', 'select'):
                stack.append(word)
            elif word in ('begin', 'declare', 'accept'):
                need(False)
            i += 1
        need(False)

    def declaration(at, destination, owner, *, formals=None):
        nonlocal nested_claim
        start = at
        nested_owner = destination is not None and destination is not result
        word = words[at]
        if word == 'generic':
            at += 1
            # WITH subprogram/package clauses belong to the formal part. Only
            # an unprefixed package/subprogram starts the generic template.
            formals = []
            while at < size and words[at] not in ('package', 'function', 'procedure'):
                end = statement(at)
                formals.append((at, end))
                at = end
            need(at < size)
            return declaration(at, destination, owner, formals=formals)
        if words[at:at+2] == ['not', 'overriding']: at += 2
        elif word == 'overriding': at += 1
        need(at < size)
        word = words[at]
        if word in ('package', 'task', 'protected', 'function', 'procedure'):
            kind = word
            if kind == 'function' and words[at+1:at+2] == ['(']:
                # Quoted operators are outside the identifier-only contract,
                # but cannot suppress unrelated direct declarations.
                return statement(start)
            at += 1
            body = words[at:at+1] == ['body']
            if words[at:at+1] in (['body'], ['type']): at += 1
            need(at < size)
            name = words[at]; at += 1
            while words[at:at+1] == ['.']:
                need(at+1 < size)
                name += '.' + words[at+1]; at += 2
            boundary = marker(at, size)
            value = words[boundary]
            if value == 'is' and words[boundary+1:boundary+2] not in (
                    ['new'], ['('], ['null'], ['abstract'], ['separate']):
                if nested and destination is not None and formals is not None and kind == 'package' and not body:
                    from .nested_packages import nested_formals
                    spelling = lex[start+1][0]
                    if at != boundary or not re.fullmatch(IDENT, name) or name in reserved:
                        excluded[owner.lower() + '.' + name] = 'unsupported public nested generic package header'
                        return region(boundary+1, name, None, owner)
                    parameters = nested_formals([words[first:last] for first, last in formals], reserved)
                    if parameters is None:
                        excluded[owner.lower() + '.' + name] = 'unsupported generic formal'
                        return region(boundary+1, name, None, owner)
                    nested_claim = True
                    offset = lex[start].start()
                    scope = NestedScope(owner + '.' + spelling, owner, raw.count('\n', 0, offset) + 1, offset)
                    scopes.append(scope)
                    for (first, last), (formal_kind, formal_name) in zip(formals, parameters):
                        admit(first, last, formal_kind, formal_name, scope.declarations, formal=True)
                    end = region(boundary+1, name, scope.declarations, scope.name)
                    scope.end = lex[end-1].end()
                    return end
                if nested_owner and kind in ('function', 'procedure'):
                    need(False)
                # Unsupported scope interiors cannot create owners or declarations.
                return region(boundary+1, name, None, owner, body or kind in ('function', 'procedure'))
            end = statement(start)
            instance = value == 'is' and words[boundary+1:boundary+2] == ['new']
            if (destination is not None and formals is None and kind in ('function', 'procedure') and
                    not body and not instance and not (nested_owner and
                    words[boundary:boundary+2] in (['is', '('], ['is', 'separate']))):
                admit(start, end, kind, name, destination)
            return end
        end = statement(start)
        if destination is not None and word in ('type', 'subtype'):
            need(at+1 < size)
            admit(start, end, word, words[at+1], destination)
        return end

    def admit(start, end, kind, name, destination, *, formal=False):
        begin = lex[start].start(); finish = lex[end-1].end()
        token_offset = begin
        token_line = raw.count('\n', 0, begin) + 1
        # Take spelling/signature verbatim from source, not the masked tokens.
        introduction = {'formal-package': r'with\s+package\s+', 'formal-object': ''}.get(
            kind, r'(?:not\s+overriding\s+|overriding\s+)?' + kind + r'\s+')
        spelling = re.match(introduction + '(' + IDENT + ')', masked[begin:], re.I)
        need(spelling is not None)
        if destination is not result:
            need(name == spelling[1].lower() and name not in reserved)
        # Retain the historical source inventory's associated leading comments
        # and blank lines (and therefore existing search text/profile evidence).
        begin = historical_starts.get(begin + spelling.end(), begin)
        destination.append(Declaration(kind, spelling[1], raw[begin:finish].strip(),
                                       raw.count('\n', 0, begin) + 1, token_line, formal, token_offset))

    def region(at, name, destination, owner, body=False):
        private = False
        while at < size:
            word = words[at]
            if word == 'end': return close(at, name)
            if word == 'private':
                # Preserve the historical private tail of a flat library
                # specification, but close every unit that grants nested authority.
                if destination is result and not nested_claim: return size
                need(not private and not body)
                private = True; destination = None; at += 1
            elif word == 'begin':
                need(body)
                return executable(at+1, name)
            else:
                at = declaration(at, destination, owner)
        need(False)

    start = next((i for i, m in enumerate(lex) if m.start() >= header.end()), size)
    try:
        end = region(start, header[2], result, header[2])
        need(end == size)
    except (EnhancementError, RecursionError) as exc:
        # No recovery guesses: even declarations collected before an ambiguous
        # boundary cannot authorize links from this unit. The reason is kept:
        # whoever publishes must not treat the empty list as the package's API.
        if nested_claim:
            raise EnhancementError(f'cannot establish public nested declaration boundaries in {header[2]}: {exc}') from exc
        return [], [], str(exc)
    return result, scopes, None


@dataclass(frozen=True)
class Declaration:
    kind: str
    name: str
    signature: str
    line: int
    token_line: int | None = None
    formal: bool = False
    token_offset: int | None = field(default=None, compare=False, repr=False)

    @property
    def source_line(self) -> int:
        """Actual declaration token, retaining the legacy documentation start.

        The boundary walker captures this before legacy comment association.
        Hand-built legacy records can derive an offset within their own source
        slice; no name lookup or overload guess occurs.
        """
        if self.token_line is not None:
            return self.token_line
        # Only comments are skipped: the first token never depends on the mode.
        masked = mask_ada(self.signature, reserved=RESERVED)
        token = re.search(r'\S', masked)
        require(token is not None, 'declaration lacks a source token')
        return self.line + self.signature.count('\n', 0, token.start())


@dataclass
class Package:
    name: str
    path: Path
    imports: frozenset[str]
    uses: frozenset[str]
    public_types: dict[str, Declaration]
    declarations: list[Declaration]
    source: str
    reserved: frozenset[str] = RESERVED
    # Why the declaration boundaries could not be established, if they could not.
    inventory_error: str | None = None
    parent: str | None = None
    package_line: int | None = None
    scope: Unit | None = None
    excluded_nested: dict[str, str] = field(default_factory=dict)
    scope_offset: int = 0


def type_inventory(name, declarations):
    symbols = {}
    for decl in declarations:
        if decl.kind not in ('type', 'subtype'): continue
        key = decl.name.lower()
        require(key not in symbols, f'duplicate public type identity: {name}.{decl.name}')
        symbols[key] = decl
    return symbols


def _one(path: Path, mode: str | None = None, *, scopes=None) -> Package | None:
    source = path.read_text(encoding='utf-8')
    # Only the header and context clauses are read from this masking; the
    # file's reserved words are known only once it is a public specification.
    masked = mask_ada(source, reserved=RESERVED)
    header = HEADER.search(masked)
    body_header = re.search(r'(?im)^\s*(?:package\s+body|separate\b)', masked)
    if body_header and (header is None or body_header.start() < header.start()):
        return None
    if not header:
        # Ignored only for explicitly private library packages and Ada helper units.
        if re.search(r'(?im)^\s*(?:package\s+body|separate\b)', masked): return None
        raise EnhancementError(f"unsupported Ada library-unit header: {path}")
    if header[1]: return None
    name = header[2]
    reserved = reserved_words(source, mode, path.name)
    if mode is not None: check_names(source, reserved, path.name)
    broken = malformed(source, reserved)
    if broken is not None:
        raise EnhancementError(f"malformed Ada lexical element: {path.name}:"
                               f"{source.count(chr(10), 0, broken[0]) + 1}: {broken[1]}")
    context = masked[:header.start()]
    imports = set()
    for clause in re.finditer(r"(?ims)^\s*(?:private\s+|limited\s+)?with\s+([^;]+);", context):
        imports.update(v.strip().lower() for v in clause[1].split(','))
    contents = visible_prefix(source, header.end(), reserved)
    current = mask_ada(contents, reserved=reserved)
    uses = set()
    for clause in re.finditer(r"(?im)^\s*use\s+(?!type\b)([^;]+);", current):
        uses.update(v.strip().lower() for v in clause[1].split(','))
    excluded = {}
    declarations, nested, failure = walk_declarations(source, nested=scopes is not None, reserved=reserved,
                                                      excluded=excluded)
    # A failed walk that claimed nested ownership raises; any other failure is
    # recorded, never published as an empty API (PUBLICATION-005). Nested
    # owners exist only after a successful walk, so they never carry a failure.
    pkg = Package(name, path, frozenset(imports), frozenset(uses), type_inventory(name, declarations),
                  declarations, source, reserved, failure, excluded_nested=excluded)
    if nested:
        # Independent library-unit header check; HEADER alone can match a local
        # package in an unsupported compilation unit, so it cannot grant nesting.
        from .body_inventory import parse_generic_template, parse_unit
        pkg.scope = parse_unit(source, body=False, reserved=reserved) or parse_generic_template(source, reserved)
        require(pkg.scope is not None and pkg.scope.name == name.lower(),
                f'unsupported library owner for public nested generics: {name}')
        for s in nested:
            unit = parse_unit(source[s.start:s.end], body=False, reserved=reserved)
            require(unit is not None and unit.name == s.name.rsplit('.', 1)[-1].lower(),
                    f'unsupported nested specification boundary: {s.name}')
            scopes.append(Package(s.name, path, pkg.imports, frozenset(), type_inventory(s.name, s.declarations),
                                  s.declarations, source, reserved, parent=s.parent.lower(), package_line=s.line,
                                  scope=unit, scope_offset=s.start))
    return pkg


def direct_callables(package: Package) -> tuple[str, ...]:
    """Target evidence only in an ordinary, flat source-owned public package.

    The general inventory is not a scope resolver. Decline the new renaming
    projection entirely when nested/generic/executable scopes could interfere.
    """
    if package.parent is not None: return ()
    masked=mask_ada(package.source,reserved=package.reserved)
    header=HEADER.search(masked)
    if header is None or header[3].lower()!='is':return ()
    if re.search(r'\bgeneric\b',masked[:header.start()],re.I):return ()
    public=mask_ada(visible_prefix(package.source,header.end(),package.reserved),reserved=package.reserved)
    if re.search(r'\b(package|generic|task|protected|begin|declare)\b',public,re.I):return ()
    return tuple(d.signature for d in package.declarations if d.kind in ('procedure','function'))


def packages(config: Config) -> dict[str, Package]:
    results = {}
    for folder in config.sources:
        for path in sorted((config.root / folder).rglob('*.ads')):
            require(not path.is_symlink(), f"symlink Ada source: {path}")
            nested = []
            pkg = _one(path, config.language_mode, scopes=nested)
            if pkg is None: continue
            for owner in (pkg, *nested):
                key = owner.name.lower()
                require(key not in results, f"duplicate Ada public package: {owner.name}")
                results[key] = owner
    require(results, "no public Ada packages discovered")
    if config.expected_packages:
        expected = {p.lower() for p in config.expected_packages}
        require(expected == set(results), f"public package inventory mismatch: {sorted(expected ^ set(results))}")
    return results
