# Formal package parameters

GNATDOC-GENERIC-FORMAL-001. `with package P is new T (...);` in a generic formal
part declares a parameter. It is not an instance: it gets no instance summary,
no symbol, no search entry and no implementation link. GNATdoc 26 lists it under
"Generic formal parameters", and the enhancer keeps that declaration unchanged.

With a `[generic_instances]` record, releases up to v0.1.12 read any
`package P is new` as a library instance. They rejected the specification with
`unsupported complete generic instantiation/context` if it named a qualified
template, and otherwise listed it in `unsupported_instances`. A documented
nested generic with a formal package was always rejected, with `unsupported
generic formal`.

## Supported

* Named, positional and mixed associations, `P => <>`, `others => <>` and `(<>)`.
* Actual types: a formal type, a type of an earlier formal package, or a type
  visible in the sources, only when its category proves the match. This covers
  scalar and definite private formals in the supported subset. A member subtype
  can inherit its category from an earlier local type or the template's own
  formal type. Unknown categories, such as those of derived types, do not
  establish a match. Actual objects: a decimal integer or a formal object, for
  formals of type Integer, Natural or Positive.
* Actual packages: earlier formal packages, including those of an enclosing
  generic. The template must be the same, and every association of the
  parameter that is not a box must match (RM 12.7).
* Formal packages of library generics and of public nested generics. Beside a
  formal package, a nested generic may also have scalar formal types
  (`digits <>`, `range <>`, `mod <>`, `(<>)`) and formal objects.
* With a `[generic_instances]` record, `P.Member` in a declaration links to the
  template's own native declaration, which is what GNAT's cross-reference names.
  It never links to a Float32 or Float64 instance.

The presentation manifest then has a `formal_package_parameters` count by
declaring package. It is absent when there are none.

## Change to inputs v0.1.12 already published

Only one is known and classified. The input has a `[generic_instances]` record
and a library generic whose formal package uses a template outside that record.
Its page gains the member links. In the manifest, the link counts rise,
`formal_package_parameters` appears, and the package leaves
`unsupported_instances`. Without the record the bytes are unchanged.

## Rejected or left unlinked

Missing, duplicate, unknown or misplaced associations, unknown or unimported
templates, other templates, incompatible packages, shadowed names and formal
subprogram actuals are not guessed. With a generic record, a formal part that
uses a qualified template and cannot be established rejects the publication. So
does any documented nested generic with such a formal part. Other library
generics are published as before and listed in `unsupported_instances`.

The check is stricter than Ada in one known case: a boxed association is
unknown inside the generic, so it does not match a fixed one, although GNAT
accepts that generic and checks the match when it is instantiated.

The following stay unsupported and unlinked, as in v0.1.12. Their declarations,
anchors, search entries and specification links are still published:

* Members of concrete instances declared inside a package, and members reached
  through a package renaming. In OpenCV Core PR #111 this is
  `OpenCV.Core.Dual_Quaternions`, for example `Float32.Rigid_Transform` and
  `Vec32.Vector`. The package is listed in `unsupported_instances`, and its
  eight functions have no body link (`unsupported-or-unresolved-profile`).
* Types named through an abbreviated library package, such as
  `Quaternions.Float32_Quaternion` in the same package.
* Implementation links of generic callables. The manifest records
  `no-qualified-package-body` for library generics, even if a generic body
  exists, and `nested-generic-implementation-not-supported` for nested ones.

## Qualification

`tests/test_formal_packages.py` uses a compiled fixture, pinned pages of
OpenCV Core PR #111 and GNAT itself. The scripts are:

* `scripts/qualify_formal_packages.py compatibility`: byte parity with
  published v0.1.12 on the retained inputs, and the one classified delta above.
* `scripts/qualify_formal_packages.py authentic`: pinned Core corpora.
* `scripts/check_formal_packages_with_gnat.py`: formal packages and all type
  links against GNAT's cross-reference.
* `scripts/check_formal_packages_browser.py`: Chromium with and without
  JavaScript.
* `scripts/check_release_0112_successor.py`: exact runtime changes since
  published v0.1.12.
