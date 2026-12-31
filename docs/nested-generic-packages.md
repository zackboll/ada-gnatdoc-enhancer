# Public nested generic packages in GNATdoc 26

GNATDOC-PUBLICATION-006 addresses [issue #56](https://github.com/zackboll/ada-gnatdoc-enhancer/issues/56)
and the compatibility blocker in [OpenCL Ada PR #15](https://github.com/zackboll/opencl_ada/pull/15).

## Consumer impact

No new configuration is needed. Regenerate from pristine GNATdoc 26.0.0 public HTML.
When a configuration lists `sources.expected_packages`, include the qualified
names of supported nested pages. For operation navigation, categorize each
nested package separately, using the same rules as for library packages.

With source browsing enabled, regenerate and review the source/native pin
before publication. Both schema versions keep a single source page and a single
pin entry for the whole library specification. The source-view manifest's file
record additionally lists `nested_packages` only for a specification that owns
them. Each entry has that scope's own package and declaration destinations.
Neither schema publishes a standalone source file for a nested package;
schema 2 omits implementation links for nested generic callables.

Formal packages are described in [formal packages](formal-packages.md).

The grammar is intentionally narrow: named public generic package specs with
the supported private and unconstrained one-dimensional array formal types,
and public declarations whose native profiles and destinations reconcile.
The enhancer does not publish private, ordinary nested, local, or body-scope
packages, or type links that depend on unresolved visibility. It checks the
GNATdoc 26 destination identities **in addition to** source ownership, native
entity lists, and full profile reconciliation. It never generates a native
page or anchor. Warning attribution for a shared nested specification is not
yet supported. There is no general Ada parser or overload resolver in the
runtime.

For the pinned OpenCL input, a separate exact projection accounts for what
GNATdoc omits from a C import: `with Import, Convention => C, External_Name =>
"…"`. The whole rendered callable profile must still match; arbitrary aspects,
nonliteral external names, and unsupported profile forms are not projected.

## Reproduction and qualification

The official v0.1.10 wheel has SHA-256
`a330ad5f13ebef89032af80ea6ce170caf4ce78ea0e845e32d4659807ec1c553`.
It rejects `Probe.Nested` and, on OpenCL commit
`610728ca84865e96f92fa5420e7414cd34aecffd`,
`OpenCL.Results.Sequences` during inventory, dry-run, enhancement, and
schema-2 pinning. Nothing is published or pinned, so verification then rejects
the missing publication manifest. The compiled flat control succeeds.

Use the compiled fixtures in `tests/nested-package-fixtures` with GNATdoc 26.0.0
and GNAT on `PATH`. Run `tests/test_nested_packages.py` with unittest discovery
in normal and optimized Python. Set `GNATDOC_RELEASE_0110_PYTHON` to the Python
from an isolated installation of the official wheel to exercise the baseline.
The tests also swap two byte-identical sibling callables' destinations, change
the native index, remove and duplicate pages, move a source declaration to a
private region, and damage a scope boundary. Each mutation must fail before
publication or source pinning.

Use `scripts/qualify_nested_opencl.py` with a fresh build/documentation output
from the pinned OpenCL tree (`alr -n build`, then the downstream
`tools/tests/qualify_gnatdoc.sh` gate). The script validates native inventory
and visible snippet text with an independent HTML parser, checks real source
lines and published destinations, compares independent regenerations, and
records declaration/body omissions. Then use `scripts/check_nested_packages_browser.py`
on the schema-2 output. That driver serves the complete enhanced API at
`/opencl_ada/`, exercises qualified and unqualified search, reload/direct
URLs, history, source links, JS-disabled navigation, theme and viewport
changes, and source navigation from an offline copy of the authorized file.

The pinned OpenCL inventory is 19 native package pages and 501 declaration
sections. The two generic pages link to lines 48 and 90 of the same
`opencl-results.ads` page. Both source schemas cover 19 package headings and
451 declaration destinations across 17 specification pages; 50 native
declaration sections are preserved without source destinations. Schema 2
publishes 11 implementations, with 38 verified callable body destinations
and 139 callable body omissions. The documentation search has 323 records.

## Integration with PUBLICATION-005 (R1)

Both publication contracts apply to every package, library or nested:

* One declaration walker establishes boundaries. It uses the source lexer, so
  a qualified character literal such as `Character'('(')` never ends a
  declaration or a nested scope early. Reserved words are those of the file's
  language mode.
* A library package whose boundaries cannot be established records the reason
  and is rejected before publication. This happens whatever its native page
  lists: declaration sections, an empty entity list, or no entity list. If the
  failure occurs after a supported nested generic has been claimed, the whole
  specification is rejected; a nested owner is never published empty because
  of a failed walk. A successfully inventoried empty package, enclosing or
  nested, is accepted.
* GNATdoc's native entity list is checked against the source inventory for
  every page. Nested pages additionally require exact entity categories, the
  GNATdoc 26 destination identity of each declaration, and ownership of every
  native section.

`tests/test_nested_character_literals.py` exercises both features on one
GNAT 14.2-compiled fixture, `tests/nested-package-fixtures/combined`. Its
`pristine` directory is the committed GNATdoc 26.0.0 output; the live test
regenerates it and requires identical bytes. The controls cover:

* qualified literals in nested callables and the declarations after them;
* same-name, identical-profile sibling declarations;
* empty enclosing and nested packages;
* failed inventory with sections, with an empty entity list, without an entity
  list, and inside a nested owner;
* unsupported formal ownership;
* swapped sibling anchors;
* missing, duplicated and exchanged nested pages, and a permuted index;
* a forged or stale shared-specification pin, and a wrong published source line.

Each rejected case leaves the native bytes unchanged and writes no pin or
publication manifest.