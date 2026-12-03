"""Planning and inference over explicitly enumerated binary completions."""

from collections import Counter
from itertools import combinations
from random import Random

from prediloom.data import generate, rules_hold
from prediloom.uncertainty import worlds
from .joint import ROOT, dump, read_lock


def signature(world, group):
    return tuple(int(any(world[j] for j in q)) for q in group)


def feasible(rows, rule=None):
    return tuple(tuple(worlds(row, rule)) for row in rows)


def posterior_worlds(completions, group, answers):
    return tuple(tuple(
        world for world in alternatives
        if all(a is None or a == b for a, b in zip(answers, signature(world, group), strict=True))
    ) for alternatives in completions)


def plan(completions, width, budget, *, greedy):
    active = [alternatives for alternatives in completions if alternatives]
    if not active:
        return ()
    m = len(active[0][0])
    pool = tuple(q for n in range(1, width + 1) for q in combinations(range(m), n))
    # A uniform candidate prior and a separate uniform distribution on its feasible completions.
    catalog = sorted({world for alternatives in active for world in alternatives})
    weights = Counter()
    support = Counter()
    for i, alternatives in enumerate(active):
        for world in alternatives:
            weights[world] += 1 / (len(active) * len(alternatives))
            support[world] |= 1 << i
    answers = {q: tuple(signature(world, (q,))[0] for world in catalog) for q in pool}

    def risk(group):
        masses = Counter()
        candidates = Counter()
        for i, world in enumerate(catalog):
            transcript = tuple(answers[q][i] for q in group)
            masses[transcript] += weights[world]
            candidates[transcript] |= support[world]
        return sum(masses[t] * candidates[t].bit_count() for t in masses)

    if greedy:
        group = ()
        for _ in range(budget):
            next_group = min(((*group, q) for q in pool if q not in group), key=risk)
            if risk(next_group) >= risk(group) - 1e-12:
                break
            group = next_group
        return group
    return min(
        (group for n in range(budget + 1) for group in combinations(pool, n)),
        key=lambda group: (round(risk(group), 12), len(group), sum(map(len, group))),
    )


def evaluate(completions, group, cases):
    m = len(cases[0][1])
    totals = Counter()
    for target, actual, unknown in cases:
        answers = tuple(None if drop else answer for drop, answer in zip(unknown, signature(actual, group)))
        compatible = posterior_worlds(completions, group, answers)
        remaining = [rows for rows in compatible if rows]
        possibilities = {world for rows in remaining for world in rows}
        before = {world for rows in completions for world in rows}
        before_fixed = sum(len({w[j] for w in before}) == 1 for j in range(m))
        after_fixed = sum(len({w[j] for w in possibilities}) == 1 for j in range(m))
        totals.update({
            "remaining": len(remaining),
            "remaining_candidate_worlds": sum(map(len, remaining)),
            "fixed_target_attributes": after_fixed,
            "new_fixed_target_attributes": after_fixed - before_fixed if remaining else 0,
            "target_retained": bool(compatible[target]),
            "true_world_retained": actual in compatible[target],
            "empty": not remaining,
            "singleton_candidate": len(remaining) == 1,
            "wrong_singleton": len(remaining) == 1 and not compatible[target],
            "unknown_answers": answers.count(None),
        })
    return {key: value / len(cases) for key, value in sorted(totals.items())}


def run(lock):
    config = lock["constraints"]
    output = []
    for seed in config["seeds"]:
        truth = generate("rules", 12, 5, seed).rows
        rng = Random(seed + 41)
        masks = [tuple(rng.random() for _ in row) for row in truth]
        mismatches = tuple(rng.random() < config["rule_mismatch_probability"] for _ in truth)
        for missing in config["missing"]:
            partial = tuple(tuple(None if r < missing else bit for bit, r in zip(row, mask))
                            for row, mask in zip(truth, masks))
            b = config["budget"]
            for condition in ("valid", "rule_mismatch", "answer_missing"):
                # Hide both implication columns for every candidate in the mismatch
                # stress arm, so stale public cells cannot explain a truth exclusion.
                public = tuple((None, None, *row[2:]) for row in partial) if condition == "rule_mismatch" else partial
                bare, ruled = feasible(public), feasible(public, rules_hold)
                single = plan(ruled, 1, b, greedy=True)
                greedy = plan(ruled, 3, b, greedy=True)
                joint = plan(ruled, 3, b, greedy=False)
                arms = {
                    "unguided_single": (bare, plan(bare, 1, b, greedy=True)),
                    "same_single_without_rules": (bare, single),
                    "single_rules": (ruled, single),
                    "compound_rules": (ruled, greedy),
                    "joint_rules": (ruled, joint),
                    "same_joint_without_rules": (bare, joint),
                }
                cases = []
                for i, row in enumerate(truth):
                    if condition == "rule_mismatch" and mismatches[i]:
                        # Make an implication violation in a deployment observation, after planning.
                        row = (1, 0, *row[2:])
                    unknown = tuple(condition == "answer_missing" and r < 0.25 for r in masks[i][:b])
                    cases.append((i, row, unknown))
                for arm, (possible, questions) in arms.items():
                    output.append({
                        "seed": seed, "missing": missing, "condition": condition, "arm": arm,
                        "trials": len(cases), "rule_violation_targets": sum(mismatches) if condition == "rule_mismatch" else 0,
                        "group": questions, "initial_candidate_worlds": sum(map(len, possible)),
                        **evaluate(possible, questions, cases),
                    })
    return output


if __name__ == "__main__":
    dump(ROOT / "results/pl02", "constraints.json", run(read_lock()))
