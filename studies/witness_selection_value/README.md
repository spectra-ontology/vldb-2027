# Semantic-witness selection comparison

Witness selection distinguishes **162 of 200 SQL controls** from the reference, up from **93** with the same hash rule applied before the final filters. Both selections cover the same 66 working-group and stratum pairs (cells). Each control slot identifies one cell and one SQL modification. All 132 reference answers match independently derived Python sets, and all 400 control executions completed successfully.

| Control slots | Count | Full pool (U), fixed hash | Eligible pool (E), fixed hash |
|---|---:|---:|---:|
| All | 200 | 93 | 162 |
| Explicitly targeted by the protocol | 113 | 56 | 113 |
| Other controls in the protocol | 87 | 37 | 49 |
| ↳ Detection follows from the selection rules | 38 | 28 | 38 |
| ↳ Remaining controls | 49 | 9 | 11 |

The two selections distinguish 92 controls in common. The eligible selection alone distinguishes 70 and the full pool alone distinguishes one, the release-blind membership control for RAN4 general conjunction. Both miss 37. Across tasks, the number of distinct wrong-output classes rises from 79 to 161. The full and eligible selections use 66 and 65 distinct `(WG, family, anchor)` combinations and 200 and 198 distinct anchor/control combinations, respectively. The paired count includes repeated uses. Eighteen pairs share an anchor.

Both selections preserve the original cohorts, pack membership and typed identities. Candidate document pairs share a typed section, and section pairs co-occur on a member. Of the 95 original cells, 66 have eligible candidates. The records include the 29 unavailable cells, including all 15 maximum-release cells.

## Which controls do the selection rules expose?

