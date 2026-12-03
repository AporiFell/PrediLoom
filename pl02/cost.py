"""Execute finite binary queries with instrumented acquisition and cache scopes."""

from collections import Counter
from itertools import combinations
from random import Random

from prediloom.data import generate
from .joint import ROOT, dump, read_lock


class Meter:
    """One target and source revision. Failed measurements are cached within that scope."""

    def __init__(self, row, roots, failed, model, prices, *, cache="session", short=True):
        self.row = row
        self.roots = roots
        self.failed = frozenset(failed)
        self.model = model
        self.prices = prices
        self.cache = cache
        self.short = short
        self.attributes = {}
        self.evidence = {}
        self.count = Counter()

    def batch(self, group):
        self.count["round"] += 1
        if self.cache == "batch":
            self.attributes.clear()
            self.evidence.clear()
        return tuple(self.ask(terms) for terms in group)

    def ask(self, terms):
        self.count["call"] += 1
        if self.model == "external":
            return int(any(self.row[j] for j in terms))
        if self.cache == "none":
            self.attributes.clear()
            self.evidence.clear()
        values = []
        for j in terms:
            values.append(self.read(j))
            if self.short and values[-1] == 1:
                return 1
        return 1 if 1 in values else None if None in values else 0

    def read(self, j):
        if j in self.attributes:
            self.count["attribute_hit"] += 1
            return self.attributes[j]
        root = self.roots[j]
        if self.model == "independent":
            self.count["independent_predicate"] += 1
            value = None if root in self.failed else self.row[j]
            self.count["failed_attempts"] += value is None
        else:
            if root not in self.evidence:
                self.count["shared_root"] += 1
                if root in self.failed:
                    self.evidence[root] = None
                    self.count["failed_attempts"] += 1
                else:
                    self.evidence[root] = {i: x for i, x in enumerate(self.row) if self.roots[i] == root}
            else:
                self.count["root_hit"] += 1
            evidence = self.evidence[root]
            value = None
            if evidence is not None:
                self.count["derive"] += 1
                value = evidence[j]
        self.attributes[j] = value
        return value

    def units(self):
        return sum(self.count[key] * weight for key, weight in self.prices.items())

    def compute(self):
        return sum(self.count[key] * self.prices[key] for key in (
            "independent_predicate", "shared_root", "derive",
        ))


def compatible_mask(matrix, group, observations):
    result = matrix.all
    for terms, value in zip(group, observations, strict=True):
        if value is not None:
            yes = matrix.question(terms).yes
            result &= yes if value else ~yes
    return result


def evaluate(matrix, batches, roots, failed, model, prices, *, cache="session", short=True):
    group = tuple(terms for batch in batches for terms in batch)
    masks = tuple(matrix.question(terms).yes for terms in group)
    counters = Counter()
    residual, total, compute = [], [], []
    unique = 0
    for i, row in enumerate(matrix.rows):
        meter = Meter(row, roots, failed[i], model, prices, cache=cache, short=short)
        observed = tuple(answer for batch in batches for answer in meter.batch(batch))
        counters.update(meter.count)
        counters["unknown_answers"] += observed.count(None)
        compatible = matrix.all
        for yes, value in zip(masks, observed, strict=True):
            if value is not None:
                compatible &= yes if value else ~yes
        assert compatible & (1 << i)
        residual.append(compatible.bit_count())
        unique += compatible.bit_count() == 1
        total.append(meter.units())
        compute.append(meter.compute())
    return {
        "group": group, "rounds": len(batches), "questions": len(group),
        "expected_remaining": sum(residual) / matrix.n, "worst_remaining": max(residual),
        "unique_fraction": unique / matrix.n, "total_mean": sum(total) / matrix.n,
        "total_max": max(total), "compute_mean": sum(compute) / matrix.n,
        "compute_max": max(compute),
        "counts": {key: value / matrix.n for key, value in sorted(counters.items())},
    }


def nondominated(rows):
    keys = ("expected_remaining", "total_mean", "compute_max", "rounds", "questions")
    points = {}
    for row in rows:
        point = tuple(row[key] for key in keys)
        points.setdefault(point, row)
    return [
        row for point, row in sorted(points.items())
        if not any(other != point and all(a <= b for a, b in zip(other, point)) for other in points)
    ]


def run(lock):
    config = lock["cost"]
    results = []
    for case in config["cases"]:
        for seed in config["seeds"]:
            matrix = generate(case.split("-")[0], config["candidates"], config["predicates"], seed)
            roots = (0, 1, 2, 3, 4) if case.endswith("separate") else (0, 0, 0, 1, 1)
            rng = Random(seed + 211)
            failed = [tuple(root for root in set(roots) if rng.random() < 0.30)
                      if case.endswith("failure") else () for _ in matrix.rows]
            # Keep all expressions: equal answer patterns may have different costs/failure modes.
            pool = tuple(combo for size in (1, 2, 3) for combo in combinations(range(matrix.m), size))
            all_groups = [group for k in range(config["max_questions"] + 1) for group in combinations(pool, k)]
            for model in ("external", "independent", "shared"):
                evaluate_batch = lambda batches, **kwargs: evaluate(
                    matrix, batches, roots, failed, model, config["costs"], **kwargs
                )
                candidates = [evaluate_batch((group,) if group else ()) for group in all_groups]
                for width in (1, 2, 3):
                    choices = [row for row in candidates if all(len(q) <= width for q in row["group"])]
                    objective = lambda row: (row["expected_remaining"], row["total_mean"], row["questions"])
                    best = min(choices, key=objective)
                    group = best["group"]
                    batches = tuple((question,) for question in group)
                    results.append({
                        "case": case, "seed": seed, "width": width, "model": model,
                        "root_by_predicate": roots, "failed_roots_by_target": failed,
                        "enumerated": len(choices), "best_at_equal_question_cap": best,
                        "best_at_compute_cap": {cap: min(
                            (r for r in choices if r["compute_max"] <= cap), key=objective
                        ) for cap in config["caps"]},
                        "best_at_total_cap": {cap: min(
                            (r for r in choices if r["total_max"] <= cap), key=objective
                        ) for cap in config["caps"]},
                        "pareto": nondominated(choices),
                        "ablation": {
                            "no_short_circuit": evaluate_batch((group,) if group else (), short=False),
                            "no_cross_question_cache": evaluate_batch((group,) if group else (), cache="none"),
                            "same_queries_split_rounds_with_cache": evaluate_batch(batches),
                            "same_queries_split_rounds_reset_cache": evaluate_batch(batches, cache="batch"),
                        },
                    })
    return results


if __name__ == "__main__":
    dump(ROOT / "results/pl02", "cost.json", run(read_lock()))
