# How a scope value affected two RAN4 SQL sessions

Terra 6.1 (run B) and Astra 6.2 (run A) answered all 39 pack lookups correctly and returned empty sets on the same 100 decision questions. In a post hoc diagnostic, adding one value to each of those SQL queries recovered all 100 answers per session. The two original scores remain 39/139 in the [full workload](../repeated_query_writers/README.md).

Both writers received the [RAN4 schema and questions](../repeated_query_writers/packets/sql_RAN4.txt) at medium effort. We selected these two sessions after inspecting their outputs. The archived replay used SQLite 3.37.2 on the [released RAN4 database](../../sqlite/). Each of the 100 missed queries per session normalizes the decision scope before comparing it with a list of allowed values.

| Session | Treatment of the stored value `whole_target` | Value appended to the SQL list |
|---|---|---|
| Terra B | Preserves the underscore | `whole_target` |
| Astra A | Removes the underscore | `wholetarget` |

The edit preserved every original alternative and all other query text. The [Opus diagnostic](../scope_intervention/README.md) replaced one literal. Both diagnostics concern the execution of saved queries. [Table 10](../query_writer_effort/README.md) compares the inputs that writers received before generating queries.

The 100 questions span five families with 20 questions apiece. They cover revisions, disposition and pack, pack origins, full chains and clause histories. Five of these questions also appear in the [matched sample](../matched_domains/frozen/selection.json). The other 95 use anchors absent from the 50-question sample.

## Check the archived results

Run from the release root with Python 3.10 or later. The verifier uses the standard library.

```sh
python3 -B studies/ran4_scope/verify.py --release .
```

The [archive](scope_replay_ran4_pilot.json.gz) preserves the original diagnostic JSON. Its uncompressed SHA-256 is `8073ecea9c90e544bfe32802d77724826d7ed54ba3799318feea54090c2c5500`. The verifier checks the database hash, packet, 278 original query hashes and both complete first-response digests. It reconstructs all 200 SQL edits, checks their hashes and compares the archived rows against the reference rows, allowing only differences in row order. It checks sample overlap by question ID, packet ID and anchor hash. This is a check of stored evidence. The reported `sqlExecuted` flag is false.
