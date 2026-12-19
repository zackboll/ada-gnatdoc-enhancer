# Qualified character literal fixtures (GNATDOC-PUBLICATION-005)

Synthetic Ada written for these tests, Apache-2.0 like the rest of the
repository. Nothing here comes from another project.

| Path | Content |
| --- | --- |
| `site/source/src` | Seven packages with legal bodies. GNAT accepts each unit with `-gnat2022` and `-gnat2012`. |
| `site/pristine/api` | GNATdoc 26.0.0 (20260415) output for `site/source/src`, unchanged |
| `ada2005/pristine/api` | GNATdoc output for the three units that GNAT also accepts with `-gnat2005`: `character_defaults`, `parallel_literals`, `some_literals` |
| `gnat-inventory.json` | GNAT's public declarations of each specification, classified (see below) |
| `cases.json` | Changed sources, decided by GNAT and the enhancer, and changed pages |
| `empty/source/src` | PUBLICATION-005-R2: `Character_Defaults` (unchanged) and two packages that declare nothing, `Empty_Package` and `Pure_Empty` (a comment and `pragma Pure`). GNAT accepts each unit with `-gnat2022`, `-gnat2012` and `-gnat2005`. |
| `empty/pristine/api` | GNATdoc 26.0.0 (20260415) output for `empty/source/src`, unchanged. The two empty pages have an empty entity list; the `Character_Defaults` page is byte-identical to the site's. |
| `cases/<id>/api` | GNATdoc's pages for a changed source, where they differ from `site/pristine` |

The packages:

* `Character_Defaults` is the reported declaration
  `procedure Put (Value : Character := Character'('A'));`, followed by `Get`.
* `Qualified_Literals` qualifies the literals `'A'`, `'('`, `')'`, `';'`, `','`,
  `' '`, `'''` and `'"'`. The forms are defaults, a selected type name
  (`Standard.Character'(')')`), a comment between the type name and the tick,
  and a tick at the end of a line. They also include attribute references
  around literals (`Character'Pos (Character'(')'))`, `Character'Succ (';')`),
  expression functions, a constant initializer, a subtype constraint and a
  qualified array aggregate. A user enumeration has the literals `'('` to `' '`
  and `Other`. Three overloads of `Mark` differ in the qualified type. A
  renaming, a declaration after all of them and a private part complete it.
* `Identifier_Controls` has the same shapes with constants instead of
  literals.
* `Literal_Users` qualifies another package's enumeration
  (`Qualified_Literals.Symbol'(';')`).
* `Parallel_Literals` declares `type Parallel is ('(', ')', ';')`, so
  `Parallel'(')')` is legal in every GNAT mode. `parallel` is reserved only in
  the enhancer's default (RM 2022) list.
* `Some_Literals` starts with `pragma Ada_2005;` and declares `type Some`.
  From Ada 2012 `some` is reserved, so only the pragma makes this legal with
  `-gnat2012` and `-gnat2022`.
* `Entity_Kinds` has one entity of each kind that GNATdoc lists: an exception,
  a constant, a variable, simple, array, record, tagged, interface and access
  types, a subtype, an ordinary, an operator, a null, an abstract and an
  expression subprogram, a generic subprogram, an instance and a last function.

## Commands

```sh
gcc -c -gnatc -gnat2022 -I<src> <unit>      # each unit, bodies last; also -gnat2012
gnatdoc -P character_literal_fixture.gpr --backend html --generate public --style leading -O site/api
```

`character_literal_fixture.gpr` is
`project Character_Literal_Fixture is for Source_Dirs use ("src"); for Object_Dir use "obj"; end Character_Literal_Fixture;`.
`scripts/qualify_character_literals.py` repeats both and checks that the
committed pages are GNATdoc's.

## GNAT's inventory

`gnat-inventory.json` is written from the cross-reference (ALI) files of
`gcc -c -gnatc -gnat2022`. For each specification, every library-level visible
entity (marked `*`) is listed. Record components are left out: they lie within
their record type's declaration, which GNAT ends with an `e` reference. Each
entity gets a category:

| Category | Expected in the source view | Search entry |
| --- | --- | --- |
| subprogram, abstract, renaming | yes | yes |
| type, subtype | yes | yes |
| constant | yes in a flat package; otherwise an explicit omission | no (constants are not indexed) |
| variable, exception, enumeration literal, operator, generic subprogram, generic instance | no (not inventoried) | no |

The qualifier checks that every compiler and mode gives this inventory. The unit
tests compare the published site with it, without GNAT.

## Unsupported forms

These forms are not in the fixtures and are not qualified:

* Character literals outside Latin-1, and `Wide_Wide_Character` literals.
* Brackets notation (`["41"]`).
* Qualified expressions in generic formal parts and aspect specifications.
* The body profile resolver resolves no character-literal default, qualified or
  not (`unsupported-or-unresolved-profile`). This is an older limit, and the
  constant defaults of `Identifier_Controls` have it too.
