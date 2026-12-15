"""Audit Table 10 using archived flags, input packets and serialized graph properties."""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parents[1]
INPUTS = ("schema_only", "schema_domains")
REPS = "ABCDEFGHIJ"
PACK = ("pack_lookup", "pack_lookup_empty")
REGEXES = (
    "(?s).*[sS]cope[^,}]*whole_target.*",
    "(?s).*[sS]cope[^,]*whole_target.*",
    "(?s).*[Ss]cope[A-Za-z_]{0,12}[^A-Za-z0-9_]{1,8}whole_target[^A-Za-z0-9_].*",
)
CONTAINS = ("whole_target", '"whole_target"')


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def read_packets():
    index = json.loads((STUDY.parent / "repeated_query_writers/packet_sources.json").read_bytes())
    hashes, questions, domains = {}, {}, {}
    for lang in ("sql", "cypher"):
        versions = []
        for condition in INPUTS:
            entry = index["matched50"][lang + "_" + condition]
            raw = (ROOT / entry["releaseFile"]).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            require(digest == entry["sha256"], entry)
            hashes[lang, condition] = digest
            header, payload = raw.decode().split("\n\n")
            groups = json.loads(payload)
            require(len(groups) == 5 and sum(len(g["items"]) for g in groups) == 50, lang)
            for group in groups:
                wg = group["wg"]
                mapping = group["interface_mapping"]
                require("disposition.scope" in mapping and "assessmentMethod" in mapping, wg)
                for item in group["items"]:
                    require(questions.setdefault(item["id"], (wg, item)) == (wg, item), item)
                if condition == "schema_domains":
                    values = group.pop("categorical_domains")
                    require(domains.setdefault(wg, values) == values, wg)
                    require("whole_target" in values["SQL categorical columns"]["disposition.scope"], wg)
                    require("whole_target" not in json.dumps(values["Cypher categorical properties"]), wg)
            require("whole_target" not in header + json.dumps(groups), lang)
            versions.append((header, groups))
        require(versions[0] == versions[1], ("Inputs differ beyond value lists", lang))
    require(len(questions) == 50 and len(domains) == 5, "Matched inputs")
    return hashes, questions


def setting(row):
    return row["model"], row["effort"], row["language"]


def predicate(query):
    """Classify the observed expressions in exact Cypher with no contiguous 'scope'."""
    if "scope" in query.lower():
        return "containsScopeText"
    matches = re.findall(r"\.assessmentMethod\s+(CONTAINS|=~)\s*'([^']+)'", query)
    require(len(matches) == query.count("assessmentMethod") == query.count("whole_target")
            and len(set(matches)) == 1, "Unexpected value test")
    operator, value = matches[0]
    require(value in (CONTAINS if operator == "CONTAINS" else REGEXES), value)
    return value  # One count per query, even if a clause repeats the same test.


def observations():
    hashes, questions = read_packets()
    runs, cells, items, tests = {}, defaultdict(dict), {}, Counter()
    for filename in ("codex-runs.json", "claude-runs.json", "claude_effort/high_runs.json"):
        for row in json.loads((STUDY / filename).read_bytes()):
            if row["study"] != "matched50":
                continue
            rid, rep, condition = row["run"], row["repetition"], row["condition"]
            require(rid not in runs and rep in set(REPS) and row["assigned"] == 50, rid)
            require(row["packetSha256"] == hashes[row["language"], condition], rid)
            runs[rid] = setting(row), rep, condition
    recorded, outcomes = {}, defaultdict(dict)
    writers = {key[0] for key, _, _ in runs.values()}
    expected = {((model, effort, lang), rep, condition)
                for model in writers for effort in ("low", "medium", "high")
                for lang, condition in hashes for rep in REPS}
    require(len(runs) == len(expected) == 960 and set(runs.values()) == expected, "Matched sessions")
    for path in [*sorted(STUDY.glob("*.jsonl.gz")), STUDY / "claude_effort/claude-high.jsonl.gz"]:
        with gzip.open(path) as lines:
            for line in lines:
                if b"matched50" not in line:
                    continue
                row = json.loads(line)
                key, rep, condition = runs[row["run"]]
                item, packet, family = row["id"], row["packetId"], row["family"]
                require(questions[packet][0] == row["wg"], packet)
                require(items.setdefault(item, (packet, family)) == (packet, family), item)
                flag, status, query = row["identityExact"], row["status"], row["query"]
                require(status in {"scored", "execution_error", "missing"}, item)
                require((query is None) == (status == "missing") and flag in (0, 1), item)
                require((row["rows"] is not None) == (status == "scored"), item)
                require(status == "scored" or flag == 0, item)
                if family == "pack_lookup_empty" and status == "scored":
                    require((row["rows"] == []) == bool(flag), item)
                outcome = status
                if status == "scored":
                    require(isinstance(row["rows"], list), item)
                    outcome = "exact" if flag else ("wrong_nonempty" if row["rows"] else "wrong_empty")
                outcomes[key, rep, row["wg"], item][condition] = outcome
                batch = cells[key, rep, condition]
                require(item not in batch, (row["run"], item))
                recorded[key, rep, condition, item] = row["recordedExact"]
                require(row["recordedExact"] in (0, 1) and (status == "scored" or not row["recordedExact"]), item)
                batch[item] = (flag, status)
                if key[2] == "cypher" and condition == "schema_domains" and family not in PACK and flag:
                    tests[predicate(query)] += 1
    require(len(items) == 50 and {p for p, f in items.values()} == questions.keys(), "Item IDs")
    require(set(cells) == set(runs.values()) and all(b.keys() == items.keys() for b in cells.values()),
            "Question coverage")
    return cells, {i: f for i, (_, f) in items.items()}, tests, recorded, outcomes


def leave_one(blocks, labels, size):
    """Omit the same repetition or WG from both inputs. Preserve all other assignments."""
    minima, deltas, exceptions = [], [], []
    for key, by_label in sorted(blocks.items()):
        require(by_label.keys() == set(labels), key)
        require(all(len(v) == size for v in by_label.values()), key)
        total = sum(sum(v) for v in by_label.values())
        remaining = {label: total - sum(v) for label, v in sorted(by_label.items())}
        deltas.extend(remaining.values())
        minima.append(min(remaining.values()))
        if minima[-1] <= 0:
            exceptions.append({"setting": list(key), "originalGain": total, "gainAfterOmission": remaining})
    require(len(minima) == 48, "Settings covered by omissions")
    return {"byOmission": directions(deltas), "bySettingMinimum": directions(minima),
            "minimumGain": min(minima), "exceptions": exceptions}


def paired_outcomes(outcomes, scores):
    """Group transitions from the schema to the listed values using stored identity flags."""
    categories = ("exact", "wrong_empty", "wrong_nonempty", "execution_error", "missing")
    table = Counter()
    groups = defaultdict(Counter)
    reps = defaultdict(lambda: defaultdict(list))
    wgs = defaultdict(lambda: defaultdict(list))
    for (key, rep, wg, item), pair in outcomes.items():
        require(pair.keys() == set(INPUTS), item)
        a, b = (pair[c] for c in INPUTS)
        table[a, b] += 1
        if "missing" in (a, b):
            group = "atLeastOneMissing"
        elif "execution_error" in (a, b):
            group = "submittedWithError"
        else:
            group = "bothCompleted"
        diff = (b == "exact") - (a == "exact")
        groups[group].update(pairs=1, gains=diff > 0, losses=diff < 0, net=diff)
        reps[key][rep].append(diff)
        wgs[key][wg].append(diff)

    completed = groups["bothCompleted"]
    missing = groups["atLeastOneMissing"]
    for subset, names in (("bothCompleted", categories[:3]), ("bothSubmitted", categories[:4]),
                          ("identity", categories)):
        ref = scores[subset]
        require(sum(table[a, b] for a in names for b in names) == ref["pairs"]
                and sum(table["exact", b] for b in names) == ref["schema_only"]
                and sum(table[a, "exact"] for a in names) == ref["schema_domains"], subset)
    require(missing["pairs"] == len(outcomes) - scores["bothSubmitted"]["pairs"], "Missing pairs")
    changes = {a: {"toExact": table[a, "exact"], "fromExact": table["exact", a],
                   "net": table[a, "exact"] - table["exact", a]} for a in categories[1:]}
    require(sum(changes[a]["net"] for a in categories[1:3]) == completed["net"], "Completed pairs")
    require(sum(v["net"] for v in changes.values()) == sum(v["net"] for v in groups.values()), "Net gain")
    return {"schemaRowsListColumns": {a: {b: table[a, b] for b in categories} for a in categories},
            "transitionsWithExact": changes, "byCompletion": dict(groups),
            "omitOneWG": leave_one(wgs, [f"RAN{i}" for i in range(1, 6)], 100),
            "omitOneRepetition": leave_one(reps, REPS, 50)}


def sensitivity(cells, items, recorded):
    """Recount the first ten repetitions under alternate subsets and archived scoring rules."""
    order = {i for i, f in items.items() if f in ("clause_neighbours", "first_change", "previous_pack")}
    require(len(order) == 15, "Order subset")
    totals, changes = defaultdict(Counter), defaultdict(Counter)
    for key, rep, arm in cells:
        if arm != INPUTS[0]:
            continue
        for item in items:
            pair = [cells[key, rep, c][item] for c in INPUTS]
            variants = ["identity", "recorded"]
            if item in order:
                variants.append("orderOnly")
            if all(status != "missing" for _, status in pair):
                variants.append("bothSubmitted")
            if all(status == "scored" for _, status in pair):
                variants.append("bothCompleted")
            for name in variants:
                a, b = [recorded[key, rep, c, item] if name == "recorded" else flag
                        for c, (flag, _) in zip(INPUTS, pair)]
                totals[name].update(pairs=1, schema_only=a, schema_domains=b)
                changes[name][key] += b - a
    return {name: {**total, "bySetting": directions(changes[name].values())}
            for name, total in totals.items()}


def directions(values):
    values = list(values)
    return {"up": sum(v > 0 for v in values), "tied": values.count(0), "down": sum(v < 0 for v in values)}


def summarize(cells, ids, submitted=False):
    changes, by_run, by_item = Counter(), Counter(), Counter()
    completed = Counter()
    totals = {c: Counter() for c in INPUTS}
    scores = defaultdict(lambda: defaultdict(Counter))
    for key, rep, condition in cells:
        if condition != INPUTS[0]:
            continue
        for item in ids:
            pair = [cells[key, rep, c][item] for c in INPUTS]
            if submitted and any(status == "missing" for flag, status in pair):
                continue
            if all(status == "scored" for flag, status in pair):
                completed["pairs"] += 1
                for c, (flag, _) in zip(INPUTS, pair):
                    completed[c] += flag
            diff = pair[1][0] - pair[0][0]
            by_run[key, rep] += diff
            changes[key] += diff
            by_item[item] += diff
            for c, (flag, status) in zip(INPUTS, pair):
                totals[c][status] += 1
                totals[c]["exact"] += flag
                scores[key][c][rep] += flag
    metrics = {c: {k: v[k] for k in ("exact", "scored", "missing", "execution_error")}
               for c, v in totals.items()}
    if not submitted:
        metrics["bothCompleted"] = dict(completed)
    metrics["bySetting"] = directions(changes.values())
    metrics["byRun"] = directions(by_run.values())
    metrics["byQuestion"] = directions(by_item.values())
    return metrics, scores


def check_scores(cells, items):
    table = json.loads((STUDY / "claude_effort/matched_table.json").read_bytes())
    subsets = {"all": list(items), "decision": [i for i in items if items[i] not in PACK],
               **{f: [i for i in items if items[i] == f] for f in PACK}}
    require([len(v) for v in subsets.values()] == [50, 40, 5, 5], "Question groups")
    metrics, series = {}, []
    for group, ids in subsets.items():
        counts, scores = summarize(cells, ids)
        paired, _ = summarize(cells, ids, submitted=True)
        metrics[group] = {**counts, "bothSubmitted": paired}
        if group == "all":
            require(len(table["contrasts"]) == 48 and {setting(r) for r in table["contrasts"]} == scores.keys(),
                    "Settings")
            for c in INPUTS:
                require(paired[c]["exact"] == table["sensitivity"]["bothSubmitted"]["all"][c], c)
            for row in table["contrasts"]:
                key = setting(row)
                runs = [[scores[key][c][r] for r in REPS] for c in INPUTS]
                for c, values in zip(INPUTS, runs):
                    require(sum(values) == row["conditions"][c]["exact"], (key, c))
                require(sum(runs[1]) - sum(runs[0]) == row["change"]["exact"], key)
                series.append([*key, *runs])
            metrics[group]["upAllTen"] = sum(all(y > x for x, y in zip(a, b)) for *_, a, b in series)
        else:
            expected = table["byFamily"]["other_eight_families" if group == "decision" else group]
            require(all(expected[c] == counts[c]["exact"] for c in INPUTS), group)
    return metrics, series


def serialization(tests):
    """Read the stored assessmentMethod string, preserving its original inner JSON."""
    mapped = json.loads((ROOT / "ontology/scope_mapping_checks.json").read_bytes())["byWorkingGroup"]
    patterns = {s: re.compile(s) for s in REGEXES}
    disagreements, scopes = Counter(), Counter()
    for wg, projection in mapped.items():
        path = ROOT / "records/phase-2" / wg / "decision_dispositions.jsonld"
        counts = Counter()
        # The published JSON-LD places each nested string on one line.
        source = path.open("rb") if path.exists() else gzip.open(path.with_suffix(".jsonld.gz"))
        with source:
            for line in source:
                if b'"assessmentMethod": "' not in line:
                    continue
                raw = json.loads(line.split(b": ", 1)[1].rstrip(b",\r\n"))
                scope = json.loads(raw)["scope"]
                counts[scope] += 1
                target = scope == "whole_target"
                for text in CONTAINS:
                    disagreements[text] += (text in raw) != target
                for text, pattern in patterns.items():
                    disagreements[text] += bool(pattern.fullmatch(raw)) != target
        require(dict(counts) == projection["scopeCounts"], wg)
        scopes.update(counts)
    require(sum(scopes.values()) == 358062, "Disposition count")
    return {"parsedScope": dict(sorted(scopes.items())), "tests": [
        {"operator": "CONTAINS" if t in CONTAINS else "=~", "pattern": t,
         "exactQueries": tests[t], "recordDisagreements": disagreements[t]} for t in (*CONTAINS, *REGEXES)
    ]}


def build():
    cells, items, tests, recorded, outcomes = observations()
    metrics, series = check_scores(cells, items)
    cypher = {"exactDecisionWithLists": sum(tests.values()), "withScopeText": tests["containsScopeText"],
              "withoutScopeText": sum(tests.values()) - tests["containsScopeText"], **serialization(tests)}
    scores = sensitivity(cells, items, recorded)
    return {"sensitivity": scores, "pairedOutcomes": paired_outcomes(outcomes, scores),
            "groups": metrics, "cypher": cypher, "repetitions": REPS,
            "columns": ["model", "effort", "language", *INPUTS], "exactByRun": series}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with the released summary")
    args = parser.parse_args()
    result = build()
    if args.check:
        require(result == json.loads((HERE / "summary.json").read_bytes()), "Summary differs")
        print("Table 10 inputs, archived scores and serialized scope checks agree with summary.json.")
    else:
        print(json.dumps(result, separators=(",", ":")))
