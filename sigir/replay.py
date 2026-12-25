"""Score a permutation of each SPECTRA reader input using only the two small data files.

python3 replay.py
python3 replay.py --priority --k 8
python3 replay.py --bm25 --k 8
python3 replay.py --bm25 --short-first wg --k 4 8 --outcomes scores.jsonl
python3 replay.py --write-folds folds.jsonl
python3 replay.py --write-orders example.jsonl
python3 replay.py --orders example.jsonl --k 4 8 12
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import gzip
import hashlib
import io
from itertools import zip_longest
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Hash the decompressed JSONL so that different gzip implementations can reproduce it.
SHA256 = {
    "pools.jsonl.gz": "eeb0f7921b570d5200e7ec12950b5d533c69f88cec95d979016243e8282fb844",
    "judgments.jsonl.gz": "d8b5161179a55005ce08134b64fb46ee80415eb2d090dc83e70c1f4be7c8ee2a",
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


def bm25_order(topic, k1=1.2, b=0.75):
    """BM25 over each input separately, with the Lucene IDF and one vote per distinct term."""
    features = topic["lexical"]
    n = len(features)
    require(n == len(topic["keys"]), "Expected one length and term histogram per passage")
    if not n:
        return []
    avg = sum(row[0] for row in features) / n
    if not avg:
        return list(range(n))
    df = Counter(j for row in features for j, _ in row[1:])
    idf = {j: math.log1p((n - d + 0.5) / (d + 0.5)) for j, d in df.items()}

    def score(i):
        length, *counts = features[i]
        norm = k1 * (1 - b + b * length / avg)
        return math.fsum(idf[j] * (k1 + 1) * count / (norm + count) for j, count in counts)

    # The original order breaks ties.
    return sorted(range(n), key=score, reverse=True)


def short_first(topic, order, source):
    """Reorder within selected sources only, retaining BM25 order for equal lengths."""
    if topic["route"] != "raw_source":
        return order
    result = order.copy()
    prefixes = {"wg": ["w:"], "plenary": ["t:"], "both": ["w:", "t:"]}
    for prefix in prefixes[source]:
        slots = [r for r, i in enumerate(order) if topic["keys"][i].startswith(prefix)]
        passages = sorted((order[r] for r in slots), key=lambda i: topic["lexical"][i][0])
        for rank, i in zip(slots, passages, strict=True):
            result[rank] = i
    return result


def folds(pools):
    """Keep a question's four views together. Remove training questions sharing test keys."""
    keys = defaultdict(set)
    questions = {}
    for k, p in pools.items():
        q = (p["wg"], p["question"])
        questions[k] = q
        keys[q].update(p["keys"])
    for wg in sorted({q[0] for q in keys}):
        held = set().union(*(v for q, v in keys.items() if q[0] == wg))
        fold = {"held_out": wg, "train": [], "test": [], "excluded": []}
        for k in sorted(questions):
            q = questions[k]
            part = "test" if q[0] == wg else "train" if keys[q].isdisjoint(held) else "excluded"
            fold[part].append(k)
        yield fold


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


def cited_at(cited, order):
    """First depth with a passage from every resolution referenced by the item."""
    ranks = {position: rank for rank, position in enumerate(order, 1)}
    return max(min((ranks[i] for i in positions), default=float("inf"))
               for positions in cited.values())


def joint_minimum(hits, nvalues, citations):
    """Treat each required resolution as another target for exact set cover."""
    augmented = [list(row) for row in hits]
    for j, positions in enumerate(citations.values(), nvalues):
        for i in positions:
            augmented[i].append(j)
    return minimum_hits(augmented, nvalues + len(citations))


def source_splits(keys):
    """All allocations of the first eight positions, backfilling either shortfall."""
    wg = [i for i, key in enumerate(keys) if key.startswith("w:")]
    plenary = [i for i, key in enumerate(keys) if key.startswith("t:")]
    require(len(wg) + len(plenary) == len(keys), "Unknown source group")
    for slots in range(9):
        w = min(len(wg), max(slots, 8 - len(plenary)))
        yield slots, wg[:w] + plenary[:8-w]


def prefix_status(value_rank, citation_rank, needed, depth):
    """Distinguish a missing target in the pool from one missed by the prefix."""
    if math.isinf(needed):
        return "outside"
    if needed > depth:
        return "slots"
    if value_rank > depth:
        return "both" if citation_rank > depth else "values"
    return "citations" if citation_rank > depth else "joint"


