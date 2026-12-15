#!/usr/bin/env python3
"""Reconcile the stored CQ row differences against the five selection audits."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SIDES = ("source", "restored")
SELECTIONS = {
    "RAN1": "RAN1-selection-boundary-root.json",
    "RAN2": "RAN2-selection-boundary-root.json",
    "RAN3": "RAN3-selection-boundary-offline.json",
    "RAN4": "RAN4-selection-boundary-offline.json",
    "RAN5": "RAN5-selection-boundary-cq.json",
}
# Only complete, unordered collect() outputs in these frozen definitions.
# In particular, preserve labels(), the two slices and all row multiplicities.
COLLECTIONS = {
    ("RAN1", 2, "CQ2-3"): ["approvedCRs"],
    ("RAN1", 3, "CQ027"): ["specs"],
    ("RAN1", 3, "CQ031"): ["sections"],
    ("RAN1", 3, "CQ032"): ["tables"],
    ("RAN1", 3, "CQ033"): ["tables"],
    ("RAN3", 1, "CQ2-2"): ["sentTo", "ccTo", "originatedFrom"],
    ("RAN3", 5, "TR-CQ-4-1"): ["impacts"],
}
SLICES = {("RAN1", 4, "CQ2-3"): ("sampleCRs", "crCount"),
          ("RAN4", 3, "CQ1-14"): ("samples", "tableCount")}


def require(ok, key):
    if not ok:
        raise ValueError(f"Inconsistent CQ evidence: {key}")


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def key(row):
    return row["working_group"], row["phase"], row["id"]


def receipts(name, expected):
    raw = (HERE / name).read_bytes()
    require(sha256(raw).hexdigest() == expected, name)
    rows = json.loads(raw)["results"]
    indexed = {key(row): row for row in rows}
    require(len(indexed) == len(rows) == 654, name)
    return indexed


def bag(rows, fields=()):
    return Counter(digest({**row, **{k: sorted(row[k], key=digest) for k in fields}})
                   for row in rows)


def selection(wg, entry, count):
    """Read both sides' archived graph checks, which use group-specific formats."""
    if wg in ("RAN1", "RAN2"):
        v = entry["source_validation"]
        require(v == entry["restored_validation"] and v["valid"], entry["id"])
        if "pool_sizes" in v:
            pool, = v["pool_sizes"]
            return pool, None
        if v.get("boundary") is not None:
            return v["candidates"], (v["mandatory_rows"], v["boundary_tie_rows"],
                                     v["selected_boundary_rows"])
        return v.get("candidates"), None
    if wg == "RAN3":
        for checks in entry["checks"].values():
            if isinstance(checks, dict):
                require(checks["observed_rows"] == count and
                        all(v is True for k, v in checks.items() if k != "observed_rows"), entry["id"])
            else:
                require(checks is True, entry["id"])
        if "boundary_slots" in entry:
            return entry["candidate_rows"], (entry["rows_strictly_before_boundary"],
                                             entry["boundary_tie_rows"], entry["boundary_slots"])
        return entry.get("candidate_rows"), None
    if wg == "RAN4":
        for side in SIDES:
            if "sections" in entry:
                require(entry[side + "_release_and_count_match_full_candidates"] and
                        entry[side + "_sample_submultiset_of_full_tables"], side)
            else:
                require(entry[side + "_all_rows_in_full_candidates"], side)
                if "candidate_distinct_rows" in entry:
                    require(entry[side + "_all_rows_in_boundary_tie"] and
                            entry[side + "_distinct_rows"] == count, side)
                else:
                    require(entry[side + "_contains_all_strictly_before_boundary_rows"] and
                            entry[side + "_all_rows_at_or_before_boundary"] and
                            entry[side + "_row_count"] == count, side)
        if "sections" in entry:
            return None, None
        return (entry.get("candidate_rows", entry.get("candidate_distinct_rows")),
                (entry["strictly_before_boundary_rows"], entry["boundary_tie_rows"],
                 entry["boundary_slots"]))
    v = entry["source"]
    require(v == entry["restored"] and all(v["checks"].values()), entry["id"])
    return v["candidate_count"], (v["mandatory_prefix_count"], v["boundary_tie_count"],
                                  v["boundary_slots"])


