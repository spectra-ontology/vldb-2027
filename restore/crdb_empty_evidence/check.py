"""Compare the CRDB lookup trace with the report evidence for empty pack lookups."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "responses/final/crdb_baseline"
GATE = ROOT / "benchmark/items_final/gate"
ELIGIBLE = {"withdrawn", "not_treated", "not_pursued", "rejected", "not_agreed"}


def index(paths):
    result = {}
    for path in paths:
        with path.open(encoding="utf-8") as source:
            for entry in map(json.loads, source):
                if entry["family"] == "pack_lookup_empty":
                    key = entry["id"]
                    if key in result:
                        raise ValueError(f"Duplicate item {key} in {path}")
                    result[key] = entry
    return result


def compare():
    items = index(GATE / part / "chain_items_admitted.jsonl" for part in ("core", "ran5"))
    trace = index([BASE / "crdb_lookup_trace.jsonl"])
    answers = index(BASE / f"RAN{i}_crdb_lookup.jsonl" for i in range(1, 6))
    if len(items) != 86 or items.keys() != trace.keys() or items.keys() != answers.keys():
        raise ValueError("Expected the same 86 empty lookup IDs in all three sources")

    rows = []
    for key, item in sorted(items.items()):
        lookup, answer = trace[key], answers[key]
        record, = lookup["crdbRows"]
        evidence, = item["evidence"]
        report = evidence["disposition"]
        if not (item["expectsEmpty"] and item["gold"] == lookup["answerRows"] == answer["rows"] == []
                and answer["questionSha256"] == hashlib.sha256(item["question"].encode()).hexdigest()
                and answer["wg"] == item["wg"] == lookup["wg"] and lookup["crSpecFilterApplied"]
                and item["anchor"] == "tdoc:" + record["wgTdoc"]
                and record["wgTdoc"] == lookup["document"] == evidence["document"]
                and record["cr"] == lookup["statedCr"] and record["spec"] == lookup["statedSpec"]
                and record["tsgTdoc"] == record["tsgMeeting"] == "-" and report in ELIGIBLE):
            raise ValueError(f"Check item identity, empty answer and evidence for {key}")
        raw = record["wgStatus"]
        code = "_".join(raw.lower().split()) if raw != "-" else ""
        rows.append({"item": key, "wg": item["wg"], "excel_row": record["row"],
                     "wg_status": raw, "report_code": report, "eligible": code in ELIGIBLE,
                     "same_code": code == report})
    if len({row["excel_row"] for row in rows}) != len(rows):
        raise ValueError("Expected distinct Excel rows")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", action="store_true", help="Include all item IDs and Excel row numbers")
    args = parser.parse_args()
    rows = compare()
    outside = [row for row in rows if not row["eligible"]]
    summary = {"empty_answers": len(rows), "eligible_status": len(rows) - len(outside),
               "same_code": sum(row["same_code"] for row in rows),
               "outside": len(outside), "outside_by_status": Counter(row["wg_status"] for row in outside),
               "outside_by_wg": Counter(row["wg"] for row in outside)}
    if (summary["eligible_status"] != 69 or summary["same_code"] != 68
            or summary["outside_by_status"] != {"-": 14, "revised": 2, "noted": 1}):
        raise ValueError(f"Review changes to the recorded distribution: {summary}")
    if args.rows:
        summary["rows"] = rows
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
