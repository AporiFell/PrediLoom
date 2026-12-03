"""Finite partition objectives, exact enumeration, beam search and batching."""

from dataclasses import dataclass
from itertools import combinations
from math import fsum, log2
from random import Random

from .model import evaluate_path, indices, partition, refine


OBJECTIVES = ("pairs", "entropy", "unique", "worst", "signatures")


def partition_scores(parts):
    sizes = [part.bit_count() for part in parts]
    return {
        "pairs": -sum(size * size for size in sizes),
        "entropy": -fsum(size * log2(size) for size in sizes),
        "unique": sizes.count(1),
        "worst": -max(sizes),
        "signatures": len(parts),
    }


def objective_score(parts, objective, prior):
    if objective == "prior_entropy":
        masses = [sum(prior[i] for i in indices(part)) for part in parts]
        return -fsum(mass * log2(mass) for mass in masses if mass)
    sizes = [part.bit_count() for part in parts]
    if objective == "pairs":
        return -sum(size * size for size in sizes)
    if objective == "entropy":
        return -fsum(size * log2(size) for size in sizes)
    if objective == "unique":
        return sizes.count(1)
    if objective == "worst":
        return -max(sizes)
    if objective == "signatures":
        return len(parts)
    raise ValueError(f"unknown objective: {objective}")


@dataclass(frozen=True)
class Design:
    questions: tuple
    parts: tuple
    evaluated: int


def design(matrix, pool, budget, *, active=None, method="beam", objective="pairs",
           beam_width=4, seed=0, eval_cap=None):
    """Optimize a fixed batch before observing its answers."""
    active = matrix.all if active is None else active
    if not active or budget < 0 or beam_width < 1:
        raise ValueError("expected candidates, a nonnegative budget and a positive beam width")
    pool = tuple(pool)
    if method == "random":
        if eval_cap is not None:
            raise ValueError("a hard evaluation cap is supported by greedy and beam search")
        questions = tuple(Random(seed).sample(pool, min(budget, len(pool))))
        return Design(questions, partition(active, questions), 0)
    if method not in ("greedy", "beam"):
        raise ValueError(f"unknown search method: {method}")
    if method == "greedy":
        beam_width = 1
    initial = ((), (active,))
    beam = [initial]
    best = initial
    best_key = (objective_score(initial[1], objective, matrix.prior), 0, 0)
    evaluated = 0
    for _ in range(min(budget, len(pool))):
        next_states = []
        seen = set()
        for group, parts in beam:
            for i, question in enumerate(pool):
                if i in group:
                    continue
                # For uncapped designs, question order does not affect the partition.
                extended = (*group, i) if eval_cap is not None else tuple(sorted((*group, i)))
                if extended in seen:
                    continue
                seen.add(extended)
                split = refine(parts, question)
                evaluated += 1
                if len(split) == len(parts):
                    continue
                questions = tuple(pool[j] for j in extended)
                if eval_cap is not None and any(
                    evaluate_path(matrix, target, questions, 1)["base_evals"] > eval_cap
                    for target in indices(active)
                ):
                    continue
                score = objective_score(split, objective, matrix.prior)
                terms = sum(len(q.terms) for q in questions)
                key = (score, -len(extended), -terms)
                next_states.append((key, extended, split))
                if key > best_key:
                    best_key = key
                    best = (extended, split)
        if not next_states:
            break
        next_states.sort(key=lambda state: state[0], reverse=True)
        beam = [(group, parts) for _, group, parts in next_states[:beam_width]]
    return Design(tuple(pool[i] for i in best[0]), best[1], evaluated)


def dominates(left, right):
    return all(a >= b for a, b in zip(left, right)) and left != right


def exact(matrix, pool, budgets):
    """Exhaustively certify each objective and joint Pareto vectors for small panels."""
    pool = tuple(pool)
    budgets = sorted(set(budgets))
    if not budgets or budgets[0] < 0:
        raise ValueError("expected nonnegative budgets")
    # One representative per outcome vector, including number of questions and terms.
    by_size = []
    evaluated = 0
    for size in range(min(max(budgets), len(pool)) + 1):
        points = {}
        for questions in combinations(pool, size):
            parts = partition(matrix.all, questions)
            scores = partition_scores(parts)
            vector = (*scores.values(), -size, -sum(len(q.terms) for q in questions))
            points.setdefault(vector, questions)
            evaluated += 1
        by_size.append(points)
    result = {}
    for budget in budgets:
        points = {key: questions for layer in by_size[:budget + 1] for key, questions in layer.items()}
        frontier = {
            key: questions for key, questions in points.items()
            if not any(dominates(other, key) for other in points)
        }
        optimum = {
            name: points[max(points, key=lambda vector: (vector[i], vector[-2], vector[-1]))]
            for i, name in enumerate(OBJECTIVES)
        }
        result[budget] = (optimum, frontier)
    return result, evaluated


def adaptive(matrix, budget, batch_size, width, *, method="beam"):
    """Build one policy tree; all targets in a node see the same next batch."""
    if budget < 0 or batch_size < 1:
        raise ValueError("expected nonnegative budget and a positive batch size")
    leaves = []
    paths = {}
    evaluated = 0

    def visit(active, left, transcript, rounds):
        nonlocal evaluated
        slot = min(left, batch_size)
        pool = matrix.questions(width, active) if slot else ()
        result = design(matrix, pool, slot, active=active, method=method)
        evaluated += result.evaluated
        if not result.questions:
            leaves.append(active)
            for target in indices(active):
                paths[target] = (transcript, rounds)
            return
        for part in result.parts:
            visit(part, left - slot, transcript + result.questions, rounds + 1)

    visit(matrix.all, budget, (), 0)
    return tuple(leaves), paths, evaluated
