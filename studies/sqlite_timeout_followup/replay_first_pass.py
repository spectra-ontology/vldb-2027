"""Run the archived Table 11 first pass with the public inputs and a local SQLite build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TRACK = Path("publication/paper/ongoing/vldb-2027-experiment-analysis-benchmark")
GROUPS = ("RAN1", "RAN2", "RAN3", "RAN4", "RAN5")
RELEASES = ("3.37.2", "3.50.4")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checksums(path):
    return {name: digest for digest, name in
            (line.split(maxsplit=1) for line in path.read_text().splitlines())}


def check_hash(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    require(digest.hexdigest() == expected, f"SHA-256 mismatch for {path}")


def prepare(work):
    """Restore the worker's relative paths in a disposable tree and validate all bindings."""
    manifest = checksums(ROOT / "SHA256SUMS")

    def stage(source, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, dest)
        check_hash(dest, manifest[str(source)])

    # The original worker locates its root by looking for a .git directory.
    (work / ".git").mkdir()
    worker = work / "replay_stored_sql.py"
    stage("code/vldb_analysis/analysis/replay_stored_sql.py", worker)
    scorer = Path("scripts") / TRACK / "score_chain_eval.py"
    stage(Path("code") / scorer, work / scorer)
    response_files = runpy.run_path(str(worker))["response_files"]
    logs = work / "logs" / TRACK

    gold = {group: {} for group in GROUPS}
    for part in ("core", "ran5"):
        rel = Path("items_final/gate") / part / "chain_items_admitted.jsonl"
        path = logs / "integration" / rel
        stage(Path("benchmark") / rel, path)
        for item in map(json.loads, path.read_text().splitlines()):
            items = gold[item["wg"]]
            require(item["id"] not in items, f"Duplicate item {item['id']}")
            items[item["id"]] = hashlib.sha256(item["question"].encode()).hexdigest()
    require(sum(map(len, gold.values())) == 667, "Expected 667 questions")

    sums = ROOT / "sqlite/SHA256SUMS.txt"
    check_hash(sums, manifest["sqlite/SHA256SUMS.txt"])
    database_hashes = checksums(sums)
    databases = logs / "integration/sqlite_final"
    databases.mkdir()
    counts = {"opus": 0, "codex": 0}
    for wg in GROUPS:
        db = databases / f"{wg}.sqlite"
        rel = "sqlite/" + db.name
        if rel in manifest:
            stage(rel, db)
        else:
            check_hash(ROOT / (rel + ".gz"), manifest[rel + ".gz"])
            with gzip.open(ROOT / (rel + ".gz"), "rb") as src, db.open("xb") as dest:
                shutil.copyfileobj(src, dest)
        check_hash(db, database_hashes[db.name])

        for condition, path in response_files(wg):
            stage(Path("responses") / path.relative_to(logs), path)
            seen = set()
            for row in map(json.loads, path.read_text().splitlines()):
                key = row["id"]
                require(key not in seen and row["wg"] == wg and
                        gold[wg][key] == row["questionSha256"], f"Item mismatch in {path}: {key}")
                require(len(row["attempts"]) == 1 and row["attempts"][0]["sql"].strip(),
                        f"Expected one SQL submission in {path}: {key}")
                seen.add(key)
            require(seen == gold[wg].keys(), f"Incomplete question coverage in {path}")
            counts["opus" if condition.startswith("opus_run") else "codex"] += len(seen)
    require(counts == {"opus": 6670, "codex": 2001}, f"Unexpected counts {counts}")
    return worker, counts


def summarize(paths, version):
    """Apply the first-pass counting rule in table11.py to the new worker receipts."""
    results = {}
    for wg, path in zip(GROUPS, paths, strict=True):
        batch = json.loads(path.read_text())
        require((batch["wg"], batch["sqliteLibrary"], batch["capSeconds"]) == (wg, version, 60),
                f"Unexpected runtime or group in {path}")
        for row in batch["results"]:
            if row["condition"].startswith("opus_run"):
                key = (wg, row["condition"], row["id"])
                require(key not in results and row["replayed"], f"Invalid replay {key}")
                results[key] = row
    require(len(results) == 6670, "Expected 6,670 Opus submissions")
    return {
        "sqliteLibrary": version,
        "submissions": len(results),
        "first_pass_exact_within_60s": sum(
            row["exact"] == 1 and row["seconds"] <= 60 for row in results.values()),
        "first_pass_interrupted": sum(row["error"] == "interrupted" for row in results.values()),
    }


def replay(worker, out, version):
    cpus = sorted(os.sched_getaffinity(0))[:len(GROUPS)]
    out.mkdir(parents=True, exist_ok=False)
    paths = [out / f"{wg}.json" for wg in GROUPS]

    def run_groups(index):
        for wg in GROUPS[index::len(cpus)]:
            subprocess.run(["taskset", "-c", str(cpus[index]), sys.executable,
                            "-B", str(worker), "--wg", wg, "--out", str(out / f"{wg}.json")],
                           check=True)

    with ThreadPoolExecutor(max_workers=len(cpus)) as pool:
        list(pool.map(run_groups, range(len(cpus))))
    result = summarize(paths, version)
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check-inputs", action="store_true",
                        help="check files and question bindings without executing SQL or scoring")
    action.add_argument("--out", type=Path, help="execute the first pass in a new output directory")
    parser.add_argument("--sqlite", choices=RELEASES, help="required SQLite library for --out")
    args = parser.parse_args()
    if args.out:
        if args.sqlite is None:
            parser.error("--out requires --sqlite")
        if args.out.exists() or args.out.is_symlink():
            parser.error("choose a new path for --out")
        if not hasattr(os, "sched_getaffinity") or not shutil.which("taskset"):
            parser.error("execution requires Linux CPU affinity and taskset")
    if args.sqlite and args.sqlite != sqlite3.sqlite_version:
        parser.error(f"interpreter uses SQLite {sqlite3.sqlite_version}, expected {args.sqlite}")
    with tempfile.TemporaryDirectory(prefix="spectra-first-pass-") as tmp:
        worker, counts = prepare(Path(tmp).resolve())
        if args.check_inputs:
            print(json.dumps({"mode": "inputs only", "sqliteLibrary": sqlite3.sqlite_version,
                              "databases": len(GROUPS), "submissions": counts}))
        else:
            replay(worker, args.out.resolve(), args.sqlite)


if __name__ == "__main__":
    main()
