# Ada GNATdoc Enhancer

Optional [offline Ada source browsing](docs/source-view.md) is default-off
and source/native-identity verified. Enabling it publishes each selected public
package's **whole `.ads` file, including any private section**. The separate
schema-2 opt-in also exposes eligible **whole `.adb` implementation bodies**.
The [verified USE-package subset](docs/body-use-visibility-005.md) extends
ordinary and expression-function navigation without broadening source ownership.
The [implementation navigation release-readiness audit](docs/body-navigation-release-readiness.md)
documents supported rules, compiler-confirmed coverage on pinned inputs, the
[reproducible qualification runbook](docs/body-navigation-qualification.md) and
downstream adoption requirements.

## v0.1.12 release candidate (GNATDOC-REL-026)

The v0.1.12 candidate is merged main `4877922` with only its version advanced.
It is not published. See the
[v0.1.12 release record](docs/release-0.1.12-qualification.md).

* **Qualified fixed matrices.** A schema-2 generic qualification record can
  describe Float32 and Float64 fixed matrices with their verified Mat-copy
  relationship.
* **Consecutive `with` clauses.** In those publications, types imported by every
  second consecutive clause are linked. Schema-1 records keep the released
  reading.

Formal-package generics remain unsupported.

## Official release: v0.1.11

Official [v0.1.11](https://github.com/zackboll/ada-gnatdoc-enhancer/releases/tag/v0.1.11)
(published 2026-12-26 from `fab97ae`) is the latest published release. It adds
the two changes below to v0.1.10; neither needs a configuration change. See the
[v0.1.11 release record](docs/release-0.1.11-qualification.md).

* **Qualified character literals (PUBLICATION-005).** `Character'('A')` in a
  specification is read as a qualified expression, so the package's
  declarations keep their source links and search entries. Declaration
  inventories follow the file's language mode. A package whose declaration
  boundaries cannot be established, or whose GNATdoc entity list documents a
  declaration the source inventory lacks, is rejected instead of being
  published without its declarations. A successfully inventoried empty package
  is still accepted. See
  [qualified character literals](docs/qualified-character-literals-publication-005.md).
* **Public nested generic packages (PUBLICATION-006).** GNATdoc pages of
  supported public generic packages nested in a library package are
  published, each with verified package and declaration ownership and its own
  destinations, including same-named sibling declarations. All share the one
  source page of their library specification. Exact C-import profiles
  reconcile, qualified and unqualified search works, and navigation works
  without JavaScript. Official v0.1.10 rejects such sites. See
  [nested generic packages](docs/nested-generic-packages.md).

There is still no general Ada semantic resolver. Unsupported nested package
forms are rejected, nested generic callables get no implementation links, and
warnings for a shared nested specification are not attributed to a nested
package.

## v0.1.10

Official [v0.1.10](https://github.com/zackboll/ada-gnatdoc-enhancer/releases/tag/v0.1.10)
(published 2026-12-19 from `9dbc8bc`) collects the work merged after v0.1.9.
Under the existing schema-2 opt-in, implementation navigation resolves more Ada
profile forms (BODY-004A/B/C) and USE-visible subtype marks (BODY-005), with
optional, separately reviewed supplemental evidence. Declarations with
overriding indicators, `is abstract`/`is null` completions (PUBLICATION-001),
abbreviated commented enumerations (PUBLICATION-002) and renamings of another
package's subprogram (PUBLICATION-004) publish instead of being rejected, and
the optional `sources.language_mode` (PUBLICATION-003) names the GNAT mode.
Source pages link back to their API page (SOURCE-RETURN-001). See the
[v0.1.10 release record](docs/release-0.1.10-qualification.md).
Without `[source_view]` browsing stays off; schema 1 publishes selected
specifications only, and schema 2 additionally publishes authorized complete
bodies. See [source visibility and configuration](docs/source-view.md),
[source blocks](docs/source-backed-blocks.md) and
[compiler-verified examples](docs/compiler-verified-examples.md).

GNATDOC-027 adds static Ada fence and exact-source landing-example highlighting,
with optional conservative source/native-verified API links. It is disabled by
default. See [configuration and limitations](docs/ada-examples.md).

### Declaration markers, enumerations, language modes and renamings (v0.1.10)

GNATDOC-PUBLICATION-001 accepts overriding indicators and `is abstract`/`is
null` completions, which GNATdoc 26.0.0 never renders, as source-owned
omissions of an otherwise exact declaration. All other tokens must still
match. Ambiguous, swapped and otherwise unsupported declarations are still
rejected. See [declaration markers](docs/declaration-markers-publication-001.md).

GNATDOC-PUBLICATION-002 accepts the lone comma lines that GNATdoc 26.0.0
leaves in an abbreviated enumeration whose literals have comments, if the
native text is exactly what GNATdoc derives from the source declaration. See
[abbreviated enumerations](docs/enumeration-commas-publication-002.md).

GNATDOC-PUBLICATION-003 adds the optional `sources.language_mode`. It states the
GNAT mode a project is compiled with, so that a word that only another Ada
version reserves, such as `Parallel`, can be a name. Without it the complete
Ada 2022 list applies, as before. See
[language modes](docs/language-modes-publication-003.md).

GNATDOC-PUBLICATION-004 accepts a renaming of another package's subprogram,
such as `function Own (Value : String) return Text renames
Ada.Strings.Unbounded.To_Unbounded_String;`, if GNATdoc's rendering is exactly
its specification. The renaming keeps its own anchor and source link; no target
is claimed or linked. See
[cross-package renamings](docs/cross-package-renamings-publication-004.md).
These four changes are part of official v0.1.10.

Offline full-documentation search is available through the versioned opt-in
`[search]` configuration. See [documentation search](docs/documentation-search.md)
for coverage, authority, bounds, and qualification. Existing consumers retain
navigation-link filtering unless explicitly opted in.

**Offline, source-verified enhancement of GNATdoc 26.0.0 HTML sites.**

The published **v0.1.6 baseline** retains opt-in consumer-owned custom themes
(GNATDOC-017), opt-in stable external symbol bookmarks (GNATDOC-018), and default
declaration visibility restoration after browser history traversal (GNATDOC-019),
GNATDOC-023 opt-in search and compiler-verified static example links, source-backed
authored HTML and complete scope-safe declaration search. MEL Bridge adoption
requires a subsequent, separately qualified consumer change.
Python **3.11, 3.12 and 3.13** are supported on Linux. The core
has **no runtime dependencies** and needs neither Ada nor GNATdoc at installation.

## Install a standalone distribution

Download the wheel or sdist of a published release from its GitHub release
page and check it against that release's `SHA256SUMS`. The examples below name
v0.1.12 artifacts; until v0.1.12 is published they are release-candidate
builds, never public assets. Never replace a published asset. See the
[publication gates](docs/releasing.md).

```sh
python3 -m venv /tmp/enhancer-env
/tmp/enhancer-env/bin/python -m pip install /path/to/ada_gnatdoc_enhancer-0.1.12-py3-none-any.whl
/tmp/enhancer-env/bin/gnatdoc-enhancer --version
/tmp/enhancer-env/bin/gnatdoc-enhancer --help
# Alternative: standalone sdist (requires the build backend).
/tmp/enhancer-env/bin/python -m pip install /path/to/ada_gnatdoc_enhancer-0.1.12.tar.gz
```

Optional Markdown guides require the `guides` extra: install the wheel as
`'/path/to/ada_gnatdoc_enhancer-0.1.12-py3-none-any.whl[guides]'` or preinstall
`markdown-it-py==3.0.0` and `mdurl==0.1.2`. For offline use, provision those
wheels and the sdist build requirements in advance, then use `--no-index` and
`--find-links`. The renderer is optional; it is not bundled into the wheel.

## Configure and run

External type links remain exact native page/fragment URLs by default, including
precise JavaScript-disabled selection. An independently approved Core publisher
record can opt selected types into canonical package-plus-symbol bookmarks,
requiring `external_type_target = "_top"`. Stable routing needs publisher
JavaScript; without it, genuine native navigation remains available but automatic
declaration selection is not promised. See
[external bookmarks](docs/stable-public-symbol-bookmarks.md#external-publisher-bookmarks-gnatdoc-018r1).
This capability is not approval to migrate any consumer.

First build the consumer with its approved Ada toolchain and generate native
HTML with **GNATdoc 26.0.0**. Configure source directories, site layout,
navigation and security in reviewed TOML; see the four example profiles and
[configuration contract](docs/configuration.md).

```sh
gnatdoc-enhancer inventory --source-root /path/to/consumer --config docs/gnatdoc-enhance.toml --site /path/to/output
gnatdoc-enhancer enhance --dry-run --source-root /path/to/consumer --config docs/gnatdoc-enhance.toml --site /path/to/output
gnatdoc-enhancer enhance --source-root /path/to/consumer --config docs/gnatdoc-enhance.toml --site /path/to/output
gnatdoc-enhancer verify --source-root /path/to/consumer --config docs/gnatdoc-enhance.toml --site /path/to/output
```

`--config` is relative to `--source-root`. Absolute site paths are independent;
relative site paths are rooted at the supplied project path. Symlink roots,
aliases and descendants are rejected. Dry-run stages and verifies output without
changing the consumer. Qualified enhancement is deterministic and byte-idempotent.

## Capabilities

* Opt-in `navigation.resizable_sidebar = true`: an accessible desktop divider
  with iframe-safe dragging, keyboard resizing, path-scoped persistence and
  double-click reset. Disabled output stays byte-identical; theme-owned mobile
  layouts and all routers remain unchanged. See
  [resizable navigation](docs/resizable-navigation-sidebar.md).

* Default-router restoration: an exact URL/fragment can select a
  declaration that is outside the iframe viewport. Matching load/hash completion,
  Back/Forward and `pageshow` now reveal only the source/native-approved target,
  with deferred callbacks invalidated by newer selections. No global scroll policy,
  package-only scroll reset, or URL-policy redesign is introduced. See
  [declaration history](docs/api-navigation-history.md#gnatdoc-019-default-declaration-visibility).
  The default JavaScript publication hash changes and requires consumer
  requalification; no released v0.1.1 asset is replaced.

* Opt-in custom themes: paired `[presentation].theme_css_source` and
  `theme_css_sha256` publish an independently approved consumer stylesheet at
  the existing theme path. Source/configuration are rechecked by `verify`;
  unsafe resources and encoding fail closed, never sanitized. Omission preserves
  the bundled theme bytes. No landing HTML, guide CSS, native CSS or navigation
  rewrite is needed. See [syntax, real Core example and rollback](docs/configuration.md).

* Light/dark presentation, preserved native CSS, Ada highlighting, searchable
  packages, source-order operation/overload navigation, declaration/category
  browsing, direct links and browser history.
* Conservative source/native-qualified local, subtype-base, current-package
  and explicitly pinned external Core type links; no guessed destinations.
* Opt-in `[presentation] external_type_target = "_top"` lets authorized external
  type links leave the iframe. Omission preserves default navigation; local and
  generic-instance links, JavaScript and CSS are unchanged. See
  [the navigation contract](docs/external-type-target-navigation.md).
* Optional hash-bound authored Markdown/HTML guides and portals, with verified
  titles, language and charset metadata.
* Optional source-qualified summaries of the 25 supported Core Vector/Matrix
  instances. Explanatory summaries never become fabricated native members.
* Optional stable native type/subtype bookmarks and separately opted-in incoming
  generic-instance routing: 215 native symbols and 242 references to 25 summaries
  in each independently pinned Core qualification.
* Exact inventories, source signatures, native destination preservation, local
  link checks, publication reconstruction, mutation rejection and conformance.

See [symbol and instance routing](docs/stable-public-symbol-bookmarks.md),
[generic summaries](docs/generic-instance-summaries.md),
[authored content](docs/authored-guides-portal-compatibility.md),
[type links](docs/current-package-type-links.md), and
[metadata](docs/html-page-metadata.md) for opt-ins and bounded grammars.

## Security, limitations and release boundaries

Unknown GNATdoc shapes, ambiguous source/native identities, unapproved paths,
unsafe HTML/URLs, unexpected files and modified publication bytes fail closed.
Core enhancement makes no network requests. Source/configuration and pinned
qualification inputs need independent review; presentation manifests are not
signed adversarial attestations. The parser is not a complete Ada semantic front
end. Unsupported scopes, instantiations and renderer shapes are rejected rather
than acquiring guessed authority. Other GNATdoc versions are unsupported.

**Corrected symbol-only canonical URLs:** GNATDOC-011R3 clears inherited query
parameters and unsupported outer fragments before reconstructing approved package,
symbol or declaration state. A valid selection after a rejected dirty query now
survives reload. R2 intentionally fixed only the incoming-instance router; its
historical evidence does not qualify R3. Default and incoming-instance router
bytes were unchanged by R3; v0.1.2 intentionally changes the default router for
GNATDOC-019. See [symbol routing](docs/stable-public-symbol-bookmarks.md).

The toolkit does **not** replace Ada compilation, GNATdoc generation,
source-integrity verification, comprehensive member/prose coverage checks,
warning ratchets, compiled guide examples or deployment qualification.
`coverage` is declaration-level reporting, not a substitute for consumer gates.
MEL's approved renderer exceptions remain narrowly source-verified, not waived.
Linux/Chromium evidence is not cross-browser, cross-platform or complete
accessibility certification. Shared-package releasability is **not** a blanket
production-migration certificate for any consumer.

## Qualification and upgrading

The sdist includes the complete Python tests, four synthetic profiles, authentic
reduced fixtures, browser runners and the small provenance records required by
tests. The wheel contains implementation modules, CSS/JS, license and metadata,
not consumer sites or tests. Large historical evidence remains unchanged in Git,
not bundled into release archives.

```sh
# From an extracted sdist, using a non-editably installed distribution:
# Provide Node.js explicitly as a test prerequisite (not a core dependency).
python -m unittest discover -s tests -v
gnatdoc-enhancer conformance --fixtures tests/fixtures
python scripts/test_installed.py --fixtures tests/fixtures
```

Synthetic conformance never substitutes for independently pinned real sites.
Historical campaigns remain under `docs/evidence/`; current release results and
source/artifact identities are described in
[v0.1.12 release record](docs/release-0.1.12-qualification.md). Historical
[v0.1.11 qualification](docs/release-0.1.11-qualification.md),
[v0.1.10 qualification](docs/release-0.1.10-qualification.md),
[v0.1.9 qualification](docs/release-0.1.9-qualification.md),
[v0.1.8 qualification](docs/release-0.1.8-qualification.md),
[v0.1.7 qualification](docs/release-0.1.7-qualification.md),
[v0.1.6 qualification](docs/release-0.1.6-qualification.md),
[v0.1.5 preparation evidence](docs/evidence/gnatdoc035/README.md),
[v0.1.4 preparation evidence](docs/evidence/gnatdoc028/README.md),
[v0.1.3 preparation evidence](docs/evidence/gnatdoc024/README.md),
[v0.1.2 preparation evidence](docs/evidence/gnatdoc020/README.md),
[v0.1.1 evidence](docs/evidence/gnatdoc015/README.md) and the original
[v0.1.0 qualification](docs/release-0.1.0-qualification.md) remains historical.

For upgrades, regenerate from pristine native output: the version-bound
presentation manifest changes from `0.1.11` to `0.1.12`, so do not carry an
old manifest into release verification. Recheck source, native, warning,
coverage, guide and browser baselines in a separate consumer PR. See
[migration](docs/migration.md), the [consumer matrix](docs/release-compatibility.md),
and the [auditable release procedure](docs/releasing.md).

Full offline documentation search remains an explicit opt-in. Without `[search]`,
the existing navigation-link filter and native routing remain. The v0.1.3 label
**Filter navigation links** and all search assets remain byte-identical when the
new example options are off. See [search configuration, browser requirements
and scope](docs/documentation-search.md). No consumer migration is automatic.

Historical bootstrap provenance remains in [qualification](docs/qualification.md)
and [repository import](docs/repository-import.md). Do not reinitialize history.