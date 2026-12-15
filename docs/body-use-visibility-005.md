# GNATDOC-BODY-005 — verified USE-package visibility

Schema 2 can link an ordinary subprogram body or an expression function when
its fully conformant profile uses a bare subtype mark supplied by an enumerable
`use` package clause. The existing schema and publication rules are unchanged.
There is no GNAT or semantic-database dependency at runtime.

## Supported subset

The walker records context and immediate declarative-region clauses, preserving
token position, public/private region and package names. It does not export
nested declarations or nested `use` clauses to the enclosing package. The
resolver treats the specification and implementation as distinct lexical sites:

1. Establish the applicable region using the public specification, parsed
   library ancestors and, for completions, the package body. A private ancestor
   clause cannot supply a name in a public descendant's specification. A clause
   after the header in the same declarative region cannot authorize a link.
2. Bind every relevant `use` package target at the clause, not the callable.
   In a context clause only preceding `with` clauses of that context can prove
   the full library path. In a package region a unique, nonlimited library path
   can also be established relative to the enclosing library packages. A later
   alias or a descendant's `with` cannot change an inherited clause's target.
3. Require all used packages and all parents of their selected paths to be
   inventoried public specifications. At the callable site, reject a competing
   direct declaration (including a homonym in `Standard`), a possible child/library binding, multiple suppliers,
   or an opaque implicit declaration. A public full type must be uniquely
   declared by the supplier; a private view or a `subtype` declaration does
   not supply new E9 identity evidence. Ordinary `use type` exposes operators,
   not identifiers; `use all type` is not enumerated. A nested target, renamed
   USE target, instance or generic used package is not followed.
4. Independently bind both complete profiles, then apply the existing
   conformance and candidate overlap checks. A partial E9 profile cannot rule
   out an overload. E9 cannot displace a previously qualified link or reserved
   ordinary-body line, or alter an unaffected omission. E10 is not enabled.

Implicit declarations from unknown derivations can block a new identity. The
only predefined derivation exception is a directly identified
`Ada.Finalization.Limited_Controlled` record extension with no interface
progenitors: its named inherited primitives (`Initialize` and `Finalize`,
Ada RM 7.6) are still blockers for those names. This is not derivation-chain
resolution.

## Bound inputs and publication

The historical five-field schema-2 native manifest still binds the complete
public specification and eligible body inventories. All project declarations
used for E9 must come from those bytes. The separate BODY-004C supplemental pin
keeps its existing contract; E9 cannot use those private-child declarations as
positive evidence or to exclude a competitor. An omission does not make the
source page ineligible, and an E9 proof does not make a private or otherwise
ineligible page publishable.

## Qualification

On the immutable MEL corpus (`e108396b95d3d8515618fd34087cb31632f47a70`,
tree `6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027`), E9 adds four ordinary bodies
and ten expression functions. With authorized BODY-004C supplemental evidence,
this is **1,107 of 1,108** callables (99.91%): 470 ordinary bodies and 637
expression functions. Without that separate pin it is **1,105 of 1,108**;
the two E7-dependent `Close` overloads remain omitted. `Add_Job_Intervals`
remains intentionally unlinked: it is a renaming-as-declaration, not an
independently implemented subprogram.

The retained MEL and Core checkpoints remain 1,027 and 272 destinations.
The retained Scheduling overlay adds six compiler-identified destinations
to its 1,038 checkpoint. These are measurements on pinned inputs, not general
Ada coverage guarantees.

`scripts/qualify_body_use_visibility.py fixture` compiles independent GNAT
controls and requires exact publication projection and stale-pin rejection.
Run it under normal Python and `-O`, pointing `--frozen-c-python` at an isolated
installation of merged BODY-004C. `pinned-mel` consumes the pristine native
export and the separately qualified B/C publications and compiles the immutable
Scheduling.Commands body in its original GNAT project. `retained` consumes
independently replayed frozen checkpoints; see the command's `--help` and
the [BODY-004C replay](body-profile-conformance-004c.md). The compiler ledger
checks the defining tokens, complete profiles, type declarations and the
package occurrence at the actual USE clause. The publication comparator does
not authorize destinations from candidate HTML or metadata.

### R1: Standard visibility regression

Under Ada RM 8.4, a directly visible `Standard` type hides a homonymous type
made potentially use-visible by a package `use`. The reviewed revision
`b00b20f64a5e72123e993866341968b0af6ba12d` missed GNAT's target-dependent
`Standard.Long_Long_Long_Integer`. In `standard-hidden`, GNAT recorded
`5V13*Pick{long_long_long_integer} 3|2b13`. Replacing only the expression's
`Standard` qualifier with `E9.Kinds` was rejected: GNAT expected the Standard
type and found the type defined in `e9-kinds.ads:2`. The reviewed resolver,
however, issued an `E9.Kinds` witness at each site and linked specification
line 5 to body line 2. With E9 disabled it had preserved the omission.

The `-gnatS` output from the x86-64 GNAT 13.2, 14.2, 15.3, and 16.1 compilers
listed the same named types, subtypes, and exceptions. Only
`Long_Long_Long_Integer` was missing from the combined historical Standard
names and E9 exclusions. R1 adds it only to the E9 exclusions: it never
supplies a Standard type identity, even on targets that provide that type.
Explicit selection of the package type still works where previously supported.
The compiler and byte-parity controls cover both selections and result-only
overloads with reversed body order; an unresolved Standard profile must not
rule out an overload.

`scripts/check_body_use_browser.py` consumes the authorized pinned MEL report,
checking both source pages and the defining tokens through reciprocal navigation
in all eight Chromium configurations. The separate
[BROWSER-001 screenshot gate](gnatdoc-browser-reproducibility-001.md) is unchanged.