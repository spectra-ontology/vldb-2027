"""Post hoc negative control for the 667 admitted questions. No writer outputs are read."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from check_clause_history import load_database, pinned, require

# Reference-informed cr_side joins. Take the working-group meeting from the
# document's presentation. The queries have no access to the decision tables.
SQL = {
    "pack_lookup": """
        SELECT DISTINCT p.pack_number, p.tsg_meeting
        FROM cr_in_pack m JOIN cr_pack p ON p.id = m.pack_id
        WHERE m.cr = :anchor""",
    "disposition_pack": """
        SELECT DISTINCT 'agreed', g.label, p.pack_number, p.tsg_meeting
        FROM document doc JOIN meeting g ON g.id = doc.presented_at
        JOIN cr_in_pack m ON m.cr = doc.id JOIN cr_pack p ON p.id = m.pack_id
        WHERE doc.id = :anchor""",
    "full_chain": """
        SELECT DISTINCT 'agreed', g.label, p.pack_number, p.tsg_meeting, s.clause
        FROM document doc JOIN meeting g ON g.id = doc.presented_at
        JOIN cr_in_pack m ON m.cr = doc.id JOIN cr_pack p ON p.id = m.pack_id
        JOIN cr_modifies_section c ON c.cr = doc.id JOIN section s ON s.id = c.section_id
        WHERE doc.id = :anchor AND s.clause IS NOT NULL""",
    "revision_chain": """
        WITH RECURSIVE later(id) AS (
            SELECT later FROM revision WHERE earlier = :anchor
            UNION SELECT v.later FROM revision v JOIN later l ON v.earlier = l.id)
        SELECT DISTINCT doc.number, 'agreed', p.pack_number
        FROM later JOIN document doc ON doc.id = later.id
        JOIN cr_in_pack m ON m.cr = later.id JOIN cr_pack p ON p.id = m.pack_id""",
    "clause_history": """
        SELECT DISTINCT doc.number, 'agreed', g.label, p.pack_number
        FROM cr_modifies_section c JOIN section s ON s.id = c.section_id
        JOIN document doc ON doc.id = c.cr JOIN meeting g ON g.id = doc.presented_at
        JOIN cr_in_pack m ON m.cr = c.cr JOIN cr_pack p ON p.id = m.pack_id
        WHERE c.section_id = :anchor AND doc.target_release = s.release""",
    "pack_origin": """
        SELECT DISTINCT doc.number, 'agreed', g.label
        FROM pack_member m JOIN document doc ON doc.id = m.cr
        JOIN meeting g ON g.id = doc.presented_at
        WHERE m.pack_id = :anchor""",
}
SQL["pack_lookup_empty"] = SQL["pack_lookup"]


def allow_structure(action, table, column, db_name, trigger):
    if action == sqlite3.SQLITE_READ and (
            table not in {"document", "meeting", "cr_in_pack", "cr_pack", "pack_member",
                          "cr_modifies_section", "section", "revision"}
            or table == "document" and column in {"list_status", "pack_field"}):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=Path(__file__).resolve().parents[2])
    root = parser.parse_args().release
    hashes = pinned(root, "sqlite/SHA256SUMS.txt").decode().splitlines()
    digests = {name: h for h, name in (line.split() for line in hashes)}
    items = []
    for split in ("core", "ran5"):
        name = f"benchmark/items_final/gate/{split}/chain_items_admitted.jsonl"
        items.extend(map(json.loads, pinned(root, name).splitlines()))
    require(len(items) == len({q["id"] for q in items}) == 667, "Admitted question IDs")
    counts, matches, differences = Counter(), Counter(), []
    extra_docs = set()
    changed_codes = Counter()
    for wg in sorted({i["wg"] for i in items}):
        with closing(sqlite3.connect(":memory:")) as db:
            load_database(db, root, wg, digests)
            db.set_authorizer(allow_structure)
            for q in items:
                if q["wg"] != wg:
                    continue
                family = q["family"]
                actual = set(db.execute(SQL[family], {"anchor": q["anchor"]}))
                expected = set(map(tuple, q["gold"]))
                for group in (family, "all", "decision" if "disposition" in q["fields"] else "lookup"):
                    counts[group] += 1
                    matches[group] += actual == expected
                if actual != expected:
                    # Diagnose only after execution. Compare with the simpler
                    # thought experiment that changes just the reference code.
                    col = q["fields"].index("disposition")
                    constant = {r[:col] + ("agreed",) + r[col+1:] for r in expected}
                    if constant != expected:
                        require(actual == constant, q["id"])
                        changed_codes.update(r[col] for r in expected if r[col] != "agreed")
                        reason = "constant_code"
                    else:
                        require(expected < actual and q["fields"][0] == "document", q["id"])
                        extra_docs.update((wg, row[0]) for row in actual - expected)
                        reason = "extra_documents"
                    differences.append(dict(id=q["id"], reason=reason, only_in_control=sorted(actual - expected),
                                            only_in_reference=sorted(expected - actual)))
    summary = {k: dict(exact=matches[k], items=counts[k]) for k in sorted(counts)}
    require(summary["all"] == {"exact": 658, "items": 667}, "All questions")
    require(summary["decision"] == {"exact": 472, "items": 481}, "Decision questions")
    require(summary["lookup"] == {"exact": 186, "items": 186}, "Pack lookups")
    reasons = Counter(d["reason"] for d in differences)
    require(reasons == {"constant_code": 4, "extra_documents": 5}, "Mismatch types")
    require(changed_codes == {"endorsed": 12, "not_treated": 1}, "Non-agreement codes")
    require(len(extra_docs) == sum(len(d["only_in_control"]) for d in differences
                                    if d["reason"] == "extra_documents") == 6, "Additional documents")
    print(json.dumps(dict(summary=summary, mismatch_counts=reasons, changed_codes=changed_codes,
                          additional_documents=sorted(extra_docs), differences=differences), indent=2))


if __name__ == "__main__":
    main()
