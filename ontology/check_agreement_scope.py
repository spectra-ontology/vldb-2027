#!/usr/bin/env python3
"""Check agreement scopes and their effect on frozen answer sets."""

import argparse
from collections import Counter
from contextlib import closing, contextmanager
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory


SCOPE = "d.scope = 'whole_target'"
EXPANDED = "(d.scope = 'whole_target' OR (d.scope = 'subdocument' AND d.code = 'agreed'))"
PACKET = "001fc36cc5db"
CLAUSES = """
SELECT DISTINCT s.id, doc.number, d.code, g.label, p.pack_number, d.scope
FROM cr_modifies_section c
JOIN section s ON s.id = c.section_id JOIN document doc ON doc.id = c.cr
JOIN disposition d ON d.target = c.cr JOIN resolution r ON r.id = d.resolution_id
JOIN meeting g ON g.id = r.meeting_id
JOIN cr_in_pack m ON m.cr = c.cr JOIN cr_pack p ON p.id = m.pack_id
WHERE doc.target_release = s.release AND d.evidence_status = 'source_verified'
"""


def check(ok, detail):
    if not ok:
        raise ValueError(str(detail))


def lines(path):
    with path.open(encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


@contextmanager
def database(root, wg):
    with TemporaryDirectory(prefix="spectra-agreement-") as temp:
        path = root / "sqlite" / f"{wg}.sqlite"
        if not path.is_file():
            dest = Path(temp) / path.name
            with gzip.open(path.with_suffix(".sqlite.gz"), "rb") as source, dest.open("wb") as target:
                shutil.copyfileobj(source, target)
            path = dest
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            yield db


def trace_reader(root, db):
    study = root / "studies" / "disposition_reading"
    key = load(study / "keys.json")[PACKET]
    packet, = (r for r in lines(study / "packets.jsonl") if r["packetId"] == PACKET)
    graph = root / "records/phase-2/RAN1/decision_dispositions.jsonld"
    row, = (d for d in load(graph)["@graph"] if d["dispositionId"] == key["dispositionId"])
    source = packet["source"]
    expected = ("agreed", "subdocument", "source_verified")
    check((key["code"], key["scope"], key["status"]) == expected and "random_verified" in key["sets"], key)
    check((row["dispositionCode"], json.loads(row["assessmentMethod"])["scope"],
           row["evidenceStatus"]) == expected, row["dispositionId"])
    check(row["targetTdocNumber"] == packet["target"] == "R1-2308427", packet["target"])
    check((row["evidencePath"], row["evidenceSha256"], row["evidenceLocator"]) ==
          (source["path"], source["sha256"], source["locator"]), "Packet binding")
    stored, = db.execute("SELECT code, scope, evidence_status, target, evidence_path, evidence_sha256 "
                         "FROM disposition WHERE id = ?", (row["@id"],))
    check(stored == expected + ("tdoc:" + packet["target"], source["path"], source["sha256"]), stored)
    labels = {}
    for reader in ("A", "B"):
        reading, = (d for d in lines(study / "readings" / f"{reader}.jsonl") if d["packetId"] == PACKET)
        labels[reader] = [reading["code"], reading["scope"]]
        check(labels[reader] == ["agreed", "whole_target"], labels)
    return dict(packet=PACKET, disposition=row["dispositionId"], report=source["path"],
                sha256=source["sha256"], locator=source["locator"], recorded=list(expected[:2]), readers=labels)


def agreements(db):
    counts = Counter(whole_target=0, subdocument=0)
    for scope, status, n in db.execute("""
        SELECT scope, evidence_status, count(*) FROM disposition WHERE code='agreed' GROUP BY 1,2
    """):
        check(scope in counts and status == "source_verified", (scope, status))
        counts[scope] += n
    # A packed decision duplicates an eligible projection at the same meeting.
    packed = list(db.execute("""
        SELECT d.id, d.target, r.meeting_id,
            EXISTS (SELECT 1 FROM disposition h JOIN resolution t ON t.id=h.resolution_id
                    WHERE h.target=d.target AND t.meeting_id=r.meeting_id AND h.code=d.code
                      AND h.evidence_status='source_verified' AND h.scope='whole_target')
        FROM disposition d JOIN resolution r ON r.id=d.resolution_id
        WHERE d.code='agreed' AND d.scope='subdocument'
          AND EXISTS (SELECT 1 FROM cr_in_pack m WHERE m.cr=d.target)
    """))
    check(all(match for _, _, _, match in packed), packed)
    counts["in_pack"] = len(packed)
    return counts


def check_answers(db, questions, families):
    for item in questions:
        queries = families[item["family"]]["queries"]
        check(set(queries) == {"cr_side", "container_side"}, item["family"])
        gold = {tuple(row) for row in item["gold"]}
        for query in queries.values():
            lookup = item["family"] in ("pack_lookup", "pack_lookup_empty")
            check(query.count(SCOPE) == (0 if lookup else 1), item["id"])
            for sql in dict.fromkeys((query, query.replace(SCOPE, EXPANDED))):
                rows = set(db.execute(sql, {"anchor": item["anchor"]}))
                if rows != gold:
                    raise ValueError((item["id"], "Different answer", sorted(rows ^ gold)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=Path("."))
    root = parser.parse_args().release.resolve()
    benchmark = root / "benchmark"
    families = load(benchmark / "answer_contract.json")["families"]
    items = []
    for folder, size in (("items_final", 667), ("headroom", 297)):
        rows = [row for part in ("core", "ran5")
                for row in lines(benchmark / folder / "gate" / part / "chain_items_admitted.jsonl")]
        check(len(rows) == size, folder)
        items.extend(rows)
    groups, checked, anchors, extras = {}, set(), 0, []
    for i in range(1, 6):
        wg = f"RAN{i}"
        with database(root, wg) as db:
            groups[wg] = agreements(db)
            if i == 1:
                example = trace_reader(root, db)
            questions = [q for q in items if q["wg"] == wg]
            check_answers(db, questions, families)
            checked.update(q["id"] for q in questions)
            # Keep anchor eligibility fixed while removing the scope restriction.
            rows = set(db.execute(CLAUSES))
            original = {row[:-1] for row in rows if row[-1] == "whole_target"}
            eligible = {row[0] for row in original}
            additional = {row[:-1] for row in rows if row[0] in eligible} - original
            anchors += len(eligible)
            extras.extend(sorted(additional))
    total = sum(groups.values(), Counter())
    check(total == {"whole_target": 99474, "subdocument": 90, "in_pack": 28}, total)
    check([groups[g]["subdocument"] for g in groups] == [66, 24, 0, 0, 0], groups)
    check(len(checked) == 964, len(checked))
    added = Counter(row[1] for row in extras)
    check(anchors == 34599 and len({row[0] for row in extras}) == 14, anchors)
    check(added == {"R1-2009532": 1, "R1-2009685": 1, "R2-2203993": 4, "R3-222599": 8}, added)
    check({row[2] for row in extras} == {"partially_agreed"}, extras)
    print(json.dumps(dict(agreedByScope=groups, totals=total, example=example,
                          unchangedFrozenAnswers=len(checked), clauseHistoryAnchors=anchors,
                          extraRowsByDocument=added, extraSectionDocumentCodeMeetingPack=extras), indent=2))


if __name__ == "__main__":
    main()
