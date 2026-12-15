"""Aggregate archived Table 10 flags by question, writer and session. Read-only."""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ("schema_only", "schema_domains")
REPS = "ABCDEFGHIJ"
EFFORTS = ("low", "medium", "high")
LANGUAGES = ("sql", "cypher")
PACKS = ("pack_lookup", "pack_lookup_empty")


def require(test, message):
    if not test:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def load(study):
    """Bind each stored score to the original session, packet and question."""
    root = study.parents[1]
    packets = read(study.parent / "repeated_query_writers/packet_sources.json")["matched50"]
    selected = read(study.parent / "matched_domains/frozen/selection.json")
    items = {r["selectedId"]: (r["wg"], r["family"], r["packetId"]) for r in selected}
    require(len(selected) == len(items) == 50 and
            Counter(r["suite"] for r in selected) == {"main": 35, "extension": 15}, "Selection")
    for language, arm in product(LANGUAGES, ARMS):
        packet = packets[language + "_" + arm]
        raw = (root / packet["releaseFile"]).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == packet["sha256"], packet["releaseFile"])
        groups = json.loads(raw.decode().split("\n\n", 1)[1])
        actual = [(g["wg"], q["id"]) for g in groups for q in g["items"]]
        require(sorted(actual) == sorted((wg, pid) for wg, _, pid in items.values()), "Packet IDs")

    index, sessions, platforms = {}, {}, {}
    for filename in ("codex-runs.json", "claude-runs.json", "claude_effort/high_runs.json"):
        for row in read(study / filename):
            if row["study"] != "matched50":
                continue
            run, model, lang = row["run"], row["model"], row["language"]
            key = model, row["effort"], lang, row["repetition"], row["condition"]
            require(run not in index and key not in sessions and row["assigned"] == 50, run)
            require(row["packetSha256"] == packets[lang + "_" + key[-1]]["sha256"], run)
            require(platforms.setdefault(model, row["platform"]) == row["platform"], run)
            fields = ["exposureComplete", "assemblyDeviation"]
            if row["platform"] == "Codex":
                fields.append("helperFlag")
            require(all(isinstance(row[f], bool) for f in fields), run)
            index[run], sessions[key] = key, row
    expected = set(product(platforms, EFFORTS, LANGUAGES, REPS, ARMS))
    require(Counter(platforms.values()) == {"Codex": 4, "Claude": 4} and
            sessions.keys() == expected, "Session schedule")

    scores, missing = defaultdict(dict), Counter()
    for path in [*sorted(study.glob("*.jsonl.gz")), study / "claude_effort/claude-high.jsonl.gz"]:
        with gzip.open(path) as lines:
            for line in lines:
                if b"matched50" not in line:
                    continue
                row = json.loads(line)
                key, item = index[row["run"]], row["id"]
                require(items[item] == (row["wg"], row["family"], row["packetId"]), item)
                status, flag = row["status"], row["identityExact"]
                require(status in {"scored", "execution_error", "missing"} and
                        (row["query"] is None) == (status == "missing") and
                        (row["rows"] is not None) == (status == "scored"), (key, item))
                require(item not in scores[key] and flag in (0, 1) and
                        (status == "scored" or flag == 0), (key, item))
                scores[key][item] = flag
                missing[key] += status == "missing"
    require(scores.keys() == expected and all(s.keys() == items.keys() for s in scores.values()),
            "Expected the same 50 questions in all 960 sessions")

    # Same individual-session checks as input_and_effort/compare.py, applied before pairing.
    reasons = {}
    for key, row in sessions.items():
        checks = {"exposureIncomplete": not row["exposureComplete"],
                  "assemblyDeviation": row["assemblyDeviation"],
                  "helperFlag": row.get("helperFlag", False),
                  "missingQueries": missing[key] > 0}
        reasons[key] = [name for name, failed in checks.items() if failed]
    return items, platforms, scores, reasons


def check_triples(study, reasons):
    """Reconstruct the separate three-input study's retained repetition labels."""
    other = read(study / "input_and_effort/results.json")
    arms = (("low", ARMS[0]), ("low", ARMS[1]), ("medium", ARMS[0]))
    groups = set()
    for record in other["groups"]:
        model, lang = record["model"], record["language"]
        groups.add((model, lang))
        reps = [r for r in REPS if all(not reasons[model, e, lang, r, a] for e, a in arms)]
        require(reps == record["strictRepetitions"], (model, lang, "Three-input check"))
    require(len(groups) == len(other["groups"]) == 16, "Three-input coverage")


def directions(values):
    values = list(values)
    return {"up": sum(x > 0 for x in values), "tied": values.count(0),
            "down": sum(x < 0 for x in values)}


def summarize(ids, pairs, scores):
    """Keep every question in each retained session and aggregate before comparing."""
    by_setting, by_item, by_writer_item = Counter(), Counter(), Counter()
    counts = {arm: Counter() for arm in ARMS}
    for pair in pairs:
        writer = pair[0]
        left, right = (scores[pair + (arm,)] for arm in ARMS)
        for arm, batch in zip(ARMS, (left, right)):
            n = sum(batch[i] for i in ids)
            counts[arm].update(exact=n, sessionsAllExact=int(n == len(ids)),
                               sessionsZeroExact=int(n == 0))
        for i in ids:
            delta = right[i] - left[i]
            by_setting[pair[:3]] += delta
            by_item[i] += delta
            by_writer_item[writer, i] += delta
    return {"questions": len(ids), "assignmentsPerInput": len(ids) * len(pairs),
            **counts, "bySetting": directions(by_setting.values()),
            "byQuestion": directions(by_item.values()),
            "byWriterQuestion": directions(by_writer_item.values()),
            "writerQuestionGainRange": [min(by_writer_item.values()), max(by_writer_item.values())]}


def analyze(root):
    study = root / "studies/query_writer_effort"
    items, platforms, scores, reasons = load(study)
    check_triples(study, reasons)
    groups = {"all": sorted(items),
              "decisionRequired": sorted(i for i in items if items[i][1] not in PACKS),
              "packLookups": sorted(i for i in items if items[i][1] in PACKS),
              **{f: sorted(i for i in items if items[i][1] == f) for f in PACKS}}
    require([len(ids) for ids in groups.values()] == [50, 40, 10, 5, 5], "Question groups")
    contrasts = read(study / "claude_effort/matched_table.json")["contrasts"]
    table = {(r["model"], r["effort"], r["language"]): r for r in contrasts}
    settings = list(product(sorted(platforms), EFFORTS, LANGUAGES))
    require(len(contrasts) == 48 and set(settings) == table.keys(), "Table 10 settings")
    scheduled = [s + (r,) for s in settings for r in REPS]
    kept = [p for p in scheduled if all(not reasons[p + (arm,)] for arm in ARMS)]
    result = {}
    for name, pairs in (("original", scheduled), ("strict", kept)):
        result[name] = {"sessionsPerInput": len(pairs),
                        **{k: summarize(ids, pairs, scores) for k, ids in groups.items()}}
    result["excludedSessions"] = [{"writer": m, "effort": e, "language": lang,
                                   "repetition": r, "input": arm, "reasons": flags}
                                  for (m, e, lang, r, arm), flags in sorted(reasons.items()) if flags]
    result["settings"] = []
    for s in settings:
        record = {"writer": s[0], "effort": s[1], "language": s[2]}
        for name, pairs in (("original", scheduled), ("strict", kept)):
            labels = [p[-1] for p in pairs if p[:3] == s]
            require(labels, (s, "No sessions"))
            block = {"repetitions": "".join(labels)}
            for group in ("all", "decisionRequired", "packLookups"):
                ids = groups[group]
                values = {a: sum(scores[s + (r, a)][i] for i in ids for r in labels) for a in ARMS}
                if name == "original":
                    ref = table[s]["byGroup"][group]
                    require(ref["pairs"] == len(ids) * len(labels) and
                            all(values[a] == ref[a] for a in ARMS), (s, group, "Table 10"))
                block[group] = values
            record[name] = block
        result["settings"].append(record)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=HERE.parents[2], help="Release root")
    parser.add_argument("--check", action="store_true", help="Compare against the saved summary")
    args = parser.parse_args()
    result = analyze(args.release.resolve())
    if args.check:
        require(result == read(HERE / "session_pairs.json"), "Session summary differs")
        print("Matched 48 settings, 960 sessions and 48,000 archived flags.")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
