"""Reconstruct two matched comparisons and diagnose residual numbering cues."""
from argparse import ArgumentParser
from collections import defaultdict, Counter
from functools import lru_cache
import json
import os
from pathlib import Path
from statistics import median

from check import ABS, HERE, gate, indexed, match, read, require


def suffix(doc):
    return int(doc[5:])


def closest(left, right):
    """Maximum-cardinality 1:1 matching, then minimum absolute serial distance.

    For one-dimensional distance, uncrossing two links never increases cost.
    Match the smaller side in order to a subsequence of the larger side.
    Break ties by the lexicographically first tuple of document pairs.
    """
    swap = len(left) > len(right)
    a, b = (right, left) if swap else (left, right)
    a, b = (sorted(items, key=suffix) for items in (a, b))

    @lru_cache(None)
    def optimum(i, j):
        if i == len(a):
            return 0, ()
        cost, pairs = optimum(i+1, j+1)
        pair = (b[j], a[i]) if swap else (a[i], b[j])
        best = (cost + abs(suffix(a[i])-suffix(b[j])), (pair,) + pairs)
        if len(a)-i < len(b)-j:
            best = min(best, optimum(i, j+1))
        return best

    return optimum(0, 0)[1]


def diagnostic(pairs):
    """Predict each document from the nearest serial in the other pairs."""
    rows = [(i, doc, label) for i, pair in enumerate(pairs) for label, doc in enumerate(pair)]
    require(len(set(d for _, d, _ in rows)) == len(rows), "Reused document")
    hits = Counter()
    traces = []
    for i, doc, label in rows:
        candidates = [(abs(suffix(doc)-suffix(other)), suffix(other), other, val)
                      for j, other, val in rows if i != j and doc[:5] == other[:5]]
        require(candidates, doc)
        distance, _, neighbor, guess = min(candidates)
        hits[doc[:5]] += int(guess == label)
        traces.append(dict(document=doc, neighbor=neighbor, distance=distance, correct=guess == label))
    return dict(correct=sum(hits.values()), n=len(rows), correctByPrefix=dict(hits),
                medianPairGap=median(abs(suffix(a)-suffix(b)) for a, b in pairs),
                pairs=[dict(insufficient=a, none=b) for a, b in pairs], heldOut=traces)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, help="Also verify the selected report evidence locally.")
    parser.add_argument("--out", type=Path, help="Write to a new file instead of comparing the released receipt.")
    args = parser.parse_args()
    out = args.out.resolve() if args.out else None
    root = args.source_root.resolve() if args.source_root else None
    if root:
        os.chdir(root)
    by_year, by_meeting, counts, meetings = [], [], {}, {}

    def visit(prefix, db, ctx, anchors, eligible):
        pools = defaultdict(lambda: [[], []])
        controls = ["tdoc:" + d["document"] for d in eligible]
        for side, ids in enumerate((anchors, controls)):
            for identifier in ids:
                choices = gate.usable_decisions(db, identifier)
                require(len(choices) == 1, identifier)
                meeting = choices[0][1]
                doc = gate.bare(identifier)
                require(doc.startswith(prefix) and doc not in meetings and meeting, doc)
                meetings[doc] = meeting
                pools[meeting][side].append(doc)
        for meeting, (left, right) in sorted(pools.items()):
            pairs = closest(left, right)
            require(len(pairs) == min(len(left), len(right)), meeting)
            counts[prefix + "/" + meeting] = dict(insufficient=len(left), none=len(right), pairs=len(pairs))
            by_meeting.extend(pairs)
            if root:
                for _, control in pairs:
                    identifier = "tdoc:" + control
                    item = gate.build_item(identifier, gate.judge(db, identifier, ctx), ctx)
                    for entry in item["evidence"]:
                        require((root / entry["path"]).resolve().is_relative_to(root), control)
                    require(not gate.check_item(db, item, ctx), control)

    original = []
    for wg in ("RAN3", "RAN4"):
        items = list(indexed(ABS / wg / "abstention_items_admitted.jsonl").values())
        _, pairs = match(wg, items, root, visit_pool=visit)
        original.extend(pairs)
        by_year.extend((p["insufficient"]["document"], p["none"]["document"]) for p in pairs)
    require(original == read(HERE / "pairs.json"), "Year-pair reconstruction")
    require(all(meetings[a] == meetings[b] for a, b in by_meeting), "Decision meeting mismatch")
    kept = {a for a, b in by_meeting}
    fixed = [(a, b) for a, b in by_year if a in kept]
    require(len(fixed) == len(by_meeting), "Unmatched anchor")
    result = {"poolsByYearAndMeeting": counts, "original": diagnostic(by_year),
              "sameAnchorsOriginalControls": diagnostic(fixed),
              "sameMeetingNearestControls": diagnostic(by_meeting),
              "sharedControls": len({b for a,b in fixed} & {b for a,b in by_meeting}),
              "selectedMeetings": {d:meetings[d] for pair in by_meeting for d in pair}}
    if out:
        with out.open("x") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
            f.write("\n")
    else:
        require(read(HERE / "serials.json") == result, "Serial diagnostic differs")
    for k, v in result.items():
        if isinstance(v, dict) and "correct" in v:
            print(k, v["correct"], "/", v["n"], "median absolute serial gap", v["medianPairGap"])


if __name__ == "__main__":
    main()
