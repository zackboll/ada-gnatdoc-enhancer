# Compiled language-mode fixtures (GNATDOC-PUBLICATION-003)

Synthetic, Apache-2.0. `parallel/source/src` uses `parallel` as an ordinary
name in every naming position that the enhancer reads, and in comments,
strings and character literals. It is legal with `-gnat2012` and `-gnat2022`.
`some/source/src` is the same code with the word replaced by `some`, without
the Ada 2012 expression functions. It is legal with `-gnat2005` only. The two
must stay equal up to the word.

`quotes` uses a character type named with the word in qualified expressions,
such as `Parallel'('A')`. `letters` is the smallest such package, with an
expression function, so it exists only in `parallel`.

`*/pristine/api` is the unmodified output of GNATdoc 26.0.0 (20260415), SHA-256
`d256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5`,
`--backend html --generate public --style leading`.

`words.json` lists, for each GNAT mode, which words of the Ada 2022 list the
compiler accepts as a function name, and the compilers that were measured.

`cases.json` records changes to one of the sites, with the decision of GNAT and
that of the enhancer: accept, reject with a reason, or omit the named body
links. Each enhancer decision is for the mode in the record.

`scripts/qualify_language_modes.py` checks all of it with GNAT and, if it is
given, GNATdoc. `tests/test_language_modes.py` replays the enhancer's half
without them.