def replacement(order, hits, n, refs):
    """Return a sufficient single change to the top four, if one exists. Uses judgments."""
    for add in order[4:]:
        for drop in order[:4]:
            selected = (set(order[:4]) - {drop}) | {add}
            if (all(selected.intersection(ids) for ids in refs.values())
                    and len({v for i in selected for v in hits[i]}) == n):
                return [drop, add]
    return None


def finite(rank):
    return None if math.isinf(rank) else rank


def outcome(order, depth, a, ca, hits, n, refs):
    prefix = order[:depth]
    present = {j for i in prefix for j in hits[i]}
    return dict(order=prefix, values_at=finite(a), cited_at=finite(ca), joint_at=finite(max(a, ca)),
                missing_values=sorted(set(range(n)) - present),
                missing_citations=sorted(k for k, ids in refs.items() if set(prefix).isdisjoint(ids)))


def evaluate(pools, labels, orders, depths, details, ranking="comparison order", outcomes=None):
    require(pools.keys() == labels.keys() == orders.keys(), "Mismatched pool IDs")
    runs = defaultdict(dict)
    scores = defaultdict(Counter)
    splits = defaultdict(Counter)
    paired = defaultdict(Counter)
    status = defaultdict(Counter)
    families = defaultdict(Counter)
    references = {}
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
        refs = label["cited"]
        require(bool(refs) == ("disposition" in topic["fields"]), f"Check citations for {k}")
        ca = cited_at(refs, original) if refs else float("inf")
        cb = cited_at(refs, order) if refs else float("inf")
        needed = float("inf")
        swap = None
        if refs:
            citations = frozenset(refs)
            require(references.setdefault(uid, citations) == citations, f"Inconsistent citations for {uid}")
            needed = joint_minimum(hits, n, refs)
            require((needed <= len(original)) == (max(a, ca) <= len(original))
                    and needed <= min(max(a, ca), max(b, cb)), f"Invalid joint cover for {k}")
            family = uid.split("-", 2)[1]
            families[m, family][route] += int(max(a, ca) <= len(original))
            if route == "raw_source":
                families[m, family]["n"] += 1
            if 4 in depths:
                reason = prefix_status(b, cb, needed, 4)
                if reason in {"citations", "values", "both"} and (route == "raw_source" or outcomes):
                    swap = replacement(order, hits, n, refs)
                if route == "raw_source":
                    status[m][reason] += 1
                    if reason == "citations" and swap:
                        scores[m, route, 4].update(single_change=1, still_missing=int(cb > 8))
            if route == "raw_source" and 8 in depths:
                attainable_split = False
                for slots, indices in source_splits(topic["keys"]):
                    values = len({j for i in indices for j in hits[i]}) == n
                    resolutions = all(set(indices).intersection(ix) for ix in refs.values())
                    if slots == 1 and values and b <= 8:
                        paired[m][resolutions, cb <= 8] += 1
                    joint = values and resolutions
                    wg_count = sum(topic["keys"][i].startswith("w:") for i in indices)
                    as_requested = len(indices) == 8 and wg_count == slots
                    splits[m, slots].update(values=int(values), cited=int(resolutions), joint=int(joint),
                                            as_requested=int(as_requested),
                                            joint_as_requested=int(joint and as_requested))
                    attainable_split |= joint
                proposed_joint = max(b, cb) <= 8
                splits[m, "any"].update(joint=int(attainable_split),
                                        shared=int(proposed_joint and attainable_split),
                                        split_only=int(attainable_split and not proposed_joint),
                                        proposed_only=int(proposed_joint and not attainable_split))
        runs[m, route][uid] = (a <= len(original), label["exact"], label["extra"],
                               optimum == 1, bool(refs), ca <= len(original))
        for depth in depths:
            old, new = a <= depth, b <= depth
            score = scores[m, route, depth]
            score.update(original=int(old), proposed=int(new), attainable=int(optimum <= depth),
                         gains=int(new and not old), losses=int(old and not new))
            if refs:
                score.update(cited_old=int(ca <= depth), cited_new=int(cb <= depth),
                             joint_old=int(max(a, ca) <= depth), joint_new=int(max(b, cb) <= depth),
                             values_old=int(old), values_new=int(new), joint_limit=int(needed <= depth))
            if outcomes is not None:
                row = dict(pool=k, id=uid, depth=depth, model=m, route=route, decision=bool(refs),
                           minimum_values=finite(optimum), minimum_joint=finite(needed),
                           original=outcome(original, depth, a, ca, hits, n, refs),
                           proposed=outcome(order, depth, b, cb, hits, n, refs),
                           replacement=swap if depth == 4 else None)
                print(json.dumps(row, allow_nan=False), file=outcomes)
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
        decision = {i for i in ids if text[i][4]}
        require(len(decision) == 481 and decision == {i for i in ids if keys[i][4]}, "Decision inventory")
        subsets = {
            "all": common,
            "revision": {i for i in common if "-revision_chain-" in i},
            "single": {i for i in common if text[i][3] and keys[i][3]},
            "decision": common & decision,
            "cited": {i for i in common if text[i][5] and keys[i][5]},
        }
        for name, selected in subsets.items():
            a, b = ({i for i in selected if run[i][1]} for run in (text, keys))
            x, y = (sum(run[i][2] for i in selected) for run in (text, keys))
            print(f"{m:13} {name:9} {len(selected):4} {len(a):5} {len(b):5} {len(a & b):5}"
                  f" {len(a-b):10} {len(b-a):10} {len(selected-a-b):8} {x:11} {y:11}")

    print("\nCoverage on 481 decision questions (old = archived, new = comparison order)")
    print("reader        route          k    values old/new   cited old/new   joint old/new   joint limit")
    for m in MODELS:
        for r in ROUTES:
            for depth in depths:
                c = scores[m, r, depth]
                print(f"{m:13} {r:12} {depth:3} "
                      f"{c['values_old']:11} / {c['values_new']:3}"
                      f"{c['cited_old']:9} / {c['cited_new']:3}"
                      f"{c['joint_old']:9} / {c['joint_new']:3} {c['joint_limit']:12}")
            run = runs[m, r]
            full = [sum(v[4] and v[0] for v in run.values()), sum(v[5] for v in run.values()),
                    sum(v[5] and v[0] for v in run.values())]
            print(f"{m:13} {r:12} all {full[0]:11} / {full[0]:3}{full[1]:9} / {full[1]:3}"
                  f"{full[2]:9} / {full[2]:3} {full[2]:12}")

    if 8 in depths:
        print("\nTarget source splits at depth eight on 481 decision questions (source text)")
        print("Each source fills vacancies left by the other. As requested = actual split matches target.")
        print("reader          WG  plenary   values   cited   joint   as requested   joint as requested")
        for m in MODELS:
            for slots in range(9):
                c = splits[m, slots]
                print(f"{m:13} {slots:4} {8-slots:8} {c['values']:8} {c['cited']:7} {c['joint']:7} "
                      f"{c['as_requested']:14} {c['joint_as_requested']:20}")
            c = splits[m, "any"]
            print(f"{m:13} any allocation per question {c['joint']:7}")
            print(f"  Joint coverage, any allocation vs comparison order: shared {c['shared']}, "
                  f"allocation only {c['split_only']}, comparison only {c['proposed_only']}")

        print(f"\nSource text at k=8: 1 WG / 7 plenary with backfill vs {ranking}")
        print("Both rankings contain all values. Columns count coverage of all cited resolutions.")
        print("reader           n   both   comparison_only   split_only   neither")
        for m in MODELS:
            p = paired[m]
            print(f"{m:13} {sum(p.values()):4} {p[True, True]:6} {p[False, True]:17}"
                  f" {p[True, False]:12} {p[False, False]:9}")

    if 4 in depths:
        print(f"\nSource text at k=4: {ranking}, mutually exclusive outcomes on 481 decision questions")
        print("For the three missing-target columns, a different top four from the same pool covers both targets.")
        print("More slots = feasible in this pool at greater depth. Outside = additional candidates needed.")
        print("reader         joint   missing_citations   missing_values   missing_both   more_slots   outside")
        for m in MODELS:
            s = status[m]
            require(sum(s.values()) == 481, "Expected one outcome per decision question")
            totals = scores[m, "raw_source", 4]
            require(s["joint"] == totals["joint_new"] and
                    s["citations"] + s["values"] + s["both"] == totals["joint_limit"] - s["joint"],
                    "Mismatch between top-four outcomes and the joint coverage totals")
            print(f"{m:13} {s['joint']:6} {s['citations']:19} {s['values']:16} {s['both']:14}"
                  f" {s['slots']:12} {s['outside']:9}")

        print("\nAmong missing_citations above, one substitution suffices at k=4 (uses judgments)")
        print("reader         single_change   of_which_still_missing_at_8_in_comparison_order")
        for m in MODELS:
            c = scores[m, "raw_source", 4]
            print(f"{m:13} {c['single_change']:13} {c['still_missing']:13}")

    print("\nAll values and cited resolutions in the complete archived input (decision questions)")
    print("reader        family                n   raw_source   hopkey")
    for m in MODELS:
        for family in ("disposition_pack", "full_chain", "pack_origin", "revision_chain", "clause_history"):
            c = families[m, family]
            print(f"{m:13} {family:18} {c['n']:4} {c['raw_source']:12} {c['hopkey']:8}")

    revisions = [c for uid, c in references.items() if "-revision_chain-" in uid]
    print(f"\n{sum(map(len, references.values()))} question-resolution pairs on {len(references)} questions")
    print(f"Revision questions with multiple cited resolutions: {sum(len(c) > 1 for c in revisions)}/{len(revisions)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=HERE, help="Directory containing the two .jsonl.gz files")
    parser.add_argument("--k", type=int, nargs="+", default=[1, 2, 4, 8, 12, 16], help="Positive prefix depths")
    parser.add_argument("--details", type=Path, help="Write changed questions and source groups to new JSONL")
    parser.add_argument("--outcomes", type=Path, help="Write all per-depth results to new JSONL")
    parser.add_argument("--short-first", choices=["wg", "plenary", "both"],
                        help="With --bm25, sort selected source text by length at fixed source positions")
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--bm25", action="store_true", help="Rerank by BM25 within each pool")
    baseline.add_argument("--priority", action="store_true", help="Place plenary or change request chunks first")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--orders", type=Path, help="JSONL with pool and order fields")
    group.add_argument("--write-orders", type=Path, help="Write baseline JSONL without reading judgments")
    group.add_argument("--write-folds", type=Path, help="Write five held-out WG splits without judgments")
    args = parser.parse_args()
    if min(args.k) < 1 or len(set(args.k)) != len(args.k):
        parser.error("Use distinct positive depths")
    paths = [p for p in (args.write_folds, args.write_orders, args.details, args.outcomes) if p]
    if any(p.suffix == ".gz" for p in paths):
        parser.error("Outputs are uncompressed JSONL. Use .jsonl instead of .gz.")
    if len({p.resolve() for p in paths}) != len(paths) or any(p.exists() or p.is_symlink() for p in paths):
        parser.error("Provide a distinct, new path for each output.")
    if (args.write_orders or args.write_folds) and (args.details or args.outcomes):
        parser.error("--details and --outcomes require scoring.")
    if args.write_folds and (args.bm25 or args.priority):
        parser.error("Fold generation does not use a ranking.")
    if args.short_first and not args.bm25:
        parser.error("--short-first requires --bm25.")
    pools = checked(args.data / "pools.jsonl.gz")
    if args.write_folds:
        with args.write_folds.open("x", encoding="utf-8") as out:
            for fold in folds(pools):
                print(json.dumps(fold), file=out)
        return
    if (args.priority or args.bm25) and args.orders:
        parser.error("Use --orders alone to score your own ranking.")
    if args.bm25 or args.priority:
        method = bm25_order if args.bm25 else priority_order
        name = "BM25 within pool" if args.bm25 else "priority"
        orders = {k: method(row) for k, row in pools.items()}
        if args.short_first:
            name += f", shorter passages first ({args.short_first}, source text only)"
            orders = {k: short_first(p, orders[k], args.short_first) for k, p in pools.items()}
    else:
        name = "custom" if args.orders else "round robin"
        orders = orders_for(pools, args.orders)
    if args.write_orders:
        with args.write_orders.open("x", encoding="utf-8") as out:
            for k, order in orders.items():
                print(json.dumps({"pool": k, "order": order}), file=out)
        return
    print("Comparison order:", name)
    labels = checked(args.data / "judgments.jsonl.gz")
    details = io.StringIO() if args.details else None
    outcomes = io.StringIO() if args.outcomes else None
    evaluate(pools, labels, orders, args.k, details, name, outcomes)
    for path, data in [(args.details, details), (args.outcomes, outcomes)]:
        if path:
            with path.open("x", encoding="utf-8") as out:
                out.write(data.getvalue())


if __name__ == "__main__":
    main()
