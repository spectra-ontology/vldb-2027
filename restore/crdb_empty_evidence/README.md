# Evidence for empty pack lookups

The CRDB Excel lookup returned the reference empty set for all 86 questions.
The lookup asks for a pack and a plenary meeting. The benchmark also requires
a qualifying decision in a working group report to admit an empty answer.

| Evidence in the matched Excel row | Questions |
|---|---:|
| Same decision code as the report | 68 |
| Another qualifying code | 1 |
| Missing status (`-`) | 14 |
| `revised` | 2 |
| `noted` | 1 |

The last three rows account for 17 questions, 15 from RAN3 and two from RAN4.
For example, R3-185198 has `noted` in Excel and `not_treated` in the report.
For R2-1817265, both `not_pursued` in Excel and `not_agreed` in the report qualify.

## Reproduce the comparison

From the [release root](../../), use Python 3.10 or later with the standard library.
Add `--rows` to include the 86 item IDs, Excel row numbers and paired codes.

```sh
python3 -B restore/crdb_empty_evidence/check.py
```

The [checker](check.py) joins the [admitted items](../../benchmark/items_final/gate/)
to the [lookup trace and saved answers](../../responses/final/crdb_baseline/) by item ID.
It checks question hashes and the document, specification and CR numbers.
Each lookup used one matched row with dashes in both TSG fields. The comparison
covers those rows in the archived export. It uses the report disposition stored
in each item's evidence and normalizes spaces in Excel codes to underscores.
Section 4.2 admits `withdrawn`, `not_treated`, `not_pursued`, `rejected` and `not_agreed`.
The [workload audit](../describe_workload.py) checks report evidence and pack absence
across documents sharing the specification and CR number.
