# BODY-004C: explicitly aliased formals

Schema 2 implementation correspondence recognizes `Name : aliased T`,
`Name : aliased in T`, `Name : aliased out T`, and `Name : aliased in out T`.
Grouped defining identifiers are expanded in order. Omitted `in` and explicit
`in` have the same identity. Each formal stores the defining name, mode,
subtype identity, default, and a separate Boolean for explicit aliasing.

This is the subtype-mark alternative of Ada RM 6.1(15–16). RM 6.3(4) requires
full conformance for an ordinary completion. Under RM 6.3.1(16.2, 17–18.4),
the modes and explicit aliasing designations must agree, along with the other
requirements for subtype and full conformance. The matcher is not an Ada
legality checker. It does not extend native admission, default expressions,
null-excluded subtype marks, or the anonymous access grammar. Existing
class-wide marks and anonymous access-to-subprogram profiles are unchanged;
aliased callback formals are outside this extension.

## Why the two Close overloads are unique

Full conformance and candidate overlap are separate checks. Names, modes,
and aliasing affect full conformance but cannot independently prove
disjointness. An unparsed or unresolved helper remains a possible blocker.
An independently resolved same-subtype helper also remains a blocker, even
if its names, modes, or aliasing differ. E9 (`use` visibility) and E10
(conformance-based candidate exclusion) remain unsupported.

The matcher first retains official v0.1.9, frozen BODY-004A, and frozen
BODY-004B stages. For a BODY-004B ambiguous body omission, the raw E7 pass
must leave exactly one conforming candidate. The same spec/body profiles
must have matched before E7, and each previously plausible competitor must
have been unparsed, become fully resolved using E7, and have a conflicting
subtype identity. An arity difference alone is not blocker evidence for this
transition. The diagnostic lists each former blocker, its parsed profile,
rules used, and the subtype differences. The final additive pass does not
replace prior destinations or ordinary line reservations (including reverse
collisions). Raw results are recorded separately from final results.

In pinned `AMS.MEL.IR.Image`, the body-only helper at `142:14` is
`Close (Handle : aliased in out C.Frame_Snapshot_Handle)`. GNAT identifies
`C` at `ams-mel-ir-image.adb:8:12`, its renamed package at
`ams-mel_c_api.ads:6:21`, and the helper type at `ams-mel_c_api.ads:162:9`.
The two public profiles use `Frame_Lease` at `ams-mel-ir-image.ads:327:9`
and `Navigation_Request` at `ams-mel-ir-image.ads:769:9`. The distinct GNAT
subtype occurrences establish disjointness independently of the completion
references. E7 parses the helper and E2 resolves its selected subtype.
Disabling E7, E2, or the supplemental private-child authorization preserves
the original ambiguous omissions.
The target is a private library child. Its visible type declaration is
available only as separate, body-only evidence under RM 10.1.2. The E7
resolver requires a direct body alias and a checked nonlimited context clause
on the body or its specification. It never admits the private package to the
publication or changes the native evidence schema. R1 requires the separate
[schema-2 supplemental pin](source-view.md#optional-schema-2-private-child-type-evidence)
before a private child can supply any type facts. A pin for one native authority
does not authorize another.

| Formal | Declaration | Ordinary completion |
| --- | --- | --- |
| `Frame : in out Frame_Lease` | `ams-mel-ir-image.ads:363:14` | `ams-mel-ir-image.adb:698:14` |
| `Request : in out Navigation_Request` | `ams-mel-ir-image.ads:825:14` | `ams-mel-ir-image.adb:637:14` |

## Qualification

`scripts/qualify_body_aliased_formals.py fixture` compiles valid Ada, checks
the defining coordinates, complete profiles and package-renaming target, and
requires GNAT to reject four aliasing and three string-default conformance
mutations. The independent compiler reader preserves string contents,
including case and doubled quotes. An access-to-object overload is a
separate legal but deliberately unsupported control. The exact publication
oracle rejects resealed changes to destinations, omission reasons, counts,
and reciprocal navigation without trusting the candidate's metadata.
The additional private-child fixture independently compiles the two overloads
and the body-only helper. The actual TOML/pinning/enhance/verify path checks
ambiguity without the separate pin, exact recovery with it, and confidentiality
with search enabled. Private-only mutations preserve public specification,
body, native HTML/CSS and native manifest bytes; changing an otherwise valid
compilable private spec is rejected, as are missing files, duplicate claims or
entries, a wrong owner or file hash, stale authority/evidence, and resealed
output metadata.

The `pinned-mel` and `retained` modes use independently installed official
v0.1.9, frozen BODY-004A and frozen BODY-004B. Prepare the native export and
frozen qualification using the [BODY-004B replay](body-profile-resolution-004b.md)
from the BODY-004B checkout. Use `pinned-mel --help` for the candidate replay
inputs. It checks the pinned Git tree, compiles Image with the actual Ada
library project, and retains raw ALI, source/runtime fingerprints and a
compiler ledger. The retained replay uses the frozen compile's exact source
bytes and obtains retained positions from its own compiler records. A
schema-2 projection permits only the independently audited links, reciprocal
rows, omission transitions, corresponding counts and hashes, and the precise
supplemental identity derived independently from the reviewed input pin. Disabled
browsing and schema 1 must be byte-identical; all modes require unchanged file
inventories, idempotence and independent rebuild equality.

The pinned reconciliation yields 1,093 of 1,108 callables (98.65%), preserving
1,091 existing destinations and adding two ordinary destinations. There are
466 ordinary, 627 expression, and 261 verified overload destinations. The
remaining omissions are ten expression and four ordinary profiles requiring
E9, and one specification renaming without its own body.

| Retained input | Direct destinations | Public callables |
| --- | ---: | ---: |
| MEL | 1,027 (+2) | 1,028 |
| MEL with Scheduling Commands | 1,038 (+2) | 1,069 |
| OpenCV.Core retained publication | 272 (unchanged) | 1,047 |

Core's exponent default is still unsupported. The additional Core patterns
noted in research do not qualify for this E7 subset on the retained inputs.