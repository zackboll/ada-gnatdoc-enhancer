# Optional offline Ada source browser

Source browsing is **disabled by default**. Existing configurations produce
the same publication bytes apart from the release-version field on upgrade.
Source pages require no JavaScript, runtime Python,
network service, GitHub source URL, font download or CDN.

## Visibility and scope

| Configuration | Publication |
| --- | --- |
| No `[source_view]` table | Existing documentation; no source browsing |
| Schema 1 (available in v0.1.7) | Selected complete `.ads` specifications only |
| Schema 2 (introduced in v0.1.8) | Specifications and explicitly authorized complete `.adb` bodies |

Enabling this feature deliberately publishes the **entire original `.ads`
file**, including comments and any **private section inside a public package
specification**. It does not redact that section or claim the text is public-only.
**Security warning:** Review specifications for confidential material before
enabling schema 1. Schema 2 additionally exposes private helpers and other
implementation details in complete authorized bodies. Generated publication
metadata cannot authorize a body.

Only public library package specifications independently discovered in the
configured source directories are eligible. Schema 1 excludes `.adb` files;
schema 2 additionally authorizes complete bodies of eligible packages. Neither
mode publishes arbitrary repository files, private library units or unselected
dependencies. The existing conservative Ada inventory and exact native
profile reconciliation authorize type, subtype, function and procedure links,
plus existing supported constant identities. Unsupported declarations receive
no guessed link. Package headings have package-level links. Overloads retain
their distinct native anchors and actual declaration-token source lines.

## Configuration and reviewed input evidence

The versioned contract is strict; all four fields are required:

```toml
[source_view]
schema_version = 1
mode = "public-specifications"
native_manifest = "docs/source-native.json"
native_manifest_sha256 = "<SHA-256 of the reviewed input evidence>"
```

`native_manifest` is a project-relative, source-owned input, **not**
`api/presentation.json`. Its schema-1 JSON has `files` (complete pristine native
API HTML/CSS SHA-256 inventory) and `sources` (complete eligible specification
SHA-256 inventory). Paths and hashes are exact, case-sensitive identities.
Pinning both inputs prevents a resealed output manifest from authorizing
substituted source, wrong native anchors or swapped overload destinations.

Before adding the opt-in table, acquire pristine GNATdoc **26.0.0** output and
record its identity with the shipped source-distribution utility:

```sh
python /absolute/enhancer/scripts/pin_source_view.py \
  --source-root /absolute/project --config docs/gnatdoc-enhance.toml \
  --site /absolute/pristine-site \
  --output /absolute/project/docs/source-native.json
```

Independently review the input acquisition and evidence; commit the JSON and its
printed hash in configuration. Do not generate authorization from an enhanced
publication. Regenerate/review the pin after changing source or native input.
Then use the normal enhance/verify commands with the opt-in configuration.
No original Ada file or pristine acquisition is edited. As with existing
enhancement, the publication copy of native HTML receives bounded insertions.

### Opt in separately to specification and body browsing

```toml
[source_view]
schema_version = 2
mode = "public-specifications-and-bodies"
native_manifest = "docs/source-native-bodies.json"
native_manifest_sha256 = "<SHA-256 of independently reviewed schema-2 evidence>"
```

This mode publishes the **whole original `.adb`**, not just implementations of
public declarations. Private helpers, algorithms, comments and any sensitive
material in the file become public. Review every complete file and its
redistribution terms before enabling this mode. If you cannot publish all
eligible bodies in the configured source selection, use schema 1 or a separately
reviewed, appropriately scoped input tree. A bodyless public package is allowed.

Generate a new pin with `pin_source_view.py --schema-version 2` and the same
arguments as above, using a configuration without `[source_view]`. Do not
overwrite the old pin or re-seal an enhanced publication. The schema-2 evidence
has exactly five fields: `schema_version` (integer `2`), `mode` (the exact string
above), `files` (pristine native API HTML/CSS paths to SHA-256), `sources` and
`bodies`. The latter two objects map complete canonical project-relative `.ads`
and `.adb` paths, respectively, to objects with exactly `package` (the exact
specification spelling) and `sha256` (lowercase SHA-256 of the original complete
file bytes). They are inventories, not body allowlists: verification discovers
the eligible set again from the tree and requires exact agreement. Filename
stems do not determine ownership. Unknown fields, encoded paths, symlinks,
duplicate or case-colliding paths/owners and cross-directory ownership fail.

Each configured directory is a nonoverlapping ownership domain. The first
library declaration in an eligible body names an ordinary public package
selected by the specification and native inventories in the same domain.
Generic library templates, package renamings, instances, stand-alone subprograms
and separate subunits do not authorize `.adb` publication. If an eligible
body's complete single-unit boundary cannot be established (e.g. an unsupported
statement or a second compilation unit), publication fails closed.

### Optional schema-2 private-child type evidence

Schema 2 can additionally use a reviewed private-child specification to resolve
a type mark in an explicitly aliased **body** formal through a direct package
renaming and a checked nonlimited context clause. A declaration of a subtype
alias does not establish that two types differ. If the private child is not
authorized, an overload that needs it remains ambiguous. This option is not
available in schema 1 and does not change the five-field native manifest.

```toml
[source_view.supplemental_evidence]
manifest = "docs/source-private-dependencies.json"
sha256 = "<SHA-256 of the independently reviewed supplemental manifest>"
```

The supplemental JSON has exactly three fields: `schema_version` (integer
`1`), `native_manifest_sha256` (the exact configured native evidence digest),
and `private_children` (a nonempty object). Each key in `private_children` is a
canonical project-relative `.ads` path in a configured source directory. Each
value has exactly `package` (the lowercase qualified library-unit identity) and
`sha256` (lowercase SHA-256 of the complete original file bytes). The loader
checks the separate manifest pin and its native binding; enhance and verify
check them again, validate the source hashes and library ownership, and reject
duplicate claims or missing files. Unlisted files cannot supply type evidence.

Use `scripts/pin_source_view.py --schema-version 2 --source-root <root>
--config <config> --native-manifest <project-relative-path>
--native-manifest-sha256 <reviewed-native-digest> --private-spec <relative-ads>
--output <new-manifest-path>` to draft the supplemental manifest. Repeat
`--private-spec` to select more than one file. Independently review the selected
complete sources, unit names and manifest before placing its SHA-256 in TOML.
Keep both evidence files outside the published site. Changing the native pin
requires re-review of the supplemental binding, even if the private bytes did
not change. Do not derive authorization from an enhanced site.

The only new publication identity is `source_view.supplemental_evidence` in
`api/presentation.json`, containing the configured manifest path and SHA-256.
`source_view.native_evidence` is unchanged. No supplemental manifest content,
private-library source, source page, native declaration link or search entry is
published. This does not redact names or comments already present in a public
specification or eligible complete body. Output metadata cannot authorize
modified input, even when the output hashes have been recomputed.

## Layout and navigation

For `ada/src/ams-mel-ir-image.ads`, the static page is
`api/source/ada/src/ams-mel-ir-image.ads.html`. Native declaration headings gain
a small **View source** link. `AMS.MEL.IR.Image.Navigation_Report`, for example,
opens that file at `#L663`; `Submit_Navigation_Report` opens at `#L775` in the
retained MEL qualification input. These are qualification examples, not fixed
counts or promised locations for future revisions.

In schema 2, native headings instead say **View specification** and, when there
is a verified destination, **View body**. Types and subtypes have specification
links only. The **Corresponding operations** list pairs line-numbered declarations and bodies
in both directions without adding text inside the source `<code>` element.

Every schema-1 specification and every schema-2 specification and body has a
**Back to API documentation** link above the code. This includes generic
instances and specifications with no published body. The link goes directly
to the native page for the same library package, whose package heading and
compilation-unit link are reconciled against the pinned native input. It does
not select a declaration or depend on the API shell's JavaScript router.
Verification reconstructs the exact link from those inputs, not from the
generated publication manifest.

The link is relative to the source page. It works from a direct bookmark,
including a physical line such as `#L663`, with JavaScript disabled, offline,
and under arbitrary repository prefixes on GitHub Pages. It does not rely on
browser history and is not included when copying the source code.

### How body destinations are established

This is a conservative lexical subset of Ada 2022 RM 6.3, 6.3.1 and 6.8, not a
compiler or general Ada name resolver. Review and compile the same production
sources independently. A link requires one direct, complete same-package
implementation of a public native-backed declaration,
with matching callable kind, defining name, parameter names, order, modes, explicit aliasing,
supported subtype and result identities, and defaults. Omitted `in` and explicit
`in` are equivalent. Known Standard and
directly owned type marks can be matched in selected and bare notation when
their binding is established. Unresolved aliases, use visibility and possible
shadowing are not treated as name equivalence. Overloads match independently of
the order in either file. Duplicate, unresolved or otherwise ambiguous candidates
do not win by position.

The body-only BODY-004A pass supports these additional forms:

* String and simple decimal real literal defaults with identical token spelling
  and a separately resolved contextual subtype on each side. Integer defaults
  retain their prior behavior. Based literals, exponents, signed literals,
  concatenation, calls, qualifications and aggregates are not supported defaults.
* Bare named defaults: Standard `True`/`False` for `Standard.Boolean`, a unique
  initialized typed constant directly owned by the public specification, or a
  unique literal of the formal's directly owned public enumeration type. Unknown,
  deferred, selected, hidden and ambiguous names are not evidence. `use` never
  supplies a default-name identity.
* `T'Class` when the underlying mark binds independently. A specific subtype
  and its class-wide subtype are distinct. Other attributes and constraints are
  not matched.
* `[not null] access [protected] procedure/function` parameters. Nested formal
  names, order, modes and subtype identities, and the function result identity
  must all agree. Access-to-object, nested anonymous access and nested defaults
  are outside this subset.

This pass does not change native declaration admission or source visibility.
It can only replace a released unsupported-profile omission with a unique link;
all released links and ordinary line reservations take priority.

The BODY-004B pass also recognizes uniquely visible abbreviated enclosing
library names, direct public-specification or body package renamings, and
type members of directly owned public specification generic instances. It
checks renaming targets at the declaration site, not at the later profile,
and requires independently owned declarations on both sides. This pass cannot
displace a released or BODY-004A destination or ordinary line reservation.
See [BODY-004B resolution and evidence](body-profile-resolution-004b.md) for
the supported subset.

BODY-004C supports explicitly aliased subtype-mark formals in the body-only
grammar. The aliasing flag is part of full conformance, not a reason to exclude
a competing overload. A formerly unsupported helper can stop blocking only
when its independently bound subtype proves it is disjoint from the public
profile and the remaining body conforms uniquely. See
[BODY-004C conformance and evidence](body-profile-conformance-004c.md).
BODY-005 also supports a [verified subset of `use` package visibility](body-use-visibility-005.md)
for ordinary bodies and expression functions. Both headers must bind independently
and fully conform. An unknown supplier, shadow, unsupported scope, or ambiguous
identity leaves the existing omission in place. E10 (exclusion by names, modes
or aliasing) is not supported.

Starting in v0.1.9, an ordinary expression function directly owned by that
package body can supply the
implementation, including parameterless functions, overloaded functions and
multiline declarations. The link opens the defining declaration, not the first
line of the return expression. The walker requires a nonempty, balanced
`is (...)` payload followed directly by `;` or a bounded trailing aspect list
and `;`. Nested calls, qualified expressions, conditional expressions and
aggregate syntax within that boundary can be skipped; comments and quoted
literals do not contribute delimiters. Bracket-only `is [...]` completions are
outside the recognized form. Declaration-bearing expressions (such as Ada 2022
`declare` expressions) are not implementation evidence. The lexical aspect
allowlist is `Pre`, `Post`, `Global`, `Depends` and the GNAT `Refined_Post`
aspect, each with an explicit definition. The language or compiler may require
an aspect on the initial declaration rather than the completion; the walker
does not check that legality rule. Class-wide, duplicate, unknown and
calling-convention aspects are not supported. A balanced but
unsupported candidate can still block an ambiguous match. If the enclosing
body boundary is uncertain (for example, if the terminator is missing),
qualification fails closed rather than searching for the next declaration.
Schema 2 establishes the released ordinary-body destinations before promoting
any expression completion. A physical line reserved by ordinary matches stays
reserved even if multiple ordinary matches make it ambiguous. Prospective
expression destinations that share a line with one another or with a reserved
ordinary line do not link. There are no column anchors or order-based winners.

An unpromoted bounded expression retains its released `implementation-expression`
omission (including profile mismatches, unsupported syntax or trailing aspects,
and reverse-line collisions). A bounded specification-defined expression keeps
`specification-expression`. Internal parser classifications are not new
serialized reasons; unrelated omission reasons are unchanged.

