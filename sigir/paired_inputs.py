r"""Audit the paired reader runs offline with Python 3.11 or later.

    python3 -B paired_inputs.py --repo /path/to/vldb-2027
    python3 -B paired_inputs.py --repo /path/to/vldb-2027 \
        --index-dir /path/to/wg-indexes --plenary-index /path/to/plenary.sqlite3

The first command checks saved answers and the disposition projection. The
second also reconstructs each recorded request from the ordered passage IDs,
checks its digest and pairs questions by coverage of the two reader inputs.
The index directory holds ran1.sqlite3 through ran5.sqlite3 or their
ran1_restored.sqlite3 through ran5_restored.sqlite3 equivalents.

Each paired table reports exact and extra-row counts on the questions whose
reference strings all occur in both sets of passages for that reader.
Gold plus extra means the predicted row set strictly contains the gold set.

Add --write-trace PATH to create an ordered JSONL trace. Each hit list contains
zero-based positions in the sorted unique normalized gold values for that item.
The outer list follows the recorded chunks, including chunks with no hits.
Resolution IDs come from the WG index metadata, independent of string matching.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile


# Keep the evidence fixed when the checkout contains later documentation.
REV = "870b7a5339e454d3e91cc9c280a7807beb373d55"
CODE = "scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark"
MODELS = {"qwen2.5:14b": "qwen2_5_14b", "llama3.1:8b": "llama3_1_8b"}
ROUTES = {"raw_source": "raw_wgtsg_1500", "hopkey": "hopkey_1500"}


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def snapshot(repo):
    git = ["git", "--no-replace-objects", "-C", repo]
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    if subprocess.run([*git, "cat-file", "-e", REV + "^{commit}"], env=env).returncode:
        raise SystemExit(f"Evidence commit {REV} is required. In a shallow clone, run "
                         f"git fetch --depth=1 origin {REV} before this offline check.")

    def read(path):
        return subprocess.check_output([*git, "show", f"{REV}:{path}"], env=env)

    return read


def stage_tools(read, root, replay):
    # The released readers locate their index paths relative to a .git directory.
    (root / ".git").mkdir()
    paths = [f"{CODE}/score_chain_eval.py"]
    if replay:
        paths.extend(f"{CODE}/{name}.py" for name in (
            "run_identifier_route_reader", "run_chain_eval", "measure_raw_source_route",
            "measure_text_route_ceiling", "build_plenary_index", "raw_source_text", "word97_text"))
        paths.append("scripts/tsg/RAN/formal/common/symbol_fonts.py")
    for path in paths:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(read("code/" + path))
    sys.path.insert(0, str(root / CODE))


def open_indexes(stack, directory, plenary_path):
    import run_identifier_route_reader as reader
    from measure_text_route_ceiling import index_path

    groups = {}
    for i in range(1, 6):
        wg = f"RAN{i}"
        paths = [directory / f"ran{i}{suffix}.sqlite3" for suffix in ("", "_restored")]
        source = next((p for p in paths if p.is_file()), None)
        check(source, f"Missing {wg} retrieval index in {directory}")
        link = index_path(wg)
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(source.resolve(strict=True))
        groups[wg] = reader.WgSource(wg)
        stack.callback(groups[wg].con.close)
    plenary = reader.PlenarySource(plenary_path.resolve(strict=True))
    stack.callback(plenary.con.close)
    return groups, plenary


def lexical_features(question, passages):
    """Lengths and sparse question-term counts in exactly the text fed to the reader."""
    def tokens(text):
        return re.findall(r"[a-z0-9]+", text, re.I | re.ASCII)

    indices = {term: i for i, term in enumerate(dict.fromkeys(t.lower() for t in tokens(question)))}
    features = []
    for text in passages:
        words = tokens(text)
        counts = Counter(indices[w.lower()] for w in words if w.lower() in indices)
        features.append([len(words), *sorted(counts.items())])
    return features


def replay_request(indexes, route, item, response, trace):
    import run_identifier_route_reader as reader
    from score_chain_eval import meeting_spelling, cell_key

    groups, plenary = indexes
    wg = groups[item["wg"]]
    keys = [chunk["key"] for chunk in response["retrieved"]]
    resolutions = {}
    if route == "raw_source":
        chunks = {}
        reader.load(keys, [wg, plenary], chunks)
        texts = [reader.raw_visible(chunks[k], reader.PASSAGE_CHARS) for k in keys]
        if trace is not None:
            for i, key in enumerate(keys):
                if key.startswith("w:"):
                    prefix, group, rowid = key.split(":")
                    check(group == item["wg"], key)
                    collection, meta = wg.con.execute(
                        "SELECT collection, meta FROM docs WHERE id = ?", (int(rowid),)).fetchone()
                    if collection.endswith("_resolution_chunks"):
                        resolutions[i] = json.loads(meta)["resolutionId"]
    else:
        records = [wg.index.by_chunk(*k.split(":", 1)) for k in keys]
        texts = [reader.hop_visible(row, reader.PASSAGE_CHARS) for row in records]
        if trace is not None:
            resolutions = {i: json.loads(row["metaJson"])["resolutionId"]
                           for i, row in enumerate(records)
                           if keys[i].split(":", 1)[0].endswith("_resolution_chunks")}
    request = reader.passage_request(item, response["model"], texts)
    check(reader.request_sha(request) == response["requestSha256"],
          (response["model"], route, item["id"], "request digest"))
    # Only the retrieved passages count. Instructions and questions can contain examples.
    pieces = [meeting_spelling(text.lower()) for text in texts]
    values = sorted({cell_key(value) for row in item["gold"] for value in row})
    hits = [[i for i, value in enumerate(values) if value in piece] for piece in pieces]
    if trace is not None:
        trace.append(dict(id=item["id"], model=response["model"], route=route,
                          requestSha256=response["requestSha256"], hits=hits, resolutions=resolutions,
                          lexical=lexical_features(item["question"], texts)))
    return bool(values) and len({i for chunk in hits for i in chunk}) == len(values)


def compare(read, items, model, route, indexes, trace):
    from score_chain_eval import key

    seen, exact, extra, projected, covered = set(), set(), set(), set(), set()
    readable = set()
    for i in range(1, 6):
        wg = f"RAN{i}"
        path = f"responses/chain_eval/identifier_route/{wg}_{route}_{MODELS[model]}.jsonl"
        for response in map(json.loads, read(path).splitlines()):
            uid = response["id"]
            item = items[uid]
            pack = response["packing"]
            check(uid not in seen and item["wg"] == response["wg"] == wg
                  and response["family"] == item["family"] and response["model"] == model
                  and response["method"] == "identifier_" + route and pack["variant"] == ROUTES[route]
                  and pack["packedChunks"] == len(response["retrieved"])
                  and pack["promptTokens"] <= pack["promptTokenLimit"] == 12288
                  and response["questionSha256"] == hashlib.sha256(item["question"].encode()).hexdigest(),
                  (path, uid))
            seen.add(uid)
            if indexes and replay_request(indexes, route, item, response, trace):
                covered.add(uid)
            rows = response["rows"]
            if rows is None:
                continue
            readable.add(uid)
            gold, given = set(map(key, item["gold"])), set(map(key, rows))
            if given == gold:
                exact.add(uid)
            elif given > gold:
                extra.add(uid)
            # A wrong-width response stays incorrect even after projecting away one field.
            fields = item["fields"]
            if "disposition" in fields and all(len(row) == len(fields) for row in rows):
                j = fields.index("disposition")
                if ({row[:j] + row[j + 1:] for row in gold} ==
                        {row[:j] + row[j + 1:] for row in given}):
                    projected.add(uid)
    check(seen == items.keys(), (model, route, "question IDs"))
    return exact, extra, projected, covered, readable


def paired(ids, source, keys):
    se, sx, _, sc, sr = source
    ke, kx, _, kc, kr = keys
    common = ids & sc & kc
    return dict(questions=len(ids), readable_responses=len(sr & common) + len(kr & common),
                source_covered=len(ids & sc), keys_covered=len(ids & kc),
                both_covered=len(common), source_exact=len(common & se), keys_exact=len(common & ke),
                both_exact=len(common & se & ke), source_only_exact=len((common & se) - ke),
                keys_only_exact=len((common & ke) - se), neither_exact=len(common - se - ke),
                source_gold_plus_extra=len(common & sx), keys_gold_plus_extra=len(common & kx))


def verify(args, stack):
    read = snapshot(args.repo)
    root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
    stage_tools(read, root, args.index_dir is not None)
    indexes = open_indexes(stack, args.index_dir, args.plenary_index) if args.index_dir else None
    questions = [q for part in ("core", "ran5") for q in map(json.loads, read(
        f"benchmark/items_final/gate/{part}/chain_items_admitted.jsonl").splitlines())]
    items = {q["id"]: q for q in questions}
    nonempty = {u for u, q in items.items() if q["gold"]}
    revisions = {u for u, q in items.items() if q["family"] == "revision_chain"}
    decisions = {u for u, q in items.items() if "disposition" in q["fields"]}
    check(len(questions) == len(items) == 667 and len(nonempty) == 581 and len(revisions) == 82
          and all(len(items[u]["gold"]) == 1 for u in revisions), "question inventory")
    labels = [[row[items[u]["fields"].index("disposition")] for row in items[u]["gold"]]
              for u in decisions]
    counts = Counter(code for group in labels for code in group)
    agreed = sum(set(group) == {"agreed"} for group in labels)
    check(len(decisions) == 481 and agreed == 477 and
          counts == {"agreed": 1755, "endorsed": 12, "not_treated": 1}, "disposition labels")
    report = dict(evidence_commit=REV, disposition=dict(questions=len(decisions),
                  all_rows_agreed=agreed, rows_by_code=counts), requests_verified=0, readers={})
    trace = [] if args.write_trace else None
    for model in MODELS:
        result = {}
        runs = {route: compare(read, items, model, route, indexes, trace) for route in ROUTES}
        for route, (exact, extra, projected, _, _) in runs.items():
            result[route] = dict(nonempty_exact=len(nonempty & exact),
                                 disposition_exact=len(decisions & exact),
                                 exact_without_disposition=len(projected),
                                 revision_questions=len(revisions), revision_exact=len(revisions & exact),
                                 revision_gold_plus_extra=len(revisions & extra))
            check((decisions & exact) <= projected, (model, route, "projection"))
        if indexes:
            report["requests_verified"] += len(items) * len(runs)
            for name, ids in (("nonempty", nonempty), ("revision", revisions)):
                result[name + "_paired"] = paired(ids, runs["raw_source"], runs["hopkey"])
        report["readers"][model] = result
    if trace is not None:
        check(len(trace) == report["requests_verified"] == 2668, "trace size")
        trace.sort(key=lambda row: (row["id"], row["model"], row["route"]))
        with args.write_trace.open("x", encoding="utf-8", newline="\n") as stream:
            for row in trace:
                stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Local Git clone containing the evidence")
    parser.add_argument("--index-dir", type=Path, help="Directory with five WG retrieval SQLite indexes")
    parser.add_argument("--plenary-index", type=Path, help="Restored plenary SQLite index")
    parser.add_argument("--write-trace", type=Path, help="New JSONL output path for per-chunk hit positions")
    args = parser.parse_args()
    if (args.index_dir is None) != (args.plenary_index is None):
        parser.error("Supply --index-dir and --plenary-index together for prompt replay.")
    if args.write_trace and not args.index_dir:
        parser.error("--write-trace requires --index-dir and --plenary-index.")
    with ExitStack() as stack:
        print(json.dumps(verify(args, stack), indent=2, sort_keys=True))
