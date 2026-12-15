#!/usr/bin/env python3
"""Audit identity receipts against the frozen dispositions. Run from the release root.

The sensitivity count withholds verified rows with negative evidence and keeps
all existing pending rows pending. It does not rebuild records or resample items.
"""
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

VERIFIED = "source_verified"
UNRESOLVED = "unresolved_source_document"
CONFLICT = "identity_conflict"
METADATA = "same_document_metadata_discrepancy"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def graph(group, phase, name):
    path, = Path(f"records/phase-{phase}/{group}").glob(f"{name}.jsonld*")
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf8") as f:
        return json.load(f)["@graph"]


def evidence_key(receipt):
    source = receipt["decisionEvidence"]
    return source["path"], source["sha256"], source["locator"]


def check_items(folder, expected, targets):
    seen = set()
    for part in ("core", "ran5"):
        path = Path(f"benchmark/{folder}/gate/{part}/chain_items_admitted.jsonl")
        for line in path.read_text(encoding="utf8").splitlines():
            item = json.loads(line)
            check(item["id"] not in seen, "Duplicate item " + item["id"])
            seen.add(item["id"])
            # Covers anchors, gold rows, question text and all evidence fields.
            check(not any(doc in line for doc in targets), "Review item " + item["id"])
    check(len(seen) == expected, "Admission count changed in " + folder)
    print(f"{folder}: {len(seen)} admitted, 0 with a case-mismatched target")


def ran4_resolutions():
    result = set()
    for path in Path("records/phase-2/RAN4").glob("resolutions_*.jsonld*"):
        for row in graph("RAN4", 2, path.name.split(".")[0]):
            if "madeAt" in row:
                result.add(row["@id"])
    return result


