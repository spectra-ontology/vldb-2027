# SPECTRA: An Ontology and Benchmark for 3GPP Traceability

SPECTRA links contributions from five 3GPP Radio Access Network working groups to recorded decisions, plenary change-request packs and specification clauses. The [ontology](docs/spectra.ttl) defines those links. Readers can locate the source passage for each recorded decision using the report path, file hash and passage locator.

The [TraceChain benchmark](BENCHMARK.md) supplies reference answer sets for 667 questions and 297 more that test clause relationships and meeting order. The [JSON-LD records](records/) and [SQLite databases](sqlite/) let researchers compare interfaces on the same changes. The release also provides the [graph views for 654 competency queries](restore/competency_queries/README.md) and the [SHACL shapes](docs/spectra-shapes.ttl) used to check the records.

## Retrieval and reader inputs

The **[SIGIR Resources guide](sigir/README.md)** connects each figure and table in the resource paper to its evidence. Start with [three small files](sigir/README.md#rerank-passages) to rerank the passages in 2,324 archived inputs, track answer strings and cited resolutions at different depths and compare answer scores on matched questions. The example runs offline with Python's standard library.

## Database experiments and accompanying studies

The table and figure numbers below refer to the database study. For the retrieval study, use the [resource guide](sigir/README.md#find-a-result).

Use Python 3.11 or later. Clone the reproducibility package from the SPECTRA organization on GitHub.

```sh
git clone https://github.com/spectra-ontology/vldb-2027.git
cd vldb-2027
```

To reproduce the exact snapshot cited in the paper, run `git checkout --detach <commit-id>` using the commit ID from its artifact link.

**Table 10.** On the same 50 questions, supplying the stored categorical values increased the [ten-run total](studies/query_writer_effort/claude_effort/matched_table.json) in all 48 combinations of eight writers, three effort levels and two languages. With the schema alone, 25 of 480 sessions answered all 40 decision questions correctly. With lists, 338 did. [Restricting the comparison to 446 session pairs](studies/query_writer_effort/input_diagnostics/session_pairs.md) preserved gains in all 48 settings for the decision questions and in 47 for the full set of 50.

The [breakdown by outcome](studies/query_writer_effort/input_diagnostics/README.md) traces 14,649 of the 14,657 net gains among completed pairs to transitions between wrong empty results and exact answers. The commands below check the [original A–J submissions](studies/query_writer_effort/README.md#which-runs-enter-table-10) and the 48,000 archived scores.

```sh
python3 -B studies/query_writer_effort/claude_effort/table10.py --check
python3 -B studies/query_writer_effort/input_diagnostics/session_pairs.py --check
```

**Figures 2 and 3.** [Figure 2](studies/evidence_access_figure/README.md) compares field coverage and the number of chunks returned. [Figure 3(a,b)](studies/first_response_cost/README.md#figure-3ab) pairs accuracy with input volume for five archived Opus methods. [Figure 3(c)](studies/repeated_query_writers/README.md) shows ten-run means and ranges for eight query writers in a separate study. Each guide provides a plotting command that uses the saved results.

**Stored-response replay.** The following commands check the package hashes, replay 60 historical score entries and reproduce 37 search and query-writing conditions.

```sh
python3 -m venv .venv
. .venv/bin/activate
.venv/bin/python -m pip install -r requirements-replay.txt
.venv/bin/python restore/reproduce.py --out work/replay
```

After dependency installation, the replay runs offline and writes `work/replay/report.json`. In `work/replay/current_tables_report.json`, `matches_expected_output: true` confirms that the scores and bootstrap summaries match the archived reference.

[Reproducing the paper](REPRODUCING.md) maps results to commands and expected outputs. [Experimental interfaces and inputs](EXPERIMENTS.md) describes what each solver received. The [datasheet](datasheet.md) documents the source population, question construction and distribution terms.

## Studies and results

| Study | Reuse | Recorded result |
|---|---|---|
| [First-submission accounting](studies/first_response_cost/README.md) | Anonymous completion/usage ledger bound to original answers and initial query execution | Recomputes all 220 headline batches, separating later repair activity; record-query processed inputs are 2.25% (SQL) and 1.89% (Cypher) of raw search per batch item. |
| [Document identity](restore/IDENTITY.md) | Match identity receipts to source passages across five WGs | Both reference directions preserve all 964 answers when the 40 dispositions linked by case-insensitive meeting names are withheld. |
| [Disposition readings](studies/disposition_reading/README.md) and [finite identity inspection](studies/disposition_reading/finite_identity/README.md) | Frozen samples, both readers, source-packet reconstruction and accurately attributed follow-ups | Reproduces 997 supported/3 jointly contradicted records among 1,000; separately inspects all 233 identity-dependent disposition cases used by 99 main items. |
| [Operator pilot](studies/operator_pilot/README.md) | Six analytical operations across five WGs | One schema-and-domain first submission answers 30/30 authored items. |
| [Repeated query writers](studies/repeated_query_writers/README.md) | Eight models writing SQL and Cypher on fixed questions | Ten full-workload repetitions per model and language, plus the matched 50-question domain study. |
| [Query writers across effort settings](studies/query_writer_effort/README.md) | Compare low, medium and high effort on 667 questions and categorical-value guidance on 50 matched questions | The [Claude effort study](studies/query_writer_effort/claude_effort/README.md) reports exact answers and session times at each effort, with a sensitivity analysis for revised submissions. |
| [Codex high and xhigh effort](studies/query_writer_effort/codex_xhigh/README.md) | Four Codex writers on the 667-question and matched 50-question workloads | Eight high-to-xhigh comparisons with all ten repetition scores and median batch times. |
| [Scope-value replay](studies/scope_intervention/README.md) | A one-literal intervention on fixed saved queries | All 298 preclassified scope failures recover their gold sets. |
| [SQLite release replay](studies/sqlite_timeout_followup/README.md) | The same 6,670 stored Opus SQL submissions on two SQLite builds | Reconstruct Table 11 from saved outcomes or [repeat the first pass](studies/sqlite_timeout_followup/README.md#repeat-the-full-first-pass) with a local SQLite build. |
| [Semantic witnesses](studies/semantic_witnesses/README.md) and [anchor comparison](studies/witness_selection_value/README.md) | Data that distinguish grouping, set, tie and composition errors | Selection detects 162/200 controls versus 93/200 with the full pool. The 113 explicit targets and 38 more controls guaranteed by the rules account for 67 of the 69 net gains. |
| [Semantic coverage census](studies/semantic_witnesses/coverage_census/README.md) | Raw candidate properties, joint witness predicates and their construction trace | Recounts 2,269,290 candidate memberships across 95 property/working-group cells and accounts for the 66 supported and 29 unavailable cells. |
| [Full-candidate sensitivity](studies/witness_selection_value/full_candidate_sensitivity/README.md) | Exact uniform-anchor policies over all 2,269,290 frozen candidate/cell memberships | With uniform draws in both pools, filtering raises expected detection from 48.76% to 80.77% across all 200 controls. For the [remaining 49](studies/witness_selection_value/README.md#which-controls-do-the-selection-rules-expose), the rates are 22.50% and 21.49%. |
| [Four-configuration native query study](studies/codex_model_comparison/README.md) | Fixed 50-question cohort; native schemas with and without categorical domains, SQL/Cypher and A/B first submissions | All 32 configured sessions, 1,500 native executions and 100 unanswered slots; complete outcomes, input/first-write deviations and paired eligibility retained. |
| [Matched domains](studies/matched_domains/README.md) | SQL/Cypher first submissions on the same 50 fixed representatives | Two sessions per language each return 50/50; the archived configuration retains unknown provider-model identity. |
| [Engineer questions](studies/practitioner_questions/README.md) and [five-unit decomposition](studies/practitioner_questions/decomposition/README.md) | 33 de-identified units with original classifications and two documented trace-context illustrations | U004 supplies 28 clause-history rows; U003 supplies a source-verified CR/disposition/pack/clause context. Technical interpretation retains its own evidence requirements. |

The [schema evidence index](docs/schema_evidence.json) records the inspected versions, source sections and hashes behind the manuscript's dedicated process-slot comparison.

For the [full-candidate policy census](studies/witness_selection_value/full_candidate_sensitivity/README.md#cold-replay-from-an-external-temporary-copy), use SQLite 3.37.2 and copy the study to an external temporary directory before running it. The linked guide gives the complete byte-pinned command; its output must be a fresh child of that copy, outside the release.

## Contents

| Path | Content |
|---|---|
| `records/` | 48 JSON-LD files, partitioned by phase and WG; eight large files use gzip. RAN5 pack/clause records are in `records/RAN5_graph_export/RAN5/`. |
| `sqlite/` | Five query databases, each with 11 tables; four use gzip. `SHA256SUMS.txt` covers the database bytes before and after compression. |
| `ontology/` | The construction vocabulary and SHACL snapshots (7.3.0), with the [disposition-scope mapping](ontology/scope_mapping.md) used by the graph, SQL and gold records. [Two Cypher examples](ontology/scope_mapping.md#cypher-filters-on-report-entries) show how report entry type affects the rows returned. |
| `docs/` | The public vocabulary 1.2.0 and its 44 SHACL node shapes. The [validation checks](restore/BINDING_CONSTRAINTS.md) cover 20 controls and all 99,564 records coded `agreed`. The [scope check](ontology/agreement_scope.md) separates code from coverage of the document. The [build record](docs/ontology_build.json) connects the public files to the construction snapshots. The two shape graphs have the same 909 triples outside the ontology header, up to blank-node names. |
| `metadata/` | [DCAT and VoID descriptions](metadata/dcat_void.ttl) and [archived body-graph descriptions](metadata/archived_body_graphs.ttl) of the package and its 57 RDF/SQLite distributions, with paths, formats, sizes and rights scopes; annotation normalization code. |
| `benchmark/` | 670 drawn main items, their 667 admitted items and gate reports; fixed anchors; 300 drawn order-extension items and 297 admitted items; [family answer contract](benchmark/ANSWER_CONTRACT.md), [archived prompts and new-run wrapper](benchmark/task_exposure/README.md). |
| `abstention/` | 160 three-way questions, packets and recorded results, plus [40 matched pairs](abstention/diagnostics/README.md) that hold working group and document year fixed. A second comparison matches 27 of those anchors by decision meeting and serial proximity. |
| `responses/` | 3,052 stored response, query, score and analysis files. |
| `diagnosis/` | Per-item diagnoses for the main and five-hop conditions, with source-locator follow-up evidence. |
| `code/` | Measurement scripts and their repository dependencies, plus analysis scripts and results. `code_manifest.json` lists each shipped source and hash. |
| `receipts/` | Ten target-identity review receipts. |
| `sources/competency_queries/` | [Executable CQ contract and graph views](restore/competency_queries/README.md): 25 original definition sets, 654 queries/assertions, five restorable input graphs and original/fresh execution receipts. |
| `sources/manifest.jsonl` | URLs and hashes for 280 cited reports and their conversions. |
| `sources/disposition_bindings.jsonl.gz` | 358,062 text-free quote-hash receipts, decision spans and source-field locators. |
| `restore/source_links/` | Official archive/member manifests, native and reconstructed CR-form checkers, and receipts for the 604 distinct CR–clause pairs in the main benchmark. |
| [Clause editions](diagnosis/section_editions/README.md) | Resolving affected-clause labels and comparing the stored Section and document target releases across five working groups. |
| `restore/retrieval/` | Text-free frontiers, official source recipes and constructors for all five WG search indexes and the plenary index, with source-version and execution receipts. |
| `restore/lexical_containment/`, `restore/dense_retrieval/` | Portable deterministic-route replay and reconstruction of the recorded dense-reader requests. |
| `restore/census/`, `restore/census_native/` | Complete source inventories, metadata, original corpus auditors and an executed native-field preservation fallback. |
| `restore/census_reconstructed/` | Executed selected reconstruction checks, complete original audit comparisons, text-free expected digests and public-reference projection verification. |
| `studies/operator_pilot/`, `studies/scope_intervention/`, `studies/semantic_witnesses/` | Analytical operations, fixed-cohort scope intervention and complete semantic witness pools, with frozen inputs, complete outputs and portable replay. |
| `studies/review_dependence/` | Public record-to-gold dependence trace and complete subset-score replay. |
| `studies/witness_selection_value/` | Paired witness/hash anchor selection, full candidate universes, complete SQL outputs and independent replay; `full_candidate_sensitivity/` adds exact uniform-policy means, distributions and full-rowset SQL validation. |
| `studies/matched_domains/`, `studies/practitioner_questions/` | Fixed-sample matched-value first submissions and de-identified real-question context, with separate protocols, data and portable verification. |
| `studies/interface_condition/`, `studies/correspondence_context/` | Archived input-condition audit and identity-free contextual correspondence analysis, each with its own stated scope. |
| `restore/` | Source retrieval, passage rehydration, SHACL validation, clean benchmark rebuild/gate and stored-response rescoring. |
| `records_redactions.jsonl`, `results_redactions.jsonl`, `code_redactions.jsonl` | Changed-file provenance and original/released hashes. |
| `SHA256SUMS` | Package file hashes, excluding this hash list itself. |

## Preparation

Run the source-restoration and benchmark-construction commands below from the package root with Python 3.11 or later, with `. .venv/bin/activate` in each shell. `requirements-replay.txt` pins the tested table-replay dependency; `requirements-sources.txt` adds the tested source and shape-validation dependencies. The builder, gate and scorer use the Python standard library. Source restoration uses LibreOffice 7.3.7.2 for the reports marked for conversion; conversion hashes bind the tested output bytes. Additional historical analysis scripts have the dependencies listed in `code_report.md`.

The follow-up SQL studies use their own recorded engine conditions. For a study that requires SQLite 3.37.2, select an interpreter linked to that release independently of the replay virtual environment; `python3` follows the active environment. The reference Linux interpreter is `/usr/bin/python3` with Python 3.10.12 and SQLite 3.37.2. Check the selected interpreter with `/path/to/python -c "import sys, sqlite3; print(sys.version.split()[0], sqlite3.sqlite_version)"`, then use that same executable for the study commands. The linked study guides identify their exact requirements.

```sh
sha256sum -c SHA256SUMS
mkdir -p work code/.git
```

The empty `code/.git` marker gives copied repository modules a root for their existing path discovery. It contains no repository history. To use all five SQLite databases, decompress the four compressed partitions and verify their bytes:

```sh
gzip -dk sqlite/RAN2.sqlite.gz sqlite/RAN3.sqlite.gz sqlite/RAN4.sqlite.gz sqlite/RAN5.sqlite.gz
(cd sqlite && sha256sum -c SHA256SUMS.txt)
```

## Restore sources and evidence

```sh
python3 -m pip install -r requirements-sources.txt
python3 restore/restore_sources.py --manifest sources/manifest.jsonl \
  --dest work/sources --work work/downloads --report work/source_restore.json

python3 restore/restore_bindings.py --release . --source-root work/sources \
  --limit 20 --out work/dispositions_100.jsonld --report work/bindings_100.json

python3 restore/validate_bindings.py --release . --records work/dispositions_100.jsonld \
  --report work/shacl_100.json
```

`--limit 20` checks the first 20 dispositions per WG. Removing it selects every disposition in the selected WGs; `--wg RAN1` selects a partition. Passage rehydration checks the source file SHA-256, restores accepted body blocks or the precise annex row with its governing text, and compares the recovered quote's exact SHA-256 and character count with its producer receipt before emitting it. The report separately counts agreement of the direct target-predicate reread. Target-identity reviews remain separate evidence.

The local preparation check rehydrated 100/100 passages, agreed with 100/100 direct rule readings, and conformed to all 44 released node shapes for this sample. The validator normalizes RDF 1.1 simple strings and explicit `xsd:string` literals to the same representation while retaining every shape constraint. This is a sample validation; the previously measured corpus-wide locator audit remains in `responses/final/next_cycle/analysis/locator_recompute.json`.

The [source-locator follow-up](diagnosis/source_locator/README.md) additionally rehydrates the complete 368-record saved `source_verified` exception class from 79 reports, checks its exact source/quote hashes and validates the restored records with the released shapes. It explains the original rich-rendering mismatches through accepted-prose rendering, with the original locator-census outputs preserved. Its 11-disposition intersection with seven main items has separate target/code/scope receipts.

## Check CR form links

The [CR source check](restore/source_links/README.md) connects the main benchmark's 604 distinct CR–clause pairs to pinned official archive members. It runs with the Python standard library and the released independent reader:

```sh
python3 restore/source_links/check_source_links.py --release . \
  --manifest restore/source_links/benchmark_clause_manifest.json \
  --work work/cr_sources --report work/cr_source_check.json
```

The original official-download execution fetched 251 archives and confirmed 549 pairs. A [reconstruction follow-up](restore/source_links/README.md#reconstruct-the-53-source-format-and-url-exceptions) restores the remaining 53 source-format/URL cases from 29 pinned official archives and confirms their complete scientific-reader fields against the historical forms and current gold. Together the checks confirm 602 of the 604 pairs. The two remaining forms enumerate tables within the named clauses and retain the reader's `table_or_figure_in_clause` classification. The original manifests and measurements are preserved.

The reconstruction command uses LibreOffice and a Python interpreter with PyUNO (commonly the operating system's `/usr/bin/python3`):

```sh
python3 restore/source_links/check_reconstructed_sources.py --release . \
  --manifest restore/source_links/reconstructed_source_manifest.json \
  --conversion-python /usr/bin/python3 --workers 2 \
  --work work/cr_reconstructed --report work/cr_reconstructed.json
```

Repeat either checker with `--offline` to verify cached bytes. The linked guide explains conversion provenance, reader equivalence and the separate whole-corpus audit paths.

## Reconstruct retrieval and audit inputs

[Retrieval restoration](restore/retrieval/README.md) supplies the five WG and plenary frontiers, official source recipes, native parsing commands and FTS construction. [Lexical containment](restore/lexical_containment/README.md) reproduces twelve deterministic routes for all 667 admitted questions. [Dense-reader input replay](restore/dense_retrieval/README.md) reconstructs the 1,334 recorded local-reader requests and documents its separate fresh-query pilot. [The census adapter](restore/census/README.md) provides the original pack and clause auditors with pinned metadata and complete source inventories. Each workflow records its actual source, parsing and execution coverage.

## When does an exact answer test the intended condition?

The [CRDB comparison](restore/crdb_empty_evidence/README.md) shows why the source of a decision matters. All 86 empty pack lookups agree with the Excel result. For 17 of them, the matched spreadsheet row lacks a qualifying status and the working group report supplies it.

The [report overlap analysis](studies/report_overlap/README.md) follows the decision evidence beyond the 50 matched questions. In the separate Table 9 Codex run, 293 questions drew their decisions from 115 other working group reports. With language-specific value domains, Codex answered 293 exactly in SQL and 291 in Cypher, up from zero in both languages.

In the [archived Opus study](restore/opus_sql_diagnostics/README.md), a shared scope value accounts for 298 errors in 15 groups of queries. In [two selected RAN4 sessions](studies/ran4_scope/README.md), adding the stored value to the SQL lists recovered the same 100 answers for Terra and Astra.

On the [five pairs of pack lookups](studies/query_writer_effort/input_diagnostics/README.md#paired-pack-lookups), the query for an existing pack sometimes returns an empty set even when the same pattern correctly answers the empty lookup.

## Test stored queries on controlled examples

Across [34,599 eligible clause histories](restore/semantic_stress/CLAUSE_HISTORY.md), dropping scope changes 14 answer sets and dropping the target-release check changes 1,241. To test both conditions on the same questions, we replayed archived Opus queries on [synthetic records](restore/paired_queries/README.md). In 877 matched pairs, 39 SQL and 877 Cypher queries kept an endorsement of only part of the document. When a second CR targeted another release, 200 SQL and zero Cypher queries kept it. Both queries in each pair passed the corresponding inclusion checks.

Each of the 100 questions had a matched SQL submission that passed both exclusion tests. On [80 of those questions](restore/semantic_stress/CLAUSE_HISTORY.md#do-the-same-questions-fail-on-every-run), another run failed one test. Within each of the 44 working-group sessions, all matched SQL submissions had the same outcome.

A [reference-informed SQL control](restore/semantic_stress/DECISION_SHORTCUT.md) uses the document presentation meeting and the constant `agreed`. It recovers 472 of the 481 decision answers without consulting decision records. The nine remaining questions distinguish wrong codes from spurious documents.

Removing the scope condition alone preserves the answers to all 481 questions that require a decision. Removing both scope and source verification changes 29. The [reference-query check](restore/semantic_stress/README.md#reference-queries-on-the-released-snapshot) compares four versions of each query. In the [synthetic insertion test](restore/semantic_stress/README.md#what-the-scope-tests-admit), ten previously exact SQL queries admitted 14 extra rows. Their scope tests matched `doc` inside `subdocument`.

The [relational contract check](restore/semantic_stress/README.md) runs a fast
offline pilot and supplies the full fixed-design measurement. It adds marked
synthetic rows to disposable memory copies and preserves the released gold,
records and responses. Its separate runtime requires SQLite 3.37.2; check the
linked instructions before running it. This complements stored-score replay
with explicit tests of snapshot-correct queries under changed scope values.

## Rebuild and gate the benchmark

After source restoration, the following command creates a clean workspace, stages only released records, rebuilds each WG sequentially from its fixed anchors, runs the independent SQL gate and compares drawn and admitted files byte for byte with their stored counterparts:

```sh
python3 restore/check_benchmark.py --release . --source-root work/sources \
  --work work/benchmark_check --report work/benchmark_check.json
```

Use an empty `--work` directory. The five-hop families use the same builder with `--families clause_neighbours first_change previous_pack` and the stored five-hop anchor sets. The lower-level scripts are under `code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/`; `restore/rebuild_items.sh` exposes the main builder check for selected WGs.

Local preparation rebuilt all 670 drawn items and independently admitted the same 667 items, byte for byte, across all five WGs. `sources/package_checks.json` records this check.

The JSON-LD records and the five SQLite databases represent the same query graph. `sources/released_record_counts.json` reports table counts by WG; the forward CR links and reverse pack/clause links support independent gold derivation. These counts describe this released query projection; the wider SPECTRA process graph is a separate resource.

## Rescore stored responses

```sh
python3 restore/rescore_stored.py --release . --out work/rescored.json
```

The [offline replay](sources/package_checks.json) matched all 60 entries in [scores.json](responses/chain_eval/scores.json) in every field except the response path. Ten entries cover 14-question search samples, one per working group and search interface. These 60 entries are part of a [broader audit](datasheet.md) that matched 202 of 206 entries across 30 reports.

All four differences concern an [earlier dense retrieval report](responses/chain_eval/oracle_evidence/scores_dense_current_items.json) for Llama 3.1 8B in RAN1, RAN2, RAN4 and RAN5. Table 8 uses the [final dense results](responses/chain_eval/summary.json), with 15 correct empty answers out of 86, compared with 16 in the earlier report.

## Replay the 37 search and query-writing conditions

```sh
mkdir -p code/.git
python3 restore/reproduce_current_tables.py --release . \
  --out work/m2_template_session.json --report work/m2_reproduction.json \
  --expected sources/current_tables_reference.json
```

This offline command scores the 37 conditions on the 667 admitted questions. It runs the packaged scoring and template/session analysis unchanged, including both scoring rules and 10,000-draw cluster and session bootstraps. A temporary filesystem adapter maps released responses, packets and databases into the expected input layout. The output matches the reference SHA-256 byte for byte; the report records condition totals and the original analysis-source hashes.

## Review-dependent gold and score sensitivity

The [public dependence replay](studies/review_dependence/README.md) joins the released disposition records to their identity-review receipts and benchmark evidence. It reconstructs 242 dependent gold rows in 99 items (53 RAN1, 46 RAN2), then matches all 296 subset score cells across 37 conditions and both scoring rules to the original analysis:

```sh
free -h
python3 -B studies/review_dependence/replay.py --release . --output work/review_dependence
```

The output retains every subset count/share, source-bound gold trace and input hash. It distinguishes aggregate method ordering from the separately recorded individual-run relations.

## Provenance paths

Stored results retain their original repository paths under `logs/publication/paper/ongoing/sigir-2027-research/`; executable commands use the current VLDB directory. For the historical log prefix, `chain_eval/` and `final/` map to `responses/`, `integration/items_final/` to `benchmark/items_final/`, `abstention3/` to `abstention/`, and the fixed anchor directories to the matching directories under `benchmark/`. `RAN5_graph_export/` maps to `records/RAN5_graph_export/`.

Text copied from source documents and personal/company attributions are represented in stored results by hash-and-length withholding markers. The root-level redaction lists preserve the original and released file hashes. `datasheet.md` gives the field-level distribution policy and audit scope.

## Ontology and license

The packaged vocabulary and stored outcomes can be recounted with `python3 restore/recount_resources.py --release . --out work/resource_counts.json`.

The [CQ reconstruction guide](restore/competency_queries/README.md) supplies all 25 original definition sets and 654 query/assertion contracts, five graph views and empty-database restore/run commands. The [recorded source/restored runs](sources/competency_queries/reproduction/README.md) each give 644 PASS and 10 NO_DATA, with matching statuses, guards and row counts; the [five-WG summary](sources/competency_queries/reproduction/summary.json) binds their inputs and evidence. The [row audit](sources/competency_queries/reproduction/README.md#what-changed-in-the-returned-rows) separates 42 changes in row order from 50 changes in row multisets. Six involve list order, 34 involve ties at the cutoff and ten involve unordered selections. The [historical index](sources/competency_queries/index.json) preserves the 25 archived receipts and their original bindings separately.

The [official ontology repository](https://github.com/spectra-ontology/spec-trace) publishes the vocabulary and SHACL shapes for the [SPECTRA namespace](https://w3id.org/spectra), which is registered in [Linked Open Vocabularies](https://lov.linkeddata.es/dataset/vocabs/spectra). This package includes the [version 1.2.0 ontology](docs/spectra.ttl) and its [SHACL shapes](docs/spectra-shapes.ttl) alongside the benchmark and replay data. The ontology defines 37 named classes, 86 object properties and 112 datatype properties. The shapes file supplies 44 node shapes. The [decision-code guide](ontology/decision_codes.md) documents the 16 disposition codes and their frequencies in each working group. The [build record](docs/ontology_build.json) identifies the source snapshots, hashes and retained attribution and license metadata.

The [first Zenodo release](https://doi.org/10.5281/zenodo.20034872) archives the five working-group body graphs. The [file manifest](metadata/archived_body_manifest.json) records their names, sizes and MD5 checksums. The preceding benchmark and replay package was distributed at `spec-trace` commit `ce6c94410c09`.

Project-authored material and structural record projections use CC BY 4.0 ([LICENSE](LICENSE)). Cite the [SPECTRA dataset](CITATION.cff) and include the Git revision you used. Source-derived metadata, contextual correspondence excerpts and the whitelisted fields of the CQ input views retain their original rights. The CQ views include process metadata and Resolution-family report passages; documents fetched by the restoration workflows and their locally rehydrated passages retain their source terms. The [concept DOI](https://doi.org/10.5281/zenodo.20034871) identifies the earlier body-graph archive series.
