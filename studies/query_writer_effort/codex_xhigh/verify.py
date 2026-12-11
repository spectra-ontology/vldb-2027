"""Reconstruct the Codex high/xhigh comparison from the archived native outcomes."""
from collections import Counter, defaultdict
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
RELEASE = STUDY.parent.parent
REPETITIONS = "ABCDEFGHIJ"


def load(path):
    return json.loads(path.read_bytes())


def lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(str(detail))


def check_packets():
    location = STUDY.parent / "repeated_query_writers"
    sources = load(location / "packet_sources.json")
    packet_hashes = {}
    for study, packets in sources.items():
        for name, packet in packets.items():
            path = RELEASE / packet["releaseFile"] if "releaseFile" in packet else location / packet["file"]
            observed = digest(path.read_bytes())
            require(observed == packet["sha256"], path)
            packet_hashes[study, name] = observed
    require(len(packet_hashes) == 14, "Packet coverage")
    return packet_hashes


def read_runs():
    packet_hashes = check_packets()
    with gzip.open(HERE / "runs.json.gz", "rb") as stream:
        bundle = json.load(stream)
    for path, expected in bundle["sourcePins"].items():
        require(digest((RELEASE / path).read_bytes()) == expected, path)
    high = {r["run"]: r for r in load(STUDY / "codex-runs.json") if r["effort"] == "high"}
    runs = {}
    for row in bundle["runs"]:
        rid = row["run"]
        require(rid not in runs, rid)
        if row["effort"] == "high":
            original = high[rid]
            for field in ("nativeEvaluationSha256", "receiptSha256"):
                require(row[field] == original[field], (rid, field))
            row = {**original, **row}
        study = row["study"]
        packet_key = row["language"] + "_" + (row["wg"] if study == "full667" else row["condition"])
        require(packet_hashes[study, packet_key] == row["packetSha256"], rid)
        runs[rid] = row
    require(len(high) == 560 and len(runs) == 1120, "Session count")
    return runs


def read_responses(runs):
    queries = {}
    for row in lines(HERE / "first_submissions.jsonl.gz"):
        rid, text = row["run"], row["response"]
        run = runs[rid]
        require(rid not in queries and run["effort"] == "xhigh", rid)
        raw = text.encode("utf-8")
        require(digest(raw) == run["responseSha256"] and len(raw) == run["firstFileBytes"], rid)
        if run["study"] == "full667":
            field = run["language"]
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            field = "query"
            records = json.loads(text)["queries"]
        queries[rid] = {entry["id"]: entry[field] for entry in records}
        require(len(queries[rid]) == len(records) == run["assigned"], rid)
    require(len(queries) == 560, "First submission coverage")
    return queries


def summarize():
    runs = read_runs()
    plan = load(HERE / "extension_plan.json")
    xhigh_ids = {rid for rid, row in runs.items() if row["effort"] == "xhigh"}
    historical = plan["existingEvaluationHashes"]
    require(set(plan["registeredIds"]) == xhigh_ids, "Registered xhigh schedule")
    require(len(historical) == 540 and set(plan["missingIds"]) == xhigh_ids - set(historical), "Continuation")
    for rid, sha in historical.items():
        require(runs[rid]["nativeEvaluationSha256"] == sha, rid)
    queries = read_responses(runs)
    archived = sorted(STUDY.glob("codex-*-high.jsonl.gz"))
    require(len(archived) == 4, "Four high-effort observation files")
    outcomes = defaultdict(dict)
    status = defaultdict(Counter)
    for path in [*archived, HERE / "observations.jsonl.gz"]:
        for row in lines(path):
            rid, item = row["run"], row["id"]
            require(rid in runs and item not in outcomes[rid], (rid, item))
            if runs[rid]["effort"] == "xhigh":
                require(queries[rid][row["packetId"]] == row["query"], (rid, item))
            require(row["identityExact"] in (0, 1), (rid, item))
            outcomes[rid][item] = row["identityExact"]
            status[rid][row["status"]] += 1

    totals = defaultdict(lambda: defaultdict(dict))
    statuses = defaultdict(Counter)
    times = defaultdict(list)
    combined = hashlib.sha256()
    counts = Counter()
    for rid, run in sorted(runs.items()):
        require(len(outcomes[rid]) == run["assigned"], rid)
        effort = run["effort"]
        counts[effort] += 1
        combined.update((rid + "\t" + run["nativeEvaluationSha256"] + "\n").encode())
        lang = "SQL" if run["language"] == "sql" else "Cypher"
        label = "full" if run["study"] == "full667" else ("domains" if run["condition"] == "schema_domains" else "schema")
        key = (run["model"], lang, effort, label)
        rep = totals[key][run["repetition"]]
        require(rep.keys().isdisjoint(outcomes[rid]), rid)
        rep.update(outcomes[rid])
        statuses[key].update(status[rid])
        if label == "full":
            start = datetime.fromisoformat(run["launchUtc"].replace("Z", "+00:00"))
            end = datetime.fromisoformat(run["turnCompleteUtc"].replace("Z", "+00:00"))
            elapsed = (end - start).total_seconds()
            require(elapsed >= 0, rid)
            times[key].append(elapsed)
    require(counts == {"high": 560, "xhigh": 560}, "Coverage per effort")
    models = ("gpt-6.2-sol", "gpt-6.2-astra", "gpt-6.1-terra", "gpt-6-luna")
    reference_items = {}
    rows = []
    for model in models:
        for language in ("SQL", "Cypher"):
            result = {"model": model, "language": language}
            for effort in ("high", "xhigh"):
                cell = {}
                for label, expected in (("full", 667), ("schema", 50), ("domains", 50)):
                    key = (model, language, effort, label)
                    reps = totals[key]
                    require(set(reps) == set(REPETITIONS), key)
                    for items in reps.values():
                        require(len(items) == expected and set(items) == reference_items.setdefault(expected, set(items)), key)
                    exact = [sum(reps[rep].values()) for rep in REPETITIONS]
                    cell[label] = {"byRepetition": exact, "exact": sum(exact), "assigned": expected * 10,
                                   "statusCounts": dict(statuses[key])}
                durations = times[model, language, effort, "full"]
                require(len(durations) == 50, (model, language, effort))
                cell["fullSessionSeconds"] = {"median": median(durations), "observed": len(durations), "scheduled": 50}
                cell["domainGain"] = cell["domains"]["exact"] - cell["schema"]["exact"]
                result[effort] = cell
            result["domainGainChange"] = result["xhigh"]["domainGain"] - result["high"]["domainGain"]
            result["fullExactChange"] = result["xhigh"]["full"]["exact"] - result["high"]["full"]["exact"]
            rows.append(result)
    return {"scheduleSha256": plan["scheduleSha256"], "combinedEvaluationDigest": combined.hexdigest(),
            "sessionsPerEffort": dict(counts), "rows": rows}


if __name__ == "__main__":
    require(summarize() == load(HERE / "results.json"), "Published and reconstructed results differ")
    print("Verified eight model–language pairs, 1,120 sessions, 122,720 assignments and 800 timed batches.")
