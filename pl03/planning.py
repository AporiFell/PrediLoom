"""Finite identification (B) and declared-set coverage planning (C)."""

from itertools import combinations

from prediloom.model import Matrix, indices, remaining
from prediloom.search import design
from pl02.joint import guarded_design
from pl02.domain import filter_capabilities


SPANS = ("em", "ml", "el")
SIGNATURES = {
    "all_equal": (0, 0, 0), "transient": (1, 1, 0), "lasting": (1, 0, 1),
    "late_onset": (0, 1, 1), "all_distinct": (1, 1, 1),
}


def predicted_gain(group, goals):
    return len(set(goals).intersection(goal for action in group for goal in action.provides))


def work(group, weights, paid=()):
    operations = set().union(*(action.operations for action in group)).difference(paid)
    return sum(weights[name.split(":")[0]] for name in operations)


def select(actions, goals, budget, weights, *, method, paid=()):
    if method == "independent":
        return tuple(action for action in actions if action.provides.intersection(goals))[:budget]
    if method == "greedy":
        pending = list(actions)
        group = []
        while pending and len(group) < budget:
            index = max(range(len(pending)), key=lambda i: (
                predicted_gain((*group, pending[i]), goals),
                -work((*group, pending[i]), weights, paid),
                -i,
            ))
            if predicted_gain((*group, pending[index]), goals) == predicted_gain(group, goals):
                break
            group.append(pending.pop(index))
        return tuple(group)
    if method != "joint":
        raise ValueError(method)
    return min(
        (group for size in range(budget + 1) for group in combinations(actions, size)),
        key=lambda group: (-predicted_gain(group, goals), work(group, weights, paid), len(group)),
    )


def coverage_plan(actions, goals, budget, weights, strategy, read):
    goals = frozenset(goals)
    observations = []
    if strategy != "adaptive":
        plan = select(actions, goals, budget, weights, method=strategy)
        observations = [read(action) for action in plan]
        return observations, int(bool(observations))
    pending = list(actions)
    unresolved = set(goals)
    paid = set()
    while pending and unresolved and len(observations) < budget:
        planned = select(pending, unresolved, 1, weights, method="joint", paid=paid)
        if not planned:
            break
        action, = planned
        row = read(action)
        observations.append(row)
        pending.remove(action)
        unresolved.difference_update(k for k, v in row["status"].items() if v is True)
        paid.update(action.operations)
    return observations, len(observations)


def identify(budget, width, method, read):
    matrix = Matrix(SPANS, SIGNATURES.values(), ids=SIGNATURES)
    live = matrix.all
    questions, observations = [], []
    rounds = 0
    if method != "adaptive":
        pool = tuple(matrix.questions(width))
        policy = (design(matrix, pool, budget, method="greedy") if method == "greedy"
                  else guarded_design(matrix, pool, budget)[2])
        batch = policy.questions
    else:
        batch = ()
    for step in range(budget):
        if method == "adaptive":
            batch = design(matrix, matrix.questions(width, live), 1, active=live, method="greedy").questions
            if not batch:
                break
            question = batch[0]
        elif step < len(batch):
            question = batch[step]
        else:
            break
        answer = 0
        for index in question.terms:
            outcome = read(SPANS[index])
            observations.append({"span": SPANS[index], "value": outcome})
            if outcome == 1:
                answer = 1
                break
            if outcome is None:
                answer = None
        questions.append({"terms": [SPANS[i] for i in question.terms], "answer": answer})
        if answer is not None:
            live = remaining(live, (question,), (answer,))
        rounds += 1
        if not live or (method == "adaptive" and live.bit_count() < 2):
            break
    return {"questions": questions, "measurements": observations,
            "rounds": rounds if method == "adaptive" else int(bool(questions)),
            "remaining": [matrix.ids[i] for i in indices(live)]}


def direct_filter(catalog):
    names = catalog["predicates"]
    families = catalog["rows"]
    requests = (
        (("coherent_lk_sift_group_relation",), ()),
        (("coherent_lk_sift_group_relation", "validated_reference_compensated_group_relation"), ()),
        (("witnessed_discrete_evolution",), ()),
        (("exact_native_original_attachment", "witnessed_discrete_evolution"), ()),
    )
    return [
        {"required": required, "excluded": excluded, **filter_capabilities(
            families, tuple(map(names.index, required)), tuple(map(names.index, excluded)),
        )}
        for required, excluded in requests
    ]


def coverage(observations, goals):
    requested = set(goals)
    achieved = set()
    evidences, roots, sources = set(), set(), set()
    for record in observations:
        achieved.update(goal for goal, answer in record["status"].items() if answer is True)
        for item in record["evidence"]:
            if item["goal"] not in requested:
                continue
            for root in item.get("roots", [item.get("root")]):
                roots.add(root)
                source, timebase, left, right, _ = root.rsplit(":", 4)
                sources.add((source, timebase, int(left), int(right)))
            evidences.add((item["goal"], tuple(item["pts"])))
    return {
        "achieved": sorted(achieved & requested), "missing": sorted(requested - achieved),
        "scoped_evidence_cells": len(evidences), "unique_algorithm_roots": len(roots),
        "unique_source_pairs": len(sources),
        "unknown_outputs": sum(value is None for row in observations for value in row["status"].values()),
    }
