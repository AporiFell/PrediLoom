"""Reproducible PL-01 experiment runner. Invoke with python -m prediloom.experiment."""

import argparse
import csv
import json
from pathlib import Path
from time import perf_counter_ns

from .data import DEVELOPMENT, HOLDOUT, HOLDOUT_SEEDS, generate
from .model import bounds, measure, partition, path_costs
from .search import OBJECTIVES, adaptive, design, exact
from .uncertainty import run_uncertainty

BUDGETS = (1, 2, 3, 4, 5, 6, 8, 10)
ARMS = (
    ("S0", "random", 1),
    ("S1", "greedy", 1),
    ("S2", "beam", 1),
    ("S3", "greedy", 3),
    ("S4", "beam", 3),
    ("B-beam", "beam", 2),
)


def matrix_stats(matrix):
    return dict(candidates=matrix.n, predicates=matrix.m, density=sum(
        column.bit_count() for column in matrix.columns
    ) / (matrix.n * matrix.m))


def record(matrix, budget, questions, parts, evaluated):
    paths = {i: (questions, int(bool(questions))) for i in range(matrix.n)}
    return {
        "budget": budget,
        "group": [q.terms for q in questions],
        **measure(matrix, parts),
        **path_costs(matrix, paths),
        "evaluated": evaluated,
    }


def run_primary(rows, metadata, get_timing):
    for kind, n, m in HOLDOUT:
        for seed in HOLDOUT_SEEDS:
            panel = f"{kind}-{n}-{seed}"
            matrix = generate(kind, n, m, seed)
            pools = {width: tuple(matrix.questions(width)) for width in (1, 2, 3)}
            metadata[panel] = {
                "kind": kind, "seed": seed, **matrix_stats(matrix),
                "bounds_by_width": {
                    width: bounds(matrix, pool, max(BUDGETS)) for width, pool in pools.items()
                },
            }
            for budget in BUDGETS:
                for arm, method, width in ARMS:
                    repetitions = range(5) if arm == "S0" else range(1)
                    for replicate in repetitions:
                        start = perf_counter_ns()
                        selection = design(
                            matrix, pools[width], budget, method=method,
                            seed=seed + 1009 * replicate,
                        )
                        get_timing(panel, "primary", arm, budget, replicate, start)
                        rows.append({
                            "panel": panel, "arm": arm, "width": width, "replicate": replicate,
                            **record(matrix, budget, selection.questions, selection.parts, selection.evaluated),
                            "signature_upper_bound": min(1 << budget, metadata[panel][
                                "bounds_by_width"][width]["full_pool_signatures"]),
                        })
            print(f"completed {panel}", flush=True)


def run_exact(get_timing):
    results = []
    for kind, n, m, seed in DEVELOPMENT:
        matrix = generate(kind, n, m, seed)
        panel = f"{kind}-{n}-{seed}"
        for width in (1, 2, 3):
            pool = tuple(matrix.questions(width))
            start = perf_counter_ns()
            certificates, evaluated = exact(matrix, pool, range(1, 6))
            get_timing(panel, "exact", f"width-{width}", 5, 0, start)
            for budget, (best, frontier) in certificates.items():
                evaluation = {
                    objective: record(matrix, budget, qs, partition(matrix.all, qs), None)
                    for objective, qs in best.items()
                }
                heuristic = design(matrix, pool, budget)
                results.append({
                    "panel": panel, "kind": kind, "seed": seed, **matrix_stats(matrix),
                    "width": width, "budget": budget, "pool_size": len(pool),
                    "total_subsets_enumerated_for_budgets_1_to_5": evaluated,
                    "bounds": bounds(matrix, pool, budget),
                    "optima": evaluation,
                    "pareto": [
                        {"objective_vector": vector, "questions": [q.terms for q in group]}
                        for vector, group in frontier.items()
                    ],
                    "beam": record(matrix, budget, heuristic.questions, heuristic.parts, heuristic.evaluated),
                })
    return results


def run_tradeoffs(get_timing):
    costs, rounds, other_objectives = [], [], []
    for kind in ("sparse", "balanced", "dense", "rules", "correlated"):
        for seed in HOLDOUT_SEEDS:
            n, m = (32, 8) if kind in ("rules", "correlated") else (64, 9)
            matrix = generate(kind, n, m, seed)
            panel = f"{kind}-{n}-{seed}"
            for budget, batch_size in ((5, 5), (5, 2), (5, 1), (10, 10), (10, 5), (10, 2), (10, 1)):
                start = perf_counter_ns()
                leaves, paths, evaluated = adaptive(
                    matrix, budget, batch_size, 3, method="greedy" if batch_size == 1 else "beam",
                )
                get_timing(panel, "adaptive", f"batch-{batch_size}", budget, 0, start)
                rounds.append({
                    "panel": panel, "kind": kind, "seed": seed, "budget": budget,
                    "batch_size": batch_size, "arm": "S5" if batch_size == 1 else f"batch-{batch_size}",
                    "round_cap": (budget + batch_size - 1) // batch_size,
                    **measure(matrix, leaves), **path_costs(matrix, paths), "evaluated": evaluated,
                })
            for width in (1, 2, 3):
                pool = tuple(matrix.questions(width, collapse_patterns=False))
                for cap in (3, 5, 8):
                    start = perf_counter_ns()
                    chosen = design(matrix, pool, 10, eval_cap=cap)
                    get_timing(panel, "equal_cost", f"width-{width}", cap, 0, start)
                    costs.append({
                        "panel": panel, "kind": kind, "seed": seed, "width": width, "eval_cap": cap,
                        **record(matrix, 10, chosen.questions, chosen.parts, chosen.evaluated),
                    })
            pool = tuple(matrix.questions(3))
            for objective in OBJECTIVES:
                start = perf_counter_ns()
                selected = design(matrix, pool, 5, objective=objective)
                get_timing(panel, "objectives", objective, 5, 0, start)
                other_objectives.append({
                    "panel": panel, "kind": kind, "seed": seed, "width": 3, "objective": objective,
                    **record(matrix, 5, selected.questions, selected.parts, selected.evaluated),
                })
    return costs, rounds, other_objectives


def dump(output, name, data):
    (output / name).write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/pl01"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    timing = []

    def get_timing(panel, experiment, arm, budget, replicate, start):
        timing.append((panel, experiment, arm, budget, replicate, perf_counter_ns() - start))

    primary = []
    metadata = {}
    exact_rows = run_exact(get_timing)
    dump(args.output, "exact.json", exact_rows)
    run_primary(primary, metadata, get_timing)
    dump(args.output, "panels.json", metadata)
    dump(args.output, "primary.json", primary)
    costs, rounds, objectives = run_tradeoffs(get_timing)
    dump(args.output, "equal_cost.json", costs)
    dump(args.output, "adaptive.json", rounds)
    dump(args.output, "objectives.json", objectives)
    dump(args.output, "uncertainty.json", run_uncertainty())
    with (args.output / "timings.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("panel", "experiment", "arm", "budget_or_cost_cap", "replicate", "optimization_ns"))
        writer.writerows(timing)


if __name__ == "__main__":
    main()
