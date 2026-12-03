"""Synthetic panels with explicit distribution and seed metadata."""

from random import Random

from .model import Matrix


def rules_hold(row):
    a, b, c, d, e = row[:5]
    return (not a or b) and not (c and d) and (c or e) and not (a and d and e)


def generate(kind, n, m, seed):
    generator = Random(seed)

    def iid(rate):
        return tuple(int(generator.random() < rate) for _ in range(m))

    rows = []
    if kind == "duplicates":
        source = [iid(0.5) for _ in range(max(1, n // 3))]
        rows = [source[i % len(source)] for i in range(n)]
        generator.shuffle(rows)
    elif kind == "similar":
        prototype = iid(0.5)
        for _ in range(n):
            changed = set(generator.sample(range(m), min(m, generator.choice((0, 1, 1, 2)))))
            rows.append(tuple(bit ^ (j in changed) for j, bit in enumerate(prototype)))
    elif kind == "correlated":
        for _ in range(n):
            latent = (generator.randrange(2), generator.randrange(2))
            rows.append(tuple(int(latent[j % 2] ^ (generator.random() < 0.08)) for j in range(m)))
    elif kind == "rules":
        if m < 5:
            raise ValueError("rules panel requires at least five predicates")
        while len(rows) < n:
            candidate = iid(0.5)
            if rules_hold(candidate):
                rows.append(candidate)
    else:
        rates = {"sparse": 0.16, "balanced": 0.5, "dense": 0.84}
        if kind not in rates:
            raise ValueError(f"unknown panel: {kind}")
        rows = [iid(rates[kind]) for _ in range(n)]
    weights = [1 / (i + 1) ** 1.45 for i in range(n)] if kind == "balanced" else None
    if weights:
        generator.shuffle(weights)
    return Matrix([f"P{j}" for j in range(m)], rows, prior=weights)


DEVELOPMENT = (
    ("sparse", 8, 4, 111),
    ("balanced", 8, 4, 113),
    ("dense", 8, 4, 117),
    ("sparse", 8, 5, 2),  # OR witness, selected on development data.
    ("sparse", 8, 5, 114),  # Singleton joint-search witness.
)

# Held-out seeds are disjoint from exact/development panels.
HOLDOUT = (
    ("sparse", 16, 6), ("sparse", 64, 9), ("sparse", 256, 12),
    ("balanced", 16, 6), ("balanced", 64, 9), ("balanced", 256, 12),
    ("dense", 16, 6), ("dense", 64, 9), ("dense", 256, 12),
    ("correlated", 32, 8), ("rules", 32, 8),
    ("duplicates", 128, 10), ("similar", 128, 10),
)

HOLDOUT_SEEDS = (27103, 48311, 67967)
