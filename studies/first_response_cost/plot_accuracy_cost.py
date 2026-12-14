"""Draw Figure 3(a,b) using archived exact counts and first-submission token totals."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parents[1] / "sources" / "current_tables_reference.json"

# Archived method, first-submission route, printed label, number of runs.
ROUTES = [
    ("claude_text2cypher", "text2cypher", "Opus Cypher", 10),
    ("claude_text2sql", "text2sql", "Opus SQL", 10),
    ("text_search", "text_search", "Record chunks", 3),
    ("raw_index", "raw_text", "Raw text", 2),
    ("text_search_text_only", "text_only", "Record bodies", 3),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract(analysis, cost):
    """Extract only the five plotted methods from the pinned 37-condition analysis."""
    reference = json.loads(REFERENCE.read_text())
    if digest(analysis) != reference["output_sha256"]:
        raise ValueError("Expected the pinned current-tables analysis")
    source = json.loads(analysis.read_text())
    if len(source["conditions"]) != 37 or source["itemCount"] != 667:
        raise ValueError("Unexpected condition or question count")
    methods = {}
    for key, _, _, _ in ROUTES:
        methods[key] = {
            "exactByRun": {run: item["answered"]["identity"]
                           for run, item in source["conditions"].items() if item["method"] == key},
            "cluster95Percent": source["clusterBootstrap"]["methodMean"][key]["identity"]["cluster95Percent"],
        }
    return {"analysisSha256": digest(analysis), "costSummarySha256": digest(cost),
            "questionsPerRun": source["itemCount"], "score": "identity", "methods": methods}


def load_rows(analysis=None, cost=HERE / "summary.json"):
    packet = json.loads((HERE / "figure3_identity.json").read_text())
    if packet["analysisSha256"] != json.loads(REFERENCE.read_text())["output_sha256"]:
        raise ValueError("Score source differs from the public reference")
    if packet["costSummarySha256"] != digest(cost):
        raise ValueError("Token source differs from the archived summary")
    if analysis is not None and packet != extract(analysis, cost):
        raise ValueError("Extract differs from the 37-condition analysis")
    if packet["questionsPerRun"] != 667 or packet["score"] != "identity":
        raise ValueError("Expected identity scoring on 667 questions")
    costs = json.loads(cost.read_text())["routes"]
    rows = []
    for method, route, label, count in ROUTES:
        entry = packet["methods"][method]
        runs = entry["exactByRun"]
        if set(runs) != {f"{method}_run{x}" for x in "ABCDEFGHIJ"[:count]}:
            raise ValueError(f"Unexpected runs for {method}")
        n = count * packet["questionsPerRun"]
        correct = sum(runs.values())
        c = costs[route]
        if n != c["completed_items"]:
            raise ValueError(f"Unequal score and cost denominators for {method}")
        first = c["first_submission"]
        mean = first["processed_input_tokens"] / n
        if abs(mean - first["processed_input_tokens_per_item"]) > 1e-7:
            raise ValueError(f"Token mean differs for {method}")
        rows.append(dict(method=method, cost_route=route, label=label, runs=count,
                         items_per_run=packet["questionsPerRun"], correct=correct,
                         observations=n, accuracy_percent=100 * correct / n,
                         cluster95_percent=entry["cluster95Percent"],
                         input_tokens_total=first["processed_input_tokens"],
                         mean_input_tokens_per_question=mean, score_conditions=list(runs),
                         cost_completed_sessions=c["completed_sessions"]))
    if sum(row["cost_completed_sessions"] for row in rows) != 220:
        raise ValueError("Expected 220 first-submission cutoffs")
    return rows


def render(rows, output):
    # Coordinates in print points. The companion writer panel shares this height.
    width, height = 214, 144
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                         "pdf.fonttype": 42, "svg.fonttype": "none",
                         "svg.hashsalt": "spectra-archived-cost"})
    fig = plt.figure(figsize=(width / 72, height / 72), dpi=144)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0))
    ax.axis("off")
    labels = []

    def text(x, y, label, align="left", size=8, color="#191f25"):
        labels.append(ax.text(x, y, label, ha=align, va="center", fontsize=size, color=color))

    text(1, 8, "Method")
    text(87, 8, "(a) Exact (%)", "center", 7.6)
    text(165, 8, "(b) Input tokens/item (k)", "center", 7.6)
    ax.hlines(16, 0, width, color="#8a989d", lw=.55)
    ax.hlines(59, 0, width, color="#c5cdcf", lw=.5)
    left, right = 117, 183
    for tick in (0, 150, 300):
        x = left + (right - left) * tick / 300
        ax.vlines(x, 17, 123, color="#d4dadc", lw=.45)
        text(x, 133, str(tick), "center", 7.5, "#38474e")
    ax.hlines(123, left, right, color="#718086", lw=.6)
    for i, row in enumerate(rows):
        y = 27 + 21 * i + (2 if i >= 2 else 0)
        text(1, y, row["label"])
        text(98, y, f'{row["accuracy_percent"]:.1f}', "right")
        mean_k = row["mean_input_tokens_per_question"] / 1000
        ax.barh(y, (right - left) * mean_k / 300, left=left, height=6.7,
                color="#466779", linewidth=0, zorder=3)
        text(213, y, f"{mean_k:.1f}", "right")
    fig.canvas.draw()
    boxes = [label.get_window_extent(fig.canvas.get_renderer()) for label in labels]
    for i, box in enumerate(boxes):
        if not fig.bbox.contains(*box.p0) or not fig.bbox.contains(*box.p1):
            raise ValueError(f"Label falls outside the panel: {labels[i].get_text()}")
        if any(box.overlaps(b) for b in boxes[:i]):
            raise ValueError(f"Overlapping label: {labels[i].get_text()}")
    meta = {"Title": "Archived Opus accuracy and first-submission token use", "CreationDate": None}
    if output.suffix == ".svg":
        meta = {"Title": meta["Title"], "Date": None}
    elif output.suffix == ".png":
        meta = {"Title": meta["Title"]}
    fig.savefig(output, metadata=meta, dpi=240)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--analysis", type=Path, help="Check the extract against the full 37-condition JSON")
    args = parser.parse_args()
    render(load_rows(args.analysis), args.output)