A function already defined by an expression in the public specification has
only its specification destination. Private-section expression completions
do not authorize `.adb` destinations. There is no operation body link for
abstract, imported/intrinsic, renamed, instantiated or null operations; for nested/protected/task or
generic operations; or when the supported profile/scope rules cannot establish
correspondence. `is separate` is only a stub (RM 10.1.3): neither it nor an
unverified subunit is an implementation destination. Package-level browsing
remains available when operation links are omitted. The schema-2 publication
manifest records a `body_omission` reason for native-backed callables without
links, or `body_source` and `body_line` for verified destinations.

Links leave the native iframe for a directly addressable static source page;
browser Back returns to the API. Every physical line has a stable `#L1`, `#L2`,
etc. Keyboard-focusable line links expose their line number accessibly. Displayed
numbers are CSS-generated, not source text, and do not contaminate copied code.
The layout supports narrow screens and system light/dark color preferences.

The complete UTF-8 source, indentation, tabs, LF or CRLF and missing final newline
are preserved in the code element's DOM text and independently tested. HTML
character references preserve CR without HTML newline normalization. Browser
clipboard/OS newline conversion is outside this byte-identity guarantee. Invalid
UTF-8, NUL, bare CR, unsafe path characters and symlinked input trees fail closed.

## Static Ada syntax highlighting

Source pages reuse the existing presentation setting (enabled by default):

```toml
[presentation]
syntax_highlighting = true
```

This setting does not enable source browsing: the separately reviewed
`[source_view]` input evidence above is still required. Set
`syntax_highlighting = false` to render plain-text source HTML in either mode.
Highlighting has no separate flag and cannot authorize body browsing.

The existing display-only Ada lexer styles reserved words (case-insensitively;
of Ada 2022, or of the [configured language mode](language-modes-publication-003.md)),
comments, strings (including doubled quotes), character literals, numeric
literals (including based literals and underscores), attributes and operators.
Ordinary identifiers, whitespace and unclassified text remain unstyled. Unicode
identifiers and all original decoded UTF-8 text are preserved, including trailing
spaces, blank lines, CRLF and terminal-newline presence or absence. Token text
reconstruction and the complete code element's `textContent` equal the original
source; highlighting never normalizes or edits it. Source text is always escaped
before insertion into fixed token spans; it cannot introduce HTML or links.

The standalone source stylesheet uses the normal GNATdoc light/dark Ada palette
without requiring the main theme stylesheet. Active fragment targets use paired
system highlight colors, overriding nested token colors for readable contrast.
The static HTML/CSS works with JavaScript disabled, offline, without remote
resources or browser-side highlighting dependencies.

This is lexical display, not compiler-semantic classification or Ada validation.
Unrecognized/malformed constructs remain literal text; lexical categories may be
approximate for unsupported Ada syntax. It adds no type-reference hyperlinks,
compiler/Libadalang dependency, declaration mappings or ownership authority.

## Verification and compatibility

The publication manifest records ownership, source hashes, line counts and
declaration/anchor/line correspondence. Verification reconstructs all pages and
links from source and pinned native evidence, then compares exact output bytes
and the complete inventory. Output-side digests do not authorize themselves.
Only the exact reconstructed source markup is admitted; no blanket HTML,
`data-*`, scripting or URL permission is introduced. Malicious comments remain
inert source text. Existing native anchors, search, navigation, bookmarks,
guides, examples and theme assets are unchanged by this opt-in.

The qualification utility records complete disabled/enabled publication hashes
and the compatibility delta for retained official GNATdoc MEL/Core fixtures,
without freezing source-page counts in the product contract. A dedicated hosted
Chromium job covers both configurations and the mandatory Navigation Report
journey. Retained fixtures do not represent a new GNATdoc/compiler execution.

Absence of `[source_view]` and the schema-1 source/native contract remain
unchanged. Source navigation is static and relative in both modes.
See the [BODY-002 qualification record](expression-completion-qualification.md)
for retained compiler evidence and input-specific consumer coverage, the
[v0.1.9 qualification record](release-0.1.9-qualification.md) for v0.1.9 release
parity and the [v0.1.10 release record](release-0.1.10-qualification.md) for the
BODY-004A to BODY-005 extensions and current release parity.