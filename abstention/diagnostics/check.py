"""Audit the released three-way packets and build a post hoc matched record contrast."""
import argparse
from collections import Counter
from contextlib import closing
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ABS = HERE.parent
ROOT = ABS.parent
CY = ABS / "text2cypher"
sys.path.insert(0, str(ROOT / "code/scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark"))
import verify_abstention_items as gate

PREFIXES = ("R3-16", "R3-17", "R4-16")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(path):
    return json.loads(path.read_bytes())


def indexed(path, key="id"):
    rows = list(map(json.loads, path.read_bytes().splitlines()))
    result = {r[key]: r for r in rows}
    require(len(rows) == len(result), f"Duplicate {key} in {path.name}")
    return result


def group_year(item):
    number = gate.bare(item["anchor"])
    require(re.fullmatch(r"R[345]-\d+", number) and number[1] == item["wg"][-1], number)
    return number[:5]


def prefix_audit(items):
    """Count labels by group and two-digit year, independent of the solver scores."""
    cells = {}
    correct = 0
    errors = []
    for row in items:
        prefix = group_year(row)
        cells.setdefault(prefix, Counter())[row["answerClass"]] += 1
        if (prefix in PREFIXES) == (row["answerClass"] == "insufficient"):
            correct += 1
        else:
            errors.append(row["id"])
    return {"prefixes": PREFIXES, "counts": dict(sorted(cells.items())),
            "binaryCorrect": correct, "total": len(items), "errors": sorted(errors)}


def status_audit(items):
    """Condition the status rule on the absence of a recorded pack."""
    by_class = {}
    correct = total = 0
    for item in items:
        label = item["answerClass"]
        status = item["support"]["documentListStatus"]
        by_class.setdefault(label, Counter())[status] += 1
        if item["basis"] != gate.BASIS["answer"]:
            total += 1
            correct += (status == "agreed") == (label == "insufficient")
    require(total == 100, "Archived documents without a pack")
    return {"countsByClass": {k: dict(sorted(v.items())) for k, v in sorted(by_class.items())},
            "withoutRecordedPack": total, "correctIfAgreedPredictsInsufficient": correct}


def query_audit(wg, items, run, score):
    """Join packet IDs to the immutable item IDs by full question text."""
    packet = read(CY / "packets" / f"{wg}_schema.json")
    schema = packet["task"]
    label = next(x for x in schema.splitlines() if x.startswith("(:DecisionDisposition {"))
    require("assessmentMethod" in label and "resolutionScope" in schema, wg)
    for node in ("Tdoc", "CR"):
        declaration = next(line for line in schema.splitlines() if line.startswith("(:" + node + " {"))
        require(re.search(r"\bstatus\b", declaration), wg)
    require(all(set(i) == {"id", "question", "fields"} for i in packet["items"]), wg)
    # Only node declarations name assessmentMethod. The JSON output instruction
    # concerns the response format. TechnicalReport.scope belongs to another node.
    declarations = [line for line in schema.splitlines() if "assessmentMethod" in line]
    require(all(line.startswith("(:") for line in declarations), wg)
    require("whole_target" not in schema and "scope key" not in schema.lower(), wg)
    require(all("whole document" in i["question"] for i in packet["items"]), wg)
    require(all("assessmentMethod" not in i["question"] and "scope" not in i["question"].lower()
                and "whole_target" not in i["question"] for i in packet["items"]), wg)
    by_question = {i["question"]: i for i in items}
    prompts = {i["id"]: by_question[i["question"]] for i in packet["items"]}
    require(len(items) == len(by_question) == len(prompts) == len(packet["items"]), wg)
    require({i["id"] for i in prompts.values()} == {i["id"] for i in items}, wg)
    name = f"{wg}_run{run}"
    queries = indexed(CY / "queries_final" / f"{name}_repair1.jsonl")
    original = indexed(CY / "queries_final" / f"{name}.jsonl")
    requests = indexed(CY / "repair_requests" / f"{name}_round1.jsonl")
    path = ABS / "responses" / f"{wg}_text2cypher_claude_subagent_run{run}_repair.jsonl"
    saved = indexed(path)
    require(prompts.keys() == requests.keys() == queries.keys() == original.keys(), name)
    require(saved.keys() == {i["id"] for i in items}, name)
    forms = set()
    for key, item in prompts.items():
        record = saved[item["id"]]
        require(sha256(item["question"].encode()).hexdigest() == record["questionSha256"], key)
        first, last = record["attempts"]
        require(requests[key] == dict(first, id=key) and first["cypher"] == original[key]["cypher"], key)
        require("implicit grouping" in first["error"] and "whole_target" not in str(first)
                and "assessmentMethod" not in str(first), key)
        q = queries[key]["cypher"]
        require(q == last["cypher"] and "rowCount" in last, key)
        doc = gate.bare(item["anchor"])
        require(set(re.findall(r"R[345]-\d+", q)) == {doc}, key)
        forms.add(q.replace(doc, "<TDOC>"))
    require(len(forms) == 1, name)
    form = forms.pop()
    require("CRPack" in form and "DecisionDisposition" in form, name)
    require("assessmentmethod" not in form.lower() and "whole_target" not in form.lower(), name)
    require(Path(score["responses"]).name == path.name and not score["missing"] and not score["staleQuestion"], name)
    all_items = next(r for r in score["groups"] if r["by"] == "all")
    require(all_items["n"] == len(items), name)
    return {"batch": name, "count": len(items), "archivedExact": all_items["exact"],
            "schemaSha256": sha256(schema.encode()).hexdigest(),
            "schemaDeclaration": label, "questionRequiresWholeDocument": True,
            "referencesStatusToken": bool(re.search(r"\bstatus\b", form, re.I)),
            "referencesEvidenceStatus": bool(re.search(r"\bevidenceStatus\b", form, re.I)),
            "readsAssessmentMethod": "assessmentmethod" in form.lower(),
            "referencesResolutionScope": "resolutionscope" in form.lower(),
            "queryWithDocumentReplaced": form}


class ReleasedGraph:
    """Give the historical JSON-LD reader the decompressed release text."""
    def __init__(self, pin, manifest):
        entry = manifest[pin["path"]]
        self.path = ROOT / entry["releasePath"]
        require(pin["sha256"] == entry["originalSha256"], pin["path"])
        require(gate.file_sha(self.path) == entry["storedSha256"], self.path)

    def read_text(self):
        with (gzip.open if self.path.suffix == ".gz" else open)(self.path, "rt", encoding="utf-8") as stream:
            return stream.read()


def released_records(wg, summary):
    manifest = indexed(ROOT / "records_redactions.jsonl", "sourcePath")
    graphs = {Path(p["path"]).name: ReleasedGraph(p, manifest) for p in summary["inputs"]}
    files = {key: [graphs[name + ".jsonld"]] for key, name in
             [("tdocs", "tdocs"), ("meetings", "meetings"), ("dispositions", "decision_dispositions"),
              ("crExtensions", "cr_extensions"), ("crPacks", "crpacks")]}
    files["resolutions"] = [graphs[k] for k in sorted(graphs) if k.startswith("resolutions_")]
    # The archived sample and matched controls use the pack and recorded-decision branches.
    return gate.load(wg, files, reports=[])


def evidence(verdict, context, reports):
    entries = gate.evidence_of(verdict, context.cover)
    require(entries and all(r["sha256"] and reports[r["path"]] == r["sha256"]
                            and r["locator"] for r in entries), verdict["number"])
    return {"document": verdict["number"], "spec": verdict["spec"], "cr": verdict["cr_raw"],
            "decisionIds": [r["dispositionId"] for r in entries],
            "codes": [r["disposition"] for r in entries]}


def key_for_control(doc):
    return sha256(("pack_status3/year-control/" + doc).encode("ascii")).hexdigest()


