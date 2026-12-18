# Compiled renaming fixtures (GNATDOC-PUBLICATION-004)

Synthetic, Apache-2.0. `site/source/src` renames subprograms of other
documented packages, of a child package, through a package renaming, of the
GNAT runtime (both overloads of `Ada.Strings.Unbounded.To_Unbounded_String`,
`Append`, `Ada.Containers.Indefinite_Holders`) and of the declaring package
itself, with mixed case, explicit modes and defaults. `Renamings` also has two
renamings-as-body, one in the private part. Every unit compiles with GNAT 13.2,
14.2, 15.3 and 16.1 and with Debian's GCC 14.2.

`site/pristine/api` is the unmodified output of GNATdoc 26.0.0 (20260415),
SHA-256 `d256f0ece2f181046dfeb3ce490d7aa5c994992550c78da14e9065d453aa52c5`,
`--backend html --generate public --style leading`. GNATdoc renders a
renaming as its specification alone: the renamed name is not in the page.

`targets.json` names, for every public subprogram renaming, the declaration
that GNAT's cross-reference says it renames (file and specification), and what
the enhancer claims: the same-package rule names its target, the rule for
other packages claims none.

`cases.json` records changes to the site, with the decision of GNAT and that
of the enhancer: accept with the named rule and claim (none, unless `claim`
names one), or reject with a reason. Where both accept a changed source, every
renaming in it is checked against GNAT's cross-reference as for the site, with
the case's own `targets` added; one marked `limit` is a documented limit. A source
change has GNATdoc's own pages for it under `cases/<id>`, where they differ from
the site's. Cases with `pages` edits are synthetic page tampering, not GNATdoc
output.

`scripts/qualify_renamings.py` checks all of it with GNAT and, if it is given,
GNATdoc and Chromium. `tests/test_renamings.py` replays the enhancer's half
without them.
