# GNATDOC-BODY-004A — callable profile correspondence

This increment uses the T1 subset of the [BODY-003 research](body-profile-resolution-research.md).
The research was merged in [PR #42](https://github.com/zackboll/ada-gnatdoc-enhancer/pull/42)
at `3824e89075919b7e88ce8ce86e7b573fbad337fb`, tree
`816b864faa589ef4ffb16890e289d76638550753`. The
[independent review](https://github.com/zackboll/ada-gnatdoc-enhancer/pull/42#issuecomment-7657553588)
identifies the limits of the research type oracle. Neither the prototype nor the
independent consumer auditor is used at runtime.

## Runtime design and limits

The existing lexical package walker records token positions and direct binding
multiplicity, including nonpublic declarations that can block a binding. The
new body-only profile binder does not change native declaration verification,
the source inventory, source publication modes, or the release version.

* **E3:** Accept an unchanged string token or a decimal real of the form
  `numeral.numeral`, with Ada digit separators, and independently resolve the
  contextual subtype. The token comparison is case-sensitive for strings,
  preserves doubled quotation marks, and does not evaluate expressions. Real
  exponent notation is excluded deliberately. Integer defaults are unchanged.
* **E4:** A bare name must independently select Standard `True` or `False`
  for Standard Boolean, a directly owned initialized public typed constant,
  or an enumeration literal whose directly owned type is the formal's resolved
  type. Deferred constants, number declarations, unproven imported constants,
  selected defaults, and unresolved or competing declarations do not qualify.
  A potentially use-visible homograph cannot replace an immediately scoped
  declaration (RM 8.4(10)); the binder never looks up an entity through `use`.
  It conservatively rejects even later potential lexical shadows. Known
  earlier formal names are also blockers; formal visibility is not inferred.
* **E5:** Keep class-wide identity separate from the specific subtype and use
  the existing type resolution as a prerequisite. No attributes other than
  `'Class`, constraints, shortened library names, or instance members are
  added. Valid tagged-type usage is a compiler qualification condition, not
  something the runtime binder infers by following derivation chains.
* **E6:** Keep an explicit designated profile: kind, null exclusion, protected
  designation, ordered formal names, modes and subtype identities, and separate
  result identity. Anonymous access-to-object, nested anonymous access and
  nested defaults are excluded. A nested profile with an unbound mark cannot
  win or prove that an overload does not overlap. Names, modes and designation
  are compared for conformance but do not by themselves remove a candidate.

Reconciliation first records released links, omissions and ordinary body line
reservations. The second pass can replace an `unsupported-or-unresolved-profile`
omission only with a unique link on a line not already linked or reserved.
The qualification records raw extended results separately from the additive
result. In particular, an unsupported respelling in the generic fixture changes
the raw reason, but does not change the published reason.

E1, E2, E7, E8, E9 and E10 remain outside this change. They need separate
qualification; in particular, abbreviated package names and renamings should
be reviewed together, and USE-based lookup independently.

## Qualification and replay

The baseline is the independently installed official wheel for v0.1.9,
commit `39198ef71aa15b1b237c26742cd2bcf98d1ba008`, tree
`706f983f337fbb53949f264e2bad897f836d0610`, wheel SHA-256
`62089381b58853a2737c53ad7c3207bc7b6e0e2ff4f006167faa357250e9d811`.
The feature comparator uses this wheel's complete publication and a separate
compiler destination map. It does not use candidate metadata to authorize a
change. Disabled and schema-1 output must be byte-identical; schema 2 may differ
only by native links, reciprocal rows, the exact omission transitions, counts
and affected file hashes. The historical release comparators still take the
historical engine, not the feature candidate.

`scripts/qualify_body_profile_conformance.py` runs the shipped Ada fixture,
checks both defining tokens of each of its 12 callables, and compares all
three publication modes. For class-wide, nested formal/result and named-default
checks it inspects compiler type or occurrence records at exact coordinates on
both sides where available. GNAT does not emit separate Standard declaration
occurrences for every use; a compiled and executed client checks the Standard
Boolean, constant and enum defaults in the presence of competing USE sources.
Separate negative compilations replace the class-wide and nested parameter or
result type and require a compiler conformance failure. The publication check
rejects 13 forged variants, including coordinated HTML, navigation and
resealed metadata changes. Both gates run under normal and optimized Python.

For the disposable MEL run, set up GNAT 16.1.0, GPRbuild 26.0.0, and GNATdoc
26.0.0 (20260415), and install the official wheel with the pinned guides extras
in an external environment. Use `scripts/prepare_body_profile_mel.py` with
the MEL repository and a fresh auditor output directory. It verifies the MEL
tree at `e108396b95d3d8515618fd34087cb31632f47a70` and reconstructs the exact
BODY-002 overlay, preimage and result both checked. Then follow the native-only
generation step of the [research replay](../research/gnatdoc-body-003/README.md)
with that auditor. Run `scripts/qualify_body_profile_mel.py --help` for inputs to
the feature replay. The script independently rebuilds the official inventory,
recompiles the Ada source, checks the T1 compiler defining-token map and compares
complete publications. Raw `.ali` files and the baseline, compiler-map and
projection reports are retained in the external workspace; no MEL source is
vendored. The full MEL compiler destination check does not on its own prove
both sites' type binding for every nested mark. The generic compiler controls
are separate corroboration, not a comprehensive MEL semantic proof.

The measured lexical result on the pinned MEL inventory is 1,040 of 1,108
callables (93.86%, formerly 89.71%). All 994 released destinations are preserved:
ordinary bodies rise from 403 to 449, expression destinations stay at 591, and
verified overload destinations rise from 246 to 250. The 68 remaining
omissions are 47 unsupported/unresolved profiles, 10 expression profiles,
8 unsupported/nonconformant ordinary profiles, 2 ambiguities and 1 renaming.
Normal and optimized replay produced identical reports with no raw-versus-final
reconciliation differences. The disposable publication comparison was exact
over 64 disabled files, 111 schema-1 files, and 154 schema-2 files (34 changed:
11 native pages, 11 specification source pages, 11 body source pages and the
presentation manifest). Both re-rendering and rebuilding from pristine
inputs retained the same output hashes.
The retained fixture destination maps are separately checked against
compiler defining tokens: 46 additions to MEL, 46 with the Scheduling Commands
overlay and 32 to OpenCV.Core. The research's 33rd Core candidate,
`OpenCV.Core.Solve_Linear_Program` (`public/opencv-core.ads:1011`, GNAT body
token at `public/opencv-core.adb:6493:13`), stays omitted: the
`Constraint_Tolerance` default is `1.0E-12`, not an admitted simple decimal
real token. `scripts/qualify_body_profile_retained.py` accepts
the three out-of-tree compiled-source and ALI acquisitions to replay these
checks and otherwise uses the pinned maps for publication-only comparisons.