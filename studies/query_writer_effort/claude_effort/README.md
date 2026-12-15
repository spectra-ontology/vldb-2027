# Claude Code query writing across reasoning efforts

Each effort covers 400 full-workload sessions and 160 matched-input sessions. The four writers each produced ten SQL and ten Cypher repetitions at low, medium and high effort. The full-workload task spans 667 questions across five working groups. The 50-question comparison fixes the questions, schema, and scope mapping and varies whether the packet lists stored categorical values.

## Full workload

The eight medium-effort Codex entries in [full_repetitions.json](full_repetitions.json) belong to the file-reading study in Figure 3(c). The [separate Codex effort comparison](../README.md) supplied the packet in the prompt.

The [effort comparison](effort_comparison.json) contains all 24 model/language/effort series, their 95% working-group/family cluster-bootstrap intervals, the 50-question results, delivery counts and median session times. Medium is the main cohort in Figure 3(c). Among the low and high intervals compared with the medium interval for the same model and language, the two disjoint intervals both belong to Fable at high effort.

| Fable, 667 questions | Low | Medium | High |
|---|---:|---:|---:|
| Cypher exact, % (95% interval) | 56.6 (47.9–66.0) | 60.8 (52.7–69.6) | 82.7 (76.3–88.8) |
| SQL exact, % (95% interval) | 39.1 (27.1–52.0) | 31.5 (19.0–45.3) | 67.9 (59.6–76.2) |
| Median delivered full-workload session, seconds | 65 | 73 | 340 |

For Fable, the [full-workload totals](full_repetitions.json) rise from 4,055 to 5,515 in Cypher and from 2,099 to 4,532 in SQL. Dividing each difference by 6,670 gives 21.9 and 36.5 percentage points, respectively, rounded after subtraction.

For the high-effort matched cohort, Fable averaged 34.0/50 on Cypher and 38.0/50 on SQL with the schema alone. With the value list its means were 49.5/50 and 50.0/50. The comparison file gives every model’s means and all ten individual counts for each input. Across the sweep, low-effort Haiku SQL averaged 22.7/50 with the value list and 8.0/50 with the schema alone.

## Table 10 and deposited responses

Run the following command from the release root to reconstruct [all 48 matched contrasts](matched_table.json) from the archived scores.

```sh
python3 -B studies/query_writer_effort/claude_effort/table10.py --check
```

The command pairs the same question and repetition (A–J) across the two inputs in the [Codex](../codex-runs.json), [Claude low and medium](../claude-runs.json) and [Claude high](high_runs.json) indexes. It sums the stored `identityExact` flags for 48,000 assignments and checks the [replication](../paired_table/runs.json) separately.

In [matched_table.json](matched_table.json), `contrasts` gives the two scores per setting. The `byFamily` and `byGroup` summaries separate the ten families and the two question groups. Under `sensitivity`, `bothSubmitted` retains pairs with two submitted queries, including execution errors. The `lunaReplication` entry reports R01–R10 for low-effort Luna Cypher. [Cohort definitions and archived analysis](../README.md#which-runs-enter-table-10)

For Claude at high effort, the command also checks all 560 [delivered files](high_submissions.jsonl.gz) against their [indexed hashes](high_runs.json) and compares full-workload totals with the [repetition counts](full_repetitions.json). The [packet index](../../repeated_query_writers/packet_sources.json) identifies the shared inputs. The [score reproduction guide](../README.md#reproduce-the-scores) and [native replay instructions](../../codex_model_comparison/README.md) describe the scoring procedure, engines and graph inputs.

## Delivery audit

All 560 scheduled sessions per effort produced a delivered file. The [audit record](audit.json) identifies seven low, three medium and one high submission with a change after the first write. Accuracy uses the delivered files. For each affected full-workload series, `full667Sensitivity` also gives the exact counts when the entire affected repetitions are omitted. The record binds both submission hashes for each change. All four flagged file reads (one low and three high) were attempts to reread the writer’s own tool output at a mistyped path. Each returned a missing-file error and no file contents. Four high-effort Fable sessions completed on recorded second attempts after a subscription limit interrupted the first attempts. High Fable accuracy uses all ten repetitions per language. Its supplementary token means use eight Cypher and nine SQL repetitions with complete usage records.
