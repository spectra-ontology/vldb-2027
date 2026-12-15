"""Describe fixed-question session variation and the sampling frame of Table 10."""
import json
from random import Random
from statistics import median

from session_pairs import ARMS, HERE, PACKS, REPS, load, read, require

DRAWS = 10_000
SEED = 503580
ROOT = HERE.parents[2]


def sample_sizes():
    selected = read(ROOT / "studies/matched_domains/frozen/selection.json")
    sizes = {}
    for suite, prefix, total in (("main", "items_final", 667), ("extension", "headroom", 297)):
        by_id = {}
        for split in ("core", "ran5"):
            path = ROOT / "benchmark" / prefix / "gate" / split / "chain_items_admitted.jsonl"
            for item in map(json.loads, path.read_bytes().splitlines()):
                require(item["id"] not in by_id, "Duplicate question")
                by_id[item["id"]] = len(item["gold"])
        ids = {s["selectedId"] for s in selected if s["suite"] == suite}
        require(len(by_id) == total and ids <= by_id.keys(), suite)
        sizes[suite] = {"available": len(by_id), "selected": len(ids),
                        "medianRowsAvailable": median(by_id.values()),
                        "medianRowsSelected": median(by_id[i] for i in ids)}
    return sizes


def main():
    items, _, scores, reasons = load(HERE.parent)
    groups = [[i for i, (_, f, _) in items.items() if (f in PACKS) == is_pack]
              for is_pack in (False, True)]
    strata = sorted({s[:3] for s in scores})
    require(len(strata) == 48 and list(map(len, groups)) == [40, 10], "Design")
    values = []
    for setting in strata:
        sessions = []
        for rep in REPS:
            keys = [setting + (rep, arm) for arm in ARMS]
            totals = [tuple(sum(scores[key][i] for i in subset) for subset in groups)
                      for key in keys]
            sessions.append((*totals, any(reasons[key] for key in keys)))
        values.append(sessions)
    result = {"questions": sample_sizes(), "draws": DRAWS, "seed": SEED}
    for j, name in enumerate(("decision", "pack")):
        result[name] = {}
        for excluded, group in ((None, "full"), (False, "retained"), (True, "excluded")):
            observations = [(left[j], right[j]) for rows in values for left, right, bad in rows
                            if excluded is None or bad == excluded]
            result[name][group] = {"pairs": len(observations),
                                   "schema": sum(x for x, y in observations),
                                   "lists": sum(y for x, y in observations),
                                   "improved": sum(y > x for x, y in observations),
                                   "tied": sum(y == x for x, y in observations),
                                   "declined": sum(y < x for x, y in observations)}
    # A run letter indexes position, not a shared random seed. Keep the whole
    # session intact and resample the two arms separately within each setting.
    rng = Random(SEED)
    differences = [[], []]
    for _ in range(DRAWS):
        decision = pack = 0
        for rows in values:
            for _ in REPS:
                a = rows[int(rng.random() * 10)][0]
                b = rows[int(rng.random() * 10)][1]
                decision += b[0] - a[0]
                pack += b[1] - a[1]
        differences[0].append(decision)
        differences[1].append(pack)
    for j, name in enumerate(("decision", "pack")):
        scale = len(strata) * len(REPS) * len(groups[j])
        differences[j].sort()
        result[name]["central95pp"] = [round(100 * differences[j][i] / scale, 5)
                                       for i in (249, 9749)]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
