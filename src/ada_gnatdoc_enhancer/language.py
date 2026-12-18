"""Which words a source file may use as names, by Ada language version.

The default is the complete Ada 2022 list (RM 2.9) for every file. A consumer
may instead state the GNAT mode its sources are compiled with, because the
text cannot tell: GNAT does not reserve `parallel` even with `-gnat2022`.
The word lists below were measured with GNAT 13.2, 14.2, 15.3 and 16.1, see
`tests/language-fixtures`. They only remove words from the default, and none
of the removed words is syntax to this engine.

Ada 83 and Ada 95 are not supported. They also free words whose syntax the
engine reads (`overriding`, `interface`, `synchronized`, and more in Ada 83).
"""
from __future__ import annotations

import re

from .source_lexer import KEYWORDS as RESERVED, tokenize
from .util import require

MODES = {
    'gnat2005': RESERVED - {'some', 'parallel'},
    'gnat2012': RESERVED - {'parallel'},
    'gnat2022': RESERVED - {'parallel'},
}
# GNAT's configuration pragmas override the switch for their own file only.
PRAGMAS = {'ada_83': None, 'ada_95': None, 'ada_05': 'gnat2005', 'ada_2005': 'gnat2005',
           'ada_12': 'gnat2012', 'ada_2012': 'gnat2012', 'ada_2022': 'gnat2022'}
# Each alternative starts with its own character, so matching stays linear.
COMMENT = r'--[^\n]*(?:\n|\Z)'
BLANK = r'(?:\s|' + COMMENT + ')*'
LEADING_PRAGMA = re.compile(BLANK + r'pragma\b' + BLANK + r'([A-Za-z]\w*)((?:"[^"\n]*"|' + COMMENT +
                            r'|-(?!-)|[^;"-])*);', re.I)


class Unreserved(str):
    """A name that Ada 2022 reserves and this file's version does not.

    The lexer decides once per word and the token carries the decision through
    every grammar function. It equals the plain word. Text derived from it is
    an ordinary string again, so a lost decision rejects and never accepts.
    """
    __slots__ = ()


def lexeme(word: str, reserved: frozenset[str]) -> str:
    return Unreserved(word) if word in RESERVED and word not in reserved else word


def reserved_words(text: str, mode: str | None, name: str = 'source') -> frozenset[str]:
    """The reserved words of one file: its last leading version pragma, else the mode."""
    if mode is None:
        return RESERVED
    position = 0
    while match := LEADING_PRAGMA.match(text, position):
        position = match.end()
        version = match[1].lower()
        if version in PRAGMAS and re.fullmatch(BLANK, match[2]):
            mode = PRAGMAS[version]
            require(mode is not None, f'unsupported Ada language version pragma {match[1]}: {name}')
    return MODES[mode]


def check_names(text: str, reserved: frozenset[str], name: str) -> None:
    """Reject a reserved word in the place of a defining name.

    GNATdoc renders such a file without complaint, so a wrong mode would
    otherwise be published. Covers every name list before a colon, the names
    of subprograms, types and packages, and enumeration literals. This is not
    a legality check; the compiler remains the authority.
    """
    items = [t for t in tokenize(text, reserved) if t.kind not in ('space', 'comment')]
    words = [t.text.lower() for t in items]

    def check(at):
        require(items[at].kind != 'keyword', f'reserved word used as a name: {name}:'
                f"{text.count(chr(10), 0, items[at].start)+1}: {items[at].text}")

    for i, word in enumerate(words[:-1]):
        if word == ':' and i:
            check(i-1)
            while i > 2 and words[i-2] == ',':
                i -= 2
                check(i-1)
        elif word in ('type', 'subtype', 'package', 'function', 'procedure'):
            if word in ('function', 'procedure') and words[i-1:i] in (['access'], ['protected']):
                continue  # an access-to-subprogram definition has no name
            at = i+1 + (words[i:i+2] == ['package', 'body'])
            while at < len(items):
                check(at)
                if words[at+1:at+2] != ['.']:
                    break
                at += 2
            if word == 'type' and words[i+2:i+4] == ['is', '(']:
                at = i+4
                while at < len(items) and words[at] != ')':
                    check(at)
                    at += 1
