# Claude Code query writing across reasoning efforts

Each effort covers 400 full-workload sessions and 160 matched-input sessions. The four writers each produced ten SQL and ten Cypher repetitions at low, medium and high effort. The full-workload task spans 667 questions across five working groups. The 50-question comparison fixes the questions, schema, and scope mapping and varies whether the packet lists stored categorical values.

## Full workload

The [effort comparison](effort_comparison.json) contains all 24 model/language/effort series, their 95% working-group/family cluster-bootstrap intervals, the 50-question results, delivery counts and median session times. Medium is the main cohort in Figure 3(c). Among the low and high intervals compared with the medium interval for the same model and language, the two disjoint intervals both belong to Fable at high effort.

| Fable, 667 questions | Low | Medium | High |
|---|---:|---:|---:|
| Cypher exact, % (95% interval) | 56.6 (47.9–66.0) | 60.8 (52.7–69.6) | 82.7 (76.3–88.8) |
| SQL exact, % (95% interval) | 39.1 (27.1–52.0) | 31.5 (19.0–45.3) | 67.9 (59.6–76.2) |
| Median delivered full-workload session, seconds | 65 | 73 | 340 |

For the high-effort matched cohort, Fable averaged 34.0/50 on Cypher and 38.0/50 on SQL with the schema alone. With the value list its means were 49.5/50 and 50.0/50. The comparison file gives every model’s means and all ten individual counts for each input. Across the sweep, low-effort Haiku SQL averaged 22.7/50 with the value list and 8.0/50 with the schema alone.

## Table 10 and deposited responses

Run this command from the release root to reconstruct [all 48 matched contrasts](matched_table.json) from the archived scores:

```sh
python3 -B studies/query_writer_effort/claude_effort/table10.py --check
```

The command combines the [preceding 40 contrasts](../paired_table/results.json) with eight high-effort Claude contrasts. It checks the hashes of all 560 high-effort [delivered files](high_submissions.jsonl.gz) against the [run index](high_runs.json), compares the stored exact-match flags with the completed native analyses, and reconstructs each gain and family total. Each row of the [high-effort observation file](claude-high.jsonl.gz) records its run, question, submitted query, returned rows and saved scores. The [packet index](../../repeated_query_writers/packet_sources.json) identifies the shared inputs. The [low/medium archives](../README.md#reproduce-the-scores) and the [repetition totals](full_repetitions.json) cover the corresponding earlier cohorts. The [native replay instructions](../../codex_model_comparison/README.md) describe the engines and graph inputs.

## Delivery audit

All 560 scheduled sessions per effort produced a delivered file. The [audit record](audit.json) identifies seven low, three medium and one high submission with a change after the first write. Accuracy uses the delivered files. For each affected full-workload series, `full667Sensitivity` also gives the exact counts when the entire affected repetitions are omitted. The record binds both submission hashes for each change. All four flagged file reads (one low and three high) were attempts to reread the writer’s own tool output at a mistyped path. Each returned a missing-file error and no file contents. Four high-effort Fable sessions completed on recorded second attempts after a subscription limit interrupted the first attempts. High Fable accuracy uses all ten repetitions per language. Its supplementary token means use eight Cypher and nine SQL repetitions with complete usage records.
