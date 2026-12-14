# Query writers with and without categorical value lists

On the same 50 questions, listing the categorical values stored in the database increased the ten-run total of exact answers in all 48 combinations of writer, effort and query language in Table 10. Both inputs gave the writer the question text, schema and scope mapping. For both languages, the second input added SQL and Cypher value lists. For example, `whole_target` describes how much of a document a decision covers, while `document_disposition` identifies its [source entry in a report](../../ontology/scope_mapping.md#cypher-filters-on-report-entries).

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
| Luna 6 | +179 / +142 | +98 / +6 | +256 / +262 |

A smaller gain can reflect a higher score with the schema alone. Fable SQL reached 500 exact answers with the list at all three efforts. Its schema-only score was 100 at low and medium effort and 380 at high, so the gain fell from 400 to 120.

Most of the gain came from the 40 questions that require a qualifying disposition. Across all 48 settings, exact answers on these questions rose from 1,552 to 16,769 per 19,200 assignments. On the ten pack lookups they rose from 4,381 to 4,518 per 4,800. A second measure counts questions answered exactly in every one of the ten repetitions. That count increased in 20 of 24 Codex settings and 20 of 24 Claude settings. [Counts by family and setting](claude_effort/matched_table.json)

For contribution R1-1913654, Sol's medium-effort SQL query tried four spellings of the decision scope and returned zero rows. Given the list, Sol used `whole_target` and returned all 17 reference rows. The `scopeExample` entry identifies the two runs and their submitted query hashes. [Original observations and results](results.json)

## Workloads and inputs

| Workload | One repetition for a writer, effort and language |
|---|---|
| 667 main questions | Five batches, one per working group, each with its schema and questions. |
| 50 matched questions | Two batches with the same 50 questions, one per input condition. |

The two platforms used the same 14 packet files. Codex received the full packet in the first message. Claude Code received the packet path and read it with tools. This effort study and the medium-effort study in Figure 3(c) share the Claude medium submissions and use separate Codex sessions. [Medium-effort study](../repeated_query_writers/README.md) · [Packet index](../repeated_query_writers/packet_sources.json)

The [Claude effort comparison](claude_effort/README.md) reports full-workload accuracy intervals and session times at low, medium and high effort. The [Codex high-to-xhigh comparison](codex_xhigh/README.md) reports all eight model–language pairs on both workloads.

## Which runs enter Table 10

Each setting contributes ten sessions per input. Table 10 uses A–J in 47 settings. For low-effort Luna Cypher, we selected a paired replication after inspecting the original output. The [protocol](paired_table/protocol.md) fixed both inputs and the [schedule](paired_table/schedule.jsonl) before collection. All 500 assignments per input count, including missing queries.

| Low-effort Luna Cypher | Exact with schema | Exact with values | Gain | Missing queries, schema / values |
|---|---:|---:|---:|---:|
| [Original A–J](results.json) | 50 | 119 | +69 | 200 / 200 |
| [R01–R10 used in Table 10](paired_table/results.json) | 34 | 176 | +142 | 250 / 100 |

Both series show a gain. The difference in submission coverage also changes how many queries can return an exact answer. [Original observations](codex-gpt-6-luna-low.jsonl.gz) · [Replication observations](paired_table/observations.jsonl.gz)

## Reproduce the scores

Run this command from the release root to reconstruct all 48 entries of Table 10 from the archived scores. The complete table covers 48,000 assignments across the two inputs. [Verifier and deposited responses](claude_effort/README.md#table-10-and-deposited-responses)

```sh
python3 -B studies/query_writer_effort/claude_effort/table10.py --check
```

For a separate check, the next command recomputes scores from archived responses for the 40 settings collected before the eight high-effort Claude settings. It checks all 40,000 assignments and binds the replication sessions to their packets, first submissions and graph inputs. The cohort file identifies the twenty run IDs for each setting. [Cohort and run IDs](paired_table/results.json) · [First submissions](paired_table/first_responses.jsonl.gz) · [Native outcomes](paired_table/observations.jsonl.gz)

```sh
python3 -B studies/query_writer_effort/paired_table/verify.py --check
```

The original A–J archive (formerly `spec-trace` commit `d7462409699c`) contains 306,800 assignments across both workloads. Its verifier checks packet and question identities, recomputes scores under recorded notation and meeting identity, and matches 61,360 Claude medium observations to the earlier study's query hashes and returned sets. [Original family counts](family_counts.py) · [Three-condition input and effort comparison](input_and_effort/README.md) · [Original archived results](results.json)

```sh
python3 -B studies/query_writer_effort/verify.py
```

Use `run` to join each observation to the run index and `id` to locate the question. Each observation contains the submitted query, returned rows, execution status and both exact scores. An executed query that returns no rows has `rows: []` and earns exact credit when the reference set is empty. A missing submission or execution error has `rows: null` and scores zero. Codex scores the first captured file and Claude the delivered response. The run indexes record packet exposure and how the writer assembled the response. [Native replay instructions](../codex_model_comparison/README.md)
