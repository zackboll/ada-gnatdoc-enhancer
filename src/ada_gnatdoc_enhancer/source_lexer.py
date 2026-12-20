"""Canonical executable-ada-catalog-v1 display lexer.

Adapted from MEL Bridge docs/tools/ada_examples.py at
039bd4f05be969f0f224747728dfbae5305ee29b (Apache-2.0).
Tokenization is display-only, never compiler or execution evidence.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass

KEYWORDS = frozenset("""abort abs abstract accept access aliased all and array at
begin body case constant declare delay delta digits do else elsif end entry
exception exit for function generic goto if in interface is limited loop mod new
not null of or others out overriding package parallel pragma private procedure
protected raise range record rem renames requeue return reverse select separate
some subtype synchronized tagged task terminate then type until use when while
with xor""".split())
PATTERN = re.compile(
    r'(?P<space>\s+)|(?P<comment>--[^\r\n]*)|'
    r'(?P<string>"(?:""|[^"\r\n])*")|'
    r"(?P<character>'[^\r\n]')|(?P<attribute>'[A-Za-z][A-Za-z0-9_]*)|"
    r'(?P<number>[0-9](?:_?[0-9])*(?:#[0-9A-Fa-f](?:_?[0-9A-Fa-f])*'
    r'(?:\.[0-9A-Fa-f](?:_?[0-9A-Fa-f])*)?#|(?:\.[0-9](?:_?[0-9])*)?)'
    r'(?:[Ee][+-]?[0-9](?:_?[0-9])*)?)|'
    r'(?P<identifier>[^\W\d_](?:\w)*)|'
    r'(?P<operator>:=|=>|\.\.|\*\*|/=|<=|>=|<<|>>|<>|[&()*+,\-./:;<=>\[\]|\'])|'
    r'(?P<plain>.)', re.UNICODE)


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    start: int
    end: int


# RM 2.2(7) needs no separator in Character'('A'), so what follows an
# apostrophe cannot tell a tick from a character literal; what precedes it
# can, as in GNAT's scanner. After a name, an attribute, a literal or a
# closing bracket it is the tick of an attribute or a qualified expression;
# anywhere else it starts a character literal. Whether a word is a name
# depends on the reserved words of the file's language version.
TICK_AFTER_KINDS = frozenset(("identifier", "attribute", "number", "string", "character"))
TICK_AFTER_TEXT = frozenset((")", "]"))
# GNAT's scanner also takes an apostrophe after these reserved words for a
# tick, as in A.all'Access; no legal expression has a character literal there.
TICK_AFTER_WORDS = frozenset(("all", "delta", "digits"))
# What may follow a tick: a qualified expression or an attribute designator.
ATTRIBUTE_WORDS = frozenset(("access", "delta", "digits", "mod", "range"))
# The words that some language modes reserve and others leave as names.
MODE_WORDS = frozenset(("parallel", "some"))


def tick_after(previous):
    """Whether an apostrophe after this significant token is a tick."""
    return previous is not None and (previous.kind in TICK_AFTER_KINDS or previous.text in TICK_AFTER_TEXT or
                                     previous.kind == "keyword" and previous.text.lower() in TICK_AFTER_WORDS)


def tick_after_lexeme(text, reserved=KEYWORDS):
    """tick_after for a lexeme given only as its text, for readers with their own tokens."""
    if not text:
        return False
    if text[0].isalpha():
        return text.lower() not in reserved or text.lower() in TICK_AFTER_WORDS
    # A string or character literal or an attribute, but not a tick itself.
    return text[0].isdigit() or len(text) > 1 and text[0] in "\"'" or text in TICK_AFTER_TEXT


def tokenize(text, reserved=KEYWORDS):
    tokens = []
    cursor, previous = 0, None
    while cursor < len(text):
        match = PATTERN.match(text, cursor)
        kind = match.lastgroup
        if kind == "character" and tick_after(previous):
            tokens.append(Token("operator", "'", cursor, cursor + 1))
            previous = tokens[-1]
            cursor += 1
            continue
        if kind == "identifier" and match[0].lower() in reserved:
            kind = "keyword"
        tokens.append(Token(kind, match[0], match.start(), match.end()))
        if kind not in {"space", "comment"}:
            previous = tokens[-1]
        cursor = match.end()
    if "".join(t.text for t in tokens) != text:
        raise ValueError("Ada lexer did not preserve source")
    return tokens


def malformed(text, reserved=KEYWORDS):
    """The first quotation mark or apostrophe that no Ada lexical element explains.

    Returns (offset, reason) or None. An apostrophe is a character literal, or
    a tick where tick_after allows one, followed by a parenthesis, a bracket or
    an attribute designator. This is not a legality
    check; it keeps a broken literal from moving declaration boundaries.
    """
    previous = pending = suspect = None

    def failure(offset, reason):
        if suspect is not None and suspect[0] <= offset:
            reason += (f"; the character literal at offset {suspect[0]} follows {suspect[1]!r}, "
                       "a reserved word in this language mode")
        return offset, reason

    for token in tokenize(text, reserved):
        if token.kind in ("space", "comment"):
            continue
        if pending is not None:
            if not (token.text in ("(", "[") or token.kind == "identifier" or
                    token.kind == "keyword" and token.text.lower() in ATTRIBUTE_WORDS):
                return failure(*pending)
            pending = None
        if token.kind == "plain" and token.text == '"':
            return failure(token.start, "unterminated string literal")
        if token.kind == "attribute" or token.text == "'":
            if not tick_after(previous):
                return failure(token.start, "apostrophe is neither a character literal nor a tick")
            if token.text == "'":
                pending = (token.start, "tick is not followed by a parenthesis or an attribute")
        if (suspect is None and token.kind == "character" and previous is not None and
                previous.kind == "keyword" and previous.text.lower() in MODE_WORDS):
            suspect = (token.start, previous.text)
        previous = token
    return None if pending is None else failure(*pending)


def chains(tokens, start, stop):
    """Maximal selected names; never resume midway through a selected chain."""
    i = start
    while i < stop:
        if tokens[i].kind != "identifier" or (i and tokens[i - 1].text == "."):
            i += 1
            continue
        end = i + 1
        while end + 1 < stop and tokens[end].text == "." and tokens[end + 1].kind == "identifier":
            end += 2
        yield i, end, "".join(t.text.lower() for t in tokens[i:end])
        i = end


def annotate(text, occurrences=(), reserved=KEYWORDS):
    """One canonical, balanced serialization; no generated metadata is trusted."""
    starts = {r["start"]: r for r in occurrences}
    ends = {r["end"]: r for r in occurrences}
    if len(starts) != len(occurrences) or len(ends) != len(occurrences):
        raise ValueError("duplicate example link span")
    output = []
    for token in tokenize(text, reserved):
        if token.start in starts:
            output.append('<a class="ada-reference" href="' + html.escape(starts[token.start]["href"], quote=True) + '">')
        escaped = html.escape(token.text)
        if token.kind not in {"space", "identifier", "plain"}:
            escaped = '<span class="ada-' + token.kind + '">' + escaped + '</span>'
        output.append(escaped)
        if token.end in ends:
            output.append('</a>')
    # Chromium otherwise drops the final source newline from Selection.toString.
    # This empty inline box contributes no text (including to accessible text).
    return "".join(output) + '<span class="ada-source-end" aria-hidden="true"></span>'
