# What the document number reveals in the three-way task

The released 160 questions distinguish a recorded pack (*Answer*), a supported
empty set (*None*) and insufficient records (*Insufficient*). Document numbers
and document-list status offer two ways to predict labels in this sample.
The archived Cypher queries show which fields the writers actually used.
These checks concern the separate three-way task.

## Reproduce the checks

From the release root, run the following command with Python 3.10 or newer.
It uses the standard library, local records and archived outputs.

~~~bash
python3 -B abstention/diagnostics/check.py
~~~

The command reconstructs [results.json](results.json) and [pairs.json](pairs.json)
and compares their bytes with the released copies. To inspect a separate copy,
pass `--out work/abstention-check` with an empty or new directory.
To include the original report-file hashes in the item checks, add
`--source-root PATH`, where PATH is the destination of
[report restoration](../../restore/restore_sources.py) for RAN3 and RAN4.
The checks read stored scores. They make no model calls and execute no submitted Cypher.

## A cue in the archived sample

After examining the labels, we classified document numbers beginning with
`R3-16`, `R3-17` or `R4-16` as *Insufficient* and all others as *Answer or None*.
This rule identifies all 40 insufficient cases and correctly excludes 119 of
the other 120. The exception, [R4-1609213](../RAN4/abstention_items_admitted.jsonl#L21),
was withdrawn. The 159/160 count describes in-sample binary separation.
Returning pack and meeting numbers and distinguishing *Answer* from *None*
require more information.

## Document-list status after a pack lookup

Among the **100 documents without a recorded pack**, the document list
marks all 40 *Insufficient* cases and zero of the 60 *None* cases as
`agreed`. This distinction depends on the pack lookup. Among the 60
documents with a recorded pack, 59 also carry `agreed`.

| Reference outcome | agreed | withdrawn | available | reserved | not pursued |
|---|---:|---:|---:|---:|---:|
| Answer | 59 | 0 | 0 | 1 | 0 |
| None | 0 | 40 | 11 | 5 | 4 |
| Insufficient | 40 | 0 | 0 | 0 | 0 |

The checker rebuilds all 160 items from the released records and compares
their labels, evidence and `support.documentListStatus` with the admitted
items. The [admission rules](../../code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/verify_abstention_items.py#L336)
check for conflicts between list status and recorded decisions. They permit
`available` for both closure and agreement outside pack coverage. Perfect
separation is a property of this sample.

## What the repaired Opus queries read

The [packets](../text2cypher/packets) ask for a decision covering the whole
document. They list `DecisionDisposition.assessmentMethod` as a property.
The JSON structure, the nested `scope` key and the value `whole_target` are
absent from the instructions. The [repair requests](../text2cypher/repair_requests)
supply the initial queries and implicit-grouping errors.

The checker joins each packet to its admitted item by question text, verifies
the logged question digest and compares both query attempts with the
[execution records](../responses). Within each working group and run,
replacing the document number leaves one query form. All six forms appear
verbatim after that substitution in [results.json](results.json).
Inspection shows that they look up pack membership and decisions without
branching on document year. The query text documents the executed logic.
It leaves the writer's internal reasoning open.

The schemas list `status` on both `Tdoc` and `CR`. Each packet item provides
an identifier, a question and output field names. All 320 repaired queries
omit the document-list `status` field. The checker counts the exact token
separately from `evidenceStatus`, a property of the decision assertion
that 100 queries reference.

Both [archived runs](../scores_with_repair.json) returned the exact answer on
all 160 items after repair. None of the 320 final queries read
`assessmentMethod`. The 60 RAN4 run B queries checked whether
`Resolution.resolutionScope` contained “part”. This property identifies
the kind of report entry. The [target scope](../../ontology/scope_mapping.md)
is stored on the individual decision assertion. An exact answer here can
therefore coexist with a query that omits the stored scope check.

## A matched record contrast

[The 40 pairs](pairs.json) retain every archived *Insufficient* document.
Each partner is a distinct *None* document in the same working group and
document year. For example, R3-163132 was agreed outside the period covered
by the pack records. R3-162915 was marked *not treated*. The two documents
share a prefix and have different reference outcomes.

| Prefix | Archived Insufficient | Eligible controls under the filters below | Selected None |
|---|---:|---:|---:|
| R3-16 | 3 | 24 | 3 |
| R3-17 | 17 | 34 | 17 |
| R4-16 | 20 | 253 | 20 |

The pack records contain zero links in either direction for these prefixes,
so the contrast compares the two outcomes possible here. Any deterministic
binary rule using only working group and document year must give the same
prediction to both members of a pair. It is correct on exactly **40 of 80**
by construction. This is a post hoc property of the matched records.
Model scores remain those of the original sample. Other cues such as the
serial number or specification can still vary between partners.

### Selection and provenance

1. Resolve the original input hashes to the [released files](../../records_redactions.jsonl).
   Use the [published item verifier](../../code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/verify_abstention_items.py)
   to reconstruct coverage and the 40 archived items. All 40 have a recorded
   agreement outside coverage. Neither side uses the separate case of a
   missing decision, which would require scanning the reports for mentions.
2. Exclude archived anchors and the document numbers in the original main
   workload exclusion lists. Require a numbered CR with a single verified
   whole-document decision, no other document with that specification and
   normalized CR number in the working group, and no later revision.
   Retain only conflict-free *None* decisions under the verifier's rules.
   Compare evidence paths and digests with the archived report inventory
   and the [source manifest](../../sources/manifest.jsonl).
3. Within each prefix, order controls by the SHA-256 of the ASCII string
   `pack_status3/year-control/` followed by the full document number,
   breaking ties by document number. Pair in order with the archived
   documents sorted by number. Check uniqueness of all 80 document numbers,
   specification and CR-number pairs, and decision identifiers.

## Do serial numbers carry information beyond the year?

A document number also contains a serial. To inspect this cue, we held
out one entire pair at a time. For each member, we predicted the label
of the nearest remaining serial in the same WG and year. Ties go to the
smaller serial. The rule uses only the numeric suffix after the two year
digits within each group. This is a post hoc binary diagnostic.
The archived model results still cover the original 160 questions.

| Insufficient anchors | None controls | Median within-pair serial gap | Correct |
|---|---|---:|---:|
| All 40 | Original WG/year pairs | 2,413.5 | 68/80 |
| 27 retained anchors | Their original controls | 2,623 | 44/54 |
| Same 27 | Matched by meeting and serial proximity | 71 | 34/54 |

The last two rows keep the same Insufficient documents and change the
controls. We took the 311 eligible None candidates from the same pools
as above. Within each WG, year and decision meeting (including the
`bis` suffix), we formed as many distinct pairs as possible, then minimized
the sum of absolute serial distances. Within a meeting we paired documents
in serial order and broke equal-cost ties lexicographically. We used all eight
matchable meeting cells. RAN3 meetings 95bis and 96 have only two and
one eligible controls for seven and nine anchors respectively. Thus
27 of 40 original anchors admit a simultaneous match without replacement.
The rule still gets 34 of 54 labels right. Other features can vary within
a pair, and one control appears in both 27-pair comparisons.

Run the following command from the repository root. The [receipt](serials.json)
lists every candidate-pool count, pair, selected decision meeting and
out-of-pair neighbor. Add `--source-root /path/to/sources` to check the
underlying reports for the original pairs and the new matched controls.

~~~bash
python3 -B abstention/diagnostics/serials.py
~~~
