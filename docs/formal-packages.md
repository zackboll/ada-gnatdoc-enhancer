# Formal package parameters

GNATDOC-GENERIC-FORMAL-001. `with package P is new T (...);` in a generic formal
part declares a parameter. It is not an instance: it gets no instance summary,
no symbol, no search entry and no implementation link. GNATdoc 26 lists it under
"Generic formal parameters", and the enhancer keeps that declaration unchanged.

Releases up to v0.1.12 read any `package P is new` in a specification as a
library instance and rejected the file with `unsupported complete generic
instantiation/context`. Nested generics with a formal package were rejected
earlier, with `unsupported generic formal`.

## Supported

* Named, positional and mixed associations, `P => <>`, `others => <>` and `(<>)`.
* Actual types: a formal type, a type of an earlier formal package, or a type
  that is visible in the sources. Actual objects: a decimal integer or a formal
  object, for formals of type Integer, Natural or Positive.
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

The following stay unsupported and unlinked: members of concrete instances
declared inside a package, members reached through a package renaming, and
implementation links of nested generic callables.

## Qualification

`tests/test_formal_packages.py` uses a compiled fixture, pinned pages of
OpenCV Core PR #111 and GNAT itself. The scripts are:

* `scripts/qualify_formal_packages.py compatibility`: byte parity with
  published v0.1.12 for the inputs that release publishes.
* `scripts/qualify_formal_packages.py authentic`: pinned Core corpora.
* `scripts/check_formal_packages_with_gnat.py`: formal packages and all type
  links against GNAT's cross-reference.
* `scripts/check_formal_packages_browser.py`: Chromium with and without
  JavaScript.
* `scripts/check_release_0112_successor.py`: exact runtime changes since
  published v0.1.12.
