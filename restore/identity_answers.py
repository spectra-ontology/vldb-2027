"""Replay both reference directions with selected RAN4 decisions withheld.

Run from the release root with Python 3.10 or later. Temporary SQLite copies
isolate the checks from the original partitions. Use the admitted questions
and published answers throughout. The two exclusions are sensitivity checks.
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


def inspect_diagnostics(root, db, excluded):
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
    expected_changes = {} if excluded == 6 else {
        "RAN4-witness-meeting_duplicates": [
            [("agreed", "472"), ("endorsed", "64")],
            [("agreed", "471"), ("endorsed", "63")],
        ]
    }
    if changes != expected_changes:
        raise ValueError(f"Unexpected diagnostic differences: {changes}")
    print(f"Withheld {excluded} dispositions: separate diagnostic changes {changes}")


def replay(root, remove):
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
            count = db.executemany("DELETE FROM disposition WHERE id = ?", [(key,) for key in sorted(remove)])
            if count.rowcount != len(remove):
                raise ValueError(f"Withheld {count.rowcount} instead of {len(remove)} dispositions")
            inspect_diagnostics(root, db, len(remove))
        result = check(work)["summary"]
        if (result["compared_by_direction"] != {"cr_side": 964, "container_side": 964}
                or not result["all_row_sets_match"] or not result["all_boundaries_pass"]):
            raise ValueError(result)
        print(f"Withheld {len(remove)} dispositions: all 964 answers match in both directions")


if __name__ == "__main__":
    for ids in run_audit():
        replay(Path.cwd(), ids)
