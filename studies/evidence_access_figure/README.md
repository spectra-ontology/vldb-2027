# Reproduce Figure 2

Following document and pack identifiers by key covers 554 of 581 questions at a median of 34 chunks per question. Including mentions covers up to 575, with a larger retrieved context. Figure 2 places coverage and retrieval volume side by side. Including full-text mentions covers 21 more questions than following keys alone and increases the median from 34 to 961 chunks.

| One identifier hop | Body visible per chunk | Questions covered | Median chunks |
| --- | --- | ---: | ---: |
| Key only | First 1,500 characters or full text | 554 | 34 |
| Key or mention | First 1,500 characters | 573 | 550 |
| Key or mention | Full text | 575 | 961 |

## Generate the figure

Run the Python 3 standard-library script from the repository root to write the TikZ figure, caption and accessibility description.

```sh
python3 studies/evidence_access_figure/make_figure.py > figure2.tex
```

To check the figure against the block labeled `fig:access` in a manuscript, pass its source path. The comparison requires a byte-for-byte match.

```sh
python3 studies/evidence_access_figure/make_figure.py --check-paper /path/to/main.tex > figure2.tex
```

## Read the measurements

The script joins the [route observations](../../responses/final/text_route_ceiling/items.jsonl) and [dense observations](../../responses/final/dense_ceiling_by_k_items.jsonl) for all 667 questions by ID. It checks the question and answer hashes, field lists and reference row counts. It then computes both columns on the 581 questions with nonempty reference sets and checks them against the [route summary](../../responses/final/text_route_ceiling/ceiling.json) and [dense summary](../../responses/final/dense_ceiling_by_k.json).

A question counts as covered when the retrieved context contains every field value in every reference row after case and `bis` normalization. Values may occur in different chunks. The median includes all 581 questions, including those with incomplete coverage. These measurements describe retrieval before prompt packing. The [input-budget comparison](../../responses/final/identifier_route/budget_containment.json) tracks the values retained in the reader's prompt.

A blue dot marks coverage on a linear scale. An orange square marks the median number of chunks on a logarithmic scale. Segments span the settings for each measure. The numbers alongside both plots give the exact values. The two BM25 and rank-fusion settings use eight chunks with 1,500 body characters each or twelve with 4,000. ID lookup starts from the identifiers in the question. Its range covers key and mention matching at both body lengths shown in the table above.

One hop follows document and pack identifiers visible in the initial results. Key matching uses record fields. Mention matching also finds identifiers in text or metadata. The body length determines what the traversal can follow and which reference values are visible. The [retrieval implementation](../../code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark/measure_text_route_ceiling.py) defines these rules.
