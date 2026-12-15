# Agreement codes and document scope

Of the 99,564 source-verified decisions coded `agreed`, 99,474 have
scope `whole_target` and 90 have scope `subdocument` (66 in RAN1 and
24 in RAN2). The [answer contract](../benchmark/ANSWER_CONTRACT.md)
uses the recorded scope to qualify a decision.

**A scope discrepancy.** For R1-2308427 at RAN1#114, the
[record](../records/phase-2/RAN1/decision_dispositions.jsonld)
`RAN1:DOC-114-R1-2308378-b990:R1-2308427` cites accepted report
blocks [989, 991). The first sentence qualifies a draft and the second
records agreement on the final CR. The record and both
[readers](../studies/disposition_reading/README.md) give `agreed`.
The record assigns `subdocument`, while both readers assign
`whole_target` in packet `001fc36cc5db`. The
[output rule](../code/scripts/tsg/RAN/formal/common/document_decision_source.py#L753-L760)
classifies the approval clause and returns the full decision text.
The [scope rule](../code/scripts/tsg/RAN/formal/common/decision_disposition.py#L146-L159)
can match content words from the preceding draft sentence.

**Scope in future builds.** The [builder patch](../restore/output-scope.patch)
keeps the full decision field for classifying approval. For the two revision
output rules, it checks scope within a single sentence when that sentence
alone mentions the target, names a final CR, liaison statement (LS) or
version as its subject, and identifies the target as the sole approved output.
Consider this synthetic example.

> The draft CR is endorsed after removing issue 3. Final CR is agreed in R1-1800078.

The issue qualifies the draft. The final CR receives whole-document scope.
A sentence approving only a text proposal retains subdocument scope.

Applying this rule to the 90 agreements above shifts 58 in 29 reports to
`whole_target`, including R1-2308427. The other 32 retain `subdocument`.
These counts describe a change in the builder rule. The released snapshot
and reader comparison use the original labels.

**Effect on answers.** Admitting all 90 additional records as whole-document
agreements preserves the 667 main and 297 extension answer sets in both
reference directions. The 28 with a recorded pack each duplicate a qualifying
agreement for the same document and meeting. The other 62 lack pack membership.

**Effect of dropping scope across all codes.** Across 34,599 eligible
clause-history anchors, removing the scope predicate adds one row at each
of 14 anchors. The extra rows project four recorded `partially_agreed`
decisions, for R1-2009532 (1), R1-2009685 (1), R2-2203993 (4) and
R3-222599 (8). These counts measure the effect of the stored labels.
The [paired tests](../restore/paired_queries/README.md) use synthetic
endorsements with controlled scopes to isolate query behavior.

## Check the released records and answer sets

Run the [check](check_agreement_scope.py) from the release root with Python
3.10 or later. It uses read-only SQLite connections and public record,
question and reader files. It prints the report locator, file digest,
reader labels and all 14 added rows. The [source reconstruction
procedure](../studies/disposition_reading/README.md#reconstruct-the-actual-reader-packets)
recovers the original reader inputs separately.

```sh
python3 -B ontology/check_agreement_scope.py --release .
```

## Test the builder patch

Run from the release root with Python 3.11 and `patch`. The empty `.git`
directory lets the builder locate the temporary project root. These 30 tests
include synthetic cases for draft wording, partial approval and withdrawal.

```sh
scratch=$(mktemp -d)
cp -R code/scripts "$scratch/"
mkdir "$scratch/.git"
patch -s -d "$scratch" -p1 < restore/output-scope.patch
(
  cd "$scratch/scripts/tsg/RAN/formal/common" &&
  python3 -B -m unittest test_document_decision_source.OutputScope \
    test_document_decision_source.OutputClauseInLongerField \
    test_document_decision_source.QualifiedRevisionOutputs
)
```

## Reproduce the scope change from the cited reports

In the same shell, select the 90 records and the 43 source files they cite.

```sh
python3 -B - "$scratch" <<'PY'
import json, sys
from pathlib import Path
from studies.disposition_reading.replay import stream_dispositions
tmp = Path(sys.argv[1])
rows = [r for path in Path("records/phase-2").glob("RAN[12]/decision_dispositions.jsonld*")
        for r in stream_dispositions(path) if r["dispositionCode"] == "agreed"
        and json.loads(r["assessmentMethod"])["scope"] == "subdocument"]
paths = {r["evidencePath"] for r in rows}
assert len(rows) == 90 and len(paths) == 43
(tmp / "rows.json").write_text(json.dumps(rows))
with open("sources/manifest.jsonl", encoding="utf-8") as f:
    files = [line for line in f if json.loads(line)["path"] in paths]
assert len(files) == 43
(tmp / "reports.jsonl").write_text("".join(files), encoding="utf-8")
PY
```

Set `reports` to the root of an existing restored source tree, or use the
[source setup](../REPRODUCING.md) and download the selected files.

```sh
reports="$scratch/sources"
python3 -B restore/restore_sources.py --manifest "$scratch/reports.jsonl" \
  --dest "$reports" --work "$scratch/downloads" --report "$scratch/restore.jsonl"
```

The last accepted block of each cited span contains the decision for the
target. The following comparison verifies the file hashes and reproduces
each original scope before checking the narrower rule on that block.

```sh
python3 -B - "$scratch" "$reports" <<'PY'
import json, re, sys
from pathlib import Path
tmp, root = map(Path, sys.argv[1:])
sys.path.insert(0, str(tmp / "scripts/tsg/RAN/formal/common"))
import decision_disposition as d
rows = json.loads((tmp / "rows.json").read_text())
changed = {}
for path in sorted({r["evidencePath"] for r in rows}):
    blocks, digest, _ = d.source_blocks.__wrapped__(root / path)
    for row in (r for r in rows if r["evidencePath"] == path):
        assert digest == row["evidenceSha256"]
        target = row["targetTdocNumber"]
        assert json.loads(row["assessmentMethod"])["rule"] in {
            "explicit_document_revision_output_approval",
            "explicit_document_revision_output_clause_approval"}
        stop = int(re.search(r",\s*(\d+)\)$", row["evidenceLocator"])[1])
        text = blocks[stop - 1]
        assert d.target_content_scope(text, target)
        if not d.target_content_scope(d.output_scope_context(text, target), target):
            changed[row["dispositionId"]] = path
assert (len(changed), len(set(changed.values())), len(rows) - len(changed)) == (58, 29, 32)
assert "RAN1:DOC-114-R1-2308378-b990:R1-2308427" in changed
print("58 changed across 29 reports, 32 unchanged")
PY
```
