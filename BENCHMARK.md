# Benchmark families and requested fields

The released questions exercise documentary operations over contributions, dispositions, meetings, packs and clauses. This inventory is computed from the admitted item records, with each source file bound by SHA-256 in [the machine-readable inventory](sources/workload_inventory.json).

| Workload | Family | Items | Empty gold | Record hops | Requested fields | WG item counts |
|---|---|---:|---:|---|---|---|
| Main | `clause_history` | 100 | 0 | 4 | `document`, `disposition`, `wg_meeting`, `cr_pack` | RAN1: 20, RAN2: 20, RAN3: 20, RAN4: 20, RAN5: 20 |
| Main | `disposition_pack` | 99 | 0 | 3 | `disposition`, `wg_meeting`, `cr_pack`, `tsg_meeting` | RAN1: 20, RAN2: 20, RAN3: 20, RAN4: 20, RAN5: 19 |
| Main | `full_chain` | 100 | 0 | 4 | `disposition`, `wg_meeting`, `cr_pack`, `tsg_meeting`, `clause` | RAN1: 20, RAN2: 20, RAN3: 20, RAN4: 20, RAN5: 20 |
| Main | `pack_lookup` | 100 | 0 | 1 | `cr_pack`, `tsg_meeting` | RAN1: 20, RAN2: 20, RAN3: 20, RAN4: 20, RAN5: 20 |
| Main | `pack_lookup_empty` | 86 | 86 | 1 | `cr_pack`, `tsg_meeting` | RAN1: 7, RAN2: 20, RAN3: 20, RAN4: 19, RAN5: 20 |
| Main | `pack_origin` | 100 | 0 | 3 | `document`, `disposition`, `wg_meeting` | RAN1: 20, RAN2: 20, RAN3: 20, RAN4: 20, RAN5: 20 |
| Main | `revision_chain` | 82 | 0 | 4 | `final_document`, `disposition`, `cr_pack` | RAN1: 3, RAN2: 20, RAN3: 20, RAN4: 20, RAN5: 19 |
| Order-sensitive extension | `clause_neighbours` | 100 | 0 | 5 | `clause`, `document`, `disposition`, `wg_meeting`, `cr_pack` | RAN1: 20, RAN2: 20, RAN3: 20, RAN4: 20, RAN5: 20 |
| Order-sensitive extension | `first_change` | 98 | 0 | 5 | `document`, `specification`, `clause` | RAN1: 20, RAN2: 20, RAN3: 19, RAN4: 19, RAN5: 20 |
| Order-sensitive extension | `previous_pack` | 99 | 0 | 5 | `specification`, `clause`, `cr_pack`, `tsg_meeting` | RAN1: 20, RAN2: 20, RAN3: 19, RAN4: 20, RAN5: 20 |

Record hops describe each family's construction contract. A solver may answer the released projection with a different number of joins. The item records retain their anchor, evidence and complete gold row set; the independent gate derives answers from the released relations.

Seven main family labels include an empty-gold variant of pack lookup. The three extension families add clause-set comparison and meeting-order conditions. Main and extension results retain their separate analysis scopes.

The [family answer contract](benchmark/ANSWER_CONTRACT.md) defines each family's record universe, identity, eligibility, clause and ordering rules. Its executable checker compares all 964 main/extension gold sets in both record directions and exercises meaning-changing boundary cases. The [historical task-exposure audit](benchmark/task_exposure/README.md) records the actual instructions supplied to the original solvers.

## Reading an empty answer

For a pack lookup, return an empty set when the snapshot contains at least one verified whole-document decision, all such decisions are non-approving, and neither the pack records nor the secretariat list names a pack for this document or another document with the same specification and CR number. The 86 empty answers use this rule. The separate three-way task also allows an explicit insufficient-evidence answer. Its [matched pairs](abstention/diagnostics/README.md) show how two documents from the same working group and year can require different answers. Historical packets retain their original wording.

## Main-workload structure and answer contract

The 667 main items use 667 distinct working-group/anchor pairs. Of the 581 answerable items, 411 return one row. Row count measures output size; the inventory separately records the actual directed revision path when `--check-snapshot-contract` is selected.

An empty answer refers to the exact TDoc and specification/CR identity in the fixed released snapshot and its meeting coverage. The gate checks pack membership and the corresponding list fields for that identity. The source disposition codes of the 86 empty items are `not_agreed`: 1, `not_pursued`: 25, `not_treated`: 18, `withdrawn`: 42. Later revisions retain their own document and CR identities.

The database check confirms all 86 empty snapshot contracts. The 82 revision questions have shortest paths to their returned documents at these depths: 1: 62 items, 2: 18 items, 9: 1 items, 12: 1 items. All 82 return one row. The inventory also records the different-identity successor of R1-167179, including its separate specification, CR number and pack field.

Recompute this inventory from the checkout:

```sh
free -h
python3 restore/describe_workload.py --release . --out work/workload_inventory.json --markdown work/BENCHMARK.md --check-snapshot-contract
```

[The builder](code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/build_chain_items.py) defines the family contracts; [reproduction instructions](REPRODUCING.md) connect fixed-anchor construction, independent admission and scoring. Preserve item identity, requested fields and gold row sets when adding a comparison.

## Order extension selection

