"""Budget forecasting and feedback policies for a known finite population."""


from prediloom.data import generate
from prediloom.model import bounds, indices, measure, path_costs
from .joint import ROOT, dump, guarded_design, read_lock


def forecast(matrix, pool, budgets, *, active=None):
    active = matrix.all if active is None else active
    n = active.bit_count()
    previous = n
    records = []
    best = guarded_design(matrix, pool, 0, active=active)[2]
    for budget in budgets:
        result = guarded_design(matrix, pool, budget, active=active)[2]
        if sum(p.bit_count() ** 2 for p in result.parts) < sum(p.bit_count() ** 2 for p in best.parts):
            best = result
        score = measure(matrix, best.parts)
        records.append((budget, best, score, previous - score["expected_remaining"]))
        previous = score["expected_remaining"]
    return records


def execute(matrix, width, cap, rounds, *, goal=None, marginal=0.0):
    leaves, paths, decisions = [], {}, []

    def visit(active, budget, available, transcript, used):
        n = active.bit_count()
        pool = tuple(matrix.questions(width, active))
        if not budget or not available or not pool or (goal is not None and n <= goal):
            leaves.append(active)
            paths.update({i: (transcript, used) for i in indices(active)})
            return
        slot = (budget + available - 1) // available
        options = forecast(matrix, pool, range(1, slot + 1), active=active)
        chosen = options[-1]
        if goal is not None:
            for row in options:
                if row[2]["expected_remaining"] <= goal:
                    chosen = row
                    break
            else:
                # Average marginal return over the proposed batch, measured before answers.
                if (n - chosen[2]["expected_remaining"]) / chosen[0] < marginal:
                    leaves.append(active)
                    paths.update({i: (transcript, used) for i in indices(active)})
                    return
        _, result, score, gain = chosen
        batch = result.questions
        if not batch:
            leaves.append(active)
            paths.update({i: (transcript, used) for i in indices(active)})
            return
        n_upper = bounds(matrix, pool, budget, active)["signature_upper_bound"]
        decisions.append({
            "size": n, "questions": len(batch), "remaining_budget": budget,
            "signature_upper_bound": n_upper, "expected_after_batch": score["expected_remaining"],
            "forecast_last_grid_gain": gain,
        })
        for part in result.parts:
            visit(part, budget - len(batch), available - 1, transcript + batch, used + 1)

    visit(matrix.all, cap, rounds, (), 0)
    return measure(matrix, leaves) | path_costs(matrix, paths) | {
        "goal_retention_fraction": (
            sum(p.bit_count() for p in leaves if p.bit_count() <= goal) / matrix.n if goal else None
        ), "decisions": decisions,
    }


def run(lock):
    config = lock["adaptive"]
    forecasts, policies = [], []
    for kind in ("sparse", "dense", "duplicates"):
        for seed in config["seeds"]:
            matrix = generate(kind, 24, 7, seed)
            for width in config["widths"]:
                pool = tuple(matrix.questions(width))
                previous_width = tuple(matrix.questions(width - 1)) if width > 1 else ()
                baseline = {k: score["expected_remaining"] for k, _, score, _ in forecast(
                    matrix, previous_width, config["budgets"]
                )} if previous_width else {}
                for budget, _, score, gain in forecast(matrix, pool, config["budgets"]):
                    forecasts.append({
                        "kind": kind, "seed": seed, "width": width, "budget": budget,
                        "signature_cap": bounds(matrix, pool, budget)["signature_upper_bound"],
                        "full_pool_signatures": bounds(matrix, pool, budget)["full_pool_signatures"],
                        "previous_grid_gain": gain,
                        "widening_gain": baseline[budget] - score["expected_remaining"] if baseline else None,
                        **score,
                    })
            cap = max(config["budgets"])
            for rounds in config["max_rounds"]:
                fixed = execute(matrix, 3, cap, rounds)
                policies.append({"kind": kind, "seed": seed, "round_cap": rounds, "goal":None, **fixed})
                for goal in config["quality_targets"]:
                    controlled = execute(matrix, 3, cap, rounds, goal=goal, marginal=config["min_marginal_gain"])
                    policies.append({"kind":kind, "seed":seed, "round_cap":rounds, "goal":goal, **controlled})
    return {"forecasts": forecasts, "policies": policies}


if __name__ == "__main__":
    dump(ROOT / "results/pl02", "budget.json", run(read_lock()))
