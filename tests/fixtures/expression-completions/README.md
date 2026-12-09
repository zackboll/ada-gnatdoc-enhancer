# Expression-completion controls

`expression_fixture` is the original compile-only profile control. The two
`collision_fixture` bodies share one specification and are both compile-only
GNAT Ada 2022 inputs. The omission-only variant adds `Refined_Global` on the
two `Read` completions. This is legal with the specification's `Global` and
the package body's state refinement, but deliberately outside the lexical
allowlist. The other variant admits both `Read` overloads.

GNAT identifies `Ordinary_First` and `Expression_Second` at line 3, columns
13 and 91; `Expression_First` and `Ordinary_Second` at line 4, columns 13 and
62; `Collision_First` and `Collision_Second` at line 5, columns 13 and 61.
The line-addressable publication preserves the ordinary link on each mixed
line and omits both expressions on the expression-only line. It omits the
declare-expression body and the unsupported aspect with
`implementation-expression`, and the specification-defined declare-expression
with `specification-expression`. The `Read` specification lines 11 and 12
correspond to body lines 9 and 8, respectively, in both compiler runs.

`r1-reproduction.json` records the focused released-wheel versus reviewed and
corrected reconciliation. Its invalid controls are not claimed to be legal
Ada: duplicate `Post`, class-wide `Post` on a nonprimitive function, and
trailing `Inline` on a completion with a prior declaration. The complete
publication control uses the legal `Refined_Global` alternative instead.