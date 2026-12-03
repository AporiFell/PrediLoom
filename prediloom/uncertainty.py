"""Separate finite-world, prior, reliability, and success-rate experiments."""

from itertools import product
from math import prod
from random import Random

from .data import generate, rules_hold
from .model import measure, partition, remaining
from .search import design


def matches(world, questions, answers):
    return all(
        answer is None or answer == any(world[j] for j in question.terms)
        for question, answer in zip(questions, answers, strict=True)
    )


def worlds(row, rule=None):
    for world in product(*((0, 1) if x is None else (x,) for x in row)):
        if rule is None or rule(world):
            yield world


def compatible(rows, questions, answers, rule=None):
    return tuple(
        i for i, row in enumerate(rows)
        if any(matches(world, questions, answers) for world in worlds(row, rule))
    )


def posterior(matrix, questions, answers, *, common_flip, false_yes, false_no):
    def conditional(target, shared):
        factors = []
        for question, answer in zip(questions, answers, strict=True):
            if answer is None:
                continue
            bit = ((question.yes >> target) & 1) ^ shared
            flip = false_no if bit else false_yes
            factors.append(1 - flip if bit == answer else flip)
        return prod(factors)

    masses = [
        weight * ((1 - common_flip) * conditional(i, 0) + common_flip * conditional(i, 1))
        for i, weight in enumerate(matrix.prior)
    ]
    total = sum(masses)
    return tuple(weight / total for weight in masses) if total else None


def credible_set(weights, mass=0.95):
    if weights is None:
        return ()
    ranked = sorted(range(len(weights)), key=lambda i: (-weights[i], i))
    chosen = []
    total = 0
    for candidate in ranked:
        chosen.append(candidate)
        total += weights[candidate]
        if total >= mass:
            break
    return tuple(chosen)


def run_uncertainty():
    results = {}
    rule_matrix = generate("rules", 16, 6, 7673)
    development = generate("rules", 16, 6, 3911)
    planned = design(development, development.questions(3), 4).questions
    missing_questions = tuple(rule_matrix.question(q.terms) for q in planned)
    rng = Random(21493)
    missing_sweep = []
    for rate in (0.0, 0.25, 0.5, 0.75):
        totals = [0, 0, 0, 0]
        trials = 40 * rule_matrix.n
        for _ in range(40):
            masked = [
                tuple(None if rng.random() < rate else bit for bit in row)
                for row in rule_matrix.rows
            ]
            for i in range(rule_matrix.n):
                answers = [(q.yes >> i) & 1 for q in missing_questions]
                bare = compatible(masked, missing_questions, answers)
                constrained = compatible(masked, missing_questions, answers, rules_hold)
                totals[0] += len(bare)
                totals[1] += len(constrained)
                totals[2] += len(constrained) < len(bare)
                totals[3] += i not in constrained
        missing_sweep.append(dict(zip(
            ("mean_remaining_without_rules", "mean_remaining_with_rules", "fraction_pruned_by_rules",
             "truth_exclusion_rate"), (value / trials for value in totals)
        )) | {"missing_probability": rate, "trials": trials})
    results["missing_attributes"] = missing_sweep

    matrix = generate("balanced", 32, 9, 27181)
    pool = tuple(matrix.questions(3))
    prior_rows = []
    for objective in ("entropy", "prior_entropy"):
        selection = design(matrix, pool, 5, objective=objective)
        prior_rows.append({
            "objective": objective,
            "questions": [q.terms for q in selection.questions],
            **measure(matrix, selection.parts),
        })
    results["prior_design"] = prior_rows

    questions = design(matrix, pool, 5, objective="prior_entropy").questions
    reliability = []
    rng = Random(48191)
    for shared_rate, false_yes, false_no, missing_rate in (
        (0.0, 0.0, 0.0, 0.0),
        (0.0, 0.03, 0.10, 0.0),
        (0.12, 0.03, 0.10, 0.0),
        (0.12, 0.03, 0.10, 0.20),
    ):
        counts = [0] * 7
        num_trials = 3000
        for target in rng.choices(range(matrix.n), weights=matrix.prior, k=num_trials):
            shared = rng.random() < shared_rate
            answers = []
            for q in questions:
                bit = ((q.yes >> target) & 1) ^ shared
                flip = false_no if bit else false_yes
                answers.append(None if rng.random() < missing_rate else bit ^ (rng.random() < flip))
            observed = [(q, answer) for q, answer in zip(questions, answers) if answer is not None]
            strict = remaining(matrix.all, (q for q, _ in observed), (a for _, a in observed))
            calibrated = posterior(
                matrix, questions, answers, common_flip=shared_rate, false_yes=false_yes, false_no=false_no,
            )
            independent = posterior(
                matrix, questions, answers, common_flip=0, false_yes=false_yes, false_no=false_no,
            )
            credible = credible_set(calibrated)
            counts[0] += not strict
            counts[1] += not (strict >> target) & 1
            counts[2] += bool(credible) and credible[0] == target
            counts[3] += target in credible
            counts[4] += len(credible)
            counts[5] += target in credible_set(independent)
            counts[6] += len(credible) == 1
        reliability.append(dict(zip(
            ("strict_contradiction_rate", "strict_truth_exclusion_rate", "map_accuracy",
             "credible_coverage", "mean_credible_size", "misspecified_coverage", "credible_singleton_rate"),
            (value / num_trials for value in counts),
        )) | {
            "shared_flip": shared_rate, "false_yes": false_yes, "false_no": false_no,
            "missing_answer": missing_rate, "trials": num_trials,
        })
    results["answer_reliability"] = reliability

    # Separate capability filtering with known success rates under one fixed context.
    supported = (False, True, True, True, True, True, True, True)
    success = (0, 1e-9, 1e-7, 1e-5, 0.01, 0.1, 0.6, 0.9)
    thresholds = []
    for threshold in (0, 1e-8, 1e-7, 1e-6, 0.02, 0.2):
        keep = [flag and rate >= threshold for flag, rate in zip(supported, success)]
        thresholds.append({
            "threshold": threshold,
            "retained": sum(keep),
            "supported_target_exclusion_uniform": sum(
                flag and not retained for flag, retained in zip(supported, keep)
            ) / sum(supported),
            "success_weighted_exclusion": sum(
                rate for rate, retained in zip(success, keep) if not retained
            ) / sum(success),
        })
    results["success_thresholds"] = thresholds
    results["success_model"] = {"support": supported, "context_success": success}
    results["seeds"] = {"rule_design": 3911, "rule_matrix": 7673, "mask": 21493, "prior_matrix": 27181, "answers": 48191}
    results["questions"] = {
        "missing": [q.terms for q in missing_questions],
        "reliability": [q.terms for q in questions],
    }
    return results