def run_audit():
    """Return disposition @id sets for unresolved rows and all case differences."""
    joined, case, counts = Counter(), Counter(), Counter()
    targets, excluded = set(), {}
    unresolved_ids, case_ids = set(), set()
    longer, additional = 0, 0
    made_at = ran4_resolutions()
    ran4_codes = defaultdict(list)
    for group in ("RAN1", "RAN2", "RAN3", "RAN4", "RAN5"):
        folder = Path("receipts") / group
        reviews = json.loads((folder / "document_decision_identity_reviews.json").read_bytes())["reviews"]
        # Use the source binding and target independently of the meeting spelling.
        index = {(r["targetTdocNumber"], evidence_key(r)): r for r in reviews}
        check(len(index) == len(reviews), "Duplicate source binding in " + group)
        extra = folder / "decision_disposition_identity_reviews.json"
        others = json.loads(extra.read_bytes())["reviews"] if extra.exists() else []
        by_id = {r["dispositionId"]: evidence_key(r) for r in others}
        check(len(by_id) == len(others), "Duplicate target review in " + group)
        matched = set()
        for row in graph(group, 2, "decision_dispositions"):
            doc, rid = row["targetTdocNumber"], row["dispositionId"]
            key = row["evidencePath"], row["evidenceSha256"], row["evidenceLocator"]
            status = row["evidenceStatus"]
            scope = json.loads(row["assessmentMethod"])["scope"]
            counts[status, scope] += 1
            if (group == "RAN4" and status == VERIFIED and scope == "whole_target"
                    and row["dispositionOf"] in made_at):
                ran4_codes[row["dispositionTarget"]].append(row["dispositionCode"])
            if rid in by_id:
                check(by_id.pop(rid) == key and status == "pending", rid)
                additional += 1
            review = index.get((doc, key))
            if review is None:
                continue
            check((doc, key) not in matched, "Ambiguous source binding " + rid)
            matched.add((doc, key))
            kind = review["identityStatus"]
            joined[kind, status] += 1
            # DOC-<meeting>-<target>-... preserves the report's meeting token.
            prefix, sep, _ = rid.partition("-" + doc + "-")
            check(sep and prefix.startswith(group + ":DOC-"), rid)
            meeting = group + "#" + prefix.split(":DOC-")[1]
            check(meeting.casefold() == review["meetingId"].casefold(), rid)
            if meeting != review["meetingId"]:
                case[kind, status] += 1
                targets.add(doc)
                case_ids.add(row["@id"])
            if kind in (UNRESOLVED, CONFLICT) and status == VERIFIED:
                check(group == "RAN4" and meeting != review["meetingId"] and scope == "whole_target", rid)
                excluded[row["dispositionTarget"]] = row["dispositionCode"]
                unresolved_ids.add(row["@id"])
        check(not by_id, "Missing disposition-target review binding in " + group)
        # Four longer spans start at the single retained pending R4-1610910 entry.
        for doc, key in index.keys() - matched:
            short = (doc, (*key[:2], "word/document.xml accepted body blocks [1862,1869)"))
            check(doc == "R4-1610910" and key[2].startswith("word/document.xml accepted body blocks [1862,")
                  and int(key[2].split(",")[-1][:-1]) > 1869 and short in matched
                  and index[short]["identityStatus"] == index[doc, key]["identityStatus"] == UNRESOLVED, doc)
            longer += 1
        print(f"{group}: {len(matched)}/{len(reviews)} exact source bindings")

    check(counts == {(VERIFIED, "whole_target"): 331932, (VERIFIED, "subdocument"): 1607,
                     ("pending", "undetermined"): 24523}, "Frozen disposition census changed")
    check(sum(joined.values()) == 13564 and longer == additional == 4, "Review totals changed")
    check(joined[CONFLICT, "pending"] == 92 and joined[UNRESOLVED, "pending"] == 301
          and joined[UNRESOLVED, VERIFIED] == len(excluded) == 6, "Negative review counts changed")
    check(case == {(METADATA, VERIFIED): 27, (METADATA, "pending"): 6,
                   (CONFLICT, "pending"): 1, (UNRESOLVED, VERIFIED): 6}, "Case differences changed")
    print(f"{longer} longer spans, {additional} separate disposition-target conflicts (pending)")
    for kind in sorted({kind for kind, _ in joined}):
        print(f"{kind}: verified {joined[kind, VERIFIED]}, pending {joined[kind, 'pending']}"
              f" (of these, meeting case differs for {case[kind, VERIFIED]} verified, {case[kind, 'pending']} pending)")

    # Reconstruct the RAN4 empty-lookup pool before the admission gate.
    listed = {d["@id"] for d in graph("RAN4", 1, "tdocs") if "tdoc:tdocNumber" in d
              and d.get("@type") == "tdoc:CR" and d.get("tdoc:type") == "CR" and d.get("tdoc:crNumber")
              and isinstance(d.get("modifies"), str) and d["modifies"].rsplit("/", 1)[-1].removeprefix("tdoc:")}
    packed = {d["@id"] for d in graph("RAN4", 4, "cr_extensions") if d.get("belongsToCRPack")}
    closed = {"withdrawn", "not_treated", "not_pursued", "rejected", "not_agreed"}
    pool = {doc for doc, codes in ran4_codes.items() if doc in listed and doc not in packed and set(codes) <= closed}
    for doc, code in sorted(excluded.items()):
        check(doc in listed and doc not in packed and ran4_codes[doc] == [code], doc)
        print(f"Withhold in sensitivity count: {doc} ({code})")
    check((len(pool), len(pool - excluded.keys())) == (5218, 5213), "RAN4 anchor counts changed")
    whole, parts = counts[VERIFIED, "whole_target"], counts[VERIFIED, "subdocument"]
    print(f"Frozen / sensitivity: verified {whole + parts}/{whole + parts - len(excluded)},"
          f" whole {whole}/{whole - len(excluded)}, RAN4 empty candidates {len(pool)}/{len(pool - excluded.keys())}")
    check_items("items_final", 667, targets)
    check_items("headroom", 297, targets)
    check(len(unresolved_ids) == 6 and len(case_ids) == 40 and unresolved_ids < case_ids,
          "Unexpected disposition ID overlap")
    return frozenset(unresolved_ids), frozenset(case_ids)


if __name__ == "__main__":
    run_audit()
