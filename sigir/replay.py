"""Score a permutation of each SPECTRA reader input using only the two small data files.

python3 replay.py
python3 replay.py --priority --k 8
python3 replay.py --write-orders example.jsonl
python3 replay.py --orders example.jsonl --k 4 8 12
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import gzip
import hashlib
from itertools import zip_longest
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Hash the decompressed JSONL so that different gzip implementations can reproduce it.
SHA256 = {
    "pools.jsonl.gz": "b27beaa4190e1b62ff512cba850707b67b8aef55d670732f8a10d5df7b9f6c6b",
    "judgments.jsonl.gz": "e2ada9459d1201106529dc91a8916f49b46b4e93a270d937854f3151eedcaf9f",
}
MODELS = ("qwen2.5:14b", "llama3.1:8b")
ROUTES = ("raw_source", "hopkey")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(path):
    require(hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() == SHA256[path.name],
            f"Unexpected SHA-256 for {path}. Use both data files from the same release as replay.py.")
    return read(path)


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    result = {}
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            key = row["pool"]
            require(key not in result, f"Duplicate pool {key} in {path}")
            result[key] = row
    return result


def interleave(keys):
    """Visit collections in order of first appearance, preserving order within each."""
    groups = defaultdict(list)
    for position, key in enumerate(keys):
        groups[key.split(":", 1)[0]].append(position)
    return [i for turn in zip_longest(*groups.values()) for i in turn if i is not None]


def priority_order(topic):
    """Promote plenary files in text pools and change requests in record pools."""
    first = "t" if topic["route"] == "raw_source" else topic["wg"].lower() + "_cr_chunks"
    keys = topic["keys"]
    return sorted(range(len(keys)), key=lambda i: keys[i].split(":", 1)[0] != first)


def orders_for(pools, path):
    if path is None:
        return {k: interleave(row["keys"]) for k, row in pools.items()}
    submitted = read(path)
    require(submitted.keys() == pools.keys(), "Submit exactly one permutation per pool")
    return {k: v["order"] for k, v in submitted.items()}


def complete_at(hits, nvalues, order):
    seen = set()
    for rank, i in enumerate(order, 1):
        seen.update(hits[i])
        if len(seen) == nvalues:
            return rank
    return float("inf")


def minimum_hits(hits, nvalues):
    """Exact size of a smallest cover of the reference strings. Evaluation only."""
    groups = {frozenset(chunk) for chunk in hits if chunk}
    maximal = [chunk for chunk in groups if not any(chunk < other for other in groups)]
    by_value = {i: [chunk for chunk in maximal if i in chunk] for i in range(nvalues)}

    @cache
    def solve(uncovered):
        if not uncovered:
            return 0
        pivot = min(uncovered, key=lambda value: len(by_value[value]))
        # Some chunk covering the pivot must occur in every solution.
        return 1 + min((solve(uncovered - s) for s in by_value[pivot]), default=float("inf"))

    return solve(frozenset(range(nvalues)))


def changed_sources(keys, hits, covered, incomplete):
    """Collections supplying the strings missing from the incomplete prefix."""
    present = {j for i in incomplete for j in hits[i]}
    return tuple(sorted({keys[i].split(":", 1)[0] for i in covered
                         if any(j not in present for j in hits[i])}))


def evaluate(pools, labels, orders, depths, details):
    require(pools.keys() == labels.keys() == orders.keys(), "Mismatched pool IDs")
    runs = defaultdict(dict)
    scores = defaultdict(Counter)
    for k, topic in pools.items():
        label = labels[k]
        uid, n, hits = label["id"], label["nvalues"], label["hits"]
        m, route = topic["model"], topic["route"]
        order = orders[k]
        original = list(range(len(topic["keys"])))
        require(isinstance(order, list) and all(type(i) is int for i in order)
                and sorted(order) == original, f"Invalid permutation for {k}")
        require(len(hits) == len(original) and n > 0 and
                all(type(i) is int and 0 <= i < n for chunk in hits for i in chunk),
                f"Invalid value positions for {k}")
        require(m in MODELS and route in ROUTES and uid not in runs[m, route],
                f"Unexpected or repeated request for {k}")
        a = complete_at(hits, n, original)
        b = complete_at(hits, n, order)
        optimum = minimum_hits(hits, n)
        require((a <= len(original)) == (optimum <= len(original)) and optimum <= min(a, b),
                f"Invalid minimum cover for {k}")
        runs[m, route][uid] = (a <= len(original), label["exact"], label["extra"])
        for depth in depths:
            old, new = a <= depth, b <= depth
            score = scores[m, route, depth]
            score.update(original=int(old), proposed=int(new), attainable=int(optimum <= depth),
                         gains=int(new and not old), losses=int(old and not new))
            if old == new:
                continue
            good, bad = (order, original) if new else (original, order)
            sources = changed_sources(topic["keys"], hits, good[:depth], bad[:depth])
            score["plenary_gain"] += int(new and sources == ("t",))
            if new and route == "raw_source":
                plenary = {v for i in good[:depth] if topic["keys"][i].startswith("t:") for v in hits[i]}
                score["t_alone"] += int(len(plenary) == n)
            score["cr_loss"] += int(old and sources == (topic["wg"].lower() + "_cr_chunks",))
            if details:
                print(json.dumps(dict(pool=k, id=uid, model=m, route=route, depth=depth,
                                      change="gain" if new else "loss", sources=sources)), file=details)
    ids = runs[MODELS[0], ROUTES[0]].keys()
    require(len(ids) == 581 and all(runs[m, r].keys() == ids for m in MODELS for r in ROUTES),
            "Expected the same 581 questions for every reader and route")
    print("Prefix coverage on 581 nonempty questions per row")
    print("reader        route          k  original  proposed  gains  losses  attainable  plenary_gain  t_alone  cr_loss")
    for m in MODELS:
        for r in ROUTES:
            for depth in depths:
                c = scores[m, r, depth]
                print(f"{m:13} {r:12} {depth:3} {c['original']:9} {c['proposed']:9}"
                      f" {c['gains']:6} {c['losses']:7} {c['attainable']:11} {c['plenary_gain']:13} {c['t_alone']:8} {c['cr_loss']:8}")
    print("\nArchived answers on questions with complete value coverage in both inputs")
    print("reader        subset       n  text  keys  both  text_only  keys_only  neither  extra_text  extra_keys")
    for m in MODELS:
        text, keys = (runs[m, r] for r in ROUTES)
        common = {i for i in ids if text[i][0] and keys[i][0]}
        for name, selected in (("all", common), ("revision", {i for i in common if "-revision_chain-" in i})):
            a, b = ({i for i in selected if run[i][1]} for run in (text, keys))
            x, y = (sum(run[i][2] for i in selected) for run in (text, keys))
            print(f"{m:13} {name:9} {len(selected):4} {len(a):5} {len(b):5} {len(a & b):5}"
                  f" {len(a-b):10} {len(b-a):10} {len(selected-a-b):8} {x:11} {y:11}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=HERE, help="Directory containing the two .jsonl.gz files")
    parser.add_argument("--k", type=int, nargs="+", default=[1, 2, 4, 8, 12, 16], help="Positive prefix depths")
    parser.add_argument("--details", type=Path, help="Write changed questions and source groups to new JSONL")
    parser.add_argument("--priority", action="store_true", help="Place plenary or change request chunks first")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--orders", type=Path, help="JSONL with pool and order fields")
    group.add_argument("--write-orders", type=Path, help="Write baseline JSONL without reading judgments")
    args = parser.parse_args()
    if min(args.k) < 1 or len(set(args.k)) != len(args.k):
        parser.error("Use distinct positive depths")
    pools = checked(args.data / "pools.jsonl.gz")
    if args.priority and args.orders:
        parser.error("Choose one of --orders and --priority")
    orders = ({k: priority_order(row) for k, row in pools.items()} if args.priority
              else orders_for(pools, args.orders))
    if args.write_orders and args.details:
        parser.error("--details requires scoring. Omit --write-orders.")
    if args.write_orders and args.write_orders.suffix == ".gz":
        parser.error("--write-orders writes uncompressed JSONL. Use a .jsonl extension.")
    if args.write_orders:
        with args.write_orders.open("x", encoding="utf-8") as out:
            for k, order in orders.items():
                print(json.dumps({"pool": k, "order": order}), file=out)
        return
    print("Comparison order:", "custom" if args.orders else "priority" if args.priority else "round robin")
    labels = checked(args.data / "judgments.jsonl.gz")
    if args.details:
        with args.details.open("x", encoding="utf-8") as out:
            evaluate(pools, labels, orders, args.k, out)
    else:
        evaluate(pools, labels, orders, args.k, None)


if __name__ == "__main__":
    main()
