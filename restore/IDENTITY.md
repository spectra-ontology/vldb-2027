# Matching document identity checks to decisions

All **667 main answers and 297 order answers** hold when we withhold the six RAN4 decisions with unresolved document identities. They also hold when we withhold all 40 dispositions linked by ignoring case in meeting labels. Both checks use the published questions and both directions of the reference queries.

## Reproduce the checks

From the release root, run this command on Linux with Python 3.10 or later. It uses the standard library, temporary SQLite copies and symbolic links.

```sh
python3 -B restore/identity_answers.py
```

The [source comparison](identity_join.py) matches the document number, source path, SHA-256 and passage locator. It checks the meeting name separately, so `RAN4#86Bis` and `RAN4#86bis` can refer to the same meeting. The [answer check](identity_answers.py) removes each set of decisions in a fresh copy and compares every reference result with its frozen row set. Expect 964 matches in each direction for each exclusion. A third check applies the recorded changes to a temporary copy. The original release files stay unchanged.

## What the join establishes

Of 13,568 comparisons in the [identity receipts](../receipts/), 13,564 match the exact source and target. Four longer spans for R4-1610910 share a start with a shorter pending entry. The exact-locator rule keeps them separate. Among exact matches, 92 identity conflicts and 301 unresolved cases are pending. Four additional disposition-level target conflicts are pending as well.

The [original builder](../code/scripts/tsg/RAN/formal/common/document_decision_storage.py) looked up reviews using the recorded capitalization. All 40 meeting-name differences concern RAN4. Their dispositions have the following recorded statuses.

| Identity comparison | Source verified | Pending |
|---|---:|---:|
| Same document with a metadata discrepancy | 27 | 6 |
| Conflicting identity | 0 | 1 |
| Unresolved source document | 6 | 0 |

The six unresolved cases with verified report decisions comprise five withdrawals and one revision. The report establishes what the meeting recorded. The identity checks leave the underlying documents unresolved. The released counts describe the frozen records. Withholding just these six reduces the verified count from 333,539 to 333,533 and the RAN4 pool of candidate empty lookups from 5,218 to 5,213 before sampling. None of the 40 document numbers occurs in the 964 fixed questions or their evidence.

For the main answers, [the dependency study](../studies/disposition_reading/finite_identity/README.md) counts references to an identity review in the stored assessment. Sharing a source passage with a review alone does not establish that dependency.

## Additional tasks and future builds

Only RAN4 changes in the two sensitivity checks. Withholding the six unresolved cases also preserves the six RAN4 [operator answers](../studies/operator_pilot/frozen/selection_and_gold.json) and 15 RAN4 [witness answers](../studies/semantic_witnesses/measurement/selection_and_gold.json). Withholding all 40 changes one separate witness, the grouped counts for RAN4#80bis. The distinct-document counts fall from 472 to 471 for agreements and from 64 to 63 for endorsements. Both removed decisions have metadata discrepancies and resolved identities.

The [builder patch](bis-receipts.patch) matches the spelling of the numeric meeting suffix `Bis` or `bis` while preserving meeting numbers and electronic-session suffixes. It rejects duplicate normalized keys and keeps the checks on target, passage, file hash and quotation. We reassessed those 40 entries against the reports using the patched builder. Six verified decisions became pending. Four pending decisions became verified (two agreements and two revisions). The [comparison](bis-comparison.json) records all 40 outcomes. Its hash for `document_decision_storage.py` refers to the patched file. Applying just these ten changes to the frozen SQLite partition gives 333,537 verified decisions across all five groups. All 964 reference answers and all six RAN4 operator answers hold. The same separate witness changes, this time from 472 to 473 agreements and 239 to 241 revisions. All three checks use the original question sets.

## Test the patch

The optional builder tests use GNU patch, Python 3.11 and the Python packages below, including the Neo4j driver for exception types. Run these commands from the release root in an activated virtual environment.

```sh
(
set -eu
python3 -m pip install -r requirements-sources.txt neo4j==5.28.3
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
cp -R code/scripts "$scratch/"
mkdir "$scratch/.git"
patch -s -d "$scratch" -p1 < restore/bis-receipts.patch
python3 -B -m unittest discover -s "$scratch/scripts/tsg/RAN/formal/common" -p test_document_decision_storage.py
)
```

Expect 51 passing tests. The [answer check](identity_answers.py) uses the recorded outcomes and runs with the Python standard library alone.
