"""Derive Table 9's two pack-lookup measures from the archived per-run counts."""
from fractions import Fraction
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEARCH = {"T08": "text_search", "T09": "raw_index",
          "T07": "text_search_text_only", "T11": "dense_tool_capped"}
WRITERS = ("T12", "T13", "T14", "T15a", "T15b", "T16", "T17a", "T17b")


def metrics():
    by_family = json.loads((ROOT / "code/vldb_analysis/analysis/breakdown_by_family.json").read_bytes())
    abstention = json.loads((ROOT / "responses/final/supplement_cycle/analysis/abstention.json").read_bytes())
    minus, plus = abstention["emptyGoldItems"], abstention["packLookupAnswerableItems"]
    if (minus, plus) != (86, 100):
        raise ValueError("Unexpected pack lookup counts")
    rows = {}
    for key in (*SEARCH, *WRITERS):
        runs = by_family["breakdown"][key]["second"]["perRun"]  # identity scoring
        counts = []
        for name, details in runs.items():
            empty = details["family"]["pack_lookup_empty"]
            exact = details["family"]["pack_lookup"]
            if key in SEARCH:
                # Empty response counts are invariant to meeting normalization.
                # Only exact on the 100 nonempty items uses normalized labels.
                values = abstention["methods"][SEARCH[key]]["runs"][name]
                false_empty = values["packLookupEmptyResponse"]
                if values["emptyGoldEmptyResponse"] != empty:
                    raise ValueError((key, name, "inconsistent empty-set counts"))
            else:
                if (empty, exact) != (minus, plus):
                    raise ValueError((key, name, "check nonempty response counts"))
                false_empty = 0  # exact on all nonempty sets
            if not (0 <= empty <= minus and 0 <= exact <= plus - false_empty <= plus):
                raise ValueError((key, name, "out of range"))
            counts.append((empty, false_empty, exact))
        n = len(runs)
        ne, np, xp = [Fraction(sum(v), n * total) for v, total in zip(zip(*counts), (minus, plus, plus))]
        rows[key] = {"n": n, "D": f"{float(ne-np):.2f}", "DX": f"{float(ne+xp-1):.2f}"}
    return rows


if __name__ == "__main__":
    print(json.dumps(metrics(), indent=2))
