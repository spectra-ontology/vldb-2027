# What does a correct answer tell us about decision retrieval?

A post hoc SQL control matched **472 of 481 decision answers** without reading a disposition or resolution. It also matched all 186 pack lookups, which ask for pack and plenary information alone. A high exact score on the released records can therefore coexist with a missing decision check.

## Construction

We started from the [CR-side reference joins](original/measure_relational_equivalence.py). The control receives the family and exact anchor ID for each admitted question. It keeps pack membership, revision traversal, section links and the clause-history release check. Both pack-lookup strata use the same query. Where a disposition is requested, the query returns the literal `agreed`. Where a working-group meeting is requested, it joins `document.presented_at` to `meeting.id` and returns the meeting label. SQLite permits reads only from the structural tables and also blocks the document's list status and pack field.

This reference-informed control isolates what the recorded answer sets distinguish on this snapshot. It has the join paths and anchor IDs in advance. Writer results measure a different task in which the writer must construct the query.

| Family | Exact row sets | Questions |
|---|---:|---:|
| Disposition and pack | 98 | 99 |
| Full chain | 100 | 100 |
| Revision chain | 82 | 82 |
| Clause history | 97 | 100 |
| Pack origin | 95 | 100 |
| **Decision subtotal** | **472** | **481** |
| Pack lookup, nonempty | 100 | 100 |
| Pack lookup, empty | 86 | 86 |
| **Main workload** | **658** | **667** |

Four questions differ exactly as they would if we replaced just the reference decision codes with `agreed`. Their reference sets contain 12 `endorsed` rows and one `not_treated` row. In five other questions the control returns six extra documents. These are two distinct ways for the shortcut to fail. See the [matched clause-history tests](CLAUSE_HISTORY.md) for controlled changes to individual eligibility conditions.

## Reproduce

From the release root, use Python 3.11 or later with `sqlite3.Connection.deserialize`.

```sh
python3 -B restore/semantic_stress/check_decision_shortcut.py
```

The [checker](check_decision_shortcut.py) uses the [pinned input loader](check_clause_history.py) for the admitted core and RAN5 files and five SQLite exports. It compares distinct rows in recorded notation, prints all nine differences as JSON and leaves the archived writer scores untouched.

For a separate inspection of the six extra documents, run the following query in their respective WG exports. The document numbers appear in the checker's `additional_documents` output. Five lack a disposition in their WG export. R2-1908377 has one pending disposition.

```sql
SELECT doc.number, d.evidence_status, d.scope, d.code
FROM document doc LEFT JOIN disposition d ON d.target = doc.id
WHERE doc.number IN ('R2-1908377', 'R2-1911547', 'R2-1911549',
                     'R2-2313675', 'R3-256027', 'R4-2211075')
ORDER BY doc.number;
```
