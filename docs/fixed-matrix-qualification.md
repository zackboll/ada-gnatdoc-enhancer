# GNATDOC-GENERIC-MATRIX-001 qualification

## Reproduction and authority

The official GitHub v0.1.10 wheel (tag target
`9dbc8bc91a0f916d033c62a5f2e106bf44036e2a`, wheel SHA-256
`a330ad5f13ebef89032af80ea6ce170caf4ce78ea0e845e32d4659807ec1c553`)
rejected a schema-1 record that included the two real matrix instances:
`gnatdoc-enhancer: unsupported matrix conversion relationship`. The input
site was byte-identical after rejection.

The native input was generated from the CORE-QUAT-001 working tree based on
Core `9bfd4e237ed8d6adbb74383ace74a0d9af005bfa`. This is a local consumer
snapshot, not a claim that the quaternion changes are in that commit. The
consumer's Ada files were not modified in this qualification. The successful
`alr -n build` used GNAT 16.1.0 and OpenCV 4.10.0. With the consumer's
standard public, leading-comment configuration, GNATdoc 26.0.0 (20260415)
emitted 197 package pages without warnings. Relevant input fingerprints:

| Input | SHA-256 |
| --- | --- |
| Float32 matrix specification | `842a3a34cec90a773746714aad1475f73fb31ca956e0cbc45b696ece551190f5` |
| Float64 matrix specification | `e7b9c1f88b1cf1e79439d3038597471e5e14cd8d5d3536dbcdb825632c59c804` |
| Quaternion specification | `9078c660b84f6bad5f727fa4cdc4f9cb09485d7cf8922dcf6efaba57f36b0f6d` |
| Quaternion body | `f6e81dcc38ce0454b34d3873ed15837c077d053ba64e02975b3280ee049843ed` |
| Native compilation-unit index | `9da9dd46dc984798ed019d9cdf0cf8c4c4ff7d8f787893984379ac145e1f8d00` |
| Native Float64 matrix page | `95d8bd3fc9b901e9c364ee41feb1ceb27133727fc1aeec49f57fbd95234e37ff` |
| Native quaternion page | `b8eea413a17b2bfb2c892ae88b09a12e10a4fa645199ae274d2bc068299c6403` |
| Dual-instance schema-1 reproduction record | `55d69f7c4bd569ed3b965779ac1f0589eb166a83683354ef035793ce2a833c04` |
| Schema-2 fixed-matrix record | `c2c673b6e228a81b63183941e0d7a7f696cad71d63bba1211c6a20c40046f357` |
| Schema-2 source browsing record | `cc5362a2fe42b2feda0793e3a7cbf588b8016899613de344f0df908689e65609` |

## Comparison semantics of the Mat-copy relationship

Every comparison reads both texts with the reserved words of the file that
declares the compared package (`sources.language_mode`, or that file's own
version pragma): each candidate declaration and the two expected signatures
during the search for a declaring package, then the whole specification of the
recorded conversion package and its native sections. The two native sections
are subprogram profiles, so their reconciliation also states the declaring
package and its direct callables, as for any other source-owned package. It
admits nothing new: the specification must already equal the two plain
function declarations, so a renaming is rejected before profiles are compared.

## Scope and replay

1. In the Core checkout, build using `alr -n build`, then run the pinned
   GNATdoc with `-P docs_api.gpr --backend html --generate public --style
   leading --warnings -O <pristine>/api` through `alr exec`.
2. Run `scripts/qualify_fixed_matrices.py --core <core> --pristine <pristine>
   --output <input> --schema 1` with the installed v0.1.10 wheel available on
   that Python interpreter. Run the official `enhance` CLI against a copy of
   the pristine site. Expect the diagnostic above and no mutation.
3. Repeat staging in a new directory with `--schema 2` and the candidate
   engine. Run `enhance` and `verify` with `--source-root <input> --config
   enhancer.toml --site <site>`. The browser driver is
   `scripts/check_fixed_matrices_browser.py --site <site> --evidence <new-dir>`.
   This isolated profile enables generic summaries, package and symbol
   navigation, search, and specification/body browsing. It does not repin
   Core's production guides or publish to the consumer.

The expected result is 24 vector summaries and two matrix summaries, with
one Mat-copy package link. The same actual `Fixed_Matrices.Matrix` template
declaration backs both explanatory summaries; neither summary invents a
native declaration anchor. The four real quaternion rotation-matrix operation
anchors remain distinct; their parameter/result type links reach the matching
matrix summary. Float64 does not acquire the single-precision Mat-copy link.

The reduced automated tests reuse the unchanged historical Core fixture and
the exact Float64 source/page bytes above, with a reduced native index extended
only in a temporary copy. They check malformed and re-pinned records,
incorrect dimensions/types, omitted or wrong conversion destinations,
duplicate and absent qualifications, and an output destination swap even
when its output hash is recomputed. The original schema-1 Float32 summary
is compared directly with its schema-2 equivalent.

## Integration after v0.1.11 (PUBLICATION-007-R2)

The historical REL-024, expression compatibility, source-view/source-return,
and retained-profile workflow steps use the scripts and engine from published
v0.1.11 (`fab97ae8fa546f82cdf2fe3b0e4b59b89f1b0c8e`, tree
`5df2841f4abdf8242dfcd07dc9835862c367c69b`). Their frozen and official
authorities and their comparisons are unchanged. The version-only release
comparator does not accept development changes.

The separate `scripts/check_release_0111_successor.py` gate checks development
against that clean published commit and tree. Only the exact before/after
bytes of `generic_instances.py` and `instance_references.py` are classified.
The v0.1.10 successor ledger still ends at frozen v0.1.11 feature main; the
new classification starts at the published v0.1.11 runtime. This is an
integration check, not v0.1.12 release qualification.