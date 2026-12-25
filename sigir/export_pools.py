r"""Export passage IDs and separate value judgments for the recorded reader inputs.

    python3 -B sigir/export_pools.py --repo . \
        --trace /path/to/trace.jsonl --out-dir /path/to/new-directory

Generate the trace with paired_inputs.py --write-trace. This offline export
joins that trace to the pinned questions and saved responses. Only inputs for
nonempty reference sets have value judgments. Passage order is preserved.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys
import tempfile


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE if (HERE / "paired_inputs.py").is_file() else HERE.parent))
from paired_inputs import MODELS, REV, ROUTES, check, snapshot, stage_tools


# Digest of the complete 2,668-request replay against the fixed retrieval indexes.
TRACE_SHA256 = "aa8f648f1be9f94c18483beedbfe6cc9b5a32cd4b4249c66640f38e3b1d66827"


def read_trace(path):
    data = path.read_bytes()
    check(hashlib.sha256(data).hexdigest() == TRACE_SHA256, f"Unexpected trace SHA-256 for {path}")
    entries = {}
    for row in map(json.loads, data.splitlines()):
        key = row["id"], row["model"], row["route"]
        check(key not in entries, ("duplicate request", key))
        entries[key] = row
    check(len(entries) == 2668, "expected all 2,668 requests")
    return entries


def pool_id(model, route, question_digest):
    identity = json.dumps([model, route, question_digest], separators=(",", ":"))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


def reference_resolutions(read, questions):
    """Resolve the citations chosen by the item builder via the published graph."""
    decisions = [q for q in questions if "disposition" in q["fields"]]
    check(len(decisions) == 481, "decision inventory")
    references = {}
    for i in range(1, 6):
        wg = f"RAN{i}"
        group = [q for q in decisions if q["wg"] == wg]
        evidence = [e for q in group for e in q["evidence"]]
        required = {e["dispositionId"] for e in evidence}

        def graph(name, compressed):
            prefix = f"records/phase-2/{wg}/{name}.jsonld"
            raw = gzip.decompress(read(prefix + ".gz")) if compressed else read(prefix)
            return json.loads(raw)["@graph"]

        records = {d["dispositionId"]: d for d in graph("decision_dispositions", i != 1)
                   if d["dispositionId"] in required}
        for e in evidence:
            d = records[e["dispositionId"]]
            check(d["evidenceStatus"] == "source_verified" and
                  d["dispositionTarget"] == "tdoc:" + e["document"] and
                  d["dispositionCode"] == e["disposition"] and
                  d["evidenceSha256"] == e["sha256"] and
                  d["evidenceLocator"] == e["locator"], e["dispositionId"])
        wanted = {d["dispositionOf"] for d in records.values()}
        targets = {}
        types = ["document_dispositions", "conclusions"]
        if i != 5:
            types += ["agreements", "working_assumptions"]
        for kind in types:
            for entry in graph("resolutions_" + kind, i == 4 and kind == "document_dispositions"):
                if entry["@id"] in wanted:
                    targets[entry["@id"]] = entry["resolutionId"]
        check(wanted == targets.keys(), (wg, "resolution inventory"))
        for q in group:
            ids = {targets[records[e["dispositionId"]]["dispositionOf"]] for e in q["evidence"]}
            check(ids, (q["id"], "missing citations"))
            references[q["id"]] = sorted(ids)
    return references


def export_rows(read, trace):
    from score_chain_eval import cell_key, key, score

    questions = [item for part in ("core", "ran5") for item in map(json.loads, read(
        f"benchmark/items_final/gate/{part}/chain_items_admitted.jsonl").splitlines())]
    items = {item["id"]: item for item in questions}
    check(len(questions) == len(items) == 667 and sum(bool(q["gold"]) for q in questions) == 581,
          "question inventory")
    references = reference_resolutions(read, questions)
    pools, judgments = {}, {}
    for model, tag in MODELS.items():
        for route, variant in ROUTES.items():
            for i in range(1, 6):
                wg = f"RAN{i}"
                path = f"responses/chain_eval/identifier_route/{wg}_{route}_{tag}.jsonl"
                for response in map(json.loads, read(path).splitlines()):
                    uid = response["id"]
                    question = items[uid]
                    digest = hashlib.sha256(question["question"].encode("utf-8")).hexdigest()
                    record = trace.pop((uid, model, route))
                    keys = [c["key"] for c in response["retrieved"]]
                    hits = record["hits"]
                    check(question["wg"] == response["wg"] == wg and response["model"] == model
                          and response["method"] == "identifier_" + route
                          and response["packing"]["variant"] == variant
                          and response["questionSha256"] == digest
                          and response["requestSha256"] == record["requestSha256"]
                          and len(keys) == len(hits) == len(record["lexical"]) == response["packing"]["packedChunks"]
                          and all(isinstance(k, str) and k for k in keys), (path, uid))
                    gold = question["gold"]
                    nvalues = len({cell_key(c) for row in gold for c in row})
                    check(all(h == sorted(set(h)) and all(type(j) is int and 0 <= j < nvalues
                                                         for j in h) for h in hits), ("hit indices", uid))
                    if not gold:
                        continue
                    pool = pool_id(model, route, digest)
                    check(pool not in pools, ("duplicate pool", pool))
                    pools[pool] = dict(pool=pool, question=question["question"], wg=wg,
                                       fields=question["fields"], model=model, route=route, keys=keys,
                                       lexical=record["lexical"])
                    rows = response["rows"]
                    extra = set(map(key, rows or [])) > set(map(key, gold))
                    cited = {rid: [int(pos) for pos, value in record["resolutions"].items() if value == rid]
                             for rid in references.get(uid, [])}
                    judgments[pool] = dict(pool=pool, id=uid, requestSha256=record["requestSha256"], cited=cited,
                                           hits=hits, nvalues=nvalues, exact=score(gold, rows)["exact"],
                                           extra=int(extra))
    check(not trace and len(pools) == len(judgments) == 2324, "incomplete export")
    return pools, judgments


def write_archive(path, records):
    with path.open("xb") as output, gzip.GzipFile(
            filename="", fileobj=output, mode="wb", mtime=0, compresslevel=9) as compressed:
        for pool in sorted(records):
            line = json.dumps(records[pool], ensure_ascii=False, separators=(",", ":"))
            compressed.write((line + "\n").encode("utf-8"))
    return dict(rows=len(records), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Local Git clone containing the evidence")
    parser.add_argument("--trace", type=Path, required=True, help="JSONL from paired_inputs.py --write-trace")
    parser.add_argument("--out-dir", type=Path, required=True, help="New directory for both compressed files")
    args = parser.parse_args()
    if args.out_dir.exists():
        parser.error(f"Choose a new directory. {args.out_dir} already exists.")
    trace = read_trace(args.trace)
    read = snapshot(args.repo)
    with tempfile.TemporaryDirectory() as temp:
        stage_tools(read, Path(temp), replay=False)
        pools, judgments = export_rows(read, trace)
    args.out_dir.mkdir(parents=True)
    print(json.dumps(dict(evidence_commit=REV, trace_sha256=TRACE_SHA256,
                          pools=write_archive(args.out_dir / "pools.jsonl.gz", pools),
                          judgments=write_archive(args.out_dir / "judgments.jsonl.gz", judgments)), indent=2))


if __name__ == "__main__":
    main()