def classify(k, raw, entry, source, restored):
    q = raw["query"]
    require(sha256(q.encode()).hexdigest() == source["query_sha256"], k)
    rows = [raw[side + "_rows"] for side in SIDES]
    for result, observed in zip((source, restored), rows):
        require(len(observed) == result["row_count"] and
                digest(observed) == result["ordered_rows_sha256"] and
                digest(sorted(map(digest, observed))) == result["row_multiset_sha256"], k)
    n = len(rows[0])
    pool, tie = selection(k[0], entry, n)
    fields = COLLECTIONS.get(k, [])
    left, right = [bag(side, fields) for side in rows]
    result = dict(working_group=k[0], phase=k[1], id=k[2], rows_per_side=n)
    if fields:
        require("collect(" in q, k)
        result["complete_collection_fields"] = fields
    if left == right:
        require(fields and bag(rows[0]) != bag(rows[1]), k)
        return dict(result, difference="collection_order")
    if k in SLICES:
        field, size = SLICES[k]
        (a,), (b,) = rows
        require("[..10]" in q and len(a[field]) == len(b[field]) == 10 and
                {**a, field: None} == {**b, field: None} and a[size] > 10, k)
        if k[0] == "RAN1":
            require(entry["source_validation"]["group_cr_counts"] == [a[size]], k)
        else:
            group, = entry["sections"]
            population = Counter(group["full_tableNumber_multiset"])
            require(group["tableCount"] == sum(population.values()) == a[size], k)
            require(all(Counter(row[field]) <= population for row in (a, b)), k)
        overlap = sum((Counter(a[field]) & Counter(b[field])).values())
        require(overlap < 10, k)
        return dict(result, difference="collection_slice", field=field,
                    group_count=a[size], sample_size=10, shared_members=overlap)
    require(pool > n and int(re.findall(r"\bLIMIT (\d+)", q)[-1]) == n, k)
    result.update(candidates=pool, shared_rows=sum((left & right).values()))
    if tie:
        before, tied, slots = tie
        require("ORDER BY" in q.split("RETURN")[-1] and 0 < slots < tied and
                before + slots == n and before + tied <= pool, k)
        require(bag(rows[0][:before], fields) == bag(rows[1][:before], fields), k)
        return dict(result, difference="limit_tie", mandatory_rows=before,
                    tied_candidates=tied, available_slots=slots)
    require("ORDER BY" not in q.split("RETURN")[-1], k)
    stage = "intermediate" if q.rfind("LIMIT") < q.rfind("RETURN") else "final"
    return dict(result, difference="unordered_limit", stage=stage)


def audit():
    comparison = json.loads((HERE / "comparison-all654.json").read_text())
    src = receipts("fresh-original-all654.json", comparison["source_receipt_sha256"])
    dst = receipts("fresh-restored-all654.json", comparison["restored_receipt_sha256"])
    require(src.keys() == dst.keys(), "CQ identities")
    same = ("query_sha256", "status", "row_count", "expected_min_rows",
            "minimum_satisfied", "guard_defects")
    for k in src:
        require(all(src[k].get(field) == dst[k].get(field) for field in same), k)
    for field in ("ordered_rows_sha256", "row_multiset_sha256"):
        changed = {k for k in src if src[k][field] != dst[k][field]}
        require(changed == {key(r) for r in comparison["differences"] if field in r["differences"]},
                field)
        if field == "ordered_rows_sha256":
            ordered = changed
        else:
            strict = changed
    require(strict <= ordered, "ordered digests")
    details = {}
    for wg, filename in SELECTIONS.items():
        selection_record = json.loads((HERE / filename).read_text())
        cases = selection_record.get("cases")
        if cases is None:
            cases = {f"{r['phase']}/{r['id']}": r for r in
                     selection_record.get("findings", selection_record.get("results"))}
        path = ("RAN4-label-order-row-difference-diagnosis.json" if wg == "RAN4"
                else f"diagnoses/{wg}-schema-complete.json")
        for raw in json.loads((HERE / path).read_text()):
            k = (wg, raw["phase"], raw["id"])
            require(k in strict and k not in details and raw.get("working_group", wg) == wg, k)
            entry = cases.pop(f"{k[1]}/{k[2]}")
            details[k] = classify(k, raw, entry, src[k], dst[k])
        require(not cases, wg)
    require(details.keys() == strict, "coverage")
    records = [details[k] for k in sorted(details)]
    return dict(queries=len(src), matching_multisets=len(src) - len(strict),
                matching_multisets_with_different_row_order=len(ordered - strict),
                differing_multisets=len(strict),
                by_difference=dict(Counter(r["difference"] for r in records)),
                cases=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print the reconstructed audit")
    args = parser.parse_args()
    report = audit()
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        require(report == json.loads((HERE / "row_differences.json").read_text()), "published audit")
        print("Verified archived CQ differences:", report["by_difference"])
