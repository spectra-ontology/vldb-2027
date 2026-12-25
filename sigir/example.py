"""Inspect two TraceChain questions and compare archived reader outputs.

    python3 example.py
    python3 example.py --responses
    python3 example.py --responses --repo /path/to/vldb-2027

The online examples read 742 kB of questions and optionally 500 kB of replies.
Offline mode reads the same Git objects, independent of the working tree.
"""

import argparse
import hashlib
import json
import subprocess
from urllib.request import urlopen


COMMIT = "870b7a5339e454d3e91cc9c280a7807beb373d55"
ROOT = f"https://raw.githubusercontent.com/spectra-ontology/vldb-2027/{COMMIT}"
ITEMS = "benchmark/items_final/gate/core/chain_items_admitted.jsonl"
RESPONSES = "responses/chain_eval/identifier_route/RAN4_{}_qwen2_5_14b.jsonl"
PINS = {
    ITEMS: "9f1b58a248ae56485d0349e4254d66e786f091fd7d838f0a8b1cedab5e6a0be2",
    RESPONSES.format("raw_source"): "f06fc2061e49b4ae49f6056527307abf9e5bcf53ac0ba9b1b6ee684c37f252d0",
    RESPONSES.format("hopkey"): "8aff0492306baa6f2c6199e84a2f52b281b506e605b876b455d4b046230592c9",
}
IDS = ("RAN4-full_chain-R4-2600495", "RAN4-pack_lookup_empty-R4-2109156")


def load(path, repo):
    if repo:
        data = subprocess.check_output(["git", "-C", repo, "show", f"{COMMIT}:{path}"])
    else:
        with urlopen(f"{ROOT}/{path}", timeout=30) as stream:
            data = stream.read()
    if hashlib.sha256(data).hexdigest() != PINS[path]:
        raise SystemExit(f"SHA-256 mismatch for {path}")
    return {row["id"]: row for row in map(json.loads, data.splitlines()) if row["id"] in IDS}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", help="Use a local Git clone containing the pinned commit")
    parser.add_argument("--responses", action="store_true", help="Show Qwen2.5 14B outputs for two retrieval routes")
    args = parser.parse_args()
    items = load(ITEMS, args.repo)
    replies = {}
    if args.responses:
        for route in ("raw_source", "hopkey"):
            replies[route] = load(RESPONSES.format(route), args.repo)

    for uid in IDS:
        item = items[uid]
        print(f"\n{uid}\n{item['question']}")
        print("Fields", json.dumps(item["fields"]))
        print("Reference rows", json.dumps(item["gold"]))
        for ref in item["evidence"]:
            print("Decision", ref["disposition"], ref["path"].split("/")[-1], ref["locator"])
        for route, answers in replies.items():
            answer = answers[uid]
            if answer["questionSha256"] != hashlib.sha256(item["question"].encode()).hexdigest():
                raise SystemExit(f"Question mismatch for {route} on {uid}")
            pack = answer["packing"]
            print(f"{answer['model']} {route} ({pack['packedChunks']} chunks,"
                  f" {pack['promptTokens']} prompt tokens)", json.dumps(answer["rows"]))


if __name__ == "__main__":
    main()
