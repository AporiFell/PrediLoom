"""Reuse the frozen PL-01 search and retain the greedy incumbent."""

import hashlib
import json
from pathlib import Path

from prediloom.data import DEVELOPMENT, HOLDOUT, generate
from prediloom.model import measure
from prediloom.search import design, objective_score


ROOT = Path(__file__).resolve().parents[1]


def read_lock():
    lock = json.loads((ROOT / "config/PL02_EVALUATION_LOCK.json").read_text())
    for filename, digest in lock["pl01_sha256"].items():
        if hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f"PL-01 frozen artifact differs: {filename}")
    return lock


def dump(out, name, data):
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def guarded_design(matrix, pool, budget, *, active=None, objective="pairs", eval_cap=None):
    pool = tuple(pool)
    options = dict(active=active, objective=objective, eval_cap=eval_cap)
    greedy = design(matrix, pool, budget, method="greedy", **options)
    beam = design(matrix, pool, budget, method="beam", **options)

    def key(result):
        return (
            objective_score(result.parts, objective, matrix.prior),
            -len(result.questions),
            -sum(len(q.terms) for q in result.questions),
        )

    return greedy, beam, max((greedy, beam), key=key)


def compare(matrix, width, budget, objective):
    pool = tuple(matrix.questions(width))
    results = guarded_design(matrix, pool, budget, objective=objective)
    records = {
        name: {"group": [q.terms for q in item.questions], **measure(matrix, item.parts)}
        for name, item in zip(("greedy", "legacy", "guarded"), results)
    }
    scores = [objective_score(item.parts, objective, matrix.prior) for item in results]
    if scores[0] > scores[1]:
        records["beam_width_sweep"] = {}
        for beam_width in (2, 4, 8, 16, 32):
            expanded = design(matrix, pool, budget, objective=objective, beam_width=beam_width)
            records["beam_width_sweep"][beam_width] = objective_score(
                expanded.parts, objective, matrix.prior,
            )
        # Reconstruct the best reported prefix per depth, using the same frozen search.
        records["prefix_comparison"] = [
            [
                [q.terms for q in design(matrix, pool, k, method=method, objective=objective).questions]
                for method in ("greedy", "beam")
            ]
            for k in range(1, budget + 1)
        ]
    return {"width": width, "budget": budget, "objective": objective, "scores": scores, **records}


def run(lock):
    config = lock["joint"]
    exact = json.loads((ROOT / "results/pl01/exact.json").read_text())
    matrices = {f"{kind}-{n}-{seed}": generate(kind, n, m, seed) for kind, n, m, seed in DEVELOPMENT}
    small = []
    for certificate in exact:
        for objective in config["objectives"]:
            panel = certificate["panel"]
            row = compare(matrices[panel], certificate["width"], certificate["budget"], objective)
            row["panel"] = panel
            row["exact"] = certificate["optima"][objective]
            row["pareto_point_count"] = len(certificate["pareto"])
            small.append(row)
    panels = []
    old_seeds = sorted({item["seed"] for item in json.loads((ROOT / "results/pl01/panels.json").read_text()).values()})
    for split, seeds in (("frozen", old_seeds), ("new", config["holdout_seeds"])):
        for kind, n, m in HOLDOUT:
            if split == "new" and n > 64:
                continue
            for seed in seeds:
                matrix = generate(kind, n, m, seed)
                for width in config["widths"]:
                    for objective in config["objectives"]:
                        panels.append({
                            "split": split, "panel": f"{kind}-{n}-{seed}",
                            **compare(matrix, width, config["budget"], objective),
                        })
    return {"small": small, "panels": panels}


if __name__ == "__main__":
    dump(ROOT / "results/pl02", "joint.json", run(read_lock()))
