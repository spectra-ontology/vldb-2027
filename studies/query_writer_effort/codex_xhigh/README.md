# Codex query writing at high and xhigh effort

The four Codex writers received the same SQL and Cypher packets at high and xhigh effort. On the 50 matched questions, supplying the stored categorical values increased the ten-run total by 256–400 exact answers per 500 assignments at xhigh, across all eight model–language pairs. On the 667-question workload, moving from high to xhigh increased exact answers in six pairs and decreased them in two. The largest changes were in Cypher, up 15.17 percentage points for Astra and down 7.47 points for Sol. Median time per working-group session increased for each pair. The [result tables](results.md) give the two input scores, changes in accuracy and session times for every pair.

## Comparison and inputs

Each repetition comprises five working-group batches on the full workload. Each matched repetition comprises one batch of the same 50 questions per language and input condition. The ten repetitions A–J use the same 14 [packet files](../../repeated_query_writers/packet_sources.json) at each effort, with packet text in the initial user message. Counts use meeting-identity scoring on every assignment. The cross-platform [Table 10 comparison](../claude_effort/matched_table.json) covers the three effort settings shared by all eight writers. This extension compares only the four Codex writers with their own direct-input high runs. The [continuation plan](extension_plan.json) identifies the 540 previously sealed xhigh evaluations and the remaining four matched and sixteen full-workload sessions.

## Reproduce the tables

Run from the release root with Python 3:

```sh
python3 -B studies/query_writer_effort/codex_xhigh/verify.py
```

The verifier checks the packet digests and matches all xhigh first submissions to their archived query text. For both efforts it sums the archived exact-match flags by repetition and compares the resulting counts and median times with [results.json](results.json). Timing starts at CLI launch and ends at the recorded turn completion. Each median uses all 50 working-group sessions for its writer, effort and language.

| Evidence | Contents |
|---|---|
| [First submissions](first_submissions.jsonl.gz) | Original UTF-8 text of all 560 xhigh first files, keyed by run. |
| [Assigned questions and outcomes](observations.jsonl.gz) | All 61,360 xhigh assignments, with query text, returned rows, native execution status and both scoring conventions. |
| [Run index and timing endpoints](runs.json.gz) | Assignment and database identities for xhigh, native evaluation and receipt digests for both efforts, and the 800 pairs of full-workload timestamps. |
| [High comparator](../codex-runs.json) | Frozen high run index. Each entry names its existing per-writer observation file; the verifier uses those four files directly. |
| [Scoring and replay interfaces](../../codex_model_comparison/README.md) | Native engine inputs and the benchmark's exact-answer conventions. |
