# Which clause histories expose a missing condition?

The released records support **34,599 nonempty clause histories** across five working groups. Removing the whole-document scope check changes 14 answers. Removing the check that the CR targets the section’s release changes 1,241. The two sets of affected anchors are disjoint. Of the 100 admitted clause-history questions, zero and one expose these omissions, respectively.

## Results on the released records

Each anchor identifies one working group and an exact section ID, including specification, release and clause. We hold the pool of eligible anchors fixed before sampling and admission. The [reference query](original/measure_relational_equivalence.py) returns every distinct tuple of document number, disposition, WG meeting and pack for a CR linked to that section. It requires a verified decision on the whole document, a pack, and matching CR and section releases. The three comparisons each start from this reference. Removing the CR target-release check keeps the section ID fixed.

| WG | Eligible anchors | Changed without scope | Changed without CR target-release check | Changed without scope and verification |
|---|---:|---:|---:|---:|
| RAN1 | 1,609 | 2 | 1 | 593 |
| RAN2 | 3,771 | 4 | 1 | 1,246 |
| RAN3 | 3,834 | 8 | 33 | 40 |
| RAN4 | 17,725 | 0 | 287 | 175 |
| RAN5 | 7,660 | 0 | 919 | 1 |
| **All eligible** | **34,599** | **14** | **1,241** | **2,055** |
| Admitted sample | 100 | 0 | 1 | 13 |

The reference returns 80,526 rows across these anchors. We count a row once per anchor after projection onto the four requested fields.

* Removing scope admits 64 distinct candidate rows from verified decisions about document parts. The reference already returns 50 through whole-document decisions. The remaining 14 change one answer each. For TS 38.213, Rel-16, clause 6, the added row is `(R1-2009685, partially_agreed, RAN1#103-e, RP-202385)`.
* Removing the target-release check admits 7,484 additional join results. One duplicate leaves 7,483 distinct added rows. The CR targets a different release in 7,285 and has a missing target in 198. The sole affected sample question, TS 38.521-4, Rel-19, clause F.1.1.3, gains 23 rows.
* Removing scope and verification together adds 3,210 rows. The admitted sample gains 18 rows across 13 questions.

## Matched checks on synthetic records

The [archived tests](../paired_queries/README.md) hold each submitted query fixed and change one record condition. For clause histories, 922 SQL and 937 Cypher submissions matched both the snapshot under meeting identity and the synthetic base case. Matching by question ID and run letter gives 877 pairs covering 100 questions and 44 WG/run combinations. Runs share questions and session context.

| Synthetic comparison | SQL queries returning an extra row | Cypher queries returning an extra row |
|---|---:|---:|
| Whole-document endorsement changed to a partial endorsement | 39 / 877 | 877 / 877 |
| Whole-document endorsement changed from verified to pending | 0 / 877 | 0 / 877 |
| Second CR changed to target another release | 200 / 877 | 0 / 877 |

Both queries in every pair included the verified whole-document endorsement and excluded its pending counterpart. Both also included the second CR when its target release matched. The extra rows measure behavior on constructed records. The SQL and Cypher schemas expose decision scope differently, as documented in the [scope mapping](../../ontology/scope_mapping.md).

All 877 SQL queries mentioned `target_release`, including the 200 that returned a CR targeting another release. For example, [RAN3 run B](../../responses/chain_eval/text2sql/RAN3_text2sql_runB.jsonl) used `COALESCE(s.release, d.target_release)`. A populated section release takes precedence, so the comparison can succeed even when the CR targets a different release.

## Do the same questions fail on every run?

The following post hoc counts group the SQL side of the same 877 pairs in two ways. A pass requires both the scope and target-release tests to exclude the added row.

* **By session.** Within each of the 44 working-group sessions, every matched SQL submission had the same outcome. In 32 sessions all passed both tests. In two sessions all admitted the partial endorsement (39 submissions). In ten all admitted the CR for another release (200 submissions).
* **By question.** All 100 questions had at least one SQL submission that passed both tests. For 80 questions, another run failed a test. Across runs, 20 questions showed only scope errors, 41 only release errors and 19 both kinds on different runs. The remaining 20 passed throughout.

The counts describe the matched submissions. They show how one session can contribute many errors while the same question passes in another session. Every matched Cypher submission admitted the partial endorsement and excluded the CR targeting a different release.

## Reproduce

To check just the archived pairs and the session and question counts from the release root, use Python 3.10 or later.

```sh
python3 -B restore/semantic_stress/check_clause_history.py --archived-only
```

For the full record comparison, use Python 3.11 or later with `sqlite3.Connection.deserialize`. The check uses the standard library and prints JSON to standard output.

```sh
python3 -B restore/semantic_stress/check_clause_history.py
```

[The checker](check_clause_history.py) verifies input hashes, loads one SQLite partition at a time into query-only memory, and reconstructs all eligible row sets from the CR-side links. It checks the complete sets against independent SQL with `DISTINCT` on the reverse links and the 100 sampled reference sets against the admitted answers. Add `--details` for each affected section and its added rows. The report records the Python and SQLite versions. The reference run used Python 3.11.14 and SQLite 3.50.4.

The checker also recomputes the matched counts from the two archived outcome logs. It matches each paired SQL query to its execution record by question, run and SHA-256, then counts queries containing the word `target_release` regardless of case. To verify the submitted-query hashes and eligibility against the original packets, run `python3 -B restore/paired_queries/check.py`. The [fresh replay instructions](../paired_queries/README.md#replay-on-fresh-instances) cover execution of the stored queries on synthetic instances separately.
