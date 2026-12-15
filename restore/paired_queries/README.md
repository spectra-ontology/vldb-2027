# Which conditions do exact queries enforce?

A decision on part of a document should stay out of an answer about the whole document. In matched synthetic cases, **183 of 4,482 SQL queries** and **all 4,689 Cypher queries** returned the extra decision. Every one of these queries correctly returned it when it applied to the whole document. Holding the query fixed separates scope from the ability to retrieve an endorsement.

## Comparison

We used the Opus first submissions from Table 9 that were exact under meeting identity on the 481 questions requesting decisions. One submission is one question in one WG session and run A–J. We kept the question anchor and constructed the same small instance in SQLite 3.37.2 and Neo4j 5.26.0. The counts below describe tests on these instances. They measure sensitivity to the specified changes. Repeated submissions share questions and session context.

| Test | SQL exact / tested | Cypher exact / tested |
|---|---:|---:|
| Base, one qualifying CR with a whole-document agreement | 4,482 / 4,482 | 4,689 / 4,701 |
| Include a verified whole-document endorsement | 4,482 / 4,482 | 4,689 / 4,689 |
| Exclude the same endorsement when it applies to part of the document | 4,299 / 4,482 | 0 / 4,689 |
| Exclude a pending whole-document endorsement | 4,482 / 4,482 | 4,689 / 4,689 |
| Clause history, include a second CR in the same release | 922 / 922 | 937 / 937 |
| Clause history, exclude it with a different target release | 703 / 922 | 937 / 937 |
| Revisions, include both qualifying direct successors | 758 / 758 | 802 / 802 |

Each contrast after the first row uses the submissions that passed the base case for that family. Each extra result contains exactly the added row beyond the expected set. The pending case varies verification alone, a synthetic combination outside the observed distribution.

* **Scope.** The 183 SQL errors came from RAN1 and RAN2 in run D. Their predicates match `doc` inside `subdocument`. The Cypher errors span all 481 questions and 50 sessions. In 1,876 submissions the text mentions `resolutionScope`, which identifies a [source entry](../../ontology/scope_mapping.md). The decision's scope is a key in `assessmentMethod`. Removing the entry marker on the new resolution kept all 4,689 positive and all 4,689 negative test outcomes unchanged.
* **Release.** Across 79 questions in 11 sessions, 219 SQL submissions accepted a matching section release despite the CR targeting a different release. The 183 scope and 219 release failures are disjoint. For comparison, dropping the CR release check on the [original snapshot](../semantic_stress/README.md) changes one of 100 clause histories.
* **Revision numbering.** Twelve RAN5 run B queries required document numbers to increase along the revision path. The generated successor sorted earlier than their anchors. Replacing it with a higher number in a separate check gave 814/814 base matches and 814/814 extra subdocument rows. The original twelve remain in the first row above.
* **Common submissions.** Restricting to question and run labels that passed the base case in both languages gives 4,388 pairs. The scope change exposed 182 SQL and 4,388 Cypher errors. In the 877 clause-history pairs, the release change exposed 200 SQL and zero Cypher errors.

[Clause-history pairs](../semantic_stress/CLAUSE_HISTORY.md) hold the 877 question and run pairs fixed for both contrasts. The partial decision entered 39 SQL and all 877 Cypher results. Changing the target release instead produced an extra row for 200 SQL and zero Cypher queries.

## Observed records and constructed controls

The [record check](observed.py) joins assignments to report entries across all five WGs. Of 1,607 verified subdocument decisions, 130 have the document-entry marker. Among the 833 subdocument endorsements, one has it. The synthetic pair uses the same code to isolate scope. Real examples include R2-2203993 and R1-2009532. In each, the same meeting recorded a whole-document agreement and a partial decision coded `partially_agreed`. Both decisions have the marker in the first example and only the agreement has it in the second.

The [earlier insertion test](../semantic_stress/README.md) added records to database copies for 25 decision questions. The [present design](design.md) instead builds small instances for every decision anchor. [Probe code](probe.py) checks each answer against a constructed row set and the corresponding reference query (both link directions for SQL). The [summary](summary.json) breaks down 20,530 SQL and 32,522 Cypher executions by family and condition. The [SQL](sql.jsonl.gz) and [Cypher](cypher.jsonl.gz) logs contain one row per original submission, with a query digest and all test outcomes.

## Verify the saved results

From the release root, use Python 3.10 or later. These commands check the question and query bytes against both the original packets and the recorded executions, reconstruct eligibility and paired totals, and count the observed records. The full replay below also executes the queries.

```sh
python3 -B restore/paired_queries/check.py
python3 -B restore/paired_queries/observed.py
```

## Replay on fresh instances

Use a scratch directory, Python linked to SQLite 3.37.2 and the Neo4j Python driver 5.28.3. The graph test uses an empty, disposable local container. Each instance runs in a rolled-back transaction. The script stops on an execution error, reference mismatch, unexpected runtime version or nonempty graph.

```sh
set -eu
d=restore/paired_queries
out=$(mktemp -d)
python3 -B "$d/probe.py" sql --out "$out/sql.jsonl"
gzip -dc "$d/sql.jsonl.gz" | cmp - "$out/sql.jsonl"
id=$(docker run -d --rm -p 127.0.0.1::7687 --tmpfs /data:rw,size=2g \
  -e NEO4J_AUTH=none -e NEO4J_server_memory_heap_initial__size=1500m \
  -e NEO4J_server_memory_heap_max__size=1500m -e NEO4J_server_memory_pagecache_size=256m \
  -e NEO4J_dbms_usage__report_enabled=false neo4j:5.26.0)
trap 'docker stop "$id" >/dev/null' EXIT
port=$(docker port "$id" 7687/tcp | cut -d: -f2)
for i in $(seq 1 90); do
  docker logs "$id" 2>&1 | grep -q 'Started\.' && break
  sleep 1
done
python3 -B "$d/probe.py" cypher --port "$port" --out "$out/cypher.jsonl"
gzip -dc "$d/cypher.jsonl.gz" | cmp - "$out/cypher.jsonl"
```
