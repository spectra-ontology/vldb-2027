# Opus SQL error concentration and disposition sensitivity

Run from the checkout root with Python 3.10+ and its standard library.

```sh
python3 -I -B restore/opus_sql_diagnostics/check.py
```

The check reads the 667 admitted questions in `benchmark/items_final/gate` and
the 50 original SQL batches in `responses/chain_eval` (RAN1–5, runs A–J).
It matches packet questions to submitted SQL by packet ID and verifies the
question hash and SQL text against each execution record. It applies the released
`score_chain_eval.py` row-set scorer and checks every saved `storedExact` value
in `code/vldb_analysis/analysis/replay/RAN*_old.json`. The 29 interrupted queries
have null rows and count as errors. All calculations use saved outputs.

**Batch structure.** Grouping by working group, run and question form combines
empty and answerable pack lookups. Of 300 groups, 281 are entirely correct,
16 entirely wrong and three mixed. The 16 account for 301 of 328 errors.
Fifteen contain the 298 cases from
[`scope_intervention`](../../studies/scope_intervention/README.md), matched by
session and item and checked against the frozen SQL hashes and rows.
For the four forms with a single document number as the varying SQL input,
replacing that number everywhere with `{DOC}` leaves one SQL string per group
(4,670 queries, 200 groups, 200 distinct strings). This is a text comparison.

**Output sensitivity.** Replace the returned `disposition` field with `agreed`
where present, preserving every other cell and scoring against the original
gold row sets. Exact answers fall from 6,342 to 6,302 of 6,670. Applying the
same substitution to the gold rows identifies four sensitive questions.
Across ten runs their scores fall from 40/40 to 0/40. This measures the
contribution of the projected value with the original joins and filters held fixed.

**SQLite builds.** For each submission that completed within 60 seconds on
both builds, each replay compares its rows with the same stored response.
The [runner](../../code/vldb_analysis/analysis/replay_stored_sql.py) sorts
the string representations of rows before comparison, preserving multiplicity.
All 6,286 shared completions match under this rule. The check also verifies
that every such result fits within the runner's 2,000-row display limit.
