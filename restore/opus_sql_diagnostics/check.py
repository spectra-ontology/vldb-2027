"""Inspect archived Opus SQL submissions, their exact scores and the scope pairs."""
import hashlib
import json
import runpy
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHAIN = ROOT / "responses/chain_eval"
SCORER = (ROOT / "code/scripts/publication/paper/ongoing/"
          "vldb-2027-experiment-analysis-benchmark/score_chain_eval.py")
score = runpy.run_path(str(SCORER))["score"]
FORMS = ("pack_lookup", "disposition_pack", "revision_chain", "pack_origin")


def check(condition, context):
    if not condition:
        raise ValueError(f"Inconsistent archive or diagnostic: {context}")


def records(path):
    with path.open(encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def index(rows, *keys):
    result = {}
    for row in rows:
        key = row[keys[0]] if len(keys) == 1 else tuple(row[k] for k in keys)
        check(key not in result, ("duplicate", key))
        result[key] = row
    return result


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def submissions():
    gate = ROOT / "benchmark/items_final/gate"
    items = index((item for part in ("core", "ran5")
                   for item in records(gate / part / "chain_items_admitted.jsonl")), "id")
    check(len(items) == 667, "item count")
    for wg in ("RAN1", "RAN2", "RAN3", "RAN4", "RAN5"):
        local = {k: v for k, v in items.items() if v["wg"] == wg}
        packet = CHAIN / f"subagent_packets_sql/{wg}_schema.json"
        questions = index(json.loads(packet.read_bytes())["items"], "question")
        check(len(questions) == len(local), (wg, "packet"))
        history = ROOT / f"code/vldb_analysis/analysis/replay/{wg}_old.json"
        archived = index(json.loads(history.read_bytes())["results"], "condition", "id")
        for letter in "ABCDEFGHIJ":
            run = "run" + letter
            name = f"{wg}_text2sql_{run}.jsonl"
            queries = index(records(CHAIN / "subagent_queries" / name), "id")
            answers = index(records(CHAIN / "text2sql" / name), "id")
            check(answers.keys() == local.keys() and len(queries) == len(local), name)
            for uid, response in answers.items():
                item = local[uid]
                prompt = questions[item["question"]]
                sql = queries.pop(prompt["id"])["sql"]
                attempt, = response["attempts"]
                key = (wg, run, uid)
                check(response["wg"] == wg and response["family"] == item["family"]
                      and prompt["fields"] == item["fields"] and sql == attempt["sql"]
                      and response["questionSha256"] == digest(item["question"]), key)
                stored = archived["opus_" + run, uid]["storedExact"]
                rows = response["rows"]
                exact = score(item["gold"], rows)["exact"]
                check(stored == (None if rows is None else exact), ("stored score", key))
                yield key, item, sql, rows, exact


def substitute(fields, rows):
    if rows is None or "disposition" not in fields:
        return rows
    col = fields.index("disposition")
    check(all(len(row) == len(fields) for row in rows), "row width")
    return [row[:col] + ["agreed"] + row[col + 1:] for row in rows]


def check_replay():
    """Compare archived multiset checks against the same submitted rows."""
    finished = 0
    for wg in range(1, 6):
        builds = []
        for suffix, version in (("old", "3.37.2"), ("new", "3.50.4")):
            path = ROOT / f"code/vldb_analysis/analysis/replay/RAN{wg}_{suffix}.json"
            data = json.loads(path.read_bytes())
            check(data["sqliteLibrary"] == version and data["capSeconds"] == 60, path)
            builds.append(index((r for r in data["results"] if r["condition"].startswith("opus_run")),
                                "condition", "id"))
        left, right = builds
        check(left.keys() == right.keys(), wg)
        for key, a in left.items():
            b = right[key]
            if a["error"] or b["error"]:
                continue
            check(all(r["rowSetEqualStored"] is True and r["replayed"] for r in (a, b))
                  and a["rowCount"] == b["rowCount"] == a["storedRowCount"] == b["storedRowCount"]
                  and a["rowCount"] <= 2000, key)
            finished += 1
    check(finished == 6286, "shared completions")
    print(f"Completed on both builds with matching row multisets: {finished}")


def main():
    check_replay()
    pairs = ROOT / "studies/scope_intervention/payload/expected_paired_results.jsonl"
    scope = index(records(pairs), "wg", "session", "id")
    groups = defaultdict(list)
    patterns = defaultdict(set)
    counts = Counter()
    sensitive_ids = set()
    overall = Counter()
    subset = Counter()
    for key, item, sql, rows, exact in submissions():
        wg, run, uid = key
        form = item["family"].replace("pack_lookup_empty", "pack_lookup")
        group = (wg, run, form)
        groups[group].append((exact, key in scope))
        if form in FORMS:
            anchor = item["anchor"].removeprefix("tdoc:").removeprefix("crpack/")
            check(anchor in sql and anchor in item["question"], ("anchor", key))
            patterns[group].add(sql.replace(anchor, "{DOC}"))
            counts[form] += 1
        if key in scope:
            pair = scope.pop(key)
            original = pair["original"]
            check(pair["questionSha256"] == digest(item["question"]) and pair["gold"] == item["gold"]
                  and original["sqlSha256"] == digest(sql) and original["rows"] == rows
                  and original["score"]["exact"] == exact == 0
                  and score(item["gold"], pair["fixed"]["rows"])["exact"] == 1, ("scope", key))
        fields, gold = item["fields"], item["gold"]
        sensitive = score(gold, substitute(fields, gold))["exact"] == 0
        changed = score(gold, substitute(fields, rows))["exact"]
        overall[exact, changed] += 1
        if sensitive:
            sensitive_ids.add(uid)
            subset[exact, changed] += 1

    check(not scope and len(groups) == 300, "coverage")
    kinds = Counter()
    failures = matched = matched_groups = 0
    for group, members in groups.items():
        hits = sum(hit for hit, _ in members)
        pairs_in_group = sum(paired for _, paired in members)
        kinds["all" if hits == len(members) else "mixed" if hits else "none"] += 1
        if hits == 0:
            failures += len(members)
        if pairs_in_group:
            check(pairs_in_group == len(members), ("scope coverage", group))
            matched += pairs_in_group
            matched_groups += 1

    check(len(patterns) == 200 and all(len(p) == 1 for p in patterns.values()), "SQL patterns")
    distinct = len(set.union(*patterns.values()))
    check(kinds == {"all": 281, "none": 16, "mixed": 3}, kinds)
    check((failures, matched, matched_groups) == (301, 298, 15), "failure counts")
    check(overall == {(1, 1): 6302, (0, 0): 328, (1, 0): 40}, overall)
    check(subset == {(1, 0): 40}, subset)
    check(len(sensitive_ids) == 4 and distinct == 200 and sum(counts.values()) == 4670, "totals")
    print(f"Exact per group: all {kinds['all']}, none {kinds['none']}, mixed {kinds['mixed']}")
    print(f"Errors in all-wrong groups: {failures}/{overall[0, 0] + overall[0, 1]}, "
          f"including {matched} in {matched_groups} scope groups")
    print("SQL after anchor substitution:", ", ".join(f"{f} {counts[f]}" for f in FORMS))
    print(f"{sum(counts.values())} queries, {len(patterns)} groups, {distinct} distinct strings")
    for label, transitions in (("Overall", overall), (f"Sensitive subset ({len(sensitive_ids)} items)", subset)):
        n = sum(transitions.values())
        before = transitions[1, 1] + transitions[1, 0]
        after = transitions[1, 1] + transitions[0, 1]
        print(f"{label} exact: {before}/{n} -> {after}/{n}")


if __name__ == "__main__":
    main()
