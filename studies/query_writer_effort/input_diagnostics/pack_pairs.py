"""Pair the empty and nonempty lookups within each Table 10 session and WG."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
audit = runpy.run_path(str(HERE / "check.py"))
require = audit["require"]
EMPTY, POSITIVE = "pack_lookup_empty", "pack_lookup"


def pairs():
    hashes, questions = audit["read_packets"]()
    sessions = {}
    for name in ("codex-runs.json", "claude-runs.json", "claude_effort/high_runs.json"):
        for run in json.loads((STUDY / name).read_bytes()):
            if run["study"] != "matched50":
                continue
            rid = run["run"]
            arm = run["language"], run["condition"]
            require(rid not in sessions and run["packetSha256"] == hashes[arm], rid)
            sessions[rid] = (*arm, run["model"], run["effort"], run["repetition"])
    writers = {s[2] for s in sessions.values()}
    expected = {(*arm, model, level, rep) for arm in hashes for model in writers
                for level in ("low", "medium", "high") for rep in "ABCDEFGHIJ"}
    require(set(sessions.values()) == expected and len(sessions) == 960, "Study coverage")
    groups = defaultdict(dict)
    ids = {}
    for path in [*sorted(STUDY.glob("*.jsonl.gz")), STUDY / "claude_effort/claude-high.jsonl.gz"]:
        with gzip.open(path) as stream:
            for line in stream:
                if b'pack_lookup' not in line:
                    continue
                row = json.loads(line)
                rid, wg, kind = row["run"], row["wg"], row["family"]
                if rid not in sessions or kind not in (EMPTY, POSITIVE):
                    continue
                key = rid, wg
                ident = row["id"]
                packet = row["packetId"]
                require(questions[packet][0] == wg and ident.startswith(f"{wg}-{kind}-"), ident)
                require(ids.setdefault((wg, kind), (ident, packet)) == (ident, packet), ident)
                require(kind not in groups[key], key)
                status = row["status"]
                require(status in ("missing", "execution_error", "scored"), key)
                require((row["rows"] is not None) == (status == "scored"), key)
                require((row["query"] is None) == (status == "missing"), key)
                if kind == EMPTY:
                    require((row["rows"] == []) == bool(row["identityExact"]), key)
                groups[key][kind] = row
    require(len(ids) == 10 and len({packet for _, packet in ids.values()}) == 10, "Lookup items")
    require(set(groups) == {(rid, f"RAN{i}") for rid in sessions for i in range(1, 6)}, "Pairs")
    for (rid, _), group in sorted(groups.items()):
        yield rid, sessions[rid], group[EMPTY], group[POSITIVE]


def main():
    counts = defaultdict(Counter)
    models = Counter()
    misses = Counter()
    for rid, (lang, condition, model, _, _), empty, positive in pairs():
        if not empty["identityExact"]:
            continue
        if positive["identityExact"]:
            outcome = "exact"
        elif positive["status"] != "scored":
            outcome = positive["status"]
        else:
            outcome = "wrong_nonempty" if positive["rows"] else "empty"
        c = counts[lang, condition]
        c["pairs"] += 1
        c[outcome] += 1
        if lang == "sql" and outcome != "exact":
            models[model] += 1
            misses[rid] += 1
            old = empty["id"].split(f"-{EMPTY}-")[1]
            new = positive["id"].split(f"-{POSITIVE}-")[1]
            sql = empty["query"]
            if old in sql and sql.replace(old, new) == positive["query"]:
                c["only_number_changed"] += 1
    require(counts["sql", "schema_only"] == dict(pairs=1151, exact=966, empty=185,
                                                only_number_changed=174), "SQL schema")
    require(counts["sql", "schema_domains"] == dict(pairs=1155, exact=1093, empty=60,
                                                   execution_error=2, only_number_changed=50), "SQL lists")
    require(counts["cypher", "schema_only"] == dict(pairs=1150, exact=1130, empty=15,
                                                   wrong_nonempty=5), "Cypher schema")
    require(counts["cypher", "schema_domains"] == dict(pairs=1130, exact=1115, empty=15), "Cypher lists")
    require(len(misses) == 50 and len(models) == 2, "Concentration of SQL misses")
    print(json.dumps({"paired_outcomes": {" ".join(k): v for k, v in counts.items()},
                      "sql_misses_by_writer": models,
                      "sql_sessions_by_number_of_misses": Counter(misses.values())},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