def match(wg, items, source_root, visit_pool=None):
    summary = read(ABS / wg / "abstention_items_summary.json")
    reports = {r["path"]: r["sha256"] for r in summary["reportsScanned"]}
    sources = indexed(ROOT / "sources/manifest.jsonl", "path")
    require(all(sources[p]["sha256"] == h for p, h in reports.items()), wg)
    excluded = [ROOT / "benchmark/items_final/gate" / group / "chain_items_admitted.jsonl"
                for group in ("core", "ran5")]
    require({gate.file_sha(p) for p in excluded} == {r["sha256"] for r in summary["excludeItems"]}, wg)
    gaps = {i["anchor"]: i for i in items if i["answerClass"] == "insufficient"}
    pairs, pools = [], {}
    with closing(released_records(wg, summary)) as db:
        cover = gate.coverage(db)
        require(cover.period() == [summary["packRecordPeriod"][k] for k in ("firstWgMeeting", "lastWgMeeting")], wg)
        ctx = gate.Context(wg, gate.gated_numbers(excluded), cover, "", len(reports))
        # Rebuild each archived item, including its document-list status and evidence.
        left = {}
        for item in items:
            identifier = item["anchor"]
            v = gate.judge(db, identifier, ctx)
            require(not v["problems"] and not v["gated"], identifier)
            ctx.form = gate.placeholder_form(item["question"], v, wg)
            require(not gate.template_failures(ctx.form) and gate.build_item(identifier, v, ctx) == item, identifier)
            if identifier in gaps:
                require(v["basis"] == gate.BASIS["gap"], identifier)
                left[identifier] = evidence(v, ctx, reports)

        # Exclude the 160 archived anchors and main-workload document mentions.
        # Preserve the original set for validating archived cases with the optional sources.
        original_context = gate.Context(wg, ctx.gated.copy(), cover, ctx.form, len(reports))
        ctx.gated.update(gate.bare(i["anchor"]) for i in items)
        for prefix in sorted({group_year(i) for i in gaps.values()}):
            anchors = sorted(i for i, item in gaps.items() if group_year(item) == prefix)
            for table in ("member", "member_fwd"):
                require(not db.execute(f"SELECT 1 FROM {table} WHERE cr LIKE ? LIMIT 1",
                                       ("tdoc:" + prefix + "%",)).fetchone(), prefix)
            # A conservative subset. One recorded decision, no sibling or later revision.
            candidates = db.execute("""
                SELECT d.id FROM doc d JOIN disp s ON s.target = d.id
                WHERE d.type = 'tdoc:CR' AND d.number LIKE ? AND d.cr IS NOT NULL AND d.spec IS NOT NULL
                AND s.usable = 1 AND (SELECT count(*) FROM disp WHERE target = d.id) = 1
                AND NOT EXISTS (SELECT 1 FROM revision WHERE earlier = d.id)
                AND NOT EXISTS (SELECT 1 FROM doc b WHERE b.cr = d.cr AND b.spec = d.spec AND b.id <> d.id)
                ORDER BY d.id
            """, (prefix + "%",))
            eligible = []
            for (identifier,) in candidates:
                v = gate.judge(db, identifier, ctx)
                if v["class"] == "none" and not v["gated"] and not v["problems"]:
                    require(v["gold"] == [] and v["basis"] == gate.BASIS["none"], identifier)
                    eligible.append(evidence(v, ctx, reports))
            if visit_pool:
                visit_pool(prefix, db, ctx, anchors, eligible)
            eligible.sort(key=lambda d: (key_for_control(d["document"]), d["document"]))
            require(len(eligible) >= len(anchors), prefix)
            pools[prefix] = {"insufficient": len(anchors), "eligibleNone": len(eligible),
                             "selectedNone": len(anchors), "packLinksInEitherDirection": 0}
            for identifier, control in zip(anchors, eligible):
                pairs.append({"prefix": prefix, "insufficient": left[identifier], "none": control})
                if source_root:
                    # Check the full item predicates including the original report bytes.
                    doc = "tdoc:" + control["document"]
                    generated = gate.build_item(doc, gate.judge(db, doc, ctx), ctx)
                    for item, context in [(gaps[identifier], original_context), (generated, ctx)]:
                        for entry in item["evidence"]:
                            require((source_root / entry["path"]).resolve().is_relative_to(source_root), entry["path"])
                        failures = gate.check_item(db, item, context)
                        require(not failures, (item["id"], failures))
    return pools, pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Write reconstructed JSON to a separate directory instead of comparing.")
    parser.add_argument("--source-root", type=Path, help="Also check all 80 records against local restored reports.")
    args = parser.parse_args()
    if args.out:
        args.out = args.out.resolve()
    if args.source_root:
        args.source_root = args.source_root.resolve()
        os.chdir(args.source_root)  # The published gate reads relative report paths.
    src = {wg: list(indexed(ABS / wg / "abstention_items_admitted.jsonl").values())
           for wg in ("RAN3", "RAN4", "RAN5")}
    items = sum(src.values(), [])
    require(len({i["anchor"] for i in items}) == len(items) == 160, "Archived anchors")
    scores = {(s["wg"], s["model"]): s for s in read(ABS / "scores_with_repair.json")}
    batches = [query_audit(wg, rows, run, scores[wg, "claude-opus-subagent-run" + run])
               for wg, rows in src.items() for run in "AB"]
    pools, pairs = {}, []
    for wg in src:
        cells, matches = match(wg, src[wg], args.source_root)
        pools.update(cells)
        pairs.extend(matches)
    docs = [p[k] for p in pairs for k in ("insufficient", "none")]
    require(len(docs) == len({d["document"] for d in docs}) == 80, "Distinct documents")
    decisions = [i for d in docs for i in d["decisionIds"]]
    require(len(decisions) == len(set(decisions)), "Distinct decision IDs")
    require(len({(d["spec"], int(d["cr"])) for d in docs}) == 80, "Distinct specification and CR")
    require(all(p["prefix"] == p["insufficient"]["document"][:5] == p["none"]["document"][:5]
                for p in pairs), "Group/year match")
    results = {
        "archivedSample": prefix_audit(items),
        "documentListStatus": status_audit(items),
        "repairedOpus": {"finalQueries": sum(b["count"] for b in batches),
                         "referencesStatusToken": sum(b["count"] for b in batches if b["referencesStatusToken"]),
                         "referencesEvidenceStatus": sum(b["count"] for b in batches if b["referencesEvidenceStatus"]),
                         "readsAssessmentMethod": sum(b["count"] for b in batches if b["readsAssessmentMethod"]),
                         "referencesResolutionScope": sum(b["count"] for b in batches if b["referencesResolutionScope"]),
                         "batches": batches},
        "matchedRecords": {"cells": pools, "pairs": len(pairs), "records": len(docs),
                           "correctForAnyDeterministicBinaryRuleUsingOnlyGroupAndYear": len(pairs),
                           "modelRuns": 0},
    }
    if args.out:
        require(args.out.resolve() != HERE, "Use a separate output directory")
        args.out.mkdir(parents=True, exist_ok=True)
        require(not any(args.out.iterdir()), "Use an empty output directory")
    for name, obj in [("results.json", results), ("pairs.json", pairs)]:
        data = (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if args.out:
            (args.out / name).write_bytes(data)
        else:
            require((HERE / name).read_bytes() == data, f"{name} differs")
    if args.source_root:
        print("Checked all 80 items against restored report hashes.")
    print(f"Archived binary diagnostic: {results['archivedSample']['binaryCorrect']}/{len(items)}. "
          f"Linked {results['repairedOpus']['finalQueries']} repaired queries. "
          f"Matched {len(pairs)} group/year pairs.")


if __name__ == "__main__":
    main()
