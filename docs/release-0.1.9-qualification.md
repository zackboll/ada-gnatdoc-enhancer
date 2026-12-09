# GNATDOC-REL-021 — v0.1.9 preparation

This record defines the qualification inputs and gates, not a certification of
an unmerged candidate. Record measured results, failed attempts, and immutable
candidate commit/tree and archive identities in the PR and external provenance.

## Two independent authorities

* **Official v0.1.8**: annotated tag object `7ac9dc54fc40c1b41839238a75eaa67245c25bbe`,
  commit `1245720eb962f8a68a74dae13ab15ce370ef74f5`, tree
  `c86e6c015251ce01ab51180b157f81ac98a59df6`. Independently acquire the four
  [release assets](https://github.com/zackboll/ada-gnatdoc-enhancer/releases/tag/v0.1.8)
  and check GitHub SHA-256, `SHA256SUMS`, archive identities and provenance.
  Install the pinned wheel non-editably, outside the checkout with `PYTHONPATH`
  unset. Confirm wheel-origin digest, distribution version, and module path.
* **Frozen feature-complete main**: commit `01ba8f4f529535f68169980325af707303ffa5e0`,
  tree `5cb9ba9e563194343907f4084d86f99d185ac9ae`, exactly the tree of PR #40
  head `6d7dfc44a3d93a99d51f60edc5e3413d12b9536a`
  ([corrective review](https://github.com/zackboll/ada-gnatdoc-enhancer/pull/40#issuecomment-7536556459)).
  Verify a clean detached source environment, import from that exact tree, and
  confirm module version 0.1.8. Despite the version, it is not the released wheel.
  All nine jobs of [merged-main run 48206958693](https://github.com/zackboll/ada-gnatdoc-enhancer/actions/runs/48206958693)
  must pass; PR #40 jobs do not substitute.

| Official asset | Pinned SHA-256 |
| --- | --- |
| `ada_gnatdoc_enhancer-0.1.8-py3-none-any.whl` | `baa45c742383d4057444ba7562bce2a8af1c6ab36ac4523d13305daa8ea1393b` |
| `ada_gnatdoc_enhancer-0.1.8.tar.gz` | `10ba58e0d9ca67355e7777b5ee74118a6fa139ba4dfe4cd8d4fdcb190edf1f25` |
| `release-provenance.json` | `e3fd1f39cc9fb67868110e6b41ebe85732875d7d1fffea00dcb1625701727538` |
| `SHA256SUMS` | `702a84a2adfe0557ae38c3933dddae0132e4d53b93d8d7144006fdd050dffcc2` |

## Version audit

| Class | Disposition |
| --- | --- |
| Active package/release authorities | Advance `pyproject.toml`, module `__version__`, archive auditor and its provenance consumer, CLI and serialized presentation identities. README distinguishes official v0.1.8 from candidate v0.1.9. Changelog, release procedure and migration identify the candidate. |
| Current qualification expectations | Advance installed CLI/module/manifest checks, active source-view/body and source-block candidate expectations and current archive fixtures. Extend previous-release rejection to 0.1.8. CI runs active 018/019 gates separately from pinned historical jobs. |
| Historical evidence | Preserve v0.1.8 release record, source highlighting and BODY-002/R1 results, historical migration and changelog entries. |
| Independently pinned inputs | Preserve official v0.1.7/v0.1.8 wheel digests, exact 017/018 contracts and historical frozen comparator, v0.1.5 source-block reference and retained Ada/native/compiler oracles. |
| Historical test fixtures | Preserve predecessor release test data and native/consumer fixture bytes. `MANIFEST.in` already includes new scripts, tests and documentation without including raw artifacts. |

The only runtime source change from feature-complete main is the version
literal. The distribution has no mandatory runtime dependency and the exact
optional guide pins, supported Python >=3.11, license and CLI remain unchanged.

## Complete publication contracts

Rebuild and verify publications from the same pristine native and authorized Ada
inputs with each engine. `scripts/compare_release_018_019.py` compares the complete
inventory and every byte. Against the released wheel, disabled and schema 1 are
version-only; schema 2 additionally permits independent expression additions and
their exact native and reciprocal links, specific omission transitions, output
hashes and operation counts. Against frozen main all three modes are version-only.
No candidate manifest or output digest authorizes expression additions.

Directly owned expression functions in authorized package bodies require matching
full profiles and lexical evidence. Ordinary destinations and ambiguities keep
priority, expression-only collisions are omitted, and released omission reasons
remain stable. The existing schema-2 opt-in is unchanged, including visibility
of complete authorized source files; browsing remains off by default. GNAT is
a qualification tool, not a runtime dependency.

In normal and optimized Python, run `scripts/qualify_expression_compatibility.py`
with `--official-python`, `--frozen-main` and a fresh `--workspace`. The omission
fixture is version-only; the mixed fixture adds only two compiler-qualified
overload destinations. Both are version-only against frozen main. Retain the
nine resealed publication controls plus incorrect-version and noncanonical
serialization controls against both authorities.

Run `scripts/qualify_body_navigation.py` with `--starting-main` (feature tree),
`--historical-main` (`502bcae9c0194642394347ba7347c28c0af4b90a`),
`--official-python`, `--workspace` and `--browser`. Preserve all 1,198 pinned
expression destinations (MEL 578, Commands 580, Core 40), respectively 350, 359,
and 200 ordinary destinations, exact text/anchors, native restoration,
idempotence, and rebuild identity. Reproduce historical highlighting parity with
the frozen feature tree's `qualify_source_view.py` against official v0.1.7. Run
the active `qualify_source_view.py` against official v0.1.8; `qualify_release_018_019.py`
checks the other disabled profiles, including authored and source-block outputs.

Separately rebuild disposable MEL revision `e108396b95d3d8515618fd34087cb31632f47a70`,
tree `6c2f9dcff1ee1cbb22827cc8644b9854ac7cb027`. Require independent lexical and
GNAT defining-token correspondence, 403 preserved ordinary destinations, 591
expression additions, 994 direct destinations (246 overloads), and 114 omissions
out of 1,108 public callables. These are input-specific regression targets, not
coverage guarantees. Check five Scheduling Commands `Wait` journeys and
`Exec_Stare` and `Submit_Navigation_Report`. Keep MEL consumer sources and pins
unchanged outside the disposable workspace.

## Candidate and delivery gates

From the exact committed tree, export pristine source and build the wheel and
sdist. Safely extract the audited sdist and independently rebuild its wheel.
Require strict Twine, inventory, RECORD, metadata and decompressed wheel equality.
Run full normal/optimized discovery in all nine Python 3.11–3.13 source, wheel and
rebuilt-wheel environments, with installed runs outside checkout. Record every
failure/error/skip, mandatory compiler successes, and installed CLI, assets and
four-profile conformance. Retain all real Chromium campaigns, offline network and
runtime checks and the unchanged exact screenshot gate. The prior PR #40 push
attempt's eight-pixel legacy screenshot mismatch is retained as a stability
observation; diagnose any recurrence rather than silently rerunning.

Prepare only the canonical wheel, canonical sdist, `release-provenance.json`
and `SHA256SUMS` in the candidate asset set. Use `record_candidate_provenance.py`
with external qualification results and exact source identities, keeping
`publication_authorized: false`. Keep raw evidence and rebuilt wheel separate.
Check all nine hosted jobs on the final exact PR head, retaining attempts and
verifying downloaded artifact hashes. Do not count skips, pending jobs, or
older heads. Request independent technical review without self-approving. Stop
before merge, tagging, release creation, registry upload or site/consumer changes.
Approved merged main requires a fresh build and qualification before publication.