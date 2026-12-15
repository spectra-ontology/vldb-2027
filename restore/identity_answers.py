"""Replay both reference directions under three changes to RAN4.

Run from the release root with Python 3.10 or later. Temporary SQLite copies
isolate the checks from the original partitions. Use the admitted questions
and published answers throughout. The third check replays a recorded reassessment.
"""
from contextlib import closing
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile

from check_answer_contract import check
from identity_join import run_audit


def inspect_diagnostics(root, db, scenario):
    # Only the RAN4 partition changes. Audit the two separate SQL suites too.
    changes = {}
    for folder in ("operator_pilot/frozen", "semantic_witnesses/measurement"):
        path = root / "studies" / folder / "selection_and_gold.json"
        tasks = [item for item in json.loads(path.read_bytes())["items"] if item["wg"] == "RAN4"]
        if len(tasks) != (6 if folder.startswith("operator") else 15):
            raise ValueError(f"Unexpected RAN4 task count for {folder}")
        for item in tasks:
            expected = {tuple(map(str, row)) for row in item["gold"]}
            result = {tuple(map(str, row)) for row in db.execute(item["reference_sql"])}
            if result != expected:
                changes[item["id"]] = [sorted(expected - result), sorted(result - expected)]
        print(f"RAN4 {folder}: inspected {len(tasks)} fixed tasks")
    expected_changes = {} if scenario == "omit six" else {
        "RAN4-witness-meeting_duplicates": [
            [("agreed", "472"), ("endorsed", "64")],
            [("agreed", "471"), ("endorsed", "63")],
        ]
    }
    if scenario == "reassess":
        expected_changes = {
            "RAN4-witness-meeting_duplicates": [
                [("agreed", "472"), ("revised", "239")],
                [("agreed", "473"), ("revised", "241")],
            ]
        }
    if changes != expected_changes:
        raise ValueError(f"Unexpected diagnostic differences: {changes}")
    print(f"{scenario}: separate diagnostic changes {changes}")


def reassess(root, db, case_ids, unresolved_ids):
    rows = json.loads((root / "restore/bis-comparison.json").read_bytes())["rows"]
    if len(rows) != 40 or {row["@id"] for row in rows} != case_ids:
        raise ValueError("Reassessment and source join disagree")
    demoted, promoted = set(), []
    for row in rows:
        key = row["@id"]
        names = ("status", "scope", "code")
        old = tuple(row["before"][n] for n in names)
        new = tuple(row["after"][n] for n in names)
        stored = db.execute("SELECT evidence_status, scope, code FROM disposition WHERE id=?", (key,))
        if stored.fetchall() != [old]:
            raise ValueError(f"Original disposition differs for {key}")
        if new == old:
            continue
        if new == ("pending", "undetermined", "ambiguous") and old[0] == "source_verified":
            demoted.add(key)
        elif new[:2] == ("source_verified", "whole_target") and old[0] == "pending":
            promoted.append(new[2])
        else:
            raise ValueError(f"Unexpected transition for {key}")
        db.execute("UPDATE disposition SET evidence_status=?, scope=?, code=? WHERE id=?", (*new, key))
    if demoted != unresolved_ids or sorted(promoted) != ["agreed", "agreed", "revised", "revised"]:
        raise ValueError("Unexpected identity transitions")


def replay(root, scenario, ids, unresolved_ids):
    with tempfile.TemporaryDirectory(prefix="spectra-identity-") as scratch:
        work = Path(scratch)
        for name in ("benchmark", "code"):
            (work / name).symlink_to(root / name, target_is_directory=True)
        (work / "sqlite").mkdir()
        for path in (root / "sqlite").glob("RAN*.sqlite*"):
            if path.name != "RAN4.sqlite.gz":
                (work / "sqlite" / path.name).symlink_to(path)
        target = work / "sqlite/RAN4.sqlite"
        with gzip.open(root / "sqlite/RAN4.sqlite.gz", "rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        with closing(sqlite3.connect(target)) as db, db:
            if scenario == "reassess":
                reassess(root, db, ids, unresolved_ids)
            else:
                deleted = db.executemany("DELETE FROM disposition WHERE id = ?", [(key,) for key in sorted(ids)])
                if deleted.rowcount != len(ids):
                    raise ValueError(f"Withheld {deleted.rowcount} instead of {len(ids)} dispositions")
            inspect_diagnostics(root, db, scenario)
        result = check(work)["summary"]
        if (result["compared_by_direction"] != {"cr_side": 964, "container_side": 964}
                or not result["all_row_sets_match"] or not result["all_boundaries_pass"]):
            raise ValueError(result)
        print(f"{scenario}: all 964 answers match in both directions")


if __name__ == "__main__":
    unresolved, all_cases = run_audit()
    for name, cases in (("omit six", unresolved), ("omit all 40", all_cases), ("reassess", all_cases)):
        replay(Path.cwd(), name, cases, unresolved)
