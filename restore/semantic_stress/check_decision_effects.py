#!/usr/bin/env python3
"""Check decision outputs, archived scope changes and release selection in §5.4."""
import argparse
import hashlib
import json
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from check_predicates import HERE, ROOT, database, ref, verify

FORM_RECEIPT = "benchmark/task_exposure/full_chain/full_chain_source_labels.json"
FORM_SHA = "34b830fafb764cfd01092ebb44c5887d9e486d75df0df72a4d9fc7aa1c8eb19b"
RELATIONAL = "responses/final/relational_equivalence.json"
RELATIONAL_SHA = "838433c5f991390d3907ef61177b4eab38f1a93c2860c06405293d8014edc3b2"

# Fixed expressions checked verbatim against the archived text. No submitted
# statement is executed. Keep each batch's alias and all other spelling tests.
D = "LOWER(TRIM(COALESCE(d.scope,'')))"
S = "lower(ds.scope)"
SCOPE = {
    "RAN1": (
        f"({D} LIKE '%whole%' OR {D} LIKE '%entire%' OR {D} LIKE '%full%' "
        f"OR {D} IN ('all','doc','document','tdoc') OR ({D} LIKE '%doc%' "
        f"AND {D} NOT LIKE '%part%' AND {D} NOT LIKE '%section%' AND {D} NOT LIKE '%clause%'))"
    ),
    "RAN2": (
        f"(({S} LIKE '%whole%' OR {S} LIKE '%entire%' OR {S} LIKE '%full%' "
        f"OR {S} LIKE '%doc%' OR trim({S}) = 'all') AND {S} NOT LIKE '%part%' "
        f"AND {S} NOT LIKE '%section%' AND {S} NOT LIKE '%clause%')"
    ),
}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def inputs():
    manifest = json.loads((HERE / "manifest.json").read_text())
    verify(HERE / "reference_full.json", manifest["referenceFullSha256"])
    verify(ROOT / FORM_RECEIPT, FORM_SHA)
    verify(ROOT / RELATIONAL, RELATIONAL_SHA)
    for path, digest in manifest["originalCodeSha256"].items():
        verify(HERE / path, digest)
    items = {}
    for path, digest in manifest["predicateChecks"]["releaseSha256"].items():
        verify(ROOT / path, digest)
        if path.endswith(".jsonl"):
            with (ROOT / path).open(encoding="utf-8") as stream:
                for item in map(json.loads, stream):
                    require(item["id"] not in items, f"Duplicate item {item['id']}")
                    items[item["id"]] = item
    decisions = {k: v for k, v in items.items() if "disposition" in v["fields"]}
    return decisions, json.loads((HERE / "reference_full.json").read_text())


def decision_column(items):
    codes = Counter()
    changed = []
    for key, item in items.items():
        col = item["fields"].index("disposition")
        gold = set(map(tuple, item["gold"]))
        require(len(gold) == len(item["gold"]), f"Duplicate reference row in {key}")
        codes.update(row[col] for row in gold)
        constant = {row[:col] + ("agreed",) + row[col + 1:] for row in gold}
        if constant != gold:
            changed.append(key)
    return {"questions": len(items), "rows": sum(codes.values()), "codes": codes,
            "unchanged_with_agreed": len(items) - len(changed), "changed_ids": sorted(changed)}


def run_d_sql(items, archive):
    sql = {}
    for wg in sorted({item["wg"] for item in items.values()}):
        name = f"chain_eval/text2sql/{wg}_text2sql_runD.jsonl"
        pin, = [v for p, v in archive["inputFiles"].items() if p.endswith("/" + name)]
        path = ROOT / "responses" / name
        verify(path, pin)
        with path.open(encoding="utf-8") as stream:
            for row in map(json.loads, stream):
                key = row["id"]
                if key not in items:
                    continue
                item = items[key]
                require(key not in sql and item["wg"] == row["wg"] == wg
                        and item["family"] == row["family"] and len(row["attempts"]) == 1
                        and row["questionSha256"] == sha(item["question"]),
                        f"Unexpected response binding for {key}")
                text = row["attempts"][0]["sql"]
                if wg in SCOPE:
                    fragment = SCOPE[wg]
                    require(text.count(f" AND {fragment} AND (m.wg IS NULL") == 1
                            and text.lower().count(".scope") == fragment.count(".scope"),
                            f"Unexpected scope expression for {key}")
                sql[key] = text
    require(items.keys() == sql.keys(), "Incomplete run D")
    return sql


def isolated_scope(items, archive):
    values = sorted({x["scope"] for rows in archive["observedDispositionTypes"].values() for x in rows})
    out = {}
    with closing(sqlite3.connect(":memory:")) as db:
        for wg, expr in SCOPE.items():
            alias = "d" if wg == "RAN1" else "ds"
            require(expr.count("LIKE '%doc%'") == 1, f"Unexpected doc test in {wg}")
            conditions = {"archived": expr, "exact_doc_control": expr.replace("LIKE '%doc%'", "= 'doc'"),
                          "contract": f"{alias}.scope = 'whole_target'"}
            accepted = {}
            for key, condition in conditions.items():
                query = f"SELECT {condition} FROM (SELECT ? AS scope) AS {alias}"
                accepted[key] = [v for v in values if db.execute(query, (v,)).fetchone()[0]]
            out[wg] = {"decision_queries": sum(i["wg"] == wg for i in items.values()),
                       "expression": expr, "accepted": accepted}
    return {"observed_values": values, "batches": out}


