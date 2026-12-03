"""Reproduce sensitivity analysis for the scoped VisuReach annotation."""

import argparse
import json
from pathlib import Path

from .experiment import dump
from .model import Matrix, measure
from .search import design


def sensitivity(path):
    annotation = json.loads(path.read_text(encoding="utf-8"))
    names = tuple(annotation["predicates"])
    capabilities = annotation["capabilities"]
    scoped = [row for row in capabilities if None not in row["attributes"]]
    withheld = [row["id"] for row in capabilities if row not in scoped]
    scenarios = []
    for conditional, aggregate_d6 in ((0, False), (1, False), (1, True)):
        rows = []
        for capability in scoped:
            row = [conditional if bit == "C" else bit for bit in capability["attributes"]]
            if aggregate_d6 and capability["id"] == "D6":
                row[names.index("multiple_time_anchors")] = 1
            rows.append(row)
        matrix = Matrix(names, rows, ids=[row["id"] for row in scoped])
        # Exhaust the full base columns to enumerate the domain ceiling directly.
        by_row = {}
        for candidate, binary in zip(matrix.ids, matrix.rows):
            by_row.setdefault(binary, []).append(candidate)
        for width in (1, 2, 3):
            result = design(matrix, matrix.questions(width), 3)
            scenarios.append({
                "conditional_support": bool(conditional),
                "d6_catalog_aggregation": aggregate_d6,
                "width": width,
                "budget": 3,
                "group": [[names[j] for j in question.terms] for question in result.questions],
                **measure(matrix, result.parts),
                "complete_equivalence_classes": list(by_row.values()),
            })
    return {"withheld": withheld, "scenarios": scenarios}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/pl01"))
    parser.add_argument("--matrix", type=Path, default=Path("data/pl01/visureach_capabilities.json"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    dump(args.output, "domain_sensitivity.json", sensitivity(args.matrix))


if __name__ == "__main__":
    main()
