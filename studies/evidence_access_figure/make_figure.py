"""Rebuild the manuscript's literal-field coverage figure from the released item records."""
import argparse
import json
from pathlib import Path
import re
import statistics
import sys


PATHS = {
    "BM25": ("bm25_8x1500", "bm25_12x4000"),
    "Rank fusion": ("rrf_8x1500", "rrf_12x4000"),
    "ID lookup": ("idkey_1500", "idkey_full", "idany_1500", "idany_full"),
    "One hop by key": ("hopkey_1500", "hopkey_full"),
    "+ mentions (1,500)": ("hopany_1500",),
    "+ mentions (full)": ("hopany_full",),
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read_items(path):
    items = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            item = json.loads(line)
            key = item["id"]
            check(key not in items, f"Duplicate item {key} in {path}")
            items[key] = item
    return items


def summary(path, answerable, empty):
    groups = json.loads(path.read_text(encoding="utf-8"))["groups"]
    total, = [g for g in groups if (g["by"], g["value"]) == ("total", "all")]
    check((total["n"], total["emptyGold"]) == (answerable, empty), f"Denominator differs in {path}")
    return total


def covers(item, observation):
    rows = observation["rows"]
    check(len(rows) == item["goldRows"], f"Wrong number of gold rows for {item['id']}")
    check(set(rows) <= {"chunk", "document", "documents", "missing"}, f"Unknown row status for {item['id']}")
    return bool(rows) and "missing" not in rows


def measurements(items, route, reported):
    count = sum(covers(item, obs) for item, obs in items)
    median = statistics.median(obs["chunks"] for item, obs in items if item["goldRows"])
    check((count, median) == (reported["allRows"], reported["chunksMedian"]),
          f"Coverage or chunk median differs for {route}")
    return count, median


def coverage(root):
    data = root / "responses" / "final"
    items = read_items(data / "text_route_ceiling" / "items.jsonl")
    dense = read_items(data / "dense_ceiling_by_k_items.jsonl")
    check(items.keys() == dense.keys(), "Route and dense studies have different item IDs")
    for key, item in items.items():
        for field in ("goldRows", "goldSha256", "questionSha256", "fields"):
            check(item[field] == dense[key][field], f"Different {field} for {key}")
    n = sum(item["goldRows"] > 0 for item in items.values())
    empty = len(items) - n
    check((n, empty) == (581, 86), "Expected the released 667-item workload")
    route_totals = summary(data / "text_route_ceiling" / "ceiling.json", n, empty)["routes"]
    dense_totals = summary(data / "dense_ceiling_by_k.json", n, empty)["byK"]
    values = {}
    for routes in PATHS.values():
        for route in routes:
            observations = [(item, item["routes"][route]) for item in items.values()]
            values[route] = measurements(observations, route, route_totals[route])
    for k in ("8", "256"):
        observations = [(item, item["byK"][k]["meta"]) for item in dense.values()]
        values[k] = measurements(observations, k, dense_totals[k]["meta"])
    check(values["8"] == (route_totals["dense_8x1500"]["allRows"],
                          route_totals["dense_8x1500"]["chunksMedian"]), "Eight-chunk studies disagree")
    check(values["hopkey_1500"] == values["hopkey_full"], "Key-only settings differ")
    return n, values


def span(values, sep="--"):
    lo, hi = min(values), max(values)
    return str(lo) if lo == hi else f"{lo}{sep}{hi}"


def render(n, values):
    rows = {"Dense (top 8)": ("8",), "Dense (top 256)": ("256",), **PATHS}
    lines = [
        r"\begin{figure}[t]",
        r"\centering",
        r"\begin{tikzpicture}[font=\fontsize{8}{10}\selectfont,inner sep=0pt]",
        r"\node[anchor=west] at (0,0.51) {\textbf{Access path}};",
        r"\node at (4.35,0.51) {\textbf{Questions covered}};",
        r"\node[anchor=east] at (7.03,0.51) {\textbf{Count}};",
        r"\node[anchor=east] at (8.37,0.51) {\textbf{Chunks}};",
    ]
    left, width = 2.95, 2.8
    bottom = -0.40 * (len(rows) - 1) - 0.30
    for tick in (0, 200, 400, n):
        x = left + width * tick / n
        lines.append(rf"\draw[black!20,line width=0.35pt] ({x:.3f},0.19) -- ({x:.3f},{bottom:.2f}) "
                     rf"node[below=2pt,text=black!80] {{{tick}}};")
    lines.append(r"\draw[black!25,line width=0.35pt] (0,-1.80) -- (8.37,-1.80);")
    description = []
    for i, (name, routes) in enumerate(rows.items()):
        y = -0.40 * i - (0.10 if i >= 5 else 0)
        counts, medians = zip(*(values[key] for key in routes))
        lo = left + width * min(counts) / n
        hi = left + width * max(counts) / n
        lines.append(rf"\node[anchor=west] at (0,{y:.2f}) {{{name}}};")
        if lo == hi:
            lines.append(rf"\fill[SpineStroke] ({lo:.3f},{y:.2f}) circle[radius=1.75pt];")
        else:
            lines.append(rf"\draw[SpineStroke,line width=3.5pt,line cap=round] ({lo:.3f},{y:.2f}) -- ({hi:.3f},{y:.2f});")
        lines.extend([
            rf"\node[anchor=east] at (7.03,{y:.2f}) {{{span(counts)}}};",
            rf"\node[anchor=east] at (8.37,{y:.2f}) {{{span(medians)}}};",
        ])
        unit = "question" if max(counts) == 1 else "questions"
        path = name.replace("+ mentions", "One hop including mentions")
        description.append(f"{path} covers {span(counts, ' to ')} {unit} at {span(medians, ' to ')} chunks.")
    lines.extend([
        r"\end{tikzpicture}",
        rf"\caption{{Coverage on {n} questions with nonempty answers.",
        r"All reference values must occur in the retrieved chunks after",
        r"case and \texttt{bis} normalization. The last column gives median",
        r"chunks per question. Ranges span settings. One hop follows",
        r"IDs found in the initial lookup. The last two rows also match",
        r"mentions and use the first 1,500 characters or full chunk text.}",
        rf"\Description{{Coverage out of {n} and median chunks per question. " + " ".join(description) + "}",
    ])
    return "\n".join(lines + [r"\label{fig:access}", r"\end{figure}", ""]).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2], help="public repository root")
    parser.add_argument("--check-paper", type=Path, metavar="MAIN.TEX", help="require a byte-identical Figure 2 in this manuscript")
    args = parser.parse_args()
    try:
        fragment = render(*coverage(args.root))
        if args.check_paper:
            blocks = re.findall(rb"\\begin\{figure\}.*?\\end\{figure\}(?:\r?\n)?", args.check_paper.read_bytes(), re.DOTALL)
            matches = [block for block in blocks if b"\\label{fig:access}" in block]
            check(matches == [fragment], "Generated figure differs from the manuscript block labeled fig:access")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    sys.stdout.buffer.write(fragment)


if __name__ == "__main__":
    main()
