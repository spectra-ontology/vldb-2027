# Table 10 by repetition and question type

Listing stored values raised the ten-run total of exact answers in all 48 settings. Comparing the two inputs at each repetition label (A–J) gives 421 gains, 36 ties and 23 declines across 480 comparisons. In 28 settings all ten comparisons favored the lists. The labels pair sessions by position. Each session covers the same 50 questions.

| Questions | Assignments per input | Schema alone | With lists | Settings up / tied / down |
|---|---:|---:|---:|---:|
| Require a decision (40) | 19,200 | 1,552 | 16,737 | 48 / 0 / 0 |
| Pack recorded (5) | 2,400 | 2,096 | 2,208 | 8 / 37 / 3 |
| Empty lookup (5) | 2,400 | 2,301 | 2,285 | 4 / 39 / 5 |

On empty lookups, the schema-only input produced 50 missing queries, 44 execution errors and five nonempty results. The input with lists produced 80 missing queries, 35 execution errors and zero nonempty results. Among the 2,290 pairs with two submitted queries, the exact counts were 2,261 and 2,260. Both queries completed in 2,238 pairs and returned the correct empty set in every such pair.

## How Cypher writers used the values

Both [SQL and Cypher packets](../../repeated_query_writers/packet_sources.json) map the SQL scope column to the JSON key in `assessmentMethod`. Adding the lists exposes both languages’ values to either writer. Only the SQL list names `whole_target`.

Among 8,370 exact Cypher answers on decision questions with lists, 2,945 queries lack the contiguous text `scope` under case-insensitive search. Of these, 2,710 used `CONTAINS 'whole_target'`, 115 used `CONTAINS '"whole_target"'` and 120 used a regular expression spelling the key with `[sS]cope` or `[Ss]cope`. Each query counts once.

The [checker](check.py) reads each stored `assessmentMethod` string from the released JSON-LD. It compares both substring tests and the three regular expressions with the parsed [scope](../../../ontology/scope_mapping.md) on that same string. Each test selected exactly the 331,932 whole-document dispositions among 358,062 records in this snapshot. This comparison covers the scope test alone.

## Reproduce the counts

Run from the release root with the Python standard library.

```sh
python3 -B studies/query_writer_effort/input_diagnostics/check.py --check
```

The script checks the four packet hashes and sums the archived `identityExact` flags for the [original A–J sessions](../README.md#which-runs-enter-table-10). It compares the results with [Table 10](../claude_effort/matched_table.json). Running without `--check` prints the [summary](summary.json). Each `exactByRun` row contains model, effort, language and two arrays of ten exact counts in A–J order, first with the schema alone and then with lists. The group summaries distinguish submitted pairs (including execution errors) from pairs where both queries completed.
