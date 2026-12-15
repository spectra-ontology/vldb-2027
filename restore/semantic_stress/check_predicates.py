#!/usr/bin/env python3
"""Verify §5.4 reference-query sensitivity and summarize the separate stored-SQL stress."""
import argparse
import gzip
import hashlib
import json
import shutil
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from original import measure_relational_equivalence as ref

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREDICATES = {
    "base": ref.VERIFIED,
    "drop_scope": "d.evidence_status = 'source_verified'",
    "drop_evidence": "d.scope = 'whole_target'",
    "drop_both": "1 = 1",
}


def verify(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1 << 20), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise SystemExit(f"SHA-256 mismatch: {path}")


def database(wg, target, digests):
    filename = f"{wg}.sqlite"
    path = ROOT / "sqlite" / filename
    if wg != "RAN1":
        src = path.with_suffix(".sqlite.gz")
        verify(src, digests[src.name])
        path = target / filename
        with gzip.open(src, "rb") as inp, path.open("wb") as out:
            shutil.copyfileobj(inp, out)
    verify(path, digests[filename])
    return sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)


def check_sql(rows, observations):
    digests = {name: sha for sha, name in (line.split() for line in
               (ROOT / "sqlite/SHA256SUMS.txt").read_text().splitlines())}
    queries = {}
    for family in {item["family"] for item in rows.values()}:
        original = ref.SQL[family].format(**ref.VARIANTS["cr_side"])
        if original.count(ref.VERIFIED) != 1:
            raise SystemExit(f"Expected one disposition predicate in {family}")
        queries[family] = {k: original.replace(ref.VERIFIED, v) for k, v in PREDICATES.items()}
    executions = 0
    for wg in sorted({item["wg"] for item in rows.values()}):
        with tempfile.TemporaryDirectory() as tmp, closing(database(wg, Path(tmp), digests)) as db:
            for key, item in rows.items():
                if item["wg"] != wg:
                    continue
                gold = set(map(tuple, item["gold"]))
                for name, sql in queries[item["family"]].items():
                    returned = set(db.execute(sql, {"anchor": item["anchor"]}))
                    observed = dict(equalsGold=returned == gold, rows=len(returned),
                                    extraRows=len(returned - gold), lostRows=len(gold - returned))
                    if observed != observations[key]["sql"][name]:
                        raise SystemExit(f"SQL discrepancy: {key} {name} {observed}")
                    executions += 1
    return {"sqlite": sqlite3.sqlite_version, "reference_executions": executions}


def check_archive(items, report):
    rows = {k: v for k, v in items.items() if v["family"] in report["families"]}
    archive = report["perItem"]
    if rows.keys() != archive.keys() or len(rows) != report["items"] or report["sqlConditions"] != PREDICATES:
        raise SystemExit("Question IDs, count or predicates differ from the archived study")
    for key, item in rows.items():
        obs = archive[key]
        if (item["family"], item["wg"]) != (obs["family"], obs["wg"]):
            raise SystemExit(f"Item metadata mismatch: {key}")
        if obs["sql"] != obs["graph"] or not obs["sql"]["base"]["equalsGold"]:
            raise SystemExit(f"Different SQL and graph diagnostics or baseline mismatch: {key}")
        for name in PREDICATES:
            v = obs["sql"][name]
            delta = v["extraRows"] - v["lostRows"]
            if (v["rows"] != len(set(map(tuple, item["gold"]))) + delta or
                    v["equalsGold"] != (v["extraRows"] == v["lostRows"] == 0)):
                raise SystemExit(f"Invalid row counts: {key} {name}")
    changed = {c: sorted(k for k, v in archive.items() if not v["sql"][c]["equalsGold"])
               for c in PREDICATES}
    family_counts = Counter(item["family"] for item in rows.values())
    changes = Counter(rows[key]["family"] for key in changed["drop_both"])
    for store, total in report["itemSensitivity"].items():
        if (total["items"] != len(rows) or total["baseEqualsGold"] != len(rows)
                or sorted(total["sensitiveItemsDropBoth"]) != changed["drop_both"]):
            raise SystemExit(f"Inconsistent {store} baseline or item list")
        for name in PREDICATES.keys() - {"base"}:
            if total[name] != len(changed[name]):
                raise SystemExit(f"Inconsistent {store} total for {name}")
            per_family = Counter(rows[key]["family"] for key in changed[name])
            for family, count in family_counts.items():
                bucket = total["byFamily"][family]
                if bucket["items"] != count or bucket[name] != per_family[family]:
                    raise SystemExit(f"Inconsistent {store} total for {name} on {family}")
    return rows, {c: len(ids) for c, ids in changed.items()}, {f: changes[f] for f in report["families"]}


def stored_sql_summary(families):
    # Read the original query-level measurements without running a submitted query.
    queries = json.loads((HERE / "reference_full.json").read_text())["queries"]
    active = [x for x in queries if x["family"] in families]
    eligible = [x for x in active if x["baseline"]["exact"]]
    changed = []
    for x in eligible:
        stress = x["stress"]["scope_only"]
        if stress["error"] or stress["timeout"]:
            raise SystemExit(f"Cannot compare rows for {x['id']} in {x['condition']}")
        if not stress["exact"]:
            changed.append(x)
    return {"questions": len({x["id"] for x in active}), "executions": len(active),
            "baseline_exact": len(eligible), "changed_with_subdocument": len(changed),
            "changes_by_run": Counter(x["condition"] for x in changed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records-only", action="store_true", help="Check saved observations without executing SQL")
    args = parser.parse_args()
    manifest = json.loads((HERE / "manifest.json").read_text())
    pins = manifest["predicateChecks"]
    verify(HERE / "scope_481.json", pins["scope481Sha256"])
    verify(HERE / "reference_full.json", manifest["referenceFullSha256"])
    for path, sha in manifest["originalCodeSha256"].items():
        verify(HERE / path, sha)
    items = {}
    for path, sha in pins["releaseSha256"].items():
        verify(ROOT / path, sha)
        if path.endswith(".jsonl"):
            with (ROOT / path).open(encoding="utf-8") as stream:
                for item in map(json.loads, stream):
                    if item["id"] in items:
                        raise SystemExit(f"Duplicate item: {item['id']}")
                    items[item["id"]] = item
    report = json.loads((HERE / "scope_481.json").read_text())
    rows, changed, by_family = check_archive(items, report)
    print(json.dumps({
        "snapshot_reference_queries": {"questions": len(rows), "changed_vs_gold": changed,
                                       "drop_both_by_family": by_family,
                                       "archived_sql_and_graph_diagnostics_match": True},
        "sql_replay": None if args.records_only else check_sql(rows, report["perItem"]),
        "archived_synthetic_stress": stored_sql_summary(report["families"]),
    }, indent=2))


if __name__ == "__main__":
    main()
