"""Check the paper's IR counts against a local Git object, using only archived measurements."""
import argparse
from collections import Counter
import hashlib
import json
import os
from statistics import median
import subprocess


REV = "870b7a5339e454d3e91cc9c280a7807beb373d55"
CASE = "RAN4-full_chain-R4-2600495"
QWEN, LLAMA = "qwen2.5:14b", "llama3.1:8b"
ROUTES = {
    "raw_source": ("raw_source_route", "raw_wgtsg_1500", 575, 2299),
    "hopkey": ("text_route_ceiling", "hopkey_1500", 554, 34),
}
COMPARISONS = {
    "raw_source": {"raw_wg_1500": (16, 543)},
    "hopkey": {"idkey_1500": (383, 7), "hopany_1500": (573, 550),
               "bm25_8x1500": (59, 8), "dense_8x1500": (1, 8), "rrf_8x1500": (19, 8),
               "bm25_12x4000": (66, 12), "dense_12x4000": (1, 12), "rrf_12x4000": (40, 12)},
}


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def single(records, **keys):
    row, = (r for r in records if all(r[k] == v for k, v in keys.items()))
    return row


def overlap(items, covered):
    eligible = {uid for uid, q in items.items() if q["gold"]}
    source, keys = covered["raw_wgtsg_1500"], covered["hopkey_1500"]
    groups = {"both": source & keys, "source_only": source - keys,
              "keys_only": keys - source, "neither": eligible - (source | keys)}
    families = {k: Counter(items[uid]["family"] for uid in ids) for k, ids in groups.items()}
    sizes = {k: len(ids) for k, ids in groups.items()}
    check(sizes == dict(both=553, source_only=22, keys_only=1, neither=5), sizes)
    check(families["source_only"] == dict(revision_chain=19, clause_history=2, pack_origin=1)
          and families["keys_only"] == dict(full_chain=1)
          and families["neither"] == dict(revision_chain=4, pack_origin=1), families)
    mentions = covered["hopany_1500"]
    gained = Counter(items[uid]["family"] for uid in mentions - keys)
    check(covered["idkey_1500"] <= keys <= mentions and (mentions - keys) <= groups["source_only"]
          and gained == dict(revision_chain=18, pack_origin=1), gained)
    return dict(totals=sizes, by_family=families, recovered_with_mentions=gained)