def archived_changes(items, archive):
    sql = run_d_sql(items, archive)
    active = [q for q in archive["queries"] if q["id"] in items]
    anchors = {q["id"] for q in active}
    conditions = {q["condition"] for q in active}
    pairs = {(q["id"], q["condition"]) for q in active}
    require(len(pairs) == len(active) == len(anchors) * len(conditions), "Incomplete stress design")
    run_d = [q for q in active if q["condition"] == "opus_sql_runD"]
    require(len(run_d) == len(anchors), "Incomplete run D sample")
    for q in run_d:
        require(sha(sql[q["id"]]) == q["sqlSha256"], f"SQL digest mismatch for {q['id']}")
    eligible = [q for q in active if q["baseline"]["exact"]]
    changed = []
    batches = Counter()
    for q in eligible:
        key = q["id"]
        after = q["stress"]["scope_only"]
        require(not after["timeout"] and not after["error"], f"Incomplete scope stress for {key}")
        if after["exact"]:
            continue
        require(q["condition"] == "opus_sql_runD" and items[key]["wg"] in SCOPE,
                f"Unexpected affected batch for {key}")
        batches[items[key]["wg"]] += 1
        changed.append({"id": key, "sql_sha256": q["sqlSha256"],
                        "extra": after["extraRowCount"], "missing": after["missingRowCount"]})
    return {"anchors": len(anchors), "conditions": len(conditions), "instances": len(active),
            "initially_exact": len(eligible), "timeouts": sum(q["baseline"]["timeout"] for q in active),
            "run_d_instances": len(run_d), "run_d_timeouts": sum(q["baseline"]["timeout"] for q in run_d),
            "run_d_initially_exact": sum(q["baseline"]["exact"] for q in run_d),
            "changed_by_batch": batches,
            "changed": len(changed), "extra_rows": sum(q["extra"] for q in changed),
            "missing_rows": sum(q["missing"] for q in changed),
            "affected": sorted(changed, key=lambda x: x["id"])}


def release_checks(items):
    forms = json.loads((ROOT / FORM_RECEIPT).read_text())["forms"]
    require(forms.keys() == {k for k, i in items.items() if i["family"] == "full_chain"},
            "Form receipt IDs differ from the full-chain items")
    controls = json.loads((ROOT / RELATIONAL).read_text())["conditionControls"]
    drop, _ = ref.CONTROLS["without_release_match_condition"]
    history = ref.SQL["clause_history"].format(**ref.VARIANTS["cr_side"])
    chain = ref.SQL["full_chain"].format(**ref.VARIANTS["cr_side"])
    require(history.count(drop) == 1, "Expected one release match in clause history")
    digests = {name: digest for digest, name in (s.split() for s in
               (ROOT / "sqlite/SHA256SUMS.txt").read_text().splitlines())}
    histories = 0
    added, lost, different = {}, {}, []
    for wg in sorted({i["wg"] for i in items.values()}):
        with tempfile.TemporaryDirectory() as tmp, closing(database(wg, Path(tmp), digests)) as db:
            for key, item in items.items():
                if item["wg"] != wg or item["family"] not in ("clause_history", "full_chain"):
                    continue
                gold = set(map(tuple, item["gold"]))
                args = {"anchor": item["anchor"]}
                if item["family"] == "clause_history":
                    histories += 1
                    require(set(db.execute(history, args)) == gold, f"History baseline: {key}")
                    broader = set(db.execute(history.replace(drop, ""), args))
                    require(gold <= broader, f"Unexpected history loss for {key}")
                    if broader != gold:
                        added[key] = {"reference_rows": len(gold), "without_match": len(broader),
                                      "extra_rows": len(broader - gold)}
                    continue
                require(set(db.execute(chain, args)) == gold, f"Full-chain baseline: {key}")
                args["edition"] = forms[key]["source_form_release"]
                form_rows = set(db.execute(chain + " AND s.release = :edition", args))
                target_rows = set(db.execute(
                    chain + " AND s.release = (SELECT target_release FROM document WHERE id = :anchor)", args))
                if target_rows != form_rows:
                    different.append(key)
                labels = sorted({r[-1].lower() for r in gold} - {r[-1].lower() for r in form_rows})
                require(labels == forms[key]["labels_lost_under_form_release_filter"],
                        f"Form-release sensitivity mismatch for {key}")
                if labels:
                    lost[key] = labels
    recorded = controls["without_release_match_condition"]
    require((histories, len(added), drop.strip()) ==
            (recorded["items"], recorded["itemsDifferingFromGold"], recorded["removedFromSql"]),
            "History control differs from the reference report")
    return {"clause_history_drop_cr_match": {"questions": histories, "changed": len(added),
                                            "row_counts": added},
            "full_chain_restrict_to_form_release": {"questions": len(forms), "changed": len(lost),
                                                   "lost_labels": sum(map(len, lost.values())),
                                                   "losses": lost},
            "full_chain_target_vs_form_row_set_differences": sorted(different)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", action="store_true", help="Print the calculated JSON instead of comparing")
    args = parser.parse_args()
    items, archive = inputs()
    report = {"decision_column": decision_column(items),
              "archived_scope_stress": archived_changes(items, archive),
              "isolated_scope": isolated_scope(items, archive),
              "release_selection": release_checks(items)}
    if args.print:
        print(json.dumps(report, indent=2))
    else:
        require(report == json.loads((HERE / "decision_effects.json").read_text()),
                "Receipt differs. Inspect the computed fields with --print.")
        print("All decision, scope and release checks match decision_effects.json.")


if __name__ == "__main__":
    main()
