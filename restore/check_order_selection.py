"""Audit the recorded order-workload screening, draws and admission by WG and family."""
from collections import Counter
import json
from pathlib import Path


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load_items(path):
    items = {}
    for item in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
        key = item["id"]
        require(key not in items, f"Duplicate item {key}")
        items[key] = item
    return items


def check(root):
    family_names = ("clause_neighbours", "first_change", "previous_pack")
    by_family = {name: Counter() for name in family_names}
    base = root / "benchmark/headroom"
    plan = json.loads((root / "responses/final/next_cycle/analysis_plan_headroom.json").read_text())
    require(all(name in plan["families"] for name in family_names), "Families in plan")
    require("1 to 61 rows" in plan["selection"]["eligible"], "Planned row limit")
    cells = set()
    for split, wgs in (("core", {"RAN1", "RAN2", "RAN3", "RAN4"}), ("ran5", {"RAN5"})):
        folder, gated = base / "items" / split, base / "gate" / split
        summary = json.loads((folder / "chain_items_summary.json").read_text())
        screen = summary["clauseSetScreening"]
        require(summary["seed"] == 20261111 and summary["perCell"] == 20 and
                screen["maxRows"] == 61 and set(screen["byWg"]) == wgs, split)
        drawn = load_items(folder / "chain_items.jsonl")
        admitted = load_items(gated / "chain_items_admitted.jsonl")
        gate = json.loads((gated / "chain_items_gate.json").read_text())
        rejected = {item["id"] for item in gate["rejectedItems"]}
        require(len(drawn) == gate["checked"] == summary["items"] == len(wgs) * 60 and
                len(admitted) == gate["admitted"] and len(gate["rejectedItems"]) == len(rejected) == gate["rejected"], "Gate totals")
        require(set(drawn) - rejected == set(admitted) and rejected <= set(drawn), "Gate IDs")
        require(all(row == drawn[key] for key, row in admitted.items()), "Changed admitted item")
        require(all(row["failures"] == ["document_list_pack_differs_from_pack_record"]
                    for row in gate["rejectedItems"]), "Exclusion reason")
        for wg, families in screen["byWg"].items():
            require(set(families) == set(family_names), wg)
            for family, counts in families.items():
                require(counts["anchorsConsidered"] == sum(counts[k] for k in
                        ("empty", "sidesDisagree", "over61", "eligible")), "Screen totals")
                require(counts["eligible"] == summary["eligible"][wg][family] >= 20, "Pool size")
                rows = [q for q in drawn.values() if q["wg"] == wg and q["family"] == family]
                require(len(rows) == len({q["anchor"] for q in rows}) == 20, "Draw size")
                require(all(1 <= len(q["gold"]) <= 61 for q in rows), "Answer size")
                by_family[family].update(counts)
                by_family[family].update(drawn=len(rows), admitted=sum(q["id"] in admitted for q in rows))
                cells.add((wg, family))
    require([by_family[k]["admitted"] for k in family_names] == [100, 98, 99],
            "Admitted counts by family")
    total = sum(by_family.values(), Counter())
    total["sidesDisagree"] += 0
    require(len(cells) == 15 and dict(total) == {"anchorsConsidered": 58756, "empty": 29315,
            "sidesDisagree": 0, "over61": 3748, "eligible": 25693, "drawn": 300, "admitted": 297},
            "Order extension totals")
    return {"unit": "WG, family and anchor", "cells": len(cells), "byFamily": by_family, "total": total}


if __name__ == "__main__":
    print(json.dumps(check(Path(__file__).resolve().parents[1]), indent=2, sort_keys=True))
