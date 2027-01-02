# Generic member destinations

With a qualified generic-instance record, native public declaration snippets
can link selected type marks through concrete nested instances and package
renamings. Source order, enclosing declarations and nonlimited context
visibility determine the package path. Every package hop retains its owning
scope and position, even when two different instances have the same template.
Unresolved, shadowed, private and cyclic paths are not guessed.

The destination is the member's verified native type or subtype section. A
concrete instance member with no native declaration links to its template
member, not a generated native anchor. The existing qualified vector and
matrix summaries remain presentation-only destinations; a renaming to one
uses the same precision-specific summary as a direct reference. Neither
source ownership, native entity counts nor search records are expanded.

The runtime does not infer actual-parameter types; named and positional
associations do not change the template's declaration ownership. Compiler
checks use the compiled instance coordinate separately from the template
member coordinate. The scope walk does not implement general Ada name
resolution, overloads or use-visibility for selected package prefixes.

`tests/test_generic_members.py` covers renaming chains, shadowing, missing
members, wrong templates, wrong anchor identity and separate instances of one
template, with a live GNAT cross-reference check. The development inventory
command `scripts/inventory_generic_capabilities.py` compares retained native
HTML and ALI evidence with the publication. On pinned OpenCV Core PR #111 the
focused comparison found 18 recovered type links in `Dual_Quaternions`, with
zero incorrect destinations among the inventoried references and an unchanged
211 native pages / 1,513 native sections. This is not integrated release
qualification.