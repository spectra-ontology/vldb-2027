# Table 10 by writer, question and session

With the value lists, each of the eight writers answered each of the 40 decision questions correctly more often. For each writer and question, we counted exact answers across two languages, three effort levels and ten repetitions per input. Gains ranged from 8 to 60 out of 60. For the ten pack lookups, 14 of the 80 writer–question totals rose, 61 tied and five fell.

Each session covered the same [50 questions](../../matched_domains/frozen/selection.json). Of 480 sessions per input, 25 answered all 40 decision questions correctly with the schema alone and 338 with the lists. The number answering zero of the 40 correctly fell from 437 to 27. For the ten pack lookups, 415 and 441 sessions answered all ten correctly. These counts describe repeated submissions on fixed questions. Questions in one session share the same input and writer.

## Sensitivity to session inclusion

Table 10 counts all original A–J submissions, with missing queries and execution errors scored as incorrect. We also applied the [three-input study’s session checks](../input_and_effort/compare.py) to each of the two inputs here. We paired sessions by writer, effort, language and repetition label. The strict subset retains a pair when both sessions have documented complete packet exposure, all 50 queries submitted and no recorded assembly deviation or helper flag. Only the Codex index records a separate helper flag. Execution errors still score zero.

| Session pairs | Questions | Assignments per input | Schema alone | With lists | Settings up / tied / down |
|---|---|---:|---:|---:|---:|
| All 480 | Decision | 19,200 | 1,552 | 16,737 | 48 / 0 / 0 |
| All 480 | Pack lookup | 4,800 | 4,397 | 4,493 | 8 / 36 / 4 |
| All 480 | All | 24,000 | 5,949 | 21,230 | 48 / 0 / 0 |
| Strict 446 | Decision | 17,840 | 1,387 | 16,143 | 48 / 0 / 0 |
| Strict 446 | Pack lookup | 4,460 | 4,217 | 4,323 | 8 / 37 / 3 |
| Strict 446 | All | 22,300 | 5,604 | 20,466 | 47 / 0 / 1 |

All 320 writer–question totals for decisions also rose in the strict subset. The one decline across all 50 questions occurred for low-effort Luna Cypher. In its three retained pairs (A, B and H), exact decision answers rose from 0 to 10 of 120 and exact pack lookups fell from 25 to 10 of 30. The combined count fell from 25 to 20 of 150.

From the release root, run `python3 -B studies/query_writer_effort/input_diagnostics/session_pairs.py --check`. The [script](session_pairs.py) reads the archived `identityExact` flags, verifies all 48 settings against [Table 10](../claude_effort/matched_table.json) and checks the three-input study’s retained repetition labels. The [summary](session_pairs.json) includes both inputs, all retained labels and reasons for exclusions.

## How much do sessions vary on these questions?

The sample takes one anchor per family and working group. It gives equal weight to each of the ten families. The 35 main questions and all 667 main questions have a median of one answer row. The 15 order questions have a median of 12 rows, compared with six for all 297 order questions.

The following counts compare sessions at the same repetition position. The 34 pairs outside the strict subset remain in Table 10.

| Questions | Pairs | Schema exact | Lists exact | More / same / fewer exact answers with lists |
|---|---:|---:|---:|---:|
| Decision | 480 | 1,552 | 16,737 | 425 / 48 / 7 |
| Decision, retained | 446 | 1,387 | 16,143 | 409 / 33 / 4 |
| Decision, excluded | 34 | 165 | 594 | 16 / 15 / 3 |
| Pack | 480 | 4,397 | 4,493 | 41 / 418 / 21 |
| Pack, retained | 446 | 4,217 | 4,323 | 35 / 398 / 13 |
| Pack, excluded | 34 | 180 | 170 | 6 / 20 / 8 |

An exploratory bootstrap measures variation across sessions on this fixed sample. Each draw resamples ten whole sessions with replacement separately for each input in each of the 48 settings. The repetition letters identify positions in separate sessions. Every draw keeps the questions, writers and settings fixed. We divide the pooled difference by 19,200 for decisions and 4,800 for lookups. Over 10,000 draws (seed 503580), the 250th and 9,750th ordered gains were 76.7 and 81.4 percentage points for decisions, and 0.1 and 3.9 for lookups. These ranges describe repeated sessions under the observed protocols. They hold the mix of questions constant.

Run `python3 -B studies/query_writer_effort/input_diagnostics/session_variation.py` with Python 3.11 to [reconstruct the counts and intervals](session_variation.py) from stored flags and the admitted items. Compare the output with the [saved summary](session_variation.json).
