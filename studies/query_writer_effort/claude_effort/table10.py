"""Reconstruct Table 10 from archived question-level exact-match flags.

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
REPLICATION = {f"R{i:02d}" for i in range(1, 11)}
SETTING = ("platform", "model", "effort", "language")
LUNA = ("Codex", "gpt-6-luna", "low", "cypher")


def read(path):
    return json.loads(path.read_bytes())


def rows(name):
    with gzip.open(HERE / name, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def setting(entry):
    return tuple(entry[k] for k in SETTING)


def summarize(key, run_ids, scores, families, family_sums=None):
    """Pool ten repetitions per input, retaining zero-score assignments."""
    conditions = {}
    for condition in CONDITIONS:
        by_item = Counter()
        ids = run_ids[condition]
        check(len(ids) == len(set(ids)) == 10, (key, condition))
        for rid in ids:
            check(scores[rid].keys() == families.keys(), ("Question coverage", rid))
            by_item.update(scores[rid])
        conditions[condition] = {"assigned": len(ids) * len(by_item), "exact": sum(by_item.values()),
                                 "exactAllTen": sum(n == 10 for n in by_item.values())}
        if family_sums is not None:
            for ident, n in by_item.items():
                family = families[ident]
                pooled = "both_pack_lookup_families" if family in PACK else "other_eight_families"
                for label in (family, pooled):
                    family_sums[label][condition] += n
                    if condition == CONDITIONS[0]:
                        family_sums[label]["assignedPerInput"] += len(ids)
    delta = {k: conditions["schema_domains"][k] - conditions["schema_only"][k]
             for k in ("exact", "exactAllTen")}
    return {**dict(zip(SETTING, key)), "conditions": conditions, "change": delta}


def earlier_settings(prior, families):
    # Read the A–J grid and the separate paired replication. Only run IDs
    # designated in the paired table contribute to the paper's family totals.
    grid = defaultdict(lambda: defaultdict(dict))
    runs = {}
    packets = {}
    for index in ("codex-runs.json", "claude-runs.json", "paired_table/runs.json"):
        replication = index.startswith("paired_table/")
        for run in read(HERE.parent / index):
            if run["study"] != "matched50":
                continue
            key = setting(run)
            rid, condition, rep = run["run"], run["condition"], run["repetition"]
            check(run["assigned"] == 50 and condition in CONDITIONS and rid not in runs, rid)
            check((key == LUNA and rep in REPLICATION) if replication else rep in REPETITIONS, rid)
            packet = (run["language"], condition)
            check(packets.setdefault(packet, run["packetSha256"]) == run["packetSha256"], rid)
            cell = grid[key][condition]
            check(rep not in cell, ("Repeated session", rid))
            cell[rep] = rid
            runs[rid] = run
    check(len(runs) == 820 and len(grid) == 40, "Original and replication session inventory")

    scores = defaultdict(dict)
    paths = sorted(HERE.parent.glob("*.jsonl.gz"))
    for path in [*paths, HERE.parent / "paired_table/observations.jsonl.gz"]:
        for row in rows(path):
            rid, ident = row["run"], row["id"]
            if rid not in runs:
                check("matched50" not in rid and path.parent == HERE.parent, ("Unknown run", rid))
                continue
            run = runs[rid]
            expected = run.get("resultFile", f"claude-{run['effort']}.jsonl.gz")
            check(path.name == expected and families[ident] == row["family"], (rid, ident))
            check(ident not in scores[rid] and row["identityExact"] in (0, 1), (rid, ident))
            scores[rid][ident] = row["identityExact"]
    check(scores.keys() == runs.keys(), "Original and replication observation coverage")

    # Check the original ten pairs for every setting, including Luna A–J.
    cells = [r for r in read(HERE.parent / "results.json")["cells"] if r["study"] == "matched50"]
    original = {(setting(r), r["condition"]): r for r in cells}
    check(len(cells) == len(original) == 80, "Original input totals")
    labels = sorted(set(families.values())) + ["both_pack_lookup_families", "other_eight_families"]
    family_sums = {k: {"assignedPerInput": 0, "schema_only": 0, "schema_domains": 0} for k in labels}
    table = []
    for contrast in prior["contrasts"]:
        key = setting(contrast)
        group = grid[key]
        check(set(group) == set(CONDITIONS), key)
        for condition in CONDITIONS:
            expected = REPETITIONS | REPLICATION if key == LUNA else REPETITIONS
            check(set(group[condition]) == expected, (key, condition))
        original_ids = {c: [group[c][rep] for rep in sorted(REPETITIONS)] for c in CONDITIONS}
        baseline = summarize(key, original_ids, scores, families)
        for condition, totals in baseline["conditions"].items():
            cell = original[key, condition]
            check(totals == {"assigned": cell["assigned"], "exact": cell["identityExact"],
                             "exactAllTen": cell["exactAllTen"]}, ("A–J totals", key, condition))

        reps = sorted(REPLICATION if key == LUNA else REPETITIONS)
        expected_ids = {c: [group[c][rep] for rep in reps] for c in CONDITIONS}
        check(contrast["repetitions"] == reps and contrast["runIds"] == expected_ids, ("Run IDs", key))
        check(contrast["cohort"] == ("replacement" if key == LUNA else "original"), ("Cohort", key))
        record = summarize(key, contrast["runIds"], scores, families, family_sums)
        check(all(record[k] == contrast[k] for k in record), ("Paired totals", key))
        table.append(record)
    check(len(table) == 40 and {setting(r) for r in table} == grid.keys(), "Earlier 40 settings")
    check(family_sums == prior["byFamily"], "Earlier family totals")
    return table, family_sums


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

    table, family_sums = earlier_settings(prior, families)
    for model, language in sorted({(m, lang) for m, lang, _ in matched}):
        run_ids = {}
        for condition in CONDITIONS:
            group = matched[model, language, condition]
            check(set(group) == REPETITIONS, (model, language, condition))
            expected = comparison["matched50"]["|".join((model, language, condition))]["perRepetition"]
            for rep, rid in group.items():
                check(sum(scores[rid].values()) == expected[rep], rid)
            run_ids[condition] = list(group.values())
        table.append(summarize(("Claude", model, "high", language), run_ids, scores, families, family_sums))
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
