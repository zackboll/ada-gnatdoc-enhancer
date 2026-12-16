# Proposed v0.1.10 release notes (draft; not a release)

**Status: proposal only.** The package version authorities (`pyproject.toml`,
`ada_gnatdoc_enhancer.__version__`) remain `0.1.9`. No tag, GitHub release,
registry upload or consumer change is authorized by this document. A separately
reviewed release-preparation task must re-qualify the merged main before any
version change.

## Highlights since official v0.1.9

Verified implementation navigation now resolves many more Ada profile forms.
It still requires the existing explicit schema-2 `[source_view]` opt-in, and it
remains conservative: an ambiguous or unsupported profile is omitted, never
guessed.

* **Profile conformance (BODY-004A).** String and simple decimal-real default
  tokens. Name defaults that select `Standard` Boolean literals, directly owned
  public constants or enumeration literals. Class-wide `T'Class` marks.
  Anonymous access-to-subprogram formals with explicit designated profiles.
* **Package-prefix identity (BODY-004B).** Type marks abbreviated through an
  enclosing library unit, through a unique direct package renaming, and member
  types of a unique public specification-owned generic instance.
* **Explicitly aliased formals (BODY-004C).** `aliased [in|out|in out]` takes
  part in full conformance. A body-only helper overload stops blocking a unique
  match once its type is independently resolved and differs.
* **Optional supplemental evidence.** A separate, independently reviewed
  schema-2 pin may supply private-child type facts to that aliased-formal rule
  only. It never publishes, indexes or admits private declarations, and the
  five-field native manifest is unchanged.
* **USE-package visibility (BODY-005).** Bare subtype marks made visible by an
  enumerable `use` package clause, with competing direct declarations,
  `Standard` homonyms, multiple suppliers and opaque implicit declarations
  treated as blockers.

Disabled source browsing and schema 1 remain byte-identical to v0.1.9. Schema-2
output changes only through additional verified destinations, their native and
reciprocal links, the corresponding omission transitions and counts, and the
optional `source_view.supplemental_evidence` identity. Renderer, CSS,
JavaScript, search and source-admission behavior are unchanged.

## Measured on pinned inputs (not a general coverage guarantee)

On MEL Bridge `e108396b95d3d8515618fd34087cb31632f47a70` (1,108 native-backed
callables), independently confirmed against GNAT 16.1:

| Configuration | v0.1.9 | Proposed v0.1.10 |
| --- | ---: | ---: |
| With reviewed supplemental evidence | 994 | 1,107 (99.91%) |
| Without supplemental evidence | 994 | 1,105 |
| Remaining intentional omission | — | 1 renaming-as-declaration |

The retained MEL, Scheduling overlay and OpenCV.Core checkpoints are 1,027,
1,044 and 272 destinations. The 99.91% figure is specific to this corpus.
Projects using other Ada constructs, such as renaming chains, `use all type`,
derived-type primitives or real exponent defaults, will see conservative
omissions. See [release readiness](body-navigation-release-readiness.md).

## Qualification tooling (no runtime effect)

* Independent per-callable GNAT correspondence audit and campaign ledger
  (`docs/evidence/body006/`).
* Maintained Chromium history-restoration request/frame correlation with raw
  CDP evidence and mandatory rejection controls.
* Deterministic reconstruction of all historical qualification inputs from
  public authorities (`scripts/reconstruct_campaign.sh`).

## Upgrading

No configuration change is needed. Consumers already using schema 2 must
requalify: additional destinations change schema-2 publication bytes and
presentation-manifest hashes. Optional supplemental evidence must be generated
and reviewed against the consumer's own current tree, never copied.