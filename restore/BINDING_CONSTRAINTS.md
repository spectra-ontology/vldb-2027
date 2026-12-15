# Verifying evidence for agreed decisions

All **99,564** records coded `agreed` in the five released working groups
carry `evidenceStatus = source_verified`. The check below exercises the
[SHACL constraint](../docs/spectra-shapes.ttl#L132) on controlled inputs and
checks the same implication directly on all 358,062 decision records.
The [scope check](../ontology/agreement_scope.md) examines a separate field.
Of the agreements, 99,474 have whole-document scope and 90 have a partial scope label.

From the release root, use Python 3.11 with the [source-check dependencies](../requirements-sources.txt).

```sh
python3 -m pip install -r requirements-sources.txt
python3 -B restore/check_binding_constraints.py
```

## SHACL controls

The [test](check_binding_constraints.py) constructs each JSON-LD case twice,
using simple strings and explicit `xsd:string` values for the code, status,
document number and digest.
It checks both conformance and the reported SHACL constraint component.
Together the 20 cases produce six acceptances and fourteen rejections.

| Decision | Evidence status | Evidence fragment | Expected outcome |
|---|---|---|---|
| agreed | source_verified | present | Accept |
| ambiguous | pending | absent | Accept |
| noted | rejected | absent | Accept |
| agreed | pending | absent or present (two cases) | Reject under the agreement rule |
| agreed | rejected | absent | Reject under the agreement rule |
| agreed | source_verified | absent | Reject under the evidence rule |
| unknown_code | source_verified | present | Reject under the code list |
| agreed | source_verified | present, document number ends in a line feed | Reject under the document number pattern |
| agreed | source_verified | present, digest ends in a line feed | Reject under the evidence rule |

The SPARQL pattern uses the simple literals `"agreed"` and
`"source_verified"`. RDFLib distinguishes their internal representation
from explicitly typed strings during graph lookup. The [validator](validate_bindings.py)
maps untagged `xsd:string` literals in the data, shapes and ontology to the
simple form used in the pattern. This fixes a missed match for unverified
agreements while preserving the released shapes, language tags and other datatypes.

Python regular expressions allow `$` to match just before a final line feed.
For `targetTdocNumber` and `evidenceSha256`, the validator translates that
anchor to Python's strict end-of-string `\Z` in the in-memory copy passed to
pySHACL. The stored values and published shape files remain unchanged.

## Record coverage

The script verifies each file hash and its code counts against the
[release inventory](../ontology/decision_code_counts.json), checks the status
of every record coded `agreed` and independently matches the complete
document number and digest against their patterns in all 358,062 records.

| Working group | Decision records | Agreed | Agreed with source_verified |
|---|---:|---:|---:|
| RAN1 | 22,649 | 6,036 | 6,036 |
| RAN2 | 47,236 | 14,484 | 14,484 |
| RAN3 | 58,512 | 7,348 | 7,348 |
| RAN4 | 164,176 | 37,441 | 37,441 |
| RAN5 | 65,489 | 34,255 | 34,255 |
| Total | 358,062 | 99,564 | 99,564 |

The full 44-shape check uses restored evidence. The
[first 20 records per group](../README.md#restore-sources-and-evidence)
and the [368-record locator follow-up](../diagnosis/source_locator/README.md)
both conform, with 1,200 and 4,416 data triples respectively. The archived
locator receipt records the earlier string conversion. Repeating its command
with the current validator normalizes 3,312 data literals and zero shape or
ontology literals.
