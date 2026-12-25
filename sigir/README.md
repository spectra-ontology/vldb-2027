# SPECTRA: An Ontology and Benchmark for 3GPP Traceability

**SIGIR Resources guide** · [Rerank passages](#rerank-passages) · [Inspect one answer](#inspect-one-answer) · [Find a result](#find-a-result) · [Evaluate a system](#evaluate-a-system) · [Rebuild reader inputs](#rebuild-reader-inputs)

SPECTRA lets you check whether a search for a standards change finds the answer strings, the meeting records cited for the decision, or both. Compare rankings on the same passages, then inspect how two readers assembled the original answers.

The [SPECTRA vocabulary](https://w3id.org/spectra) is listed in [Linked Open Vocabularies](https://lov.linkeddata.es/dataset/vocabs/spectra). Use the [OWL file for version 1.2.0](../docs/spectra.ttl) and [44 SHACL node shapes](../docs/spectra-shapes.ttl) in this release to inspect the links from each decision to its report and document revision.

## Choose what to evaluate

| Research question | Input | What to provide | What to check |
| --- | --- | --- | --- |
| [Can a better order recover the evidence?](#rerank-passages) | `pools.jsonl.gz` | One permutation for each of 2,324 inputs | Per reader and route, test all strings on 581 questions and strings plus cited resolutions on 481. |
| [When should a search continue?](#test-when-to-stop-searching) | The same pool file | A stop or continue decision per input | Among 41 pack origins with all values, separate the 27 missing evidence from the 14 with complete citations. |
| [Can a reader link each decision to the right proposal?](#evaluate-a-system) | Question, requested fields and working group index | Answer rows in one JSONL file per working group | Compare complete sets on 667 questions, including 86 empty answers. |
| [Where did the decision come from?](#inspect-one-answer) | Change request `R4-2600495` | Inspect its reference row and report locator | Trace the five values and find the cited resolution in the two reader inputs. |

Keep `judgments.jsonl.gz` with the evaluator. The small files support ranking from passage identifiers and query term statistics. To rank the passage text itself or retrieve new candidates, [rebuild the indexes](#rebuild-reader-inputs).

## Rerank passages

Save [replay.py](replay.py), [pools.jsonl.gz](pools.jsonl.gz) and [judgments.jsonl.gz](judgments.jsonl.gz) in one directory using **Download raw file** on each page. Run the following commands there with Python 3.11 or later. The three files total about 1.35 MB. The script verifies each decompressed JSONL file by SHA-256 and runs offline with the standard library.

```sh
python3 -B replay.py
python3 -B replay.py --priority --k 8
python3 -B replay.py --bm25 --k 1 2 3 4 5 6 7 8
python3 -B replay.py --write-orders example.jsonl
python3 -B replay.py --orders example.jsonl --k 8 12 --details changes.jsonl
```

**Value coverage on 581 questions.** How early do the passages cover every reference value? The first command compares the saved order with a round-robin order. It groups passage keys by the part before the first colon, visits groups in order of first appearance and preserves order within each group. For source text, this alternates between working group and plenary passages. For record keys, it cycles through record types.

Each cell counts questions out of 581 with all distinct reference strings in the first *k* passages, using the entire pool if shorter. The arrow runs from the saved order to the round-robin order.

| *k* | Qwen2.5 14B · text | Qwen2.5 14B · keys | Llama 3.1 8B · text | Llama 3.1 8B · keys |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0 → 0 | 1 → 1 | 0 → 0 | 1 → 1 |
| 2 | 5 → 5 | 115 → 135 | 5 → 5 | 115 → 135 |
| 4 | 17 → 51 | 249 → 249 | 17 → 51 | 249 → 249 |
| 8 | 44 → 223 | 335 → 329 | 44 → 223 | 335 → 328 |
| 12 | 163 → 281 | 371 → 362 | 163 → 285 | 371 → 363 |
| 16 | 237 → 297 | 404 → 387 | 237 → 308 | 404 → 386 |

At depth eight, alternating sources gains complete coverage on 186 questions per reader and loses it on seven. For every gain, only plenary passages supply the missing strings (`plenary_gain`). The plenary passages in that prefix already contain every answer string on 157 gains for Qwen and 158 for Llama (`t_alone`). In record pools, `cr_loss` counts losses where the missing strings had appeared only in change requests in the original prefix. This accounts for 34 of 35 losses for Qwen and 35 of 36 for Llama.

**What else can the same pool deliver?** Run `python3 -B replay.py --priority --k 8`. This follow-up puts plenary files first for source text, or change requests first for record keys. Each group keeps its internal order. The `attainable` column uses the judgments to compute an upper bound. It counts questions for which some selection of at most *k* passages contains all reference strings. The script solves minimum set cover by choosing a missing string, trying each passage that supplies it and retaining the smallest complete solution.

| Reader and route | Saved | Round robin | Priority | Attainable at eight |
| --- | ---: | ---: | ---: | ---: |
| Qwen · text | 44 | 223 | 277 | 305 |
| Qwen · keys | 335 | 329 | 239 | 417 |
| Llama · text | 44 | 223 | 286 | 321 |
| Llama · keys | 335 | 328 | 239 | 419 |

**Figure 3(a).** Which mix of sources retrieves both the answer strings and the cited decisions? Run `python3 -B replay.py --bm25 --k 8` to reproduce the stacked bars for the nine source allocations and BM25. The `Target source splits` block reports all nine target splits of eight positions between working group (WG) and plenary files. Take the first passages from each source in their original order. Fill any shortfall from the other source, using the entire pool if shorter. The counts below use all 481 decision questions for each reader.

| WG target | Plenary target | Qwen · values | Qwen · cited | Qwen · both | Llama · values | Llama · cited | Llama · both |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 8 | 201 | 11 | 5 | 206 | 10 | 5 |
| 1 | 7 | 202 | 11 | 5 | 208 | 10 | 5 |
| 2 | 6 | 198 | 11 | 5 | 203 | 10 | 5 |
| 3 | 5 | 185 | 15 | 9 | 185 | 15 | 10 |
| 4 | 4 | 164 | 51 | 37 | 164 | 51 | 38 |
| 5 | 3 | 129 | 109 | 75 | 129 | 109 | 76 |
| 6 | 2 | 71 | 144 | 56 | 71 | 144 | 57 |
| 7 | 1 | 45 | 160 | 33 | 45 | 160 | 33 |
| 8 | 0 | 6 | 170 | 4 | 5 | 170 | 3 |

For each question, the ontology links the reference dispositions to specific resolutions in the working group report. The evaluator checks for all answer strings (`values`) and for a passage from every cited resolution (`cited`). It matches resolution identifiers in the index, independently of the text shown to the reader. The last criterion (`both`) requires both checks to pass on the same question. Each comparison holds the pool fixed. Table 3 uses answers to the original inputs.

The last two columns of the `Target source splits` block distinguish the requested mix from the passages available. For Qwen, the one-WG, seven-plenary target gives that exact mix on 160 questions (`as requested`). The five questions meeting both criteria all used additional WG passages because fewer than seven plenary passages were available (`joint as requested` is zero). Even a zero-WG target can therefore bring a cited WG record into the first eight. Across the nine targets, five WG positions give the highest joint count (75), compared with 105 for BM25.

Allowing a different allocation for each question gives joint coverage on 96 Qwen and 97 Llama questions. This is the union of the questions covered by the nine allocations.

**Figure 3(b).** How far can reranking go with the same passages? Run `python3 -B replay.py --bm25 --k 1 2 3 4 5 6 7 8`. In the third output block, read the `raw_source` rows for Qwen. Each entry below counts questions out of 481 with **both** all answer strings and a passage from every cited resolution.

| Passages allowed | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original order | 0 | 0 | 0 | 0 | 0 | 1 | 2 | 11 |
| BM25 | 0 | 0 | 12 | 30 | 49 | 72 | 89 | 105 |
| Best possible | 0 | 102 | 195 | 200 | 200 | 200 | 200 | 201 |

The first two rows score the first *k* passages in each order. The third row (`joint limit`) uses the judgments to solve exact set cover for each question. It counts pools with a qualifying subset of at most *k* passages. Four passages suffice on 200 questions, while BM25 places such a set in the first four on 30. Across all 481 questions, 201 pools meet both criteria at full depth. The remaining 280 require passages outside the archived prompt. The family counts at the end of the output give 86 pack origins and 99 clause histories among these 280. In the Llama pools, four suffice on 212 of the 213 covered at full depth and BM25 finds such a set for 33.

**Explain missed evidence.** In the `Source text at k=4` block, each question contributes to one column. Of the 170 Qwen misses that another top four could recover, 117 contain every string but miss a resolution, ten have every resolution but miss a string, and 43 miss at least one of each. For Llama, 123 of the 179 recoverable misses have every string but miss a resolution. The last two columns count questions that need a larger subset or additional candidates, respectively.

Use the `raw_source` rows at `k=8` in the first two commands to compare the archived order with interleaving and plenary priority. The `all` row uses the full pool. To check the record index, read the `hopkey` rows. For Qwen, interleaving changes the number of questions with all values from 249 to 248 and the joint count from 190 to 213.

**Rerank by the words in the question.** Run `python3 -B replay.py --bm25 --k 8`. This baseline ranks each pool separately using the passages as displayed, including the metadata shown by that route. It operates on the same candidates as Figure 3. The full-index retrieval experiment in §4.1 starts from the entire WG index.

| 481 decision questions | Source pools with every value | Source pools with both criteria | Record pools with every value | Record pools with both criteria |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5 14B | 200 | 105 | 289 | 234 |
| Llama 3.1 8B | 207 | 104 | 293 | 236 |

For Qwen, the 105 source questions meeting both criteria include 57 reachable by some source allocation and 48 missed by all nine allocations. Conversely, 39 of the 96 questions reachable by an allocation fall outside those 105. For Llama these three counts are 52, 52 and 45. The `Joint coverage, any allocation vs comparison order` lines give this comparison for any submitted ranking.

**Compare the same questions.** In the `Source text at k=8` block, both BM25 and the one-WG target retrieve every string. The columns now test whether the rankings also find every cited resolution. For Qwen, BM25 succeeds on 101 of 186 shared questions (three shared and 98 BM25 only), versus five for the target (three shared and two target only). For Llama the counts are 98 and four on 190 questions.

Each pool in `pools.jsonl.gz` has a `lexical` array aligned with its passage keys. Each entry contains the passage length in tokens followed by pairs `[term_index, frequency]` for question terms present in that passage. For both the question and the displayed passage, extract ASCII letter and digit runs (regular expression `[A-Za-z0-9]+`) and lowercase them. Index the distinct question terms from zero in order of first appearance. The arrays store counts for 56,409 passage occurrences across 2,324 inputs, keeping the original text at its source.

[BM25](https://doi.org/10.1561/1500000019) uses one contribution per distinct question term, with `k1=1.2`, `b=0.75` and the [Lucene IDF](https://lucene.apache.org/core/9_12_1/core/org/apache/lucene/search/similarities/BM25Similarity.html). Within a pool of *N* passages, a term present in *df* passages has weight `ln(1 + (N - df + 0.5)/(df + 0.5))`. Multiply by `(k1 + 1) * tf / (tf + k1 * (1 - b + b * length / mean_length))` and sum. The original order breaks ties. You can change these weights, combine the scores with source quotas or use any ranking derived from the pools alone.

**Try your own ranking.** Use `pools.jsonl.gz` as input. Each line gives a `pool` ID, `question`, working group (`wg`), requested `fields`, `model`, `route` and ordered passage `keys`. The two routes are `raw_source` (text) and `hopkey` (keys). Use `--write-orders` with a fresh filename to generate a template. Replace each `order` with a permutation of all zero-based positions in that pool. Submit one line per pool, covering 581 questions × two readers × two routes. For each of the four empty pools, submit `"order": []`. Use `--details` with a fresh path to list the questions whose value coverage changed, the direction of the change and the collections supplying the strings absent from the incomplete prefix. For example, this three-passage pool moves its final passage to the front.

```json
{"pool":"4c6f34c407ede4a8664ef1b2","order":[2,0,1]}
```

Reserve `judgments.jsonl.gz` for scoring. The opaque pool ID joins the two files. Within each pool, `hits[i]` lists the indices of normalized reference strings in passage *i*. A prefix covers the question when the union of its hit lists has size `nvalues`. The `cited` field maps each reference resolution ID to the zero-based positions of its passages. A missing passage gives an empty list. For the 100 pack lookups, the field is an empty object. The flags `exact` and `extra` record an exact answer and a strict superset of the reference rows, respectively.

**Table 3.** The second output block pairs questions with all answer strings in both complete inputs. The `decision` rows restrict this comparison to questions requesting a decision. The `cited` rows further require all cited resolution passages in both inputs.

| Reader | Subset | Questions | Exact with source text | Exact with record keys |
| --- | --- | ---: | ---: | ---: |
| Qwen2.5 14B | all | 293 | 50 | 259 |
| | decision | 217 | 37 | 185 |
| | cited | 173 | 37 | 154 |
| Llama 3.1 8B | all | 309 | 13 | 187 |
| | decision | 228 | 3 | 111 |
| | cited | 185 | 1 | 88 |

The `revision` rows select revision chains from `all`. The `single` rows select questions for which each input has at least one passage containing all the strings. For the 121 Qwen questions in this latter group, 17 answers with text and 117 with keys matched the entire reference set.

## Test when to stop searching

A search policy decides whether to request more passages. Use only `pools.jsonl.gz` to make this decision. For example, a policy might consider the balance of working group and plenary passages. To evaluate a policy, save one JSON object per input in `stops.jsonl` beside the three replay files. Use the opaque pool ID and a boolean, for example `{"pool":"7280c96f0d7dd9cd829eb42a","stop":true}`. Include each of the 2,324 pool IDs once.

Run the code below with or without that file. It opens the judgments after loading any decisions. The pack-origin row of Table 2 has 41 Qwen source-text inputs with every string. Of those, 14 contain all the cited resolutions and 27 miss at least one. In 24 of those 27 inputs every cited resolution is absent. The code prints the 27 question IDs for later inspection. With a policy file it also counts stops among the 27 and further searches among the 14. These two outcomes characterize the policy separately.

```sh
python3 -B - <<'PYTHON'
from replay import HERE, checked, read, require
pools = checked(HERE / "pools.jsonl.gz")
path = HERE / "stops.jsonl"
if path.is_file():
    policy = read(path)
    require(policy.keys() == pools.keys(), "Expected all pool IDs")
    require(all(type(row.get("stop")) is bool for row in policy.values()), "Expected boolean stops")
else:
    policy = None
labels = checked(HERE / "judgments.jsonl.gz")
covered = [
    row for key, row in labels.items()
    if pools[key]["model"] == "qwen2.5:14b"
    and pools[key]["route"] == "raw_source"
    and row["id"].split("-")[1] == "pack_origin"
    and len({v for hits in row["hits"] for v in hits}) == row["nvalues"]
]
missing = [row for row in covered if not all(row["cited"].values())]
complete = [row for row in covered if all(row["cited"].values())]
print("Values, complete, incomplete:", len(covered), len(complete), len(missing))
print("No cited resolution present:", sum(not any(row["cited"].values()) for row in missing))
if policy is not None:
    print("Stops with incomplete evidence:", sum(policy[r["pool"]]["stop"] for r in missing), "/", len(missing))
    print("Further searches with complete evidence:", sum(not policy[r["pool"]]["stop"] for r in complete), "/", len(complete))
for row in missing:
    print(row["id"])
PYTHON
```

## Inspect one answer

Open the [question and reference row for R4-2600495](../benchmark/items_final/gate/core/chain_items_admitted.jsonl#L431). Compare the [source-text answer](../responses/chain_eval/identifier_route/RAN4_raw_source_qwen2_5_14b.jsonl#L41) with the [record-key answer](../responses/chain_eval/identifier_route/RAN4_hopkey_qwen2_5_14b.jsonl#L41). Each input contained 24 passages. Both answers give the right decision, pack and clause. In the Qwen source pool, passages 1 and 12 together contain all five values. Passages 4 and 12 do too, and passage 4 is the cited resolution. These numbers count from one. Only the record-key answer places the decision at `RAN4#118` and the submission at `RAN#111`.

BM25 ranks the copy of the change request in the pack (passage 11) and the cover (12) first. Passage 4 ranks seventh. Swap the first and seventh passages to keep the cover in second place and bring in the cited resolution. To check the order, run `python3 -B replay.py --bm25 --write-orders bm25.jsonl` beside the two compressed files with a fresh output path. The order for pool `7280c96f0d7dd9cd829eb42a` begins `[10, 11, 7, 4, 5, 6, 3]` because the file uses zero-based positions.

These public links work without an account. Save [example.py](example.py) in a folder named `sigir` and run this command from its parent directory. In a clone, run this and all subsequent commands from the repository root.

```sh
python3 -B sigir/example.py --responses
```

The script downloads about 1.2 MB, checks each SHA-256 digest and prints the two answers alongside the reference row. A second example, `R4-2109156`, shows a withdrawal with an empty reference set. All checks here use saved responses and run without a model.

## Find a result

The numbering below follows the SIGIR manuscript. The [repository overview](../README.md) also covers other studies with their own numbering.

| Paper | Data and checks |
| --- | --- |
| §1–2 · Figure 1 | [Check the graph and SQLite records](../ontology/scope_mapping_checks.json) for 358,062 dispositions. The three files above and [check_prompt.py](check_prompt.py) connect the reference row to the report passage and the two reader inputs. |
| §2 · Table 1 | The [ontology](../docs/spectra.ttl), [SHACL constraints](../docs/spectra-shapes.ttl) and [answer rules](../benchmark/ANSWER_CONTRACT.md) define the records and six templates. The two pack lookup groups share a template. The main collection has 581 nonempty and 86 empty answers. The 297 extension questions form a separate set. See the [two rederivation samples](../responses/final/chain_rederivation/fresh_codex/result.json) and the [subclause check](../responses/final/clause_subclause_reading.json). |
| §3 · Retrieval and scoring | [Source-text results](../responses/final/raw_source_route/items.jsonl) and [record-key results](../responses/final/text_route_ceiling/items.jsonl) use the same question IDs. Compare `raw_wgtsg_1500` with `hopkey_1500`. The [judgment exporter](export_pools.py) checks disposition targets, codes and source locations. The last two lines of the replay count 1,538 question–resolution pairs. Of 82 revision questions, 79 cite multiple resolutions. A [SQL control](../restore/semantic_stress/DECISION_SHORTCUT.md) given the family, starting ID and reference joins matches 472 of 481 decision answers without reading a decision record. |
| §4 · Figure 2 and Table 2 | [Prompt coverage](../responses/final/identifier_route/budget_containment.json) and [answer scores](../responses/final/identifier_route/summary.json) cover both readers. For Qwen2.5 14B, 305 source-text and 440 record-key prompts contained every reference value. The corresponding exact counts were 56 and 352 across all 581 nonempty questions. The `All values and cited resolutions` block reproduces column J by family for each route. |
| Table 3 and Figure 3 | [Replay the two compressed files](#rerank-passages) for paired answers, value coverage and cited resolutions. [Rebuild the inputs](#rebuild-reader-inputs) to check the passage matches against the original text. |
| §4 · Table 4 | Compare [dense retrieval](../responses/chain_eval/summary.json) with the two [identifier searches](../responses/final/identifier_route/summary.json) on 86 empty lookups and 100 lookups with a recorded pack. The [spreadsheet comparison](../restore/crdb_empty_evidence/README.md) checks the grounds for returning an empty set. |
| §5 · Reuse | The [DCAT catalog](../metadata/dcat_void.ttl) describes 57 distributions. [Solver instructions](../benchmark/task_exposure/solver_wrapper_v1.txt), [paired test cases](../restore/paired_queries/README.md) and [retrieval replay](../restore/lexical_containment/README.md) support new systems and controlled comparisons. |

For the remaining checks, use a Git clone of this repository. The scripts read Git objects from [the fixed data snapshot](https://github.com/spectra-ontology/vldb-2027/tree/870b7a5339e454d3e91cc9c280a7807beb373d55). The first two lines fetch that commit if needed.

```sh
PIN=870b7a5339e454d3e91cc9c280a7807beb373d55
git cat-file -e "$PIN^{commit}" 2>/dev/null || git fetch --depth=1 origin "$PIN"
python3 -B sigir/example.py --repo . --responses
python3 -B sigir/verify_evidence.py --repo .
python3 -B sigir/paired_inputs.py --repo .
```

In the [evidence check](verify_evidence.py), `pre_packing_overlap` counts the questions with every reference value in both result sets (553), in source text alone (22), in record keys alone (1) or in neither (5). This comparison precedes the reader's token limit.

For §4.3, `llama_reference_selected` checks [reference-selected working group passages](../responses/chain_eval/oracle_evidence/oracle_containment.json). With the same passage IDs in the same order, the bodies supply every value on 16 of 581 questions and adding metadata raises this to 580. Llama returns one and 323 exact answers. Both exact counts hold on the 575 pairs that fit the same context window.

The `opus_bm25` check covers [interactive searches](../EXPERIMENTS.md#L17-L19). Opus returns 1,960 exact answers across 2,001 record assignments and 1,108 across 1,334 source-text assignments. Accepting plenary labels with or without the electronic meeting suffix adds 165 exact answers for source text. [Processed input through first submission](../studies/first_response_cost/README.md#results) includes cache reads and writes and averages 141,087 and 252,254 tokens per assignment, respectively.

With just the saved responses, `paired_inputs.py` checks answer sets and the effect of omitting the decision field from scoring. For the 82 revision questions, `revision_gold_plus_extra` counts answers containing the correct row alongside extra rows. Qwen returned 13 such answers with source text and one with record keys. On the 41 revision questions with all values in both Qwen inputs, the counts are ten and one. See [the additional rows for R5-205924](../responses/chain_eval/identifier_route/RAN5_raw_source_qwen2_5_14b.jsonl#L60). The [index replay](#rebuild-reader-inputs) adds the check of the actual prompts.

## Evaluate a system

1. Load [RAN1–4](../benchmark/items_final/gate/core/chain_items_admitted.jsonl) and [RAN5](../benchmark/items_final/gate/ran5/chain_items_admitted.jsonl). Select the working group index. Give the system the question and ordered fields. Keep the ID, family, evidence and gold rows with the evaluator. The ID reveals the family, including empty lookups.
2. For new runs, prepend [solver instructions v1](../benchmark/task_exposure/solver_wrapper_v1.txt) to the interface and output instructions. Record the version, digest and sent input. [Archived inputs](../benchmark/task_exposure/README.md) preserve the original wording.
3. Write one JSONL file per working group per run. Each record needs `id`, `wg`, `method`, `model`, `questionSha256` and `rows`. Hash the UTF-8 question with SHA-256 and store the hexadecimal digest. Return a list of rows in field order, `[]` for an empty set or `null` for an unreadable answer.

First score the five saved Qwen record-key files, then substitute your own files after `--responses`.

```sh
mkdir -p work
python3 -B code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/score_chain_eval.py \
  --items benchmark/items_final/gate/*/chain_items_admitted.jsonl \
  --responses responses/chain_eval/identifier_route/RAN?_hopkey_qwen2_5_14b.jsonl \
  --out work/qwen-keys.json
```

Check for 667 distinct IDs and zero missing or stale responses. The saved run gives 354 exact answers, including two correct empty sets. The scorer compares sets of rows, so order and duplicate rows have no effect.

## Rebuild reader inputs

Follow the [text index reconstruction guide](../restore/retrieval/README.md). It keeps 3GPP archives and reconstructed text on your machine. The [SQLite record databases](../sqlite/) support structured queries. The commands below use the **passage indexes** from the reconstruction guide, with `retrieval_work` set to its output directory.

```sh
WG_INDEX_DIR="$retrieval_work"
PLENARY_INDEX="$retrieval_work/plenary_restored.sqlite3"
python3 -B sigir/check_prompt.py --repo . \
  --ran4-index "$WG_INDEX_DIR/ran4_restored.sqlite3" --plenary-index "$PLENARY_INDEX"
python3 -B sigir/paired_inputs.py --repo . \
  --index-dir "$WG_INDEX_DIR" --plenary-index "$PLENARY_INDEX"
```

To access the passage text for another ranking method, split each key at the first colon. In the restored WG index, `w:RANn:id` points to `docs.id` in the indicated group and `collection:chunk_id` matches `docs.collection` and `docs.chunk_id`. In the plenary index, `t:id` points to `chunks.id`. The [reader code](../code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/run_identifier_route_reader.py) defines the exact display format.

The Figure 1 check uses RAN4 and the plenary index to verify both request digests and locate all five values in each input. [paired_inputs.py](paired_inputs.py) uses all five working group indexes (`ran1_restored.sqlite3` through `ran5_restored.sqlite3`, or `ran1.sqlite3` through `ran5.sqlite3`) and the plenary index.

To regenerate the compressed files in the same pass, run `paired_inputs.py` with `--write-trace` as shown below. The [exporter](export_pools.py) checks the trace digest for all 2,668 archived requests, then selects the 2,324 inputs with nonempty references. For decision questions it checks the target document, decision code, report hash and locator against the [dispositions](../records/phase-2/), then follows `dispositionOf` to the cited resolution. The questions, passage IDs and answers remain tied to evidence commit `870b7a5339e454d3e91cc9c280a7807beb373d55`.

```sh
RUN="$(mktemp -d)"
python3 -B sigir/paired_inputs.py --repo . \
  --index-dir "$WG_INDEX_DIR" --plenary-index "$PLENARY_INDEX" \
  --write-trace "$RUN/trace.jsonl"
python3 -B sigir/export_pools.py --repo . \
  --trace "$RUN/trace.jsonl" --out-dir "$RUN/pools"
python3 -B sigir/replay.py --data "$RUN/pools"
```

## Citation, terms and corrections

Credit Sihyeon Choi, *SPECTRA: An Ontology and Benchmark for 3GPP Traceability*, and include the [data commit](https://github.com/spectra-ontology/vldb-2027/tree/870b7a5339e454d3e91cc9c280a7807beb373d55) and the revision of the scripts you used. Use [CITATION.cff](../CITATION.cff) to cite the dataset. The [license](../LICENSE) applies CC BY 4.0 to project-authored material and structural record fields. Third-party quotations, source-derived metadata and original documents retain their source terms. The [datasheet](../datasheet.md) describes provenance and intended uses.

To report a discrepancy, [open an issue](https://github.com/spectra-ontology/vldb-2027/issues) with the commit, question ID, command and observed result. A separate correction commit keeps the original snapshot available for comparison.