def other_inputs(read, items, hashes):
    """Check separate reference-selected inputs and interactive searches on the original questions."""
    import re

    def load(pattern, method, model, ids):
        rows = [r for i in range(1, 6) for r in read(pattern.format(wg=f"RAN{i}"))]
        check(len(rows) == len(ids) and {r["id"] for r in rows} == ids, pattern)
        check(all(r["method"] == method and r["model"] == model and r["questionSha256"] == hashes[r["id"]]
                  and items[r["id"]]["wg"] == r["wg"] for r in rows), method)
        return {r["id"]: r for r in rows}

    # Apply the archived scorer's case and bis rules. Test the plenary suffix separately.
    def exact(uid, answer, ignore=()):
        def normalized(row):
            cells = []
            for field, value in zip(items[uid]["fields"], row):
                text = "" if value is None else str(value).strip().lower()
                text = re.sub(r"(#\d+)-e-b(?:is)?(?![a-z0-9])", r"\1bis-e", text)
                text = re.sub(r"(#\d+)-?b(?:is)?(?![a-z0-9])", r"\1bis", text)
                cells.append(text.removesuffix("-e") if field in ignore and text != "ran1#100-e" else text)
            return len(row), tuple(cells)
        return answer is not None and set(map(normalized, answer)) == set(map(normalized, items[uid]["gold"]))

    folder = "responses/chain_eval/oracle_evidence/"
    contexts = {r["id"]: r for r in read(folder + "oracle_contexts.jsonl")}
    check(contexts.keys() == {u for u, q in items.items() if q["gold"]} and len(contexts) == 581
          and median(c["chunkCount"] for c in contexts.values()) == 3, "Reference-selected chunks")
    oracle, paired = {}, []
    for method, target in (("oracle_evidence_textonly", (16, 1, 53)), ("oracle_evidence", (580, 323, 58))):
        run = load(folder + "{wg}_" + method + "_llama3_1_8b.jsonl", method, LLAMA, contexts.keys())
        chunks = lambda row: [(x["collection"], x["chunkId"]) for x in row]
        check(all(c["questionSha256"] == hashes[u] and chunks(c["chunks"]) == chunks(run[u]["retrieved"])
                  for u, c in contexts.items()), method)
        covered = sum("missing" not in c["containment"][method]["rows"] for c in contexts.values())
        correct = {u for u, r in run.items() if exact(u, r["rows"])}
        windows = Counter(r["oracle"]["numCtx"] for r in run.values())
        filled = {u for u, r in run.items() if r["oracle"]["contextFilled"]}
        check((covered, len(correct), windows[32768]) == target and set(windows) == {16384, 32768}
              and filled == {"RAN5-pack_origin-RP-190076"}, method)
        oracle[method] = dict(covered=covered, exact=len(correct), windows=windows, filled=sorted(filled))
        paired.append((run, correct))
    a, b = paired[0][0], paired[1][0]
    common = {u for u in a if a[u]["oracle"]["numCtx"] == b[u]["oracle"]["numCtx"]}
    check(len(common) == 576 and len(common - filled) == 575
          and all(correct <= common - filled for _, correct in paired), "Matched Llama windows")
    oracle.update(same_window=len(common), same_window_unfilled=len(common - filled))

    directory = "studies/first_response_cost/"
    identity = read(directory + "figure3_identity.json")["methods"]
    costs = read(directory + "summary.json")["routes"]
    agents = {}
    for route, method, expected, tokens in (("text_search", "text_search", [652, 654, 654], 282316017),
                                            ("raw_text", "raw_index", [551, 557], 336506925)):
        recorded, relaxed = [], []
        for tag in "ABC"[:len(expected)]:
            suffix = "" if tag == "A" else "_run" + tag
            base = (f"responses/chain_eval/text_search_full{suffix}" if route == "text_search" else
                    f"responses/final/supplement_cycle/raw_agent/run{tag}/collected")
            run = load(base + "/{wg}_" + method + "_claude_subagent.jsonl", method, "claude-subagent", items.keys())
            def hits(ignore):
                return {u for u, r in run.items() if exact(u, r["rows"], ignore)}
            strict, plenary = hits(()), hits(("tsg_meeting",))
            check(strict <= plenary == hits(("tsg_meeting", "wg_meeting"))
                  and len(plenary) == identity[method]["exactByRun"][method + "_run" + tag], (route, tag))
            recorded.append(len(strict))
            relaxed.append(len(plenary))
        n = len(items) * len(expected)
        c = costs[route]
        first = c["first_submission"]
        usage = first["usage"]
        check(recorded == expected and c["completed_items"] == n and c["completed_sessions"] == 15 * len(expected)
              and tokens == first["processed_input_tokens"] == sum(usage[k] for k in (
                  "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
              and tokens / n == first["processed_input_tokens_per_item"], route)
        agents[route] = dict(assigned=n, exact_by_run=recorded, identity_by_run=relaxed,
                             plenary_suffix_gains=sum(relaxed) - sum(recorded), processed_input=tokens,
                             mean_input=tokens / n)
    return dict(llama_reference_selected=oracle, opus_bm25=agents)


def verify(repo):
    def read(path):
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "-C", repo, "show", f"{REV}:{path}"],
            env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""))
        return [json.loads(s) for s in data.splitlines()] if path.endswith(".jsonl") else json.loads(data)

    def questions(directory, n):
        rows = [r for part in ("core", "ran5") for r in
                read(f"benchmark/{directory}/gate/{part}/chain_items_admitted.jsonl")]
        by_id = {r["id"]: r for r in rows}
        check(n == len(by_id) == len(rows), directory)
        return by_id

    items, order = questions("items_final", 667), questions("headroom", 297)
    counts = Counter(q["family"] for q in items.values() if q["gold"])
    check(sum(counts.values()) == 581 and all(q["expectsEmpty"] == (not q["gold"]) ==
          (q["family"] == "pack_lookup_empty") for q in items.values()), "Main denominators")
    hashes = {uid: hashlib.sha256(q["question"].encode()).hexdigest() for uid, q in items.items()}
    report = dict(commit=REV, main=len(items), nonempty=sum(counts.values()), order=len(order), pre_packing={},
                  counts={}, qwen_by_family={}, qwen_lookups={}, example={"id": CASE, "gold": items[CASE]["gold"]})
    runs = read("responses/final/identifier_route/summary.json")["runs"]
    budget = read("responses/final/identifier_route/budget_containment.json")
    check(budget["promptTokenLimit"] == 12288, "Prompt budget")
    dense = single(read("responses/chain_eval/summary.json")["runs"], method="dense", model=QWEN)

    def lookups(run):
        a = single(run["abstentionByTemplate"], template="pack_lookup")
        check((a["emptyItems"], a["answerableItems"]) == (86, 100), "Pack counts")
        return dict(exact_empty_86=a["onEmpty"], empty_on_nonempty_100=a["onAnswerable"],
                    exact_nonempty_100=a["exactOnAnswerable"])

    report["qwen_lookups"]["dense"] = lookups(dense)
    covered = {}
    for route, (folder, variant, expected_full, expected_median) in ROUTES.items():
        base = f"responses/final/{folder}"
        groups = read(base + "/ceiling.json")["groups"]
        summary = single(groups, by="total", value="all")
        observations = read(base + "/items.jsonl")
        check(len(observations) == 667 and {r["id"] for r in observations} == items.keys()
              and (summary["n"], summary["emptyGold"]) == (581, 86), route)
        variants = {variant: (expected_full, expected_median), **COMPARISONS[route]}
        for obs in observations:
            uid = obs["id"]
            item = items[uid]
            gold = "\n".join(sorted(json.dumps(r, ensure_ascii=False) for r in item["gold"]))
            check(obs["questionSha256"] == hashes[uid] and obs["fields"] == item["fields"]
                  and obs["goldSha256"] == hashlib.sha256(gold.encode()).hexdigest()
                  and obs["family"] == item["family"] and obs["goldRows"] == len(item["gold"]), uid)
        for name, expected in variants.items():
            rows = {r["id"]: r["routes"][name] for r in observations if r["goldRows"]}
            check(all(len(r["rows"]) == len(items[uid]["gold"])
                      and set(r["rows"]) <= {"missing", "chunk", "document", "documents"}
                      for uid, r in rows.items()), name)
            covered[name] = {uid for uid, r in rows.items() if "missing" not in r["rows"]}
            n = len(covered[name])
            mid = median(r["chunks"] for r in rows.values())
            saved = summary["routes"][name]
            check((n, mid) == (saved["allRows"], saved["chunksMedian"]) == expected, name)
            if name.startswith(("bm25_", "dense_", "rrf_")):
                check(all(r["chunks"] == mid for r in rows.values()), name)
            hits = Counter(items[uid]["family"] for uid in covered[name])
            for family, size in counts.items():
                group = single(groups, by="family", value=family)
                check(group["n"] == size and group["routes"][name]["allRows"] == hits[family], (name, family))
            report["pre_packing"][name] = dict(full=n, median_chunks=mid)
            if name == "hopkey_1500":
                multiple = sum("documents" in rows[uid]["rows"] for uid in covered[name])
                check(multiple == saved["multiDocument"] == 371, name)
                report["pre_packing"][name]["multiple_records"] = multiple
        full = Counter(items[uid]["family"] for uid in covered[variant])
        report["counts"][route] = dict(full=expected_full, median_chunks=expected_median)
        for reader in (QWEN, LLAMA):
            run = single(runs, method="identifier_" + route, model=reader)
            b = budget["runs"][f"{route}/{reader}"]
            check(b["variant"] == variant and b["responses"] == 667 and b["answerable"] == 581
                  and not (run["missing"] or run["staleQuestion"])
                  and set(b["byFamily"]) == counts.keys(), (route, reader))
            by_family = {}
            for family, n in counts.items():
                row = single(run["groups"], by="family", value=family)
                part = b["byFamily"][family]
                packed, size = map(int, part["budgetAllRows"].split("/"))
                check(row["n"] == size == n and part["routeAllRows"] == f"{full[family]}/{n}", family)
                by_family[family] = dict(n=n, full=full[family], packed=packed, exact=row["exact"])
            packed = sum(r["packed"] for r in by_family.values())
            exact = sum(r["exact"] for r in by_family.values())
            empty = single(run["groups"], by="family", value="pack_lookup_empty")
            total = single(run["groups"], by="all", value="all")
            check(b["routeAllRows"] == f"{expected_full}/581" and b["budgetAllRows"] == f"{packed}/581"
                  and empty["n"] == 86 and total["n"] == 667 and exact + empty["exact"] == total["exact"],
                  (route, reader))
            report["counts"][route][reader] = dict(packed=packed, exact=exact, exact_empty=empty["exact"])
            if reader == QWEN:
                report["qwen_by_family"][route] = by_family
                pack = lookups(run)
                check(pack["exact_empty_86"] == empty["exact"]
                      and pack["exact_nonempty_100"] == by_family["pack_lookup"]["exact"], route)
                report["qwen_lookups"][route] = pack
                r = single(read(f"responses/chain_eval/identifier_route/RAN4_{route}_qwen2_5_14b.jsonl"), id=CASE)
                p = r["packing"]
                case = single(observations, id=CASE)["routes"][variant]
                check(r["questionSha256"] == hashes[CASE] and CASE in covered[variant]
                      and p["routeChunks"] == case["chunks"] and p["variant"] == variant
                      and p["packedChunks"] == len(r["retrieved"])
                      and p["promptTokens"] <= p["promptTokenLimit"] == 12288, CASE)
                report["example"][route] = dict(rows=r["rows"], full_chunks=case["chunks"],
                                               packed_chunks=p["packedChunks"], prompt_tokens=p["promptTokens"])
    report["pre_packing_overlap"] = overlap(items, covered)
    report.update(other_inputs(read, items, hashes))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="Local vldb-2027 checkout containing the cited commit")
    print(json.dumps(verify(parser.parse_args().repo), indent=2, sort_keys=True))
