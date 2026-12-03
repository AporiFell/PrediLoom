"""Aggregate held-out trials and draw query budget curves."""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean

from .experiment import BUDGETS


WIDTH_ARMS = {1: "S2", 2: "B-beam", 3: "S4"}
THRESHOLDS = {
    "half_unique": ("unique_fraction", 0.5),
    "ninety_percent_unique": ("unique_fraction", 0.9),
    "all_unique": ("unique_fraction", 1.0),
    "ninety_five_percent_pairs": ("pair_separation", 0.95),
}


def earliest(records, metric, target):
    return min((record["budget"] for record in records if record[metric] >= target), default=None)


def write_csv(path, records):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def summaries(primary, panels, output):
    metrics = ("signatures", "unique_fraction", "expected_remaining", "base_evals")
    kinds = sorted({panel["kind"] for panel in panels.values()})
    curves, hits = [], []
    for width, arm in WIDTH_ARMS.items():
        selected = [row for row in primary if row["arm"] == arm]
        for panel, metadata in panels.items():
            rows = [row for row in selected if row["panel"] == panel]
            hits.append({"panel": panel, "kind": metadata["kind"], "width": width, **{
                key: earliest(rows, metric, target) for key, (metric, target) in THRESHOLDS.items()
            }})
        for kind in ("all", *kinds):
            for budget in BUDGETS:
                rows = [
                    row for row in selected
                    if row["budget"] == budget and (kind == "all" or panels[row["panel"]]["kind"] == kind)
                ]
                curves.append({"kind": kind, "width": width, "budget": budget, "panel_count": len(rows), **{
                    metric: mean(row[metric] for row in rows) for metric in metrics
                }})
    write_csv(output / "budget_curves.csv", curves)
    write_csv(output / "budget_thresholds.csv", hits)
    return curves


def plot(curves, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(10, 6.7), layout="constrained")
    fig.suptitle("PL-01   Query budget and identification", fontsize=15)
    colors = ("#195a87", "#a04c18", "#248066")
    for axis, (kind, metric, title) in zip(axes.flat, (
        ("all", "signatures", "Distinct signatures · all panels"),
        ("all", "unique_fraction", "Uniquely identified fraction · all panels"),
        ("sparse", "signatures", "Distinct signatures · sparse panels"),
        ("dense", "signatures", "Distinct signatures · dense panels"),
    )):
        for (width, _), color in zip(WIDTH_ARMS.items(), colors):
            rows = [row for row in curves if row["width"] == width and row["kind"] == kind]
            axis.plot(
                BUDGETS, [row[metric] for row in rows], marker=("o", "s", "^")[width - 1],
                color=color, linewidth=1.8, markersize=4, alpha=0.85, label=f"≤{width} terms",
            )
        axis.set_title(title, loc="left")
        axis.set_xlabel("Maximum queries")
        axis.set_xticks(BUDGETS)
        axis.grid(axis="y", alpha=0.22)
        axis.set_ylim(bottom=0)
    axes[0, 0].legend(loc="upper left", frameon=False)
    fig.savefig(path, dpi=160, metadata={"Software": "PrediLoom PL-01"})
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/pl01"))
    args = parser.parse_args()
    curves = summaries(
        json.loads((args.output / "primary.json").read_text()),
        json.loads((args.output / "panels.json").read_text()),
        args.output,
    )
    plot(curves, args.output / "query_budget.png")


if __name__ == "__main__":
    main()
