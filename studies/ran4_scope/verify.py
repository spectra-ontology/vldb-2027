"""Check the two archived RAN4 scope edits against the public first responses."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
STUDY = "studies/repeated_query_writers"
PILOT_SHA = "8073ecea9c90e544bfe32802d77724826d7ed54ba3799318feea54090c2c5500"
# Preserve each submitted normalization and all alternatives in its IN list.
EDITS = {
    "gpt-6.1-terra__sql__RAN4_B": (
        "lower(replace(replace(di.scope,'-','_'),' ','_')) IN ('whole_document','document','whole')",
        "whole_target",
    ),
    "gpt-6.2-astra__sql__RAN4_A": (
        "lower(replace(replace(replace(trim(v.scope),'-',''),'_',''),' ','')) IN "
        "('wholedocument','document','wholedoc','documentlevel','fulldocument','whole')",
        "wholetarget",
    ),
}
DECISIONS = {"revision_chain", "clause_history", "full_chain", "pack_origin", "disposition_pack"}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stream(path):
    with gzip.open(path, "rb") as handle:
        yield from map(json.loads, handle)


def unique(rows, field):
    result = {}
    for row in rows:
        key = row[field]
        require(key not in result, "Duplicate key " + key)
        result[key] = row
    return result


def check_session(record, meta, assignments, queries, packet, gold):
    run = record["runId"]
    model, _, batch = run.split("__")
    pattern, value = EDITS[run]
    require(meta["model"] == meta["observedModel"] == model and meta["language"] == "sql"
            and meta["outputAssemblyDeviation"] is False
            and meta["requestedEffort"] == meta["observedEffort"] == "medium"
            and meta["study"] == "full667" and meta["wg"] == "RAN4"
            and meta["repetition"] == batch[-1] and meta["condition"] == "schema_only"
            and meta["assigned"] == len(assignments) == 139, "Session metadata " + run)
    require(list(assignments) == list(packet) and {r["id"] for r in assignments.values()} == set(gold),
            "Packet coverage " + run)
    edits = unique(record["edits"], "id")
    require(set(edits) == {key for key, r in assignments.items() if r["exact"] == 0},
            "Archived edits must cover all and only the original misses")
    response = []
    restored = {}
    for key, r in assignments.items():
        item = gold[r["id"]]
        require(r["status"] == "scored" and r["wg"] == "RAN4" and r["suite"] == "main"
                and r["family"] == item["family"] and r["exact"] in (0, 1)
                and all(item[f] == packet[key][f] for f in ("question", "fields")), key)
        sql = queries[r["querySha256"]]["query"]
        require(sha(sql.encode()) == r["querySha256"], "Original SQL " + key)
        response.append(json.dumps({"id": key, "sql": sql}) + "\n")
        if key not in edits:
            require(item["family"] in ("pack_lookup", "pack_lookup_empty"), "Lookup " + key)
            continue
        edit = edits[key]
        require(edit["family"] == item["family"] and edit["originalQuerySha256"] == r["querySha256"]
                and item["gold"] and r["returnedIdentitySetSha256"] == sha(b"[]"), "Empty result " + key)
        require(record["addedLiteral"] == value and sql.count(pattern) == 1 and value not in sql,
                "Scope list " + key)
        revised = sql.replace(pattern, pattern[:-1] + ",'" + value + "')")
        require(sha(revised.encode()) == edit["replayQuerySha256"], "Edited SQL " + key)
        # The archived cells match literally, with row order as the only allowed difference.
        require(edit["replayExact"] == 1 and sorted(edit["rows"]) == sorted(item["gold"]),
                "Archived rows " + key)
        restored[item["id"]] = item["family"]
    require(sha("".join(response).encode()) == meta["deliveredResponseSha256"], "First response " + run)
    require(Counter(restored.values()) == record["restoredByFamily"] == dict.fromkeys(DECISIONS, 20),
            "Decision families " + run)
    require(meta["exact"] == record["originalExact"] == 39
            and record["replayExact"] == record["originalExact"] + len(edits) == 139, "Totals " + run)
    return set(restored)


def verify(root):
    with gzip.open(HERE / "scope_replay_ran4_pilot.json.gz", "rb") as archive:
        raw = archive.read()
    require(sha(raw) == PILOT_SHA, "Archived pilot checksum")
    pilot = json.loads(raw)
    native = pilot["nativeInput"]
    db = hashlib.sha256()
    with gzip.open(root / "sqlite/RAN4.sqlite.gz", "rb") as database:
        for block in iter(lambda: database.read(1 << 20), b""):
            db.update(block)
    require(native["databaseSha256"]["RAN4"] == db.hexdigest() and native["sqliteVersion"] == "3.37.2"
            and native["queryOnly"] and native["databaseHashesUnchanged"], "RAN4 input snapshot")
    records = unique(pilot["runs"], "runId")
    require(records.keys() == EDITS.keys(), "Selected sessions")
    study = root / STUDY
    sessions = unique((m for m in json.loads((study / "runs.json").read_bytes()) if m["run"] in EDITS), "run")
    contents = (study / "packets/sql_RAN4.txt").read_bytes()
    packet = unique(json.loads(contents.split(b"Assigned packet JSON follows.\n")[1])["items"], "id")
    with (root / "benchmark/items_final/gate/core/chain_items_admitted.jsonl").open("rb") as handle:
        gold = unique((j for j in map(json.loads, handle) if j["wg"] == "RAN4"), "id")
    batches = {key: [] for key in EDITS}
    for row in stream(study / "full667.jsonl.gz"):
        if row["run"] in batches:
            batches[row["run"]].append(row)
    wanted = {r["querySha256"] for rows in batches.values() for r in rows}
    queries = unique((q for q in stream(study / "queries.jsonl.gz") if q["querySha256"] in wanted), "querySha256")
    selection = json.loads((root / "studies/matched_domains/frozen/selection.json").read_bytes())
    require(len(selection) == len(unique(selection, "selectedId")) == 50, "Matched questions")
    selected_ids = {s["selectedId"] for s in selection}
    selected_keys = {s["packetId"] for s in selection}
    selected_hashes = {s["anchorSha256"] for s in selection}
    recovered = []
    for run, record in records.items():
        require(sessions[run]["packetSha256"] == sha(contents), "Solver packet " + run)
        assignments = unique(batches[run], "packetId")
        ids = check_session(record, sessions[run], assignments, queries, packet, gold)
        require(len({gold[k]["anchor"] for k in ids}) == 100, "Distinct anchors " + run)
        by_anchor = {k for k in ids if sha(gold[k]["anchor"].encode()) in selected_hashes}
        by_packet = {r["id"] for key, r in assignments.items() if key in selected_keys}
        require(ids & selected_ids == ids & by_packet == by_anchor and len(by_anchor) == 5,
                "Overlap with matched sample " + run)
        recovered.append(ids)
    require(recovered[0] == recovered[1], "Both sessions must cover the same misses")
    return {"sessions": list(records), "questionsPerSession": len(gold), "originalExactPerSession": 39,
            "withEditedQueriesPerSession": 139, "distinctRecovered": len(recovered[0]),
            "outsideMatchedSample": len(recovered[0] - selected_ids), "sqlExecuted": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=HERE.parents[1], help="Public release root")
    print(json.dumps(verify(parser.parse_args().release), indent=2))
