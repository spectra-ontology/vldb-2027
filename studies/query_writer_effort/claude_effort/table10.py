"""Reconstruct Table 10 from archived question-level exact-match flags.

Use the first ten repetitions for every setting. Check the later, paired
Luna replication separately against its archived run IDs and results.
This verifier reads archived scores without executing or rescoring queries.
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


def store_matched(row, scores, missing):
    """Use the archived status to separate absent queries from execution errors."""
    rid, ident = row["run"], row["id"]
    status = row["status"]
    check(status in {"scored", "execution_error", "missing"}, (rid, ident, status))
    check((status == "missing") == (row["query"] is None), (rid, ident, status))
    check(ident not in scores[rid] and row["identityExact"] in (0, 1), (rid, ident))
    check(status == "scored" or row["identityExact"] == 0, (rid, ident, status))
    scores[rid][ident] = row["identityExact"]
    if status == "missing":
        missing.add((rid, ident))


def family_totals(families):
    labels = sorted(set(families.values())) + ["both_pack_lookup_families", "other_eight_families"]
    return {k: {"assignedPerInput": 0, "schema_only": 0, "schema_domains": 0} for k in labels}


def group_counts(run_ids, scores, missing, families, submitted_only=False):
    """Pair by repetition and question. Execution errors retain their original zero."""
    counts = {k: Counter() for k in ("all", "decisionRequired", "packLookups")}
    for first, second in zip(run_ids["schema_only"], run_ids["schema_domains"]):
        for ident, family in families.items():
            absent_a = (first, ident) in missing
            absent_b = (second, ident) in missing
            if submitted_only and (absent_a or absent_b):
                continue
            group = "packLookups" if family in PACK else "decisionRequired"
            for row in (counts["all"], counts[group]):
                row["pairs"] += 1
                row["schema_only"] += scores[first][ident]
                row["schema_domains"] += scores[second][ident]
                row["missingSchema"] += absent_a
                row["missingValues"] += absent_b
    return counts


def distribution(settings):
    result = {}
    for group in ("all", "decisionRequired", "packLookups"):
        rows = [r[group] for r in settings]
        check(all(r["pairs"] for r in rows), ("Empty comparison", group))
        gains = [r["schema_domains"] - r["schema_only"] for r in rows]
        result[group] = {
            **{k: sum(r[k] for r in rows) for k in rows[0]},
            "gain": sum(gains),
            "minGain": min(gains),
            "maxGain": max(gains),
            "increased": sum(g > 0 for g in gains),
            "unchanged": gains.count(0),
            "decreased": sum(g < 0 for g in gains),
            "zeroWithSchema": sum(r["schema_only"] == 0 for r in rows),
            "perfectWithSchema": sum(r["schema_only"] == r["pairs"] for r in rows),
            "perfectWithValues": sum(r["schema_domains"] == r["pairs"] for r in rows),
            "perfectWithBoth": sum(r["schema_domains"] == r["schema_only"] == r["pairs"] for r in rows),
        }
    return result


def earlier_settings(families, scores, missing, packets):
    grid = defaultdict(lambda: defaultdict(dict))
    runs = {}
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
            store_matched(row, scores, missing)
    check(all(scores[rid].keys() == families.keys() for rid in runs), "Matched observation coverage")

    # Check A–J directly against the original 40-setting archive.
    cells = [r for r in read(HERE.parent / "results.json")["cells"] if r["study"] == "matched50"]
    original = {(setting(r), r["condition"]): r for r in cells}
    check(len(cells) == len(original) == 80, "Original input totals")
    primary = {}
    for key, group in sorted(grid.items()):
        check(set(group) == set(CONDITIONS), key)
        for condition in CONDITIONS:
            expected = REPETITIONS | REPLICATION if key == LUNA else REPETITIONS
            check(set(group[condition]) == expected, (key, condition))
        ids = {c: [group[c][rep] for rep in sorted(REPETITIONS)] for c in CONDITIONS}
        baseline = summarize(key, ids, scores, families)
        for condition, totals in baseline["conditions"].items():
            cell = original[key, condition]
            check(totals == {"assigned": cell["assigned"], "exact": cell["identityExact"],
                             "exactAllTen": cell["exactAllTen"]}, ("A–J totals", key, condition))
            check(sum((rid, i) in missing for rid in ids[condition] for i in families) == cell["missing"],
                  ("A–J missing", key, condition))
        primary[key] = ids

    # The archived 40-setting analysis selected R01–R10 for one setting.
    # Its run selection and family totals are checked independently of Table 10.
    prior = read(HERE.parent / "paired_table" / "results.json")
    prior_sums = family_totals(families)
    replication = {c: [grid[LUNA][c][rep] for rep in sorted(REPLICATION)] for c in CONDITIONS}
    check(len(prior["contrasts"]) == 40 and {setting(r) for r in prior["contrasts"]} == grid.keys(),
          "Archived paired settings")
    for contrast in prior["contrasts"]:
        key = setting(contrast)
        reps = sorted(REPLICATION if key == LUNA else REPETITIONS)
        ids = replication if key == LUNA else primary[key]
        check(contrast["repetitions"] == reps and contrast["runIds"] == ids, ("Run IDs", key))
        check(contrast["cohort"] == ("replacement" if key == LUNA else "original"), ("Cohort", key))
        record = summarize(key, ids, scores, families, prior_sums)
        check(all(record[k] == contrast[k] for k in record), ("Paired totals", key))
    check(prior_sums == prior["byFamily"], "Archived paired family totals")
    return primary, replication


def build():
    comparison = read(HERE / "effort_comparison.json")["efforts"]["high"]
    index = read(HERE / "high_runs.json")
    runs = {r["run"]: r for r in index}
    check(len(index) == len(runs), "Duplicate high-effort run")
    submissions = set()
    for saved in rows("high_submissions.jsonl.gz"):
        rid = saved["run"]
        observed = hashlib.sha256(saved["response"].encode("utf-8")).hexdigest()
        check(rid not in submissions and observed == runs[rid]["responseSha256"], rid)
        submissions.add(rid)
    check(len(runs) == 560 and submissions == set(runs), "High delivery coverage")

    scores = defaultdict(dict)
    families = {}
    missing = set()
    packets = {}
    for row in rows("claude-high.jsonl.gz"):
        rid, ident = row["run"], row["id"]
        if runs[rid]["study"] == "matched50":
            check(families.setdefault(ident, row["family"]) == row["family"], ident)
            store_matched(row, scores, missing)
        else:
            check(ident not in scores[rid] and row["identityExact"] in (0, 1), (rid, ident))
            scores[rid][ident] = row["identityExact"]
    check(len(families) == 50 and set(scores) == submissions, "High observation coverage")

    counts = Counter(families.values())
    check(PACK <= counts.keys() and len(counts) == 10 and set(counts.values()) == {5},
          "Expected five questions in each of ten families")
    matched = defaultdict(dict)
    full = Counter()
    for rid, run in runs.items():
        check(run["assigned"] == len(scores[rid]) and run["effort"] == "high", rid)
        key = (run["model"], run["language"], run["repetition"])
        if run["study"] == "full667":
            full[key] += sum(scores[rid].values())
        else:
            check(run["study"] == "matched50" and set(scores[rid]) == set(families), rid)
            packet = (run["language"], run["condition"])
            check(packets.setdefault(packet, run["packetSha256"]) == run["packetSha256"], rid)
            cell = matched[run["model"], run["language"], run["condition"]]
            check(run["repetition"] not in cell, rid)
            cell[run["repetition"]] = rid
    repeats = read(HERE / "full_repetitions.json")["high"]
    expected_full = {(r["requestedModel"], r["language"], rep["repetition"]): rep["exact"]
                     for r in repeats for rep in r["repetitions"]}
    check(len(expected_full) == 80 and dict(full) == expected_full, "Full-workload repetition totals")

    primary, replication = earlier_settings(families, scores, missing, packets)
    for model, language in sorted({(m, lang) for m, lang, _ in matched}):
        run_ids = {}
        for condition in CONDITIONS:
            group = matched[model, language, condition]
            check(set(group) == REPETITIONS, (model, language, condition))
            expected = comparison["matched50"]["|".join((model, language, condition))]["perRepetition"]
            for rep, rid in group.items():
                check(sum(scores[rid].values()) == expected[rep], rid)
            run_ids[condition] = [group[rep] for rep in sorted(REPETITIONS)]
        primary[("Claude", model, "high", language)] = run_ids
    writers = {(platform, model) for platform, model, _, _ in primary}
    expected_keys = {(platform, model, effort, language) for platform, model in writers
                     for effort in ("low", "medium", "high") for language in ("sql", "cypher")}
    check(Counter(p for p, m in writers) == {"Codex": 4, "Claude": 4} and set(primary) == expected_keys,
          "Expected eight writers at three efforts in both languages")
    check(len(packets) == 4, "Expected one matched packet per language and input")
    check(len({rid for group in primary.values() for ids in group.values() for rid in ids}) == 960,
          "Expected 960 original matched sessions")
    table = []
    family_sums = family_totals(families)
    submitted = []
    for key, ids in primary.items():
        record = summarize(key, ids, scores, families, family_sums)
        record["byGroup"] = group_counts(ids, scores, missing, families)
        table.append(record)
        submitted.append(group_counts(ids, scores, missing, families, submitted_only=True))
    follow_up = summarize(LUNA, replication, scores, families)
    follow_up["repetitions"] = sorted(REPLICATION)
    follow_up["byGroup"] = group_counts(replication, scores, missing, families)
    return {
        "settings": len(table),
        "assignments": sum(c["assigned"] for r in table for c in r["conditions"].values()),
        "repetitions": sorted(REPETITIONS),
        "contrasts": table,
        "byFamily": family_sums,
        "byGroup": distribution([r["byGroup"] for r in table]),
        "sensitivity": {"bothSubmitted": distribution(submitted), "lunaReplication": follow_up},
    }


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
