"""Count observed marker/decision combinations before interpreting synthetic pairs.

Run from the release root with Python 3.10 or later. Add --source-root work/sources
to verify the two local report files as well as their manifest entries.
The examples have partially_agreed decisions. The synthetic tests hold the
added code at endorsed so that scope can vary independently of the code.
"""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MARKER = "document_disposition"
EXAMPLES = {
    "RAN1": ("R1-2009532", "RAN1#103-e", "RP-202383", None),
    "RAN2": ("R2-2203993", "RAN2#117-e", "RP-220853", MARKER),
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def graph(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8") as f:
        return json.load(f)["@graph"]


def lookup(wg, phase, name, key):
    path, = (ROOT / "records" / phase / wg).glob(name + ".jsonld*")
    row, = (x for x in graph(path) if x["@id"] == key)
    return row


def example(wg, rows, sources, source_root):
    number, label, pack, partial_marker = EXAMPLES[wg]
    doc_id, pack_id = "tdoc:" + number, "tdoc:crpack/" + pack
    doc = lookup(wg, "phase-1", "tdocs", doc_id)
    meeting = lookup(wg, "phase-1", "meetings", doc["presentedAt"])
    extension = lookup(wg, "phase-4", "cr_extensions", doc_id)
    bundle = lookup(wg, "phase-4", "crpacks", pack_id)
    members = bundle["hasCR"]
    require(doc["@type"] == "tdoc:CR" and doc["tdoc:tdocNumber"] == number
            and meeting["tdoc:meetingNumber"] == label and meeting["tdoc:workingGroup"] == wg, number)
    require(doc["tdoc:tsgCRPack"] == bundle["tdoc:crPackId"] == pack
            and extension["belongsToCRPack"] == pack_id
            and doc_id in (members if isinstance(members, list) else [members]), pack)
    expected = {("agreed", "whole_target", MARKER), ("partially_agreed", "subdocument", partial_marker)}
    require(len(rows) == 2 and {(d["dispositionCode"], s, m) for d, s, m, _ in rows} == expected, number)
    path, digest = rows[0][0]["evidencePath"], rows[0][0]["evidenceSha256"]
    require(sources[path] == (wg, digest), path)
    if source_root:
        require(sha256((source_root / path).read_bytes()).hexdigest() == digest, path)
    decisions = []
    for d, scope, marker, at in rows:
        require(d["dispositionTarget"] == doc_id and d["evidenceStatus"] == "source_verified"
                and d["evidencePath"] == path and d["evidenceSha256"] == digest
                and at == meeting["@id"] and d["evidenceLocator"], number)
        decisions.append(dict(id=d["dispositionId"], code=d["dispositionCode"], scope=scope,
                              resolutionScope=marker, locator=d["evidenceLocator"]))
    return dict(document=number, meeting=label, pack=pack, tsgMeeting=bundle["tdoc:tsgMeeting"],
                report=path, sha256=digest, decisions=decisions)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-root", type=Path)
    args = ap.parse_args()
    sources = {r["path"]: (r["wg"], r["sha256"])
               for r in map(json.loads, (ROOT / "sources/manifest.jsonl").read_bytes().splitlines())}
    groups, examples = {}, []
    codes, marked_codes = Counter(), Counter()
    endorsements = {scope: Counter() for scope in ("subdocument", "whole_target")}
    for i in range(1, 6):
        wg = f"RAN{i}"
        folder = ROOT / "records/phase-2" / wg
        events, agreed, others, sample = {}, set(), [], []
        for path in sorted(folder.glob("resolutions_*.jsonld*")):
            for event in graph(path):
                key, marker = event["@id"], event.get("resolutionScope")
                require(key not in events and marker in (None, MARKER), key)
                events[key] = marker, event["madeAt"]
        path, = folder.glob("decision_dispositions.jsonld*")
        counts = Counter()
        for d in graph(path):
            marker, at = events[d["dispositionOf"]]
            scope, code = json.loads(d["assessmentMethod"])["scope"], d["dispositionCode"]
            if wg in EXAMPLES and d["targetTdocNumber"] == EXAMPLES[wg][0]:
                sample.append((d, scope, marker, at))
            if scope == "subdocument" or code == "endorsed":
                require(d["evidenceStatus"] == "source_verified", d["dispositionId"])
            if scope == "subdocument":
                counts["subdocument"] += 1
                codes[code] += 1
                if marker == MARKER:
                    counts["marked"] += 1
                    marked_codes[code] += 1
            key = (d["dispositionTarget"], at)
            if code == "agreed" and scope == "whole_target" and marker == MARKER and d["evidenceStatus"] == "source_verified":
                agreed.add(key)
            if code == "endorsed":
                others.append((key, scope, marker))
        for key, scope, marker in others:
            bucket = "marked" if marker == MARKER else "unmarked"
            endorsements[scope][bucket] += 1
            if key in agreed:
                endorsements[scope][bucket + "WithMarkedWholeAgreement"] += 1
        groups[wg] = dict(subdocument=counts["subdocument"], marked=counts["marked"])
        if wg in EXAMPLES:
            examples.append(example(wg, sample, sources, args.source_root))
    require((codes.total(), marked_codes.total()) == (1607, 130), groups)
    fields = ("marked", "unmarked", "markedWithMarkedWholeAgreement", "unmarkedWithMarkedWholeAgreement")
    observed = {s: {k: c[k] for k in fields} for s, c in endorsements.items()}
    require(tuple(observed["subdocument"].values()) == (1, 832, 0, 0), observed)
    require(tuple(observed["whole_target"].values()) == (18230, 563, 7, 19), observed)
    print(json.dumps(dict(marker=MARKER, subdocument=codes.total(), marked=marked_codes.total(),
                          byGroup=groups, codes=codes, markedCodes=marked_codes,
                          endorsementsByScope=observed, sameDocumentAndMeetingExamples=examples,
                          restoredReportHashesChecked=bool(args.source_root)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
