# Experimental interfaces and inputs

The paper compares search, SQL and Cypher on TraceChain. This guide records what each solver received and which measurements use reference answers or stored outputs.

In §7.1, the [closed-book and dense readers](code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/run_chain_eval.py#L47-L52) received examples of identifier formats and disposition codes. The *Record chunks* and *Record bodies* prompts also included these examples. The [archived schema-only SQL and Cypher packets](benchmark/task_exposure/README.md) specified the output fields without those examples.

| Condition or measurement | Input and attached fields | Execution and evidence |
|---|---|---|
| Figure 3(c), repeated query writers | Eight writers at medium effort. For each language (SQL or Cypher), all writers receive the same question and schema files for each working group. | The [medium-effort study](studies/repeated_query_writers/README.md) reports ten repetitions per writer and language over all 667 questions. The effort comparison below shares its Claude medium submissions and uses separate Codex sessions. |
| Tables 9 and 10, report overlap | Table 9, restricted after collection to the 632 main questions outside Table 10 | [Disposition sources and exact counts](studies/report_overlap/README.md) separate questions by whether they cite any WG report used in the matched sample. |
| Figure 3(c), RAN4 scope diagnostic | Two selected medium-effort SQL sessions, Terra B and Astra A | [Archived edits](studies/ran4_scope/README.md) append one value to each list in 100 missed queries per session. Original scores are retained. |
| Table 10, stored categorical values | One question per family and working group (35 main, 15 order extension). Both inputs supply the same requested fields, schema and scope mapping. One adds both SQL and Cypher value lists, whichever language the writer uses. | Eight writers, three effort settings and two languages. Each [pair of scores](studies/query_writer_effort/claude_effort/matched_table.json) totals [the first ten repetitions (A–J) per input](studies/query_writer_effort/README.md#which-runs-enter-table-10). Codex received the packet in its prompt and was scored on its first submission. Claude read the file with tools and was scored on the delivered file. [Study design and 667-question effort comparison](studies/query_writer_effort/README.md) |
| Codex high and extra-high (xhigh) effort | Four writers, two query languages, ten repetitions per workload and input | [Stored first submissions and native outcomes](studies/query_writer_effort/codex_xhigh/README.md) reconstruct eight paired comparisons with high on identical packets. |
| Closed-book local readers | Question and requested answer format | Two recorded local readers. Scores replay from released responses. |
| Dense local readers | Top eight bge-m3 chunks from the WG's resolution, CR and TDoc collections; each chunk's first 1,500 characters plus document, meeting, pack, clause and resolution metadata where present | The original retrieval corpus and embeddings determine the context. The portable replay checks all 1,334 recorded requests for the 667 admitted items against restored indexes; fresh retrieval retains its own vector-store and model requirements. |
| Oracle local readers | Chunks from documents cited by the gold, with a separate text-only variant for Llama | A reading diagnostic with selected evidence. This input is separate from end-to-end search. |
| Record-chunk BM25 agent | Search over the same record chunks, with their attached metadata | Three recorded Opus runs; one agent per third of each WG's questions in each run. |
| Text-only BM25 agent | Chunk body and own-document matches; record-built pack, plenary and resolution fields are omitted | Three recorded Opus runs. Uses its stated interface rather than the full record-metadata interface. |
| Raw-text BM25 agent | The documents' own text, including plenary documents, using the original WG and plenary indexes | Two recorded Opus runs. Raw-body transformation and original chunk identities are part of the input definition. |
| Capped dense-tool agent | bge-m3 retrieval over record chunks, at most 61 chunks per call | One recorded Opus run. The uncapped auxiliary runs retain their separate recorded scope. |
| Opus query writers | One WG's questions, requested fields and SQL or Cypher schema | Ten runs per language (A–J) on the released records. First submissions ran on read-only SQLite connections with a 60-second deadline or in Neo4j read transactions. |
| Codex query writers | Schema alone; schema plus stored-value domains; or schema with a read-only query tool | Three distinct input conditions per language. The domain representation and exploration observations are retained with their packets and responses. |
| Retrieval containment | A specified retrieval route and its returned metadata/body fields, compared with gold answer fields | A literal-containment diagnostic. Gold fields are used for this diagnostic, rather than supplied to the search agent. |
| Engine and plan comparisons | The released relation projection or loaded graph, stored query text, recorded engine release, cap and plan | These measurements preserve their engine environment. Table replay recomputes scores and uncertainty from stored responses. |
| Source and link audits | Report passages, CR forms, pack covers, source inventories and structural resolver inputs | Report rehydration and the 604-pair CR check have executable instructions and stated validation scopes. Full-corpus audits additionally consume their original corpus inventories. |
| Synthetic contract stress | Disposable copies of released SQL data, fixed anchors and stored SQL | The separate SQLite 3.37.2 workflow tests marked synthetic perturbations and preserves original gold and responses. |
| [Matched SQL and Cypher checks](restore/paired_queries/README.md) | Original first submissions exact on the 481 decision questions. Each synthetic instance preserves the anchor. | After the base case, pairs of records isolate scope, verification and target release. A separate revision case tests branching. The denominator counts queries that passed the base case for each family. |
| Disposition-stage rebuild | Prepared text and existing links | The measured stage reconstructs dispositions. Source acquisition and the rest of the process graph have their own construction steps. |

The [Table 10 sensitivity check](studies/query_writer_effort/input_diagnostics/session_pairs.md) retained 446 of 480 session pairs. Each retained session had documented exposure to the full packet, a submission covering all 50 queries and no recorded assembly deviations or helper flags. Only the Codex index records a separate helper flag.

## Fitting the evidence into a prompt

Figure 2 measures field coverage before prompt packing. With one hop, [record keys](responses/final/text_route_ceiling/ceiling.json) reached all reference values on 554 of 581 questions at a median of 34 chunks. Matching mentions as well reached 573 at 550 chunks with the first 1,500 characters of each body and 575 at 961 chunks with full bodies.

Section 7.2 compares record keys with a separate [WG and plenary text route](responses/final/raw_source_route/ceiling.json). At 1,500 characters per body, this route also covered 575 questions, at a median of 2,299 chunks. With the [12,288-token budget](responses/final/identifier_route/budget_containment.json), 440 record-key contexts and 305 raw-text contexts retained all reference values. On those same 581 questions, [qwen2.5:14b returned the exact rows](responses/final/identifier_route/summary.json) on 352 and 56, respectively.

## Reproduction status

The [reproduction guide](REPRODUCING.md) gives the commands for Table 10, the 667-question evaluations, source checks and benchmark reconstruction. The offline replay uses recorded meeting notation for the 60 historical score entries. It checks the 37 search and query-writing conditions under both recorded notation and meeting identity.

The [retrieval restoration workflow](restore/retrieval/README.md) supplies
text-free frontiers, source locators and executable reconstruction for the five
WG indexes and the plenary index. The preparation checks rebuilt all 4,753,237
WG record chunks from the original parsed-source tree. Plenary extraction
checked all 31,023 source files and 672,580 chunks against their recorded digests
before assembling the index. Acquisition, conversion, parsing and index
assembly each have their own receipts, so a fresh-download pilot and a complete
local-source reconstruction retain their respective scopes.

The [lexical diagnostic](restore/lexical_containment/README.md) reproduces
8,004 route records for the 667 admitted items. The
[dense-context replay](restore/dense_retrieval/README.md) reconstructs the
recorded top-eight contexts from the restored indexes and checks their request
digests. The released relation databases support SQL and graph-query
measurements; the retrieval frontiers reconstruct the separate text-search
interfaces.

The [corpus-audit workflow](restore/census/README.md) releases the source
inventory, metadata and reader/resolver dependencies. The whole-corpus audit
was rerun with the original local source tree and checked against the recorded
scientific outputs. Fresh source acquisition and native-document conversion
have separate, explicitly enumerated pilot receipts. Downloaded source text and
converted documents remain in the user's local workspace.

For an extension, retain the item IDs, interface, attached fields, search budget,
engine release and timeout with the new responses. The stored response replay
provides the scoring and aggregation reference.

## Matched-domain diagnostic

[studies/matched_domains](studies/matched_domains/README.md) records a separately planned comparison on 50 fixed representatives: 35 main and 15 order-sensitive. Hash selection used all 667 admitted main items and the 300 drawn extension items; each selected extension item is also in the 297-item admitted set. Four fresh context-isolated Codex sessions received the relevant schemas, identical question/field lists and the same complete categorical appendix. Each submitted one query per item before execution, with zero feedback. Both SQL sessions and both Cypher sessions return 50/50 complete sets in SQLite 3.37.2 and Neo4j 5.26.0 under the 60-second cap. The package preserves every first query and executed row set, both scoring rules and the explicit absence of provider model identifiers. This is a descriptive check of those fixed representatives and recorded sessions.
