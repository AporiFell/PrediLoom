"""Binary matrices, answer partitions, and query cost accounting."""

import json
from dataclasses import dataclass
from itertools import combinations
from math import isfinite, log2
from pathlib import Path
from typing import Iterable


def indices(mask: int):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


@dataclass(frozen=True)
class Question:
    terms: tuple[int, ...]
    yes: int


class Matrix:
    def __init__(self, names, rows, ids=None, prior=None):
        self.names = tuple(names)
        self.rows = tuple(tuple(row) for row in rows)
        self.n = len(self.rows)
        self.m = len(self.names)
        self.ids = tuple(ids) if ids is not None else tuple(map(str, range(self.n)))
        if not self.n or not self.m or len(set(self.names)) != self.m:
            raise ValueError("expected rows and unique, nonempty predicate columns")
        if len(self.ids) != self.n or len(set(self.ids)) != self.n:
            raise ValueError("expected one unique ID per candidate")
        if any(len(row) != self.m or any(x not in (0, 1) for x in row) for row in self.rows):
            raise ValueError("expected a rectangular binary matrix")
        weights = tuple(prior) if prior is not None else (1,) * self.n
        if len(weights) != self.n or any(not isfinite(x) or x < 0 for x in weights):
            raise ValueError("expected a finite nonnegative weight per candidate")
        total = sum(weights)
        if not isfinite(total) or total <= 0:
            raise ValueError("expected finite positive total prior weight")
        self.prior = tuple(x / total for x in weights)
        self.all = (1 << self.n) - 1
        self.columns = tuple(
            sum(1 << i for i, row in enumerate(self.rows) if row[j])
            for j in range(self.m)
        )

    @classmethod
    def read(cls, path):
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    def question(self, terms: Iterable[int]):
        terms = tuple(sorted(set(terms)))
        if not 1 <= len(terms) <= 3 or terms[0] < 0 or terms[-1] >= self.m:
            raise ValueError("expected one to three valid predicate indices")
        yes = 0
        for j in terms:
            yes |= self.columns[j]
        return Question(terms, yes)

    def questions(self, width, active=None, *, collapse_patterns=True):
        if width not in (1, 2, 3):
            raise ValueError("expected width 1, 2 or 3")
        active = self.all if active is None else active
        patterns = set()
        for size in range(1, min(self.m, width) + 1):
            for terms in combinations(range(self.m), size):
                question = self.question(terms)
                pattern = question.yes & active
                if pattern in (0, active) or (collapse_patterns and pattern in patterns):
                    continue
                patterns.add(pattern)
                yield question


def refine(parts, question):
    split = []
    for part in parts:
        yes = part & question.yes
        no = part ^ yes
        if no:
            split.append(no)
        if yes:
            split.append(yes)
    return tuple(split)


def partition(active, questions):
    parts = (active,) if active else ()
    for question in questions:
        parts = refine(parts, question)
    return parts


def remaining(active, questions, answers):
    for question, answer in zip(questions, answers, strict=True):
        if answer == 1:
            active &= question.yes
        elif answer == 0:
            active &= ~question.yes
        else:
            raise ValueError("deterministic answers must be 0 or 1")
    return active


def measure(matrix, parts):
    sizes = [part.bit_count() for part in parts]
    n = sum(sizes)
    if not n:
        raise ValueError("expected a nonempty partition")
    weights = [sum(matrix.prior[i] for i in indices(part)) for part in parts]
    total = sum(weights)
    weights = [weight / total for weight in weights] if total else [size / n for size in sizes]
    collisions = sum(size * (size - 1) for size in sizes)
    determined = [
        sum((part & column) in (0, part) for column in matrix.columns)
        for part in parts
    ]
    return {
        "signatures": len(parts),
        "unique_fraction": sum(size == 1 for size in sizes) / n,
        "worst_remaining": max(sizes),
        "expected_remaining": sum(size * size for size in sizes) / n,
        "prior_expected_remaining": sum(weight * size for weight, size in zip(weights, sizes)),
        "entropy_bits": sum(-(size / n) * log2(size / n) for size in sizes),
        "prior_entropy_bits": sum(-weight * log2(weight) for weight in weights if weight),
        "pair_separation": 1 - collisions / (n * (n - 1)) if n > 1 else 1.0,
        "attribute_determined": sum(size * count for size, count in zip(sizes, determined)) / (n * matrix.m),
    }


def evaluate_path(matrix, target, questions, batches):
    seen = set()
    evals = 0
    uncached = 0
    yes_count = 0
    row = matrix.rows[target]
    for question in questions:
        for j in question.terms:
            uncached += 1
            evals += j not in seen
            seen.add(j)
            if row[j]:
                yes_count += 1
                break
    return {
        "questions": len(questions),
        "term_occurrences": sum(len(q.terms) for q in questions),
        "distinct_terms": len({j for q in questions for j in q.terms}),
        "base_evals": evals,
        "uncached_evals": uncached,
        "rounds": batches,
        "yes_answers": yes_count,
    }


def path_costs(matrix, paths):
    rows = [evaluate_path(matrix, i, *path) for i, path in sorted(paths.items())]
    result = {name: sum(row[name] for row in rows) / len(rows) for name in rows[0]}
    result["max_base_evals"] = max(row["base_evals"] for row in rows)
    result["max_questions"] = max(row["questions"] for row in rows)
    result["max_rounds"] = max(row["rounds"] for row in rows)
    total = sum(row["questions"] for row in rows)
    result["yes_rate"] = sum(row["yes_answers"] for row in rows) / total if total else None
    return result


def bounds(matrix, questions, budget, active=None):
    if budget < 0:
        raise ValueError("budget must be nonnegative")
    active = matrix.all if active is None else active
    base_parts = partition(active, (matrix.question([j]) for j in range(matrix.m)))
    full_parts = partition(active, questions)
    capacity = min(1 << budget, len(full_parts))
    return {
        "identical_base_classes": [[matrix.ids[i] for i in indices(p)] for p in base_parts],
        "full_pool_signatures": len(full_parts),
        "full_pool_unique_fraction": measure(matrix, full_parts)["unique_fraction"],
        "bit_capacity": 1 << budget,
        "signature_upper_bound": capacity,
    }
