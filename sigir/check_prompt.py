"""Verify Figure 1 offline using the released readers and two restored SQLite indexes.

    python3 -B check_prompt.py --repo /path/to/vldb-2027 \
        --ran4-index /path/to/ran4.sqlite3 --plenary-index /path/to/plenary.sqlite3

The check rebuilds the two recorded requests in memory, without calling a model.
Only chunk positions, labels and digests are reported. Positions start at one.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


REV = "870b7a5339e454d3e91cc9c280a7807beb373d55"
CASE = "RAN4-full_chain-R4-2600495"
CODE = "scripts/publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark"
MODULES = ("run_identifier_route_reader", "run_chain_eval", "score_chain_eval",
           "measure_raw_source_route", "measure_text_route_ceiling", "build_plenary_index",
           "raw_source_text", "word97_text")


def verify(args, root):
    def read(path):
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-C", args.repo, "show", f"{REV}:{path}"],
            env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""))

    def example(path):
        item, = (r for r in map(json.loads, read(path).splitlines()) if r["id"] == CASE)
        return item

    # The archived tools discover their root using .git and open the indexes read-only.
    (root / ".git").mkdir()
    for path in [f"{CODE}/{name}.py" for name in MODULES] + ["scripts/tsg/RAN/formal/common/symbol_fonts.py"]:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(read("code/" + path))
    sys.path.insert(0, str(root / CODE))
    import run_identifier_route_reader as reader
    from measure_text_route_ceiling import index_path
    from score_chain_eval import cell_key

    index = index_path("RAN4")
    index.parent.mkdir(parents=True)
    index.symlink_to(args.ran4_index.resolve(strict=True))
    item = example("benchmark/items_final/gate/core/chain_items_admitted.jsonl")
    gold, = item["gold"]
    if len(gold) != 5:
        raise ValueError("Expected five reference values")
    result = {"commit": REV, "question": CASE}
    wg = reader.WgSource("RAN4")
    with closing(wg.con):
        for route in ("raw_source", "hopkey"):
            answer = example(f"responses/chain_eval/identifier_route/RAN4_{route}_qwen2_5_14b.jsonl")
            keys = [chunk["key"] for chunk in answer["retrieved"]]
            if route == "raw_source":
                chunks = {}
                plenary = reader.PlenarySource(args.plenary_index.resolve(strict=True))
                with closing(plenary.con):
                    reader.load(keys, [wg, plenary], chunks)
                texts = [reader.raw_visible(chunks[k], reader.PASSAGE_CHARS) for k in keys]
            else:
                texts = [reader.hop_visible(wg.index.by_chunk(*k.split(":", 1)), reader.PASSAGE_CHARS)
                         for k in keys]
            request = reader.passage_request(item, answer["model"], texts)
            digest = reader.request_sha(request)
            if digest != answer["requestSha256"] or len(texts) != 24:
                raise ValueError(f"{route} does not reproduce the archived 24-chunk request")
            pieces = [reader.meeting_spelling(text.lower()) for text in texts]
            hits = {value: [i for i, text in enumerate(pieces, 1) if cell_key(value) in text]
                    for value in gold}
            if not all(hits.values()):
                raise ValueError(f"Missing reference values in {route}")
            rows, = answer["rows"]
            meetings = [rows[i] for i in (1, 3)]
            instruction = request["messages"][0]["content"]
            if route == "raw_source" and (meetings != ["RAN4#102-e", "RAN#96"]
                                          or not all(v in instruction for v in meetings)
                                          or any(cell_key(v) in t for v in meetings for t in pieces)):
                raise ValueError("Unexpected source-text meeting labels or instruction examples")
            result[route] = {"request_sha256": digest, "chunks": len(texts),
                             "reference_positions": hits, "returned_meetings": meetings,
                             "returned_meetings_in_instruction": [v for v in meetings if v in instruction]}
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--repo", type=Path, required=True, help="Local clone containing the release commit")
    cli.add_argument("--ran4-index", type=Path, required=True, help="Restored RAN4 retrieval index")
    cli.add_argument("--plenary-index", type=Path, required=True, help="Restored plenary index")
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(verify(cli.parse_args(), Path(work))))
