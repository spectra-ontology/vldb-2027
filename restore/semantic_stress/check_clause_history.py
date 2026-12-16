"""Recount clause-history sensitivity and matched archived tests, without writing files."""
import argparse
from collections import Counter
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import platform
import re
import sqlite3


PINS = {
    "sqlite/SHA256SUMS.txt": "eee6ba21b508306c6292358e2670cdb2b492c1a18c3bc58a04aa957ba2c9f53b",
    "benchmark/items_final/gate/core/chain_items_admitted.jsonl":
        "9f1b58a248ae56485d0349e4254d66e786f091fd7d838f0a8b1cedab5e6a0be2",
    "benchmark/items_final/gate/ran5/chain_items_admitted.jsonl":
        "2ef1d3bab23f9d3e7fb8827fb976ad7179454bac093198d2be3a28ab39c16d64",
    "restore/paired_queries/sql.jsonl.gz": "063eddb4d1c77af97ab436999721ade87986461bdc07da28e5e294ae4014b886",
    "restore/paired_queries/cypher.jsonl.gz": "d2400629197032173bca127fbbf402d14ca75d62b08a15ecb0542edc350a904b",
}
# (eligible sections, changed without scope, changed without target-release equality)
EXPECTED = {"RAN1": (1609, 2, 1), "RAN2": (3771, 4, 1), "RAN3": (3834, 8, 33),
            "RAN4": (17725, 0, 287), "RAN5": (7660, 0, 919)}
FIELDS = ["document", "disposition", "wg_meeting", "cr_pack"]

# TraceChain clause_history, with section ID prepended as a grouping key.
# Forward links give the candidate rows before DISTINCT and the three tests.
FORWARD = """
SELECT s.id, doc.number, d.code, g.label, p.pack_number,
       d.evidence_status, d.scope, doc.target_release, s.release
FROM cr_modifies_section c
JOIN section s ON s.id = c.section_id JOIN document doc ON doc.id = c.cr
JOIN disposition d ON d.target = c.cr
JOIN resolution r ON r.id = d.resolution_id JOIN meeting g ON g.id = r.meeting_id
JOIN cr_in_pack m ON m.cr = c.cr JOIN cr_pack p ON p.id = m.pack_id
WHERE s.clause IS NOT NULL
"""
# Cross-check full sets with SQL DISTINCT and the opposite two link directions.
REVERSE = """
SELECT DISTINCT s.id, doc.number, d.code, g.label, p.pack_number
FROM section s JOIN section_modified_by c ON c.section_id = s.id
JOIN document doc ON doc.id = c.cr
JOIN pack_member m ON m.cr = c.cr JOIN cr_pack p ON p.id = m.pack_id
JOIN disposition d ON d.target = c.cr
JOIN resolution r ON r.id = d.resolution_id JOIN meeting g ON g.id = r.meeting_id
WHERE s.clause IS NOT NULL AND """
VERIFIED = "d.evidence_status = 'source_verified'"
WHOLE = "d.scope = 'whole_target'"
MATCH = "doc.target_release = s.release"
PREDICATES = {"reference": [MATCH, VERIFIED, WHOLE], "drop_scope": [MATCH, VERIFIED],
              "drop_target_release": [VERIFIED, WHOLE], "drop_verification_and_scope": [MATCH]}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked(path, digest):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f"SHA-256 mismatch for {path}")
    return data


def pinned(root, name):
    return checked(root / name, PINS[name])


def load_sample(root):
    result = {}
    for split in ("core", "ran5"):
        name = f"benchmark/items_final/gate/{split}/chain_items_admitted.jsonl"
        for item in map(json.loads, pinned(root, name).splitlines()):
            if item["family"] != "clause_history":
                continue
            key = item["wg"], item["anchor"]
            require(item["fields"] == FIELDS and key not in result, key)
            result[key] = item
    require(Counter(w for w, a in result) == {wg: 20 for wg in EXPECTED}, "Sample sizes")
    require(len({j["id"] for j in result.values()}) == 100, "Repeated sample ID")
    return result


def load_database(db, root, wg, digests):
    require(hasattr(db, "deserialize"), "Use Python 3.11+ with sqlite3.Connection.deserialize")
    name = wg + ".sqlite"
    path = name if wg == "RAN1" else name + ".gz"
    image = checked(root / "sqlite" / path, digests[path])
    if path.endswith(".gz"):
        image = gzip.decompress(image)
    require(hashlib.sha256(image).hexdigest() == digests[name], f"Database digest for {wg}")
    db.deserialize(image)
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA temp_store=MEMORY")


def projection(db, wg, sample, changes):
    # Keep section ID in every row key. Two clauses may return the same four values.
    candidates = {name: Counter() for name in PREDICATES}
    missing, different = set(), set()
    for sid, doc, code, meeting, pack, status, scope, target, release in db.execute(FORWARD):
        key = (sid, doc, code, meeting, pack)
        match = target is not None and target == release
        verified = status == "source_verified"
        whole = scope == "whole_target"
        if match and verified and whole:
            candidates["reference"][key] += 1
        elif match:
            candidates["drop_verification_and_scope"][key] += 1
            if verified:
                require(scope == "subdocument", (wg, scope))
                candidates["drop_scope"][key] += 1
        elif verified and whole:
            require(release is not None, sid)
            candidates["drop_target_release"][key] += 1
            (missing if target is None else different).add(key)

    base = candidates["reference"].keys()
    eligible = {row[0] for row in base}
    anchors = {a for w, a in sample if w == wg}
    expected = {(a, *row) for a in anchors for row in sample[wg, a]["gold"]}
    require(anchors <= eligible and {r for r in base if r[0] in anchors} == expected, f"{wg} gold")
    totals = Counter(eligible=len(eligible), sampled=len(anchors), reference_rows=len(base))
    affected = {}
    for mode, tests in PREDICATES.items():
        actual = set(db.execute(REVERSE + " AND ".join(tests)))
        require(base | candidates[mode].keys() == actual, f"{wg} link disagreement in {mode}")
        if mode == "reference":
            continue
        # Hold the original eligible pool fixed. A new section with an otherwise
        # empty answer cannot join that pool by virtue of the omitted condition.
        counts = {row: n for row, n in candidates[mode].items() if row[0] in eligible}
        extra = counts.keys() - base
        affected[mode] = {r[0] for r in extra}
        totals.update({mode + "_joined": sum(counts.values()), mode + "_distinct": len(counts),
                       mode + "_already_returned": len(counts.keys() & base),
                       mode + "_added_rows": len(extra), mode + "_changed": len(affected[mode]),
                       mode + "_sample_changed": len(anchors & affected[mode]),
                       mode + "_sample_added_rows": sum(r[0] in anchors for r in extra)})
        if mode == "drop_target_release":
            require(not (extra & missing & different), "Conflicting target-release categories")
            totals["added_rows_missing_target"] = len(extra & missing)
            totals["added_rows_different_target"] = len(extra & different)
        if changes is not None:
            for row in sorted(extra):
                changes.append(dict(wg=wg, section=row[0], condition=mode, added_row=row[1:],
                                    sampled=row[0] in anchors))
    totals["changed_by_both_single_omissions"] = len(affected["drop_scope"] & affected["drop_target_release"])
    require((len(eligible), len(affected["drop_scope"]), len(affected["drop_target_release"])) == EXPECTED[wg],
            f"Eligible or changed counts for {wg}")
    return totals


def sql_repeat_patterns(common, outcomes, by_id):
    """Group the same paired SQL submissions by batch and by question."""
    categories = {"part": "scope", "other_release": "release"}
    batches, questions = {}, {}
    for question, run in sorted(common):
        row = outcomes[question, run]
        failed = tuple(label for test, label in categories.items() if row[test] == "extra")
        require(len(failed) <= 1, "SQL submission failed both contrasts")
        pattern = failed[0] if failed else "pass"
        batches.setdefault((by_id[question], run), Counter())[pattern] += 1
        questions.setdefault(question, Counter())[pattern] += 1
    require(all(len(labels) == 1 for labels in batches.values()), "Mixed outcomes within a batch")
    profile = Counter(next(iter(c)) for c in batches.values())
    require(profile == {"pass": 32, "scope": 2, "release": 10}, "Batch profile")
    require(all(row["pass"] for row in questions.values()), "Question with no passing submission")
    # Each question contributes once, even if both failure types appeared across runs.
    patterns = Counter("+".join(sorted(c)) for c in questions.values())
    require(patterns == {"pass": 20, "pass+scope": 20, "pass+release": 41,
                         "pass+release+scope": 19}, "Question profile")
    return {"batches": profile, "questions": patterns,
            "questions_with_pass_and_failure": len(questions) - patterns["pass"],
            "batch_details": [{"wg": wg, "run": run, "outcomes": c}
                              for (wg, run), c in sorted(batches.items())]}


def paired(root, sample):
    """Read the original per-submission outcomes. No submitted query executes here."""
    by_id = {j["id"]: j["wg"] for j in sample.values()}
    records = {}
    sql_hashes = {}
    for lang, expected in (("sql", 922), ("cypher", 937)):
        passed = {}
        data = gzip.decompress(pinned(root, f"restore/paired_queries/{lang}.jsonl.gz"))
        for item in map(json.loads, data.splitlines()):
            if item["family"] != "clause_history":
                continue
            key = item["question"], item["run"]
            require(key[0] in by_id and key not in passed, key)
            outcomes = item["outcomes"]
            require(all(outcomes[c] == "exact" for c in ("base", "whole", "same_release")), key)
            require(all(outcomes[c] in {"exact", "extra"} for c in ("part", "other_release")), key)
            if lang == "sql":
                sql_hashes[key] = item["sha256"]
            passed[key] = outcomes
        require(len(passed) == expected, lang)
        records[lang] = passed

    def counts(keys):
        return dict(pairs=len(keys), questions=len({k for k, run in keys}),
                    wg_run_labels=len({(by_id[k], run) for k, run in keys}))

    common = records["sql"].keys() & records["cypher"].keys()
    require(counts(common) == dict(pairs=877, questions=100, wg_run_labels=44), "Common submissions")
    report = {"common": counts(common)}
    for lang, expected in (("sql", (39, 200)), ("cypher", (877, 0))):
        failures = {c: {k for k in common if records[lang][k][c] == "extra"}
                    for c in ("part", "other_release")}
        require((len(failures["part"]), len(failures["other_release"])) == expected, lang)
        pending = {k for k in common if records[lang][k]["pending"] == "exact"}
        require(pending == common, f"{lang} pending control")
        report[lang] = {"base_matches": len(records[lang]), "pending_exact": len(pending),
                        **{c: counts(v) for c, v in failures.items()}}

    report["sql"]["repeat_patterns"] = sql_repeat_patterns(common, records["sql"], by_id)

    # A textual mention and a successful exclusion are separate observations.
    mentions = set()
    for wg, run in sorted({(by_id[q], r) for q, r in common}):
        path = root / "responses/chain_eval/text2sql" / f"{wg}_text2sql_run{run}.jsonl"
        for row in map(json.loads, path.read_bytes().splitlines()):
            key = row["id"], run
            if key in common:
                attempt, = row["attempts"]
                sql = attempt["sql"]
                require(hashlib.sha256(sql.encode()).hexdigest() == sql_hashes[key], key)
                if re.search(r"\btarget_release\b", sql, re.IGNORECASE):
                    mentions.add(key)
    require(mentions == common, "SQL target_release mentions")
    report["sql"]["target_release_mentions"] = len(mentions)
    report["sql"]["other_release"]["target_release_mentions"] = sum(
        records["sql"][k]["other_release"] == "extra" for k in mentions)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--details", action="store_true", help="Include added rows for every affected section")
    parser.add_argument("--archived-only", action="store_true",
                        help="Group the stored clause-history outcomes without opening a database")
    args = parser.parse_args()
    if args.archived_only and args.details:
        parser.error("--details requires the database comparison")
    root = args.release
    sample = load_sample(root)
    if args.archived_only:
        print(json.dumps(paired(root, sample), indent=2, sort_keys=True))
        return
    hashes = pinned(root, "sqlite/SHA256SUMS.txt").decode().splitlines()
    digests = {name: h for h, name in (line.split() for line in hashes)}
    changes = [] if args.details else None
    partitions, total = {}, Counter()
    for wg in EXPECTED:
        with closing(sqlite3.connect(":memory:")) as db:
            load_database(db, root, wg, digests)
            partitions[wg] = projection(db, wg, sample, changes)
        total.update(partitions[wg])
    expected = dict(eligible=34599, sampled=100, reference_rows=80526,
                    drop_scope_joined=64, drop_scope_distinct=64, drop_scope_already_returned=50,
                    drop_scope_changed=14, drop_scope_added_rows=14, drop_scope_sample_changed=0,
                    drop_target_release_joined=7484, drop_target_release_distinct=7483,
                    drop_target_release_changed=1241, drop_target_release_added_rows=7483,
                    added_rows_missing_target=198, added_rows_different_target=7285,
                    drop_target_release_sample_changed=1, drop_target_release_sample_added_rows=23,
                    changed_by_both_single_omissions=0, drop_verification_and_scope_changed=2055,
                    drop_verification_and_scope_added_rows=3210, drop_verification_and_scope_sample_changed=13,
                    drop_verification_and_scope_sample_added_rows=18)
    for key, value in expected.items():
        require(total[key] == value, f"{key} measured {total[key]}, expected {value}")
    result = dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                  projection_fields=FIELDS, by_wg=partitions, total=total, archived_tests=paired(root, sample))
    if changes is not None:
        result["differences"] = changes
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
