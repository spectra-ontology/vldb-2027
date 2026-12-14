"""Render the repeated-writer panel in Figure 3 from the verified public summary."""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


MODELS = [
    ("claude-opus-5-5", "Opus 5.5"), ("claude-sonnet-5-5", "Sonnet 5.5"),
    ("claude-fable-5-2", "Fable 5.2"), ("claude-haiku-5-5", "Haiku 5.5"),
    ("gpt-6.2-sol", "Sol 6.2"), ("gpt-6.2-astra", "Astra 6.2"),
    ("gpt-6.1-terra", "Terra 6.1"), ("gpt-6-luna", "Luna 6"),
]
STYLES = [("sql", "SQL", "#245b79", "o", -2.35),
          ("cypher", "Cypher", "#934820", "s", 2.35)]


def render(summary, output):
    series = {(row["model"], row["language"]): row for row in summary["full667"]}
    if len(summary["full667"]) != 16 or len(series) != 16:
        raise ValueError("Expected eight models in both languages")
    # Coordinates in print points. A shared header line aligns with panels (a,b).
    width, height = 279, 144
    plt.rcParams.update({"font.size": 8, "pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(width / 72, height / 72), dpi=144)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, width), ylim=(height, 0))
    ax.axis("off")

    def x(rate):
        return 87 + (268 - 87) * rate

    def y(i):
        return 23 + i * 13 + (2 if i >= 4 else 0)

    def marker_line(lo, mean, hi, at, color, marker):
        ax.plot([lo, hi], [at, at], color=color, lw=1, solid_capstyle="round")
        ax.plot(mean, at, color=color, marker=marker, ms=3.2, markeredgewidth=.45)

    def text(left, at, label, align="left", size=8, color="#191f25"):
        ax.text(left, at, label, ha=align, va="center", fontsize=size, color=color)

    ax.hlines(16, 0, width, color="#8a989d", lw=.55)
    ax.hlines(69.5, 0, width, color="#c5cdcf", lw=.5)
    ax.hlines(123, 87, 268, color="#718086", lw=.6)
    for tick in (0, 25, 50, 75, 100):
        coord = x(tick / 100)
        ax.vlines(coord, 17, 123, color="#d4dadc", lw=.45, zorder=0)
        text(coord, 133, str(tick), "center", 7.5, "#38474e")
    text(1, 8, "Exact (%) · mean and min–max over 10 runs", size=7.6)
    text(1, (y(0) + y(3)) / 2, "Claude", size=7.7, color="#415360")
    text(1, (y(4) + y(7)) / 2, "Codex", size=7.7, color="#415360")
    for i, (_, label) in enumerate(MODELS):
        text(80, y(i), label, "right")
    for legend_x, (language, label, color, marker, offset) in zip([183, 226], STYLES):
        marker_line(legend_x, legend_x + 7, legend_x + 14, 8, color, marker)
        text(legend_x + 18, 8, label, size=7.6)
        for index, (model, _) in enumerate(MODELS):
            row = series[model, language]
            if row["condition"] != "schema_only" or row["cohort"] != ("claude" if index < 4 else "codex"):
                raise ValueError(f"Unexpected input or cohort for {model} {language}")
            runs = row["perRepeat"]
            if set(runs) != set("ABCDEFGHIJ") or any(v["assigned"] != 667 for v in runs.values()):
                raise ValueError(f"Incomplete repetition for {model} {language}")
            exact = sum(v["exact"] for v in runs.values())
            if row["exact"] != exact or row["assigned"] != 6670:
                raise ValueError(f"Pooled count differs for {model} {language}")
            observed = [v["exact"] / 667 for v in runs.values()]
            low, high = min(observed), max(observed)
            if row["repeatRange"] != [low, high] or row["accuracy"] != exact / 6670:
                raise ValueError(f"Mean or range differs for {model} {language}")
            marker_line(x(low), x(exact / 6670), x(high), y(index) + offset, color, marker)
    fig.canvas.draw()
    boxes = [item.get_window_extent(fig.canvas.get_renderer()) for item in ax.texts]
    for i, box in enumerate(boxes):
        if not fig.bbox.contains(*box.p0) or not fig.bbox.contains(*box.p1):
            raise ValueError(f"Label falls outside the panel: {ax.texts[i].get_text()}")
        if any(box.overlaps(b) for b in boxes[:i]):
            raise ValueError(f"Overlapping label: {ax.texts[i].get_text()}")
    fig.savefig(output, metadata={"Title": "Repeated query writing on 667 questions", "CreationDate": None})
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(json.loads(args.summary.read_text()), args.output)
