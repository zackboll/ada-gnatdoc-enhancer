# Compiler-checked enumeration fixture (GNATDOC-PUBLICATION-002)

Synthetic, Apache-2.0. `enumerations/source/src/enumerations.ads` declares
enumerations of 10, 11, 13, 17 and 20 literals with a comment above each
literal, and thirteen-literal enumerations with no comments, trailing
comments, comments above visible literals only, some and alternating
comments, blank lines, several literals on a line, and character literals.
Two types have the same literals (`Thirteen` and `Twin`).

`enumerations/pristine/api` is the unmodified output of GNATdoc 26.0.0
(20260415), SHA-256
`d256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5`,
`-P enumerations_fixture.gpr --backend html --generate public --style leading`.

`variants/*.ads` are the positive file with the substitutions recorded in
`cases.json`, which also records whether GNAT 14.2 (`gcc -c -gnatc
-gnat2022`) accepts each one and the expected enhancer outcome against the
original output. `native/*.html` is the unmodified GNATdoc page of each legal
variant. `own_rejection` names the one declaration that must be rejected
against that page: legal Ada whose rendering is not supported. Some of these
variants are accepted against the original output, because they change only
text that GNATdoc omits; the omitted literals are recorded in the report.

`scripts/qualify_declaration_markers.py --fixture enumerations` recompiles
every source, regenerates every native page (the bytes must be equal) and
checks the outcomes. `tests/test_declaration_enumerations.py` replays the
enhancer half without GNAT.
