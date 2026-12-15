"""Audit which Table 13 controls follow from the selection rules, using stored data."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "full_candidate_sensitivity/run"
ARMS = ("hash_without_final_witness_predicates", "witness")

# Post hoc implications for controls outside the declared mutation lists.
# The README gives the set identities and the counterexample for duplicate rows.
FULL = {
    "intersection": {"reverse_difference"},
    "intersection_release": {"reverse_difference"},
    "difference": {"first_only", "second_only"},
    "difference_release": {"first_only", "second_only", "intersection", "union"},
}
FILTERED = {
    "intersection_release": {"first_only", "second_only", "union"},
    "difference_release": {"reverse_difference"},
    "conjunction_release": {"first_only", "second_only", "or"},
    "maximum_ties": {"all_positive"},
}


def check(ok, context):
    if not ok:
        raise ValueError(f"Selection audit mismatch: {context}")


def classify(stratum, name, targeted):
    if targeted:
        return "targeted"
    if name in FULL.get(stratum, ()):
        return "full"
    if name in FILTERED.get(stratum, ()):
        return "filtered"
    return "remaining"


def fixed_results():
    raw = (ROOT / "protocol.json").read_bytes()
    protocol = json.loads(raw)
    freeze = json.loads((ROOT / "protocol_freeze.json").read_bytes())
    execution = json.loads((ROOT / "measurement/execution.json").read_bytes())
    check(hashlib.sha256(raw).hexdigest() == freeze["protocol_sha256"] == execution["protocol_sha256"],
          "protocol binding")
    mutations = {x["id"]: set(x["mutations"]) for x in protocol["design"]["original_strata"]}
    marked, outcomes = {}, defaultdict(list)
    for arm_index, arm in enumerate(ARMS):
        seen = set()
        for task in execution["arms"][arm]:
            cell = task["wg"], task["stratum"]
            check(cell not in seen and task["reference"]["status"] == "ok", cell)
            seen.add(cell)
            gold = set(map(tuple, task["gold"]))
            check(gold == set(map(tuple, task["reference"]["rows"])), cell)
            for control in task["controls"]:
                name = control["name"]
                slot = (*cell, name)
                check(len(outcomes[slot]) == arm_index, ("duplicate or unpaired control", slot))
                result = control["execution"]
                hit = gold != set(map(tuple, result["rows"]))
                targeted = name in mutations[cell[1]]
                check(targeted == control["required"] and result["status"] == "ok"
                      and hit == control["discriminating"], slot)
                marked[slot] = targeted
                outcomes[slot].append(hit)
        check(len(seen) == 66, arm)
    check(len(outcomes) == 200 and all(len(v) == 2 for v in outcomes.values()), "paired slots")
    return marked, outcomes


def probabilities(marked):
    totals = {}
    with (RUN / "per_control_probabilities.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["primary_available"] != "True":
                continue
            slot = (*row["cell_id"].split("/"), row["control"])
            key = slot, row["policy"]
            found, n = int(row["detected"]), int(row["population"])
            check(key not in totals and str(marked[slot]) == row["direct"]
                  and 0 <= found <= n and Fraction(found, n) == Fraction(row["probability_rational"]), key)
            totals[key] = found, n
    check(set(totals) == {(s, p) for s in marked for p in "UE"}, "probability coverage")
    return totals


def check_census(totals):
    """Recount vectors while checking candidate identities and frozen predicates."""
    found, sizes = Counter(), Counter()
    expected = defaultdict(set)
    for (wg, stratum, name), policy in totals:
        expected[wg, stratum].add(name)
    for wg in ("RAN1", "RAN2", "RAN3", "RAN4", "RAN5"):
        raw = ROOT / f"measurement/candidate_universe_{wg}.jsonl.gz"
        with gzip.open(raw) as candidates, gzip.open(RUN / f"candidates_{wg}.jsonl.gz") as vectors:
            for i, (x, y) in enumerate(zip(candidates, vectors, strict=True)):
                src, row = json.loads(x), json.loads(y)
                cell = wg, src["stratum"]
                eligible = all(src["original_predicate_results"].values())
                check(i == row["index"] and src["candidate"] == row["candidate"]
                      and cell[1] == row["stratum"] and eligible == row["eligible"], (cell, i))
                names = row["control_names"]
                bits = row["detection_vector"]
                check(len(set(names)) == len(names) == len(bits) and set(bits) <= {0, 1}, (cell, i))
                if cell in expected:
                    check(set(names) == expected[cell], (cell, i))
                for policy in ("U", "E") if eligible else ("U",):
                    sizes[cell, policy] += 1
                    for name, bit in zip(names, bits):
                        found[(*cell, name), policy] += bit
    check(sum(n for (_, p), n in sizes.items() if p == "U") == 2269290, "memberships")
    check(sum(p == "U" for _, p in sizes) == 95 and sum(p == "E" for _, p in sizes) == 66, "cells")
    for slot, policy in totals:
        check(totals[slot, policy] == (found[slot, policy], sizes[slot[:2], policy]), (slot, policy))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--census", action="store_true", help="check all 2,269,290 candidate memberships")
    parser.add_argument("--slots", action="store_true", help="print each slot and both exact fractions")
    args = parser.parse_args()
    targeted, fixed = fixed_results()
    totals = probabilities(targeted)
    if args.census:
        check_census(totals)
    rates = {s: tuple(Fraction(*totals[s, p]) for p in "UE") for s in fixed}
    groups = defaultdict(list)
    for slot in sorted(fixed):
        group = classify(*slot[1:], targeted[slot])
        groups[group].append(slot)
        if group != "remaining":
            check(fixed[slot][1] and rates[slot][1] == 1, slot)
        if group == "full":
            check(fixed[slot][0] and rates[slot][0] == 1, slot)
        if args.slots:
            print(*slot, group, *map(int, fixed[slot]), *rates[slot])
    # The meeting controls are perfect on the eligible data, without an implication.
    observed = {s for s in groups["remaining"] if rates[s][1] == 1}
    check(len(observed) == 5 and all(s[1:] == ("meeting_duplicates", "omit_group_by")
                                     for s in observed), "empirical coverage")
    groups["implied"] = groups["full"] + groups["filtered"]
    groups["other"] = groups["implied"] + groups["remaining"]
    groups["all"] = list(fixed)
    print("group       slots   fixed U/E   gains/losses    uniform U/E (%)")
    for label, expected in (("targeted", (113, 56, 113)), ("full", (20, 20, 20)),
                            ("filtered", (18, 8, 18)), ("implied", (38, 28, 38)),
                            ("remaining", (49, 9, 11)), ("other", (87, 37, 49)),
                            ("all", (200, 93, 162))):
        keys = groups[label]
        a, b = (sum(fixed[k][j] for k in keys) for j in (0, 1))
        check((len(keys), a, b) == expected, label)
        gains = sum(fixed[k] == [False, True] for k in keys)
        losses = sum(fixed[k] == [True, False] for k in keys)
        u, e = (float(mean(rates[k][j] for k in keys) * 100) for j in (0, 1))
        print(f"{label:10} {len(keys):5}  {a:4}/{b:<4}   {gains:4}/{losses:<4}     {u:8.4f}/{e:.4f}")


if __name__ == "__main__":
    main()
