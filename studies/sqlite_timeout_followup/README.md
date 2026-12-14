# SQLite replay of archived Opus submissions

Table 11 follows 6,670 archived Opus SQL submissions across two SQLite releases under [recorded-notation scoring](../../code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/score_chain_eval.py). The archive records 6,342 exact answers and 29 interruptions. Its original engine version is unrecorded. A [full first pass](../../code/vldb_analysis/analysis/release_replay_summary.json) executed the same submissions once per release under a 60-second cap. SQLite 3.37.2 returned 6,339 exact answers with 32 interruptions. SQLite 3.50.4 returned 5,990 with 381 interruptions.

Of the 6,670 submissions, 5,987 were exact on both first passes. Another 352 were exact only on 3.37.2, and three revision-chain submissions were exact only on 3.50.4. The resulting gap is 349. In 347 of the 352 cases the plan switched from materializing a common table expression to a co-routine. A materialization hint on 3.50.4 restored the exact rows within 60 seconds in 337 cases.

## Submission selection and initial timing check

A separate comparison with the archive identified three full-chain submissions that were exact in the archive and reached the time limit in the SQLite 3.37.2 first pass. We ran each stored SQL statement once on the same released database with the deadline removed. Each returned its one-row archived answer and matched the gold under both meeting-notation rules.

| Stored query and run | Archive (s) | Capped replay (s) | Follow-up wall time (s) |
|---|---:|---:|---:|
| RAN1, R1-2405514, F | 48.2 | 60.001 | 48.617 |
| RAN1, R1-2002764, F | 47.6 | 60.001 | 48.308 |
| RAN5, R5-198894, D | 58.6 | 60.002 | 59.708 |

The middle column gives the time at interruption. The last column gives the time to fetch the complete answer in a fresh connection. These checks bring the number of submissions observed exact within 60 seconds on 3.37.2 to 6,342.

The [execution record](archived_exact_3_37_2.json) contains the SQL, full native rows, archive and gold rows, file digests, SQLite source ID, and process CPU and wall times. The statements ran sequentially on a single logical CPU. Each received a fresh read-only connection. The runner read the database bytes to verify their checksum before opening each connection, which can warm the operating system file cache. Each completion time describes one execution on this host.

## Repeated timings and Table 11

The [balanced timing study](balanced_timing/README.md) ran each selected query ten times on each pinned runtime with the deadline removed. The [checkpoint record](balanced_timing/measurements/resume.json) identifies 57 completed slots and a launcher interruption. Two unfinished trials were restarted and one pending trial was then run on its assigned CPU and release. The rows below count the 60 completed scheduled measurements of those three submissions. Per-query medians, ranges and individual times are in the [timing summary](balanced_timing/summary.json).

| SQLite | Timed executions | Exact at completion | Exact within 60 seconds |
|---|---:|---:|---:|
| 3.37.2 | 30 | 30 | 30 |
| 3.50.4 | 30 | 30 | 0 |

Across the available measurements, 6,342 distinct submissions returned the reference rows within 60 seconds on SQLite 3.37.2 and 5,990 on SQLite 3.50.4 (Table 11). A submission counts once per release if it met the deadline in the full first pass, the initial timing check or the balanced study. Only the three selected submissions received additional measurements. Use the first-pass columns to compare one execution per submission on each release.

The [Table 11 verifier](table11.py) joins the archived outcomes, the full replay, the timing receipts and the execution-plan records. Run it from the artifact root.

```sh
python3 -B studies/sqlite_timeout_followup/table11.py
```

## Repeat the full first pass

Start at the artifact root with Python 3.10 or later. The [launcher](replay_first_pass.py) stages the [original worker](../../code/vldb_analysis/analysis/replay_stored_sql.py), scorer, five databases, 667 questions and 65 response files in a temporary directory. Allow about 450 MiB of temporary space. Set `TMPDIR` to choose the location.

```sh
python3 -B studies/sqlite_timeout_followup/replay_first_pass.py --check-inputs
```

This checks file hashes, question IDs and text digests, and the presence of one SQL submission per response. It stops before SQL execution and scoring. Expect 6,670 Opus submissions and 2,001 Codex submissions. Within each working group, the archived worker processes ten Opus runs followed by three Codex conditions. **Table 11 counts only the Opus runs.**

For fresh timings, use Linux with `taskset` and interpreters linked to the two SQLite libraries. The archived runs used CPython 3.11.14 with SQLite 3.50.4, then CPython 3.10.12 with SQLite 3.37.2. Substitute your interpreter paths below. The launcher checks the linked library against `--sqlite` and requires a new output directory per release.

```sh
study=studies/sqlite_timeout_followup
run_dir=$(mktemp -d)
python3.11 -B "$study/replay_first_pass.py" --sqlite 3.50.4 --out "$run_dir/sqlite350"
python3.10 -B "$study/replay_first_pass.py" --sqlite 3.37.2 --out "$run_dir/sqlite337"
```

Each worker opens its database read-only and applies the original 60-second progress handler to each query. The original workers used logical CPUs 10–14. The launcher takes the first five CPUs in the process affinity mask and queues groups when fewer CPUs are available. On a compatible host, prefix each command with `taskset -c 10-14` to match the original assignment. The full run can take hours.

Each output directory contains `RAN1.json` through `RAN5.json` with per-query outcomes and `summary.json` with Opus first-pass counts. Compare `first_pass_exact_within_60s` and `first_pass_interrupted` with the corresponding fields from `table11.py`. Host load and processor speed can change which queries finish by the deadline. The additional timing checks below contribute to the separate count of distinct submissions observed exact within 60 seconds.

## Check the saved results

From the release root, copy the saved record to a temporary directory and verify it against the original queries, released gold and scoring rules.

```bash
study=studies/sqlite_timeout_followup
run_dir=$(mktemp -d)
cp "$study/archived_exact_3_37_2.json" "$run_dir/saved.json"
python3 -B "$study/verify_receipt.py" --artifact . --receipt "$run_dir/saved.json"
```

Each output line gives the item ID, row count, recorded wall time, exact match under recorded meeting notation, and exact match under meeting identity.

## Replay the three timed submissions

Use CPython 3.10.12 linked to SQLite 3.37.2 on Linux. The run used logical CPU 10. Select an available logical CPU on your machine. The output path must be new.

```bash
study=studies/sqlite_timeout_followup
run_dir=$(mktemp -d)
cp sqlite/RAN1.sqlite "$run_dir/RAN1.sqlite"
gzip -dc sqlite/RAN5.sqlite.gz > "$run_dir/RAN5.sqlite"
cpu_id=$(python3.10 -c 'import os; print(min(os.sched_getaffinity(0)))')
taskset -c "$cpu_id" python3.10 -B "$study/replay_archived_exact.py" \
    --artifact . --database-dir "$run_dir" --out "$run_dir/fresh.json"
python3.10 -B "$study/verify_receipt.py" --artifact . --receipt "$run_dir/fresh.json"
```

The [60-second replay summary](../../code/vldb_analysis/analysis/release_replay_summary.json) gives both SQLite releases' results for the full workload. Its `oldReplayDiffersFromStored` array identifies the three executions followed here.
