#!/usr/bin/env python3
"""Validate rehydrated JSON-LD with the released vocabulary and all SHACL shapes.

Use the same RDFLib representation for RDF 1.1 strings in JSON-LD, Turtle and
the simple string constants inside the shapes' SPARQL graph patterns.
"""
import argparse
import json
from pathlib import Path
from rdflib import Graph, Literal, Namespace, SH, XSD
from pyshacl import validate


def normalize_strings(graph):
    count = 0
    for s, p, value in list(graph):
        # RDFLib parses the literal in a SPARQL pattern such as
        #   $this tdoc:dispositionCode "agreed"
        # with datatype=None. A graph lookup uses term equality, so making
        # the data explicitly typed instead would bypass that pattern.
        if isinstance(value, Literal) and value.datatype == XSD.string and value.language is None:
            graph.remove((s, p, value))
            graph.add((s, p, Literal(str(value))))
            count += 1
    return count


def bind_end_anchors(shapes):
    # Python's $ also matches before a final line feed. In the copy passed to
    # pySHACL, require the document number and digest to match the full string.
    tdoc = Namespace("https://w3id.org/spectra#")
    for node, pattern in list(shapes.subject_objects(SH.pattern)):
        if shapes.value(node, SH.path) in (tdoc.targetTdocNumber, tdoc.evidenceSha256) and pattern.endswith("$"):
            shapes.remove((node, SH.pattern, pattern))
            shapes.add((node, SH.pattern, Literal(str(pattern)[:-1] + r"\Z")))


def validate_graph(data, release):
    shapes = Graph().parse(release / "docs/spectra-shapes.ttl")
    ontology = Graph().parse(release / "docs/spectra.ttl")
    normalized = {name: normalize_strings(graph) for name, graph in
                  (("data", data), ("shapes", shapes), ("ontology", ontology))}
    bind_end_anchors(shapes)
    conforms, report, text = validate(data, shacl_graph=shapes, ont_graph=ontology, inference="rdfs")
    return conforms, report, text, normalized


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--release", type=Path, required=True)
    ap.add_argument("--records", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    args = ap.parse_args()
    data = Graph().parse(args.records, format="json-ld")
    conforms, _, text, normalized = validate_graph(data, args.release)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({"conforms": bool(conforms), "data_triples": len(data),
                                     "rdf11_strings_normalized": normalized, "validation_report": text}, indent=2) + "\n")
    print(text.strip())
    raise SystemExit(0 if conforms else 1)


if __name__ == "__main__":
    main()