The [protocol](protocol.json) names 113 targets in `design.original_strata[].mutations`. A **post hoc** review of the [candidate and eligibility rules](../semantic_witnesses/build_semantic_witnesses.py#L166-L261) splits the other 87 slots into the last two rows above. The rules force detection for 38 of these slots. The full candidate pool already accounts for 20 of them.

* **Full pool, 20 slots.** For two documents with section sets A and B, their intersection C is nonempty. For an intersection query, the reverse difference B ∖ A excludes C (6 slots). For a difference query A ∖ B, returning either input includes C (12 slots). The release-sensitive difference variant also tests intersection and union, both of which include C (2 slots).
* **Final filters, 18 more slots.** Eligible pairs also have nonempty A ∖ B and B ∖ A. In the release-sensitive strata this exposes either input or the union in place of the intersection (3 slots), and the reverse difference in place of A ∖ B (1 slot). The same intersection argument holds for the sets of member documents linked to two sections (9 slots). In `maximum_ties`, two distinct positive footprint sizes ensure that selecting all positive counts includes smaller counts as well as maxima (5 slots).

**The remaining 49 slots** span 44 cells. For 44 slots at least one eligible anchor gives the same answer for the modified and reference queries. For the five `meeting_duplicates` slots testing `omit_group_by`, every eligible meeting in the snapshot exposes the mistake. This depends on the observed meetings. A meeting with two records of the same code for one document satisfies the duplicate rule, yet both queries return that code with a distinct-document count of one.

With the fixed hash, these 49 slots account for three gains and one loss. With uniform selection within each cell, their expected detection rate is **22.50% for U and 21.49% for E**. Each rate averages the [fraction of anchors that distinguish each control](full_candidate_sensitivity/run/per_control_probabilities.csv) with equal weight per slot. The main gain comes from selecting anchors for specific faults.

From the release root, [check the split](check_selection_effects.py) using Python 3.10 or later. The default check compares the frozen protocol, complete SQL outputs and exact probability counts. Add `--slots` to see every classification and both fractions, or `--census` to match every archived candidate with its eligibility and detection vector and recompute the counts.

```sh
python3 -I -B studies/witness_selection_value/check_selection_effects.py
```

## Frozen measurements and replay

The [protocol](protocol.json), [registration receipt](protocol_freeze.json), [complete selections](measurement/selection.json), [SQL and full output sets](measurement/execution.json), [summary](measurement/summary.json) and [analysis](analysis.json) preserve the design and results. Five `measurement/candidate_universe_*.jsonl.gz` files contain every original pre-predicate candidate call: 2,269,290 candidate/cell memberships across all 95 cells. The [selection receipt](measurement/selection_freeze.json) freezes all five universes and both complete anchor selections before reference or control execution. [Final hashes](measurement/freeze.json) bind the measured outputs. Original predicate fields retain the original enumerator's short-circuit semantics; actual control behaviour is recorded in `execution.json`.

The first preparation attempt encountered a meeting identifier with a missing descriptive metadata row. [Version 1](failed_preparation_v1/) preserves its code, protocol, registration and pre-measurement failure receipt. Its [archive references](failed_preparation_v1/candidate_archive_references.json) record the original compressed hashes and verified byte-equivalence to the five current archives, sharing their identical uncompressed contents in the public package. Complete version-1 archive bytes remain preserved in the internal registration record. Version 2 retains that exact cohort and supplies a question-label fallback in a local rendering view. Candidate identities, hash rankings, gold, database bytes and SQL templates are preserved. The amendment was registered with zero reference or control executions.

The [independent checker](independent/check.py) imports neither the measurement builder nor its gold functions. It reconstructs all candidate multisets and hash minima from raw relations, checks paired SQL structures, derives reference and control semantics independently, and replays all 132 references and 400 controls. Its [receipt](independent/receipt.json) records **2,530 passing checks and zero failures**, including execution with RAN1 read from its released plain-file path. Each arm has 174 controls with independently derived complete Python rowsets and 26 ungrouped aggregation controls checked against their relationally admissible code/count values and exact stored SQLite outputs. The recorded engine condition is Python 3.10.12 with SQLite 3.37.2. The study obtains zero fresh model responses.

Output-based discrimination follows established semantic evaluation work. [Zhong, Yu and Klein (EMNLP 2020)](https://aclanthology.org/2020.emnlp-main.29/) select small suites of generated databases to distinguish altered SQL queries. This study holds the actual released databases and existing controls fixed and measures anchor selection; the [primary-source comparison](prior_work_review.json) records that relationship and the reading scope.

Run the measurement from the release root with the Python standard library and SQLite 3.37.2. The script reads the existing `sqlite/` exports, expands compressed partitions temporarily, checks input hashes, opens immutable read-only connections and writes only the new output directory. The [release guide](../../README.md) describes the database exports and restoration paths.

```sh
free -h
python3 -c "import sqlite3; print(sqlite3.sqlite_version)"
python3 -B studies/witness_selection_value/measure.py \
  --release . --output work/witness_selection_measurement
```

Use a new output directory. The default protocol is beside `measure.py`; the original builder and its pinned inputs are read from `studies/semantic_witnesses` beneath `--release`. The packaged script and registered protocol retain their measured bytes and digests. Explicit path arguments select the public layout. Fresh replay receipts record their own timings, compression metadata and file hashes; selected anchors, SQL and complete normalized rowsets are the reproducibility targets.

For the independent check, first prepare the execution databases with the existing [semantic-witness guide](../semantic_witnesses/README.md). RAN1 is read directly from the release, while the four compressed partitions are restored into the work directory:

```sh
free -h
python3 -B studies/semantic_witnesses/independent_witness_validation.py \
  --study studies/semantic_witnesses --release . \
  --database-directory work/semantic_databases \
  --output work/semantic_independent.json
python3 -B studies/witness_selection_value/independent/check.py \
  --experiment studies/witness_selection_value --release . \
  --database-directory work/semantic_databases \
  --out work/witness_selection_independent.json
```

The independent checker writes the specified new receipt and checks the existing frozen study. The [portable replay receipt](portable_replay.json) records the executed public measurement command and its agreement with the frozen selections and outputs.

## Exact full-candidate policy census

The [full-candidate census](full_candidate_sensitivity/README.md) evaluates all 2,269,290 frozen candidate/cell memberships and preserves both original anchor arms. For the same 200 known controls across 66 available cells, uniform witness-eligible anchors have 80.77% expected discrimination, compared with 48.76% for uniform anchors from each pre-predicate universe. Equal-cell weighting gives 80.82% and 49.19%. The original deterministic 162/200 versus 93/200 comparison remains separately recorded.

The [87 controls outside the explicit targets](#which-controls-do-the-selection-rules-expose) include the 38 implied slots. Together their expected rate increases from 43.50% to 55.78%. Equal-cell means over the 49 cells containing these controls increase from 40.13% to 47.33%. Their exact cell contrasts include 16 positive, 17 zero and 16 negative means. The complete finite-policy distributions preserve overlapping supports, so the result concerns average discrimination under the stated policies rather than every-anchor dominance. All 29 unavailable cells remain `NA` for eligible selection.

Follow the [external temporary-copy command](full_candidate_sensitivity/README.md#cold-replay-from-an-external-temporary-copy) with SQLite 3.37.2. The runner reads the 15 pinned release inputs and the included enumerator and writes only a fresh child of the external copied bundle. The shipped `run/` preserves all candidate annotations, exact fractions/PMFs and complete SQL audit.
