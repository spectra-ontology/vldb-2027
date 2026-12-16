# Which decisions rely on other working group reports?

The Codex run in Table 9 gives a second view of the gain on decision questions in [Table 10](../query_writer_effort/README.md). Of the 667 main questions, 35 also appear in Table 10. The other 632 start from different anchors. Providing value domains improved the exact counts on the 456 decision questions in this group. Codex already answered all 176 pack lookups exactly with the schema alone.

| Main questions outside Table 10 | Items | SQL schema | SQL domains | Cypher schema | Cypher domains |
|---|---:|---:|---:|---:|---:|
| Decisions citing at least one report also cited in Table 10 | 163 | 0 | 163 | 0 | 163 |
| Decisions citing only other reports | 293 | 0 | 293 | 0 | 291 |
| Pack lookups | 176 | 176 | 176 | 176 | 176 |
| **Total** | **632** | **176** | **632** | **176** | **630** |

The 293 questions cite 115 working group (WG) final reports for their decisions. Those reports are distinct from the 51 cited across the 50 questions in Table 10. All five decision families in each of the five WGs are represented. The [two Cypher misses](../../ontology/scope_mapping.md#cypher-filters-on-report-entries) illustrate the distinction between a decision's scope and the type of entry in which it was recorded.

## What the comparison measures

This is a post hoc partition of the [existing Table 9 results](../matched_domains/evidence/meeting_identity_source.json). Codex CLI (gpt-6.1-sol, ultra) ran once per input and language on the same snapshot. Each language had its own [value domains and examples](../../responses/chain_eval/codex_v2/packets_domain/). Table 10 supplied a shared field mapping and varied the presence of both languages' categorical lists. The two studies retain their own input conditions and denominators.

The partition uses the WG reports cited for dispositions. Questions in the two groups can share other records, including plenary packs. The split was made after collection. The original sessions contained questions from both groups.

## Reproduce the counts

From the release root, run the following with Python 3.10 or later and its standard library.

```sh
python3 -B studies/report_overlap/check.py
python3 -B studies/report_overlap/check.py --members
```

The [checker](check.py) joins the [50 selected identifiers](../matched_domains/frozen/selection.json) to both admitted suites and checks the four matched packets. It compares the question hashes in 2,668 original responses with the 667 main questions and checks the archived meeting-identity miss lists against their family totals. It uses those lists to count exact answers in the table above.

Each question contributes all of its cited disposition reports. Five positive pack lookups in the matched sample have no such citation. The checker partitions the decision questions by report SHA-256, file path and WG meeting separately and requires identical membership. It also checks the file hashes, archive separation and distinct source URLs against the [source manifest](../../sources/manifest.jsonl). The command reads archived evidence without running a model or executing queries.
