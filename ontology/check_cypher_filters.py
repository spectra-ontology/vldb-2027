#!/usr/bin/env python3
"""Inspect archived scope predicates, rows and their supporting RAN1 records offline."""

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESPONSES = ROOT / "responses/chain_eval"
RECORDS = ROOT / "records/phase-2/RAN1"
MODEL = "codex-gpt-6.1-sol"
MARKER = "document_disposition"
CASES = {  # gold, returned
    "RAN1-disposition_pack-R1-2009625": (2, 1),
    "RAN1-pack_origin-RP-253013": (28, 18),
}


def require(condition, context):
    if not condition:
        raise ValueError(f"Archive differs from the documented case: {context}")


def by_id(paths):
    result = {}
    for path in paths:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                require(row["id"] not in result, (path, row["id"]))
                result[row["id"]] = row
    return result


def query(item, response, model, language):
    digest = hashlib.sha256(item["question"].encode()).hexdigest()
    require(response["model"] == model and response["questionSha256"] == digest, item["id"])
    attempt, = response["attempts"]
    return attempt[language]


def schema_only(items):
    lookups = {"pack_lookup", "pack_lookup_empty"}
    ids = [key for key, item in items.items() if item["family"] not in lookups]
    require(len(items) == 667 and len(ids) == 481, "question coverage")
    for prefix, language, field, stored in (
        ("sql", "sql", "scope", "whole_target"),
        ("cy", "cypher", "resolutionScope", MARKER),
    ):
        responses = by_id(RESPONSES / f"codex/chain_{prefix}_RAN{i}_codex.jsonl" for i in range(1, 6))
        require(responses.keys() == items.keys(), language)
        # Inspect the IN lists in these archived queries, including normalized spellings.
        pattern = re.compile(rf"\.{field}\b[^\n]{{0,100}}?\bIN\s*[\[(]([^\]\)]+)")
        for key in ids:
            response = responses[key]
            text = query(items[key], response, MODEL, language)
            literals, = pattern.findall(text)
            values = {re.sub("[^a-z]", "", x.lower()) for x in literals.split(",")}
            require("document" in values and stored.replace("_", "") not in values, key)
            require("assessmentMethod" not in text and response["rows"] == [], key)
        print(f"Schema only, {language}: {len(ids)} empty responses, {field} lists omit {stored}")


def supports():
    """Index every qualifying disposition, including alternative evidence for a row."""
    resolutions = {}
    for path in sorted(RECORDS.glob("resolutions_*.jsonld")):
        for record in json.loads(path.read_bytes())["@graph"]:
            require(record["@id"] not in resolutions, record["@id"])
            resolutions[record["@id"]] = record
    index = defaultdict(dict)
    for d in json.loads((RECORDS / "decision_dispositions.jsonld").read_bytes())["@graph"]:
        scope = json.loads(d["assessmentMethod"])["scope"]
        if d["evidenceStatus"] != "source_verified" or scope != "whole_target":
            continue
        resolution = resolutions[d["dispositionOf"]]
        key = (d["targetTdocNumber"], d["dispositionCode"], resolution["madeAt"])
        index[key][d["dispositionId"]] = (d, resolution)
    return index


def check_rows(item, returned, index):
    key = item["id"]
    gold = set(map(tuple, item["gold"]))
    require(returned < gold and (len(gold), len(returned)) == CASES[key], key)
    omitted = {}
    agreements = set()
    for row in sorted(gold):
        fields = dict(zip(item["fields"], row))
        doc = fields.get("document", item["anchor"].split(":", 1)[1])
        code, meeting = fields["disposition"], fields["wg_meeting"]
        evidence, = [
            e for e in item["evidence"]
            if (e["document"], e["disposition"], e["wgMeeting"]) == (doc, code, meeting)
        ]
        links = index[doc, code, "tdoc:meeting/" + meeting.replace("#", "_")]
        d, resolution = links[evidence["dispositionId"]]
        source = (d["evidencePath"], d["evidenceSha256"], d["evidenceLocator"])
        require(source == (evidence["path"], evidence["sha256"], evidence["locator"]), doc)
        marked = any(r.get("resolutionScope") == MARKER for _, r in links.values())
        require(marked == (row in returned), (key, row))
        pair = (doc, meeting, evidence["sha256"])
        if row in returned:
            require(code == "agreed", doc)
            agreements.add(pair)
        else:
            require(code == "endorsed" and "Agreement" in resolution["@type"], doc)
            require("resolutionScope" not in resolution and pair not in omitted, doc)
            omitted[pair] = d["dispositionId"]
    require(omitted.keys() <= agreements, (key, "paired rows in the same report"))
    return list(omitted.values())


def follow_up(items):
    archive = ROOT / "responses/final/codex_rerun/cypher_miss_diagnosis.json"
    report = json.loads(archive.read_bytes())
    index = supports()
    previous = {}
    for label, short in (("domain", "dom"), ("explore", "exp")):
        model = f"{MODEL}-{label}"
        require(report["totals"][model] == {"answerable": [579, 581], "empty": [86, 86]}, model)
        misses = [m for m in report["misses"] if m["run"] == model]
        require(len(misses) == 2 and {m["id"] for m in misses} == CASES.keys(), label)
        responses = by_id([RESPONSES / f"codex_v2/responses/RAN1_cy_{short}_codex.jsonl"])
        for miss in misses:
            key = miss["id"]
            response = responses[key]
            text = query(items[key], response, model, "cypher")
            require(re.search(rf":Resolution\s*\{{\s*resolutionScope\s*:\s*'{MARKER}'\s*\}}", text), key)
            returned = set(map(tuple, response["rows"]))
            require(returned == previous.setdefault(key, returned), key)
            omitted = check_rows(items[key], returned, index)
            preview = len(miss["onlyInGold"])
            require(miss["cause"] == "unclassified" and preview == min(5, len(omitted)), key)
            print(f"{label}, {key}: {len(returned)}/{len(items[key]['gold'])} rows returned, "
                  f"omitted endorsements = {len(omitted)}, preview = {preview}")
            if label == "domain":
                for disposition in omitted:
                    print(f"  {disposition}")


if __name__ == "__main__":
    gate = ROOT / "benchmark/items_final/gate"
    items = by_id(gate / part / "chain_items_admitted.jsonl" for part in ("core", "ran5"))
    schema_only(items)
    follow_up(items)
