"""Build Table 10 and check the Claude high export from archived scores.

This command reads the delivered files, run index and stored exact-match flags.
It does not execute any submitted query or invoke a scorer.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
CONDITIONS = ("schema_only", "schema_domains")
PACK = {"pack_lookup", "pack_lookup_empty"}
REPETITIONS = set("ABCDEFGHIJ")


def read(path):
    return json.loads(path.read_bytes())


def rows(name):
    with gzip.open(HERE / name, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def build():
    prior = read(HERE.parent / "paired_table" / "results.json")
    comparison = read(HERE / "effort_comparison.json")["efforts"]["high"]
    runs = {r["run"]: r for r in read(HERE / "high_runs.json")}
    submissions = set()
    for saved in rows("high_submissions.jsonl.gz"):
        rid = saved["run"]
        observed = hashlib.sha256(saved["response"].encode("utf-8")).hexdigest()
        check(rid not in submissions and observed == runs[rid]["responseSha256"], rid)
        submissions.add(rid)
    check(len(runs) == 560 and submissions == set(runs), "High delivery coverage")

    scores = defaultdict(dict)
    families = {}
    for row in rows("claude-high.jsonl.gz"):
        rid, ident = row["run"], row["id"]
        check(ident not in scores[rid] and row["identityExact"] in (0, 1), (rid, ident))
        scores[rid][ident] = row["identityExact"]
        if runs[rid]["study"] == "matched50":
            check(families.setdefault(ident, row["family"]) == row["family"], ident)
    check(len(families) == 50 and set(scores) == submissions, "High observation coverage")

    matched = defaultdict(dict)
    full = Counter()
    for rid, run in runs.items():
        check(run["assigned"] == len(scores[rid]) and run["effort"] == "high", rid)
        key = (run["model"], run["language"], run["repetition"])
        if run["study"] == "full667":
            full[key] += sum(scores[rid].values())
        else:
            check(run["study"] == "matched50" and set(scores[rid]) == set(families), rid)
            cell = matched[run["model"], run["language"], run["condition"]]
            check(run["repetition"] not in cell, rid)
            cell[run["repetition"]] = rid
    repeats = read(HERE / "full_repetitions.json")["high"]
    expected_full = {(r["requestedModel"], r["language"], rep["repetition"]): rep["exact"]
                     for r in repeats for rep in r["repetitions"]}
    check(len(expected_full) == 80 and dict(full) == expected_full, "Full-workload repetition totals")

    table = [{k: c[k] for k in ("platform", "model", "effort", "language", "conditions", "change")}
             for c in prior["contrasts"]]
    family_sums = {k: dict(v) for k, v in prior["byFamily"].items()}
    for model, language in sorted({(m, lang) for m, lang, _ in matched}):
        conditions = {}
        for condition in CONDITIONS:
            group = matched[model, language, condition]
            check(set(group) == REPETITIONS, (model, language, condition))
            expected = comparison["matched50"]["|".join((model, language, condition))]["perRepetition"]
            for rep, rid in group.items():
                check(sum(scores[rid].values()) == expected[rep], rid)
            by_item = Counter()
            for rid in group.values():
                by_item.update(scores[rid])
            conditions[condition] = {"assigned": 500, "exact": sum(by_item.values()),
                                     "exactAllTen": sum(n == 10 for n in by_item.values())}
            for ident, n in by_item.items():
                family = families[ident]
                pooled = "both_pack_lookup_families" if family in PACK else "other_eight_families"
                for label in (family, pooled):
                    family_sums[label][condition] += n
                    if condition == CONDITIONS[0]:
                        family_sums[label]["assignedPerInput"] += 10
        delta = {k: conditions["schema_domains"][k] - conditions["schema_only"][k]
                 for k in ("exact", "exactAllTen")}
        table.append({"platform": "Claude", "model": model, "effort": "high",
                      "language": language, "conditions": conditions, "change": delta})
    keys = {(r["platform"], r["model"], r["effort"], r["language"]) for r in table}
    check(len(table) == len(keys) == 48, "Expected 48 distinct settings")
    return {"settings": len(table), "assignments": sum(c["assigned"] for r in table for c in r["conditions"].values()),
            "contrasts": table, "byFamily": family_sums}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare to the packaged paper table")
    args = parser.parse_args()
    result = build()
    if args.check:
        check(result == read(HERE / "matched_table.json"), "Stored paper table differs")
        print("Verified all 48 settings and 48,000 matched assignments using archived scores.")
    else:
        print(json.dumps(result, indent=2))
