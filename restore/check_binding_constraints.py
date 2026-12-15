"""Exercise the disposition shapes and check agreed records in all five public partitions."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from rdflib import Graph, Namespace, RDF, SH, URIRef, XSD

from restore_bindings import stream_rows
from validate_bindings import validate_graph

ROOT = Path(__file__).resolve().parents[1]
TDOC = Namespace("https://w3id.org/spectra#")
FOCUS = URIRef("urn:example:decision")


def check_shapes():
    # Code, status, include evidence, optional field to end with a line feed,
    # and expected SHACL component (None for a conforming graph).
    cases = (
        ("agreed", "source_verified", True, None, None),
        ("ambiguous", "pending", False, None, None),
        ("noted", "rejected", False, None, None),
        ("agreed", "pending", False, None, SH.SPARQLConstraintComponent),
        ("agreed", "pending", True, None, SH.SPARQLConstraintComponent),
        ("agreed", "rejected", False, None, SH.SPARQLConstraintComponent),
        ("agreed", "source_verified", False, None, SH.OrConstraintComponent),
        ("unknown_code", "source_verified", True, None, SH.InConstraintComponent),
        ("agreed", "source_verified", True, "targetTdocNumber", SH.PatternConstraintComponent),
        ("agreed", "source_verified", True, "evidenceSha256", SH.OrConstraintComponent),
    )
    counts = Counter()
    fields = ("dispositionCode", "evidenceStatus", "targetTdocNumber", "evidenceSha256")
    for typed in (False, True):
        context = {"@vocab": str(TDOC)}
        if typed:
            for name in fields:
                context[name] = {"@id": str(TDOC[name]), "@type": str(XSD.string)}
        for code, status, evidence, lf_field, expected in cases:
            node = {"@context": context, "@id": str(FOCUS), "@type": "DecisionDisposition",
                    "dispositionId": "fixture", "targetTdocNumber": "R1-123456",
                    "dispositionOf": {"@id": "urn:example:resolution"},
                    "dispositionTarget": {"@id": "urn:example:document"},
                    "assessmentMethod": "fixture", "dispositionCode": code, "evidenceStatus": status}
            if evidence:
                node.update(evidencePath="fixture", evidenceSha256="0" * 64,
                            evidenceLocator="line 1", evidenceQuote="Synthetic evidence.")
            if lf_field:
                node[lf_field] += "\n"
            graph = Graph().parse(data=json.dumps(node), format="json-ld")
            for name in fields:
                if name in node:
                    value = graph.value(FOCUS, TDOC[name])
                    if str(value) != node[name] or value.datatype != (XSD.string if typed else None):
                        raise ValueError(f"Unexpected JSON-LD string representation for {name}")
            conforms, report, text, _ = validate_graph(graph, ROOT)
            results = {(report.value(r, SH.focusNode), report.value(r, SH.sourceConstraintComponent))
                       for r in report.subjects(RDF.type, SH.ValidationResult)}
            wanted = set() if expected is None else {(FOCUS, expected)}
            if conforms != (expected is None) or results != wanted:
                raise ValueError(f"{typed=} {code=} {status=} {evidence=} {lf_field=} {expected=}: {text}")
            counts["accepted" if conforms else "rejected"] += 1
    return counts


def check_population():
    # The released projection retains codes and statuses. Quotation content
    # belongs to the separate source-restoration and graph-validation step.
    reference = json.loads((ROOT / "ontology/decision_code_counts.json").read_bytes())
    summary = {}
    for n in range(1, 6):
        wg = f"RAN{n}"
        name = f"records/phase-2/{wg}/decision_dispositions.jsonld" + (".gz" if n > 1 else "")
        path = ROOT / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != reference["source_sha256"][name]:
            raise ValueError(f"Release hash mismatch for {name}")
        codes = Counter()
        for row in stream_rows(path):
            if row["@type"] != "DecisionDisposition":
                raise ValueError(f"Unexpected record type in {name}")
            if not re.fullmatch(r"R[1-5]-[0-9]+", row["targetTdocNumber"]):
                raise ValueError(f"Invalid document number for {row['dispositionId']}")
            if not re.fullmatch(r"[0-9a-f]{64}", row["evidenceSha256"]):
                raise ValueError(f"Invalid evidence digest for {row['dispositionId']}")
            code = row["dispositionCode"]
            codes[code] += 1
            if code == "agreed" and row["evidenceStatus"] != "source_verified":
                raise ValueError(f"Unverified agreed decision {row['dispositionId']}")
        if codes != Counter(reference["working_groups"][wg]["codes"]):
            raise ValueError(f"Decision population differs for {wg}")
        summary[wg] = {"records": codes.total(), "agreed": codes["agreed"]}
    return summary


if __name__ == "__main__":
    controls = check_shapes()
    groups = check_population()
    totals = {key: sum(g[key] for g in groups.values()) for key in ("records", "agreed")}
    print(json.dumps({"shacl_controls": controls, "groups": groups, "total": totals}, indent=2))
