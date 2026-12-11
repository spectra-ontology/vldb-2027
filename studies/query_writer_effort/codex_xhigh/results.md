# Codex direct-input reasoning effort comparison

Four model families, SQL and Cypher, and the same ten repetitions A–J at each effort. Counts use all assigned items. The 50-question workload uses the same 50 questions under both input conditions. Each full-workload total covers 667 questions repeated ten times.

## Matched 50 questions

| Model | Language | High schema | High +domains | Xhigh schema | Xhigh +domains | Change in domain gain |
|---|---|---:|---:|---:|---:|---:|
| gpt-6.2-sol | SQL | 100/500 | 500/500 | 100/500 | 500/500 | +0 |
| gpt-6.2-sol | Cypher | 100/500 | 479/500 | 100/500 | 455/500 | -24 |
| gpt-6.2-astra | SQL | 100/500 | 500/500 | 100/500 | 500/500 | +0 |
| gpt-6.2-astra | Cypher | 100/500 | 500/500 | 100/500 | 495/500 | -5 |
| gpt-6.1-terra | SQL | 100/500 | 500/500 | 100/500 | 499/500 | -1 |
| gpt-6.1-terra | Cypher | 100/500 | 480/500 | 100/500 | 485/500 | +5 |
| gpt-6-luna | SQL | 55/500 | 311/500 | 70/500 | 355/500 | +29 |
| gpt-6-luna | Cypher | 95/500 | 357/500 | 100/500 | 356/500 | -6 |

## Full 667 questions

| Model | Language | High exact / 6,670 | Xhigh exact / 6,670 | Change (percentage points) | High median seconds (n) | Xhigh median seconds (n) |
|---|---|---:|---:|---:|---:|---:|
| gpt-6.2-sol | SQL | 1943 | 2258 | +4.72 | 90.1 (50) | 121.5 (50) |
| gpt-6.2-sol | Cypher | 3301 | 2803 | -7.47 | 131.4 (50) | 170.6 (50) |
| gpt-6.2-astra | SQL | 3039 | 3601 | +8.43 | 39.9 (50) | 85.5 (50) |
| gpt-6.2-astra | Cypher | 5542 | 6554 | +15.17 | 68.6 (50) | 191.6 (50) |
| gpt-6.1-terra | SQL | 1440 | 1640 | +3.00 | 34.8 (50) | 50.7 (50) |
| gpt-6.1-terra | Cypher | 1860 | 1840 | -0.30 | 38.3 (50) | 60.3 (50) |
| gpt-6-luna | SQL | 913 | 960 | +0.70 | 98.3 (50) | 214.9 (50) |
| gpt-6-luna | Cypher | 2173 | 2248 | +1.12 | 97.6 (50) | 232.8 (50) |

Time runs from CLI launch to the recorded turn-complete event for one working-group session. Each model and language has 50 scheduled full-workload sessions per effort. Percentages describe this fixed workload. All high repetition totals were checked against the frozen low/medium/high report.

The frozen schedule and 540 sealed xhigh evaluations predate this continuation. Four matched and sixteen full-workload sessions completed the schedule. See results.json for every repetition, outcome counts and the digest of the 1,120 underlying evaluation files.

## Interpretation

Providing the stored categorical values increased exact answers in 8/8 xhigh model–language pairs, by 256–400 answers across 500 assigned positions per input condition.
On the full workload, high to xhigh increased exact answers in 6 pairs and decreased them in 2. The largest increase was gpt-6.2-astra Cypher (+15.17 percentage points), and the largest decrease was gpt-6.2-sol Cypher (-7.47 points).
Median session duration increased in 8/8 pairs. The full-workload accuracy pattern therefore depends on the model and query language, while the matched benefit of supplying categorical values persists at xhigh.
