"""Partition Table 9 by overlap with the 50 questions of Table 10.

Reads only released identifiers, provenance and archived meeting-identity flags.
Use --members to print the item IDs of each stratum. No query is executed.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATCHED = ROOT / "studies/matched_domains"
CONDITIONS = ("codex_text2sql", "codex_v2_sql_dom", "codex_text2cypher", "codex_v2_cy_dom")
LOOKUPS = {"pack_lookup", "pack_lookup_empty"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def admitted(directory, size):
    rows = []
    for group in ("core", "ran5"):
        path = ROOT / "benchmark" / directory / "gate" / group / "chain_items_admitted.jsonl"
        rows.extend(json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    index = {q["id"]: q for q in rows}
    require(len(rows) == len(index) == size, directory)
    return index


def matched_ids(items, main):
    selected = read(MATCHED / "frozen/selection.json")
    gold = read(MATCHED / "gold/selected_items.json")
    index = {row["selectedId"]: row for row in selected}
    require(len(selected) == len(index) == len(gold) == 50, "sample size")
    require(set(index) == {r["id"] for r in gold}, "selected identifiers")
    expected = {}
    for row in gold:
        key = row["id"]
        q, s = items[key], index[key]
        require(row == dict(q, suite=s["suite"]), key)
        require((s["suite"] == "main") == (key in main), key)
        require(s["anchorSha256"] == sha256(q["anchor"].encode()).hexdigest(), key)
        expected[s["packetId"]] = (q["wg"], q["question"], q["fields"])
    require(len(expected) == 50 and len(set(index) & main.keys()) == 35, "sample mapping")
    packets = read(ROOT / "studies/repeated_query_writers/packet_sources.json")["matched50"]
    for language in ("sql", "cypher"):
        for condition in ("schema_only", "schema_domains"):
            packet = ROOT / f"studies/codex_model_comparison/frozen/packets/{language}_{condition}.json"
            ref = packets[packet.stem]
            raw = (ROOT / ref["releaseFile"]).read_bytes()
            require(sha256(raw).hexdigest() == ref["sha256"], packet.name)
            data = json.loads(raw[raw.index(b'[{"wg"'):])
            require(data == read(packet), packet.name)
            rows = [(g["wg"], x) for g in data for x in g["items"]]
            actual = {x["id"]: (wg, x["question"], x["fields"]) for wg, x in rows}
            require(len(rows) == 50 and actual == expected, str(packet))
    return set(index)


def check_questions(main):
    files = ROOT / "responses/chain_eval"
    for language in ("sql", "cy"):
        for domains in (False, True):
            ids = set()
            for group in range(1, 6):
                wg = f"RAN{group}"
                path = (files / f"codex_v2/responses/{wg}_{language}_dom_codex.jsonl" if domains
                        else files / f"codex/chain_{language}_{wg}_codex.jsonl")
                for line in path.read_text(encoding="utf-8").splitlines():
                    answer = json.loads(line)
                    key = answer["id"]
                    digest = sha256(main[key]["question"].encode()).hexdigest()
                    require(key not in ids and main[key]["wg"] == wg == answer["wg"], key)
                    require(answer["questionSha256"] == digest and answer["family"] == main[key]["family"], key)
                    model = "codex-gpt-6.1-sol" + ("-domain" if domains else "")
                    method = "text2sql" if language == "sql" else "text2cypher"
                    require((answer["model"], answer["method"]) == (model, method), key)
                    ids.add(key)
            require(ids == main.keys(), str(path))


def misses(main):
    scores = read(MATCHED / "evidence/meeting_identity_source.json")
    require(scores["itemCount"] == len(main), "Table 9 population")
    sizes = Counter(q["family"] for q in main.values())
    result = {}
    for name in CONDITIONS:
        run = scores["conditions"][name]
        require(run["method"] == name, name)
        bad = set(run["missedItems"])
        require(run["checks"]["missing"] == 0 and run["run"] == "A", name)
        require(len(bad) == len(run["missedItems"]) and bad <= main.keys(), name)
        require(run["answered"]["identity"] == len(main) - len(bad), name)
        by_family = Counter(main[i]["family"] for i in bad)
        for family, n in sizes.items():
            reported = run["byTemplate"][family]
            require((reported["items"], reported["identity"]) == (n, n - by_family[family]), name)
        result[name] = bad
    return result


def partition(include_members):
    rows = {}
    main = admitted("items_final", 667)
    extension = admitted("headroom", 297)
    items = {**main, **extension}
    require(len(items) == 964, "disjoint suites")
    sample = matched_ids(items, main)
    remaining = main.keys() - sample
    require({items[i]["anchor"] for i in sample}.isdisjoint(main[i]["anchor"] for i in remaining),
            "anchor overlap")
    lookups = {i for i in remaining if main[i]["family"] in LOOKUPS}
    decisions = remaining - lookups
    reports = defaultdict(set)
    for i in sample | decisions:
        require(i not in decisions or items[i]["evidence"], i)
        for e in items[i]["evidence"]:
            require("/Final_Report/" in e["path"] and e["path"].endswith(".docx"), i)
            require(e["wgMeeting"] and len(e["sha256"]) == 64, i)
            reports[i].add((e["sha256"], e["path"], e["wgMeeting"]))

    def sources(ids, column):
        return {rec[column] for key in ids for rec in reports[key]}

    groups = []
    for col in range(3):
        used = sources(sample, col)
        other = {i for i in decisions if used.isdisjoint(sources([i], col))}
        require(len(used) == 51 and len(sources(other, col)) == 115, "report counts")
        groups.append(other)
    different = groups[0]
    require(groups[1] == groups[2] == different, "report partitions differ")
    cells = Counter((main[i]["wg"], main[i]["family"]) for i in different)
    require(len(cells) == 25 and min(cells.values()) > 0, "WG and decision-family coverage")
    manifest = ROOT / "sources/manifest.jsonl"
    index = {x["path"]: x for x in map(json.loads, manifest.read_text(encoding="utf-8").splitlines())}
    for i in sample | different:
        for digest, path, _ in reports[i]:
            require(index[path]["sha256"] == digest, path)
    for field in ("url", "archiveSha256"):
        shared = {index[path][field] for path in sources(sample, 1)}
        elsewhere = {index[path][field] for path in sources(different, 1)}
        require(all(shared | elsewhere) and shared.isdisjoint(elsewhere), field)
    check_questions(main)
    errors = misses(main)
    strata = [
        ("pack lookups", lookups, [176, 176, 176, 176, 176]),
        ("decisions with a shared report", decisions - different, [163, 0, 163, 0, 163]),
        ("decisions with other reports", different, [293, 0, 293, 0, 291]),
        ("all decisions outside sample", decisions, [456, 0, 456, 0, 454]),
        ("all main items outside sample", remaining, [632, 176, 632, 176, 630]),
    ]
    for label, ids, expected in strata:
        values = [len(ids)] + [len(ids - errors[k]) for k in CONDITIONS]
        require(values == expected, f"{label}: {values}")
        rows[label] = dict(zip(("items", *CONDITIONS), values))
        if include_members:
            rows[label]["ids"] = sorted(ids)
    return {"matchedItems": len(sample), "matchedReports": len(sources(sample, 0)),
            "otherReports": len(sources(different, 0)), "cells": len(cells), "strata": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--members", action="store_true")
    print(json.dumps(partition(parser.parse_args().members), indent=2))
