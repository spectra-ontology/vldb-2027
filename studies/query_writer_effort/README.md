# Query writers with and without categorical value lists

On the same 50 questions, listing the categorical values stored in the database increased the ten-run total of exact answers in all 48 combinations of writer, effort and query language in Table 10. Both inputs gave the writer the question text, schema and scope mapping. For both languages, the second input added SQL and Cypher value lists. For example, `whole_target` describes how much of a document a decision covers, while `document_disposition` identifies its [source entry in a report](../../ontology/scope_mapping.md#cypher-filters-on-report-entries).

Only the SQL list names `whole_target`. The [input diagnostics](input_diagnostics/README.md) trace how Cypher queries used that value and compare the two inputs by repetition and question type.

## Results on the 50 matched questions

Each entry is the gain in exact answers with the value list. Each input had 500 assignments per setting, ten repetitions of the same 35 main-workload questions and 15 questions from the order extension. [Both input scores for every setting](claude_effort/matched_table.json)

| Writer | Low, SQL / Cypher | Medium, SQL / Cypher | High, SQL / Cypher |
|---|---:|---:|---:|
| Opus 5.5 | +244 / +350 | +287 / +294 | +384 / +245 |
| Sonnet 5.5 | +360 / +363 | +400 / +360 | +400 / +320 |
| Fable 5.2 | +400 / +235 | +400 / +240 | +120 / +155 |
| Haiku 5.5 | +147 / +305 | +326 / +326 | +357 / +400 |
| Sol 6.2 | +397 / +305 | +400 / +380 | +400 / +379 |
| Astra 6.2 | +396 / +400 | +400 / +395 | +400 / +400 |
| Terra 6.1 | +400 / +381 | +400 / +380 | +400 / +380 |
| Luna 6 | +179 / +69 | +98 / +6 | +256 / +262 |

A smaller gain can reflect a higher score with the schema alone. Fable SQL reached 500 exact answers with the list at all three efforts. Its schema-only score was 100 at low and medium effort and 380 at high, so the gain fell from 400 to 120.

The increase was concentrated in questions requiring a qualifying decision. With the schema alone, 29 settings scored zero on those 40 questions, while 35 settings already answered all ten pack lookups correctly in every run. [Counts by family and setting](claude_effort/matched_table.json)

| Original A–J | Assignments per input | Exact with schema | Exact with values | Settings up / tied / down |
|---|---:|---:|---:|---:|
| Qualifying decision (40 questions) | 19,200 | 1,552 | 16,737 | 48 / 0 / 0 |
| Pack lookup (10 questions) | 4,800 | 4,397 | 4,493 | 8 / 36 / 4 |
| All 50 questions | 24,000 | 5,949 | 21,230 | 48 / 0 / 0 |

For contribution R1-1913654, Sol's medium-effort SQL query tried four spellings of the decision scope and returned zero rows. Given the list, Sol used `whole_target` and returned all 17 reference rows. The `scopeExample` entry identifies the two runs and their submitted query hashes. [Original observations and results](results.json)

## Workloads and inputs

| Workload | One repetition for a writer, effort and language |
|---|---|
| 667 main questions | Five batches, one per working group, each with its schema and questions. |
| 50 matched questions | Two batches with the same 50 questions, one per input condition. |

The two platforms used the same 14 packet files. Codex received the full packet in the first message. Claude Code received the packet path and read it with tools. This effort study and the medium-effort study in Figure 3(c) share the Claude medium submissions and use separate Codex sessions. [Medium-effort study](../repeated_query_writers/README.md) · [Packet index](../repeated_query_writers/packet_sources.json)

The [Claude effort comparison](claude_effort/README.md) reports full-workload accuracy intervals and session times at low, medium and high effort. The [Codex high-to-xhigh comparison](codex_xhigh/README.md) reports all eight model–language pairs on both workloads.

[Session comparisons](input_diagnostics/session_pairs.md) separate questions requiring a qualifying decision from pack lookups and examine how the totals vary across sessions.

## Which runs enter Table 10

Table 10 uses the first ten repetitions (A–J) for every setting. Each input contributes 500 assignments. Missing queries and execution errors score zero. In a separate sensitivity check, we kept only pairs with a submitted query for both inputs at the same setting, repetition and question. Exact answers rose from 5,834 to 21,050 across 22,900 pairs, with gains in all 48 settings.

After inspecting low-effort Luna Cypher, we repeated both inputs under a [fixed protocol](paired_table/protocol.md). The [archived 40-setting analysis](paired_table/results.json) used the replication for that setting. The current table uses A–J throughout and reports the replication separately.

| Low-effort Luna Cypher | Exact with schema | Exact with values | Gain | Missing queries, schema / values |
|---|---:|---:|---:|---:|
| [A–J, Table 10](codex-gpt-6-luna-low.jsonl.gz) | 50 | 119 | +69 | 200 / 200 |
| [R01–R10, replication](paired_table/observations.jsonl.gz) | 34 | 176 | +142 | 250 / 100 |

## Reproduce the scores

From the release root, verify the 48,000 assignments in Table 10 and the 1,000 replication assignments against the stored scores. [Verifier and deposited responses](claude_effort/README.md#table-10-and-deposited-responses)

```sh
python3 -B studies/query_writer_effort/claude_effort/table10.py --check
```

For rescoring, the [original archive](results.json) covers 306,800 assignments across both workloads before the eight high-effort Claude settings were added. The [paired archive](paired_table/results.json) covers 40,000 matched assignments with the replication substituted for low-effort Luna Cypher. Each archive has its own verifier.

```sh
python3 -B studies/query_writer_effort/verify.py
python3 -B studies/query_writer_effort/paired_table/verify.py --check
```

Use `run` to join observations to the run index and `id` to locate a question. An executed query returning zero rows has `rows: []` and can match an empty reference set. Missing submissions and execution errors have `rows: null`. Codex scores the first captured file and Claude the delivered response. [Native replay instructions](../codex_model_comparison/README.md) · [Three-condition comparison](input_and_effort/README.md)
