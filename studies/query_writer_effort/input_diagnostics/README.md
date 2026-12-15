# Table 10 by repetition and question type

Listing stored values raised the ten-run total of exact answers in all 48 settings. Comparing the two inputs at each repetition label (A–J) gives 421 gains, 36 ties and 23 declines across 480 comparisons. In 28 settings all ten comparisons favored the lists. The labels pair sessions by position. Each session covers the same 50 questions.

| Questions | Assignments per input | Schema alone | With lists | Settings up / tied / down |
|---|---:|---:|---:|---:|
| Require a decision (40) | 19,200 | 1,552 | 16,737 | 48 / 0 / 0 |
| Pack recorded (5) | 2,400 | 2,096 | 2,208 | 8 / 37 / 3 |
| Empty lookup (5) | 2,400 | 2,301 | 2,285 | 4 / 39 / 5 |

On empty lookups, the schema-only input produced 50 missing queries, 44 execution errors and five nonempty results. The input with lists produced 80 missing queries, 35 execution errors and zero nonempty results. Among the 2,290 pairs with two submitted queries, the exact counts were 2,261 and 2,260. Both queries completed in 2,238 pairs and returned the correct empty set in every such pair.

The [writer and session breakdown](session_pairs.md) reports gains on each fixed decision question, the effect of restricting the comparison to 446 session pairs, and variability across sessions.

## How the comparison changes with the scoring rule

Table 10 uses meeting identity throughout, including all 15 questions from the order extension. The separate 297-question study uses recorded meeting notation. Each row below is a separate recount of the archived A–J scores. A pair for this comparison holds the writer, effort, language, repetition and question fixed across the two inputs.

| Rule and subset | Pairs | Schema alone | With lists | Settings with a gain |
|---|---:|---:|---:|---:|
| Meeting identity, all 50 | 24,000 | 5,949 | 21,230 | 48/48 |
| Recorded notation, all 50 | 24,000 | 5,937 | 21,182 | 48/48 |
| Meeting identity, 15 order questions | 7,200 | 564 | 6,144 | 48/48 |
| Meeting identity, both submitted | 22,900 | 5,834 | 21,050 | 48/48 |
| Meeting identity, both completed | 21,252 | 5,778 | 20,435 | 48/48 |

## Where the gains come from

Each of the 24,000 pairs compares the same question at the same repetition label within one setting. The following post hoc analysis uses archived meeting-identity scores. A gain means that only the input with lists gave an exact answer. A loss means that only the schema alone did.

| Pair status | Pairs | Gains | Losses | Net exact answers |
|---|---:|---:|---:|---:|
| Both queries completed | 21,252 | 14,699 | 42 | +14,657 |
| Both submitted, at least one execution error | 1,648 | 615 | 56 | +559 |
| At least one submission missing | 1,100 | 180 | 115 | +65 |
| Total | 24,000 | 15,494 | 213 | +15,281 |

Among pairs where both queries completed, 14,689 changed from a wrong empty result to an exact answer and 40 changed in reverse. These transitions account for 14,649 of the 14,657 net additional exact answers (99.95%). Wrong nonempty results account for the other eight (10 gains and two losses).

The table below includes every outcome. Rows give the result with the schema alone and columns give the result with lists. The upper left three-by-three block covers completed pairs. Within that block wrong empty results fell by 14,772 (15,462 to 690). This includes 123 that became wrong nonempty results and contributed zero to the gain in exact answers.

| Schema alone / With lists | Exact | Wrong empty | Wrong nonempty | Execution error | Missing | Total |
|---|---:|---:|---:|---:|---:|---:|
| Exact | 5,736 | 40 | 2 | 56 | 115 | 5,949 |
| Wrong empty | 14,689 | 650 | 123 | 587 | 312 | 16,361 |
| Wrong nonempty | 10 | 0 | 2 | 5 | 19 | 36 |
| Execution error | 615 | 43 | 28 | 314 | 154 | 1,154 |
| Missing | 180 | 10 | 5 | 105 | 200 | 500 |
| Total | 21,230 | 743 | 160 | 1,067 | 800 | 24,000 |

