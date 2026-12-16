# Compiler-checked declaration-marker fixture (GNATDOC-PUBLICATION-001)

Synthetic, Apache-2.0. `markers/source/src/markers.ads` declares every form
whose overriding indicator or `is abstract`/`is null` completion GNATdoc
26.0.0 omits: abstract and null procedures, abstract functions, indicators on
the same and on a separate line, `not overriding`, an overriding null
procedure, an overriding expression function, anonymous access-to-subprogram
formals, defaults and two null overloads. A root tagged record type is
deliberately absent: GNATdoc 26.0.0 links its "Tagged types" index entry to a
page it does not generate (U3), which is outside this fixture.

`markers/pristine/api` is the unmodified output of GNATdoc 26.0.0 (20260415),
SHA-256 `d256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5`,
`-P markers_fixture.gpr --backend html --generate public --style leading`.
The output does not depend on the checkout location.

`variants/*.ads` are the positive file with the substitutions recorded in
`cases.json`, which also records whether GNAT 14.2 (`gcc -c -gnatc
-gnat2022`) accepts each one and the expected enhancer outcome against the
original output. `scripts/qualify_declaration_markers.py` recompiles every
source, regenerates the native output (it must equal these bytes), checks
each legal variant against its own fresh GNATdoc output, and checks the
outcomes; `tests/test_declaration_markers.py` replays the enhancer half
without GNAT.

`native/*.html` is the unmodified GNATdoc page of each `renaming-*` variant,
from the same command (GNATDOC-PUBLICATION-001-R1). These variants rename a
name that also has an `overriding` or a `not overriding` overload, rename a
sole marked declaration, and rename a unique ordinary declaration. All four
are legal Ada; only the last renaming is projected. `own_rejection` names the
one declaration that must be rejected against the variant's own page. The
qualification script also regenerates these pages and compares their bytes.