The [analysis plan](responses/final/next_cycle/analysis_plan_headroom.json) specified three families and their sampling rules before question generation. We count candidates by working group, family and anchor. A change request anchors `clause_neighbours`. Each of the 4,345 packs counts once in `first_change` and once in `previous_pack`.

The [builder](code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/build_chain_items.py) derived the answer from links on the change requests and again from links on the packs and clauses. Eligibility required identical sets of 1–61 rows. Both directions agreed for all 58,756 candidates. The upper bound matches the largest answer in the main workload. It applies before sampling, so every selected answer retains all its rows.

| Family | Candidates | Empty | Over 61 rows | Eligible | Drawn | Admitted |
|---|---:|---:|---:|---:|---:|---:|
| `clause_neighbours` | 50,066 | 26,345 | 3,436 | 20,285 | 100 | 100 |
| `first_change` | 4,345 | 1,618 | 99 | 2,628 | 100 | 98 |
| `previous_pack` | 4,345 | 1,352 | 213 | 2,780 | 100 | 99 |
| **Total** | **58,756** | **29,315** | **3,748** | **25,693** | **300** | **297** |

We drew 20 eligible anchors without replacement per family and working group. Each of the 15 draws used a random stream keyed by seed `20261111`, working group and family. The gate excluded three questions where pack membership differed between the secretariat list and the pack records. Two were `first_change` questions in RAN3 and RAN4, and one was a `previous_pack` question in RAN3.

Run the [selection check](restore/check_order_selection.py) from the repository root to reproduce the table from the [RAN1–4](benchmark/headroom/items/core/chain_items_summary.json) and [RAN5](benchmark/headroom/items/ran5/chain_items_summary.json) screening counts. It checks the sampled items against both gate reports ([RAN1–4](benchmark/headroom/gate/core/chain_items_gate.json), [RAN5](benchmark/headroom/gate/ran5/chain_items_gate.json)) and the admitted files.

```sh
python3 restore/check_order_selection.py
```

## Public-schema comparison

[Table 4’s comparison](sources/schema_comparison_review.json) covers 16 public resources and SPECTRA across all 667 main questions. The [evidence index](docs/schema_evidence.json) links each resource to its citation and the inspected source. The calculation preserves the original 15-resource report, applies the three KG reassessments and adds 3GPP-EvoCorp. Its `affects` edges establish CR-to-clause links (E6). E1–E5 and the resulting item count remain undetermined (`null`).

The benchmark uses the reported disposition (E1), the meeting that recorded it (E2) and directed revision links (E3). The [secretariat-list comparison](code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/measure_substitution_ablation.py) tests list status, presentation meeting and the earlier document’s `revisedTo` field as substitutes. The schema inventory’s E2 label describes the presentation meeting used as a proxy.

The [CRDB Excel lookup](responses/final/crdb_baseline/crdb_lookup_run.json) uses `WG-level status` for E1 and `Meeting WG-level` for E2. For E3 it selects higher `Revision` numbers within the same specification and CR number. The [schema assessment](responses/final/public_schema_expressibility_with_cr_db.json) counts 385 questions that the export supports without revision links and 82 more with this revision proxy, for a total of 467.

The command checks that each cited resource has one assessment. For each family, a missing required slot rules out schema support. If the remaining required slots include an unresolved field, support for that family stays undetermined. A positive count measures what the schema can express, independently of how many records populate those slots.

```sh
free -h
python3 restore/describe_schema_comparison.py --release . --out work/schema_comparison.json
```

## Data that expose operator mistakes

The [witness design](studies/semantic_witnesses/README.md) fixes 19 data properties across five WGs and retains every candidate and predicate outcome. In the 66 available property/WG cells, the [paired anchor comparison](studies/witness_selection_value/README.md) holds query templates, the hash rule and 200 error controls fixed. With the same hash rule, detection rises from 93/200 in the full pool to 162/200 after filtering. Both pools retain query-validity and shared-identity preconditions. The protocol explicitly targets 113 controls (56 to 113 detections). A [post hoc check](studies/witness_selection_value/README.md#which-controls-do-the-selection-rules-expose) identifies another 38 exposed by construction (28 to 38). On the remaining 49, detection rises from 9 to 11 with the fixed hash and expected detection falls from 22.50% to 21.49% with uniform draws within cells. Full candidate universes, selected queries and raw row sets support independent replay. This measures sensitivity to the specified operator mistakes on released records, separately from model accuracy.

## Using a documentary subquery in a real question

The [engineer-question analysis](studies/practitioner_questions/README.md) gives de-identified summaries and model classifications of 33 existing question units, separately from the generated benchmark. A power-class wording question illustrates a supported clause-history subquery: the released SQL retrieves 28 source-bound documentary rows for TS 38.101-1 clause 6.2.1 in Rel-17. Those rows identify candidate CRs and their recorded dispositions, meetings and packs for subsequent inspection of the technical text and discussion. The example preserves its curated derivation and source context.

## The 50 questions in the stored-value comparison

For [Table 10](studies/query_writer_effort/README.md), the selection takes one question by anchor hash from each family in each working group. The seven main families contribute 35 questions and the three order-extension families contribute 15. Each question has the same requested fields and reference rows under both inputs. One input adds the stored categorical values.

An [earlier interface check](studies/matched_domains/README.md) gave the value list to two SQL sessions and two Cypher sessions on these same questions. Each first submission answered all 50 correctly. The archive includes the submitted queries and all returned rows.