## Omitting one working group or repetition

We omitted the same WG or repetition label from both inputs and recomputed the difference in exact counts for each setting. These post hoc checks retain missing submissions and execution errors in the denominator.

| Omit from both inputs | Assignments left per input and setting | Positive comparisons | Settings positive after every omission |
|---|---:|---:|---:|
| One WG, across ten repetitions | 400 | 240/240 | 48/48 |
| One repetition, across five WGs | 450 | 478/480 | 47/48 |

Luna at medium effort in Cypher had 60 exact answers with the schema alone and 66 with lists. Omitting F (10 versus 18) gave 50 versus 48. Omitting H (0 versus 33) gave 60 versus 33. Table 10 uses all ten repetitions.

## Paired pack lookups

Each of the five WGs contributes one lookup with an empty answer and one with a recorded pack. Within each original A–J session, take the WGs where the empty lookup was exact and inspect the other lookup. The table counts repeated pairs of submissions on these five question pairs. The two inputs can select different subsets.

| Language and input | Correct empty lookup | Companion exact | Companion empty | Wrong nonempty | Execution error |
|---|---:|---:|---:|---:|---:|
| SQL, schema | 1,151 | 966 | 185 | 0 | 0 |
| SQL, with lists | 1,155 | 1,093 | 60 | 0 | 2 |
| Cypher, schema | 1,150 | 1,130 | 15 | 5 | 0 |
| Cypher, with lists | 1,130 | 1,115 | 15 | 0 | 0 |

SQL missed the recorded pack in 247 of 2,306 pairs. The misses came from 50 sessions (127 misses for Luna and 120 for Haiku). In 49 sessions, all five companion queries returned empty sets. The other session had two execution errors. Of the 245 pairs returning two empty sets, 224 used the same SQL after substituting the document number. The check requires the actual number in the first SQL string and replaces every occurrence before comparing the strings.

Run `python3 -B studies/query_writer_effort/input_diagnostics/pack_pairs.py` from the release root. The check reads original queries, execution status, returned rows and stored meeting-identity scores for two distinct documents per WG on the released snapshot.

## How Cypher writers used the values

Both [SQL and Cypher packets](../../repeated_query_writers/packet_sources.json) map the SQL scope column to the JSON key in `assessmentMethod`. Adding the lists exposes both languages’ values to either writer. Only the SQL list names `whole_target`.

Among 8,370 exact Cypher answers on decision questions with lists, 2,945 queries lack the contiguous text `scope` under case-insensitive search. Of these, 2,710 used `CONTAINS 'whole_target'`, 115 used `CONTAINS '"whole_target"'` and 120 used a regular expression spelling the key with `[sS]cope` or `[Ss]cope`. Each query counts once.

The [checker](check.py) reads each stored `assessmentMethod` string from the released JSON-LD. It compares both substring tests and the three regular expressions with the parsed [scope](../../../ontology/scope_mapping.md) on that same string. Each test selected exactly the 331,932 whole-document dispositions among 358,062 records in this snapshot. This comparison covers the scope test alone.

## Reproduce the counts

Run from the release root with the Python standard library.

```sh
python3 -B studies/query_writer_effort/input_diagnostics/check.py --check
```

The script checks the four packet hashes and sums the archived `identityExact` flags for the [original A–J sessions](../README.md#which-runs-enter-table-10). It compares the results with [Table 10](../claude_effort/matched_table.json). Running without `--check` prints the [summary](summary.json). Each `exactByRun` row contains model, effort, language and two arrays of ten exact counts in A–J order, first with the schema alone and then with lists. The `pairedOutcomes` section records the transition table, the three disjoint pair groups and both omission checks. The script distinguishes wrong empty and wrong nonempty results by inspecting the returned rows of completed queries with a stored score of zero.
