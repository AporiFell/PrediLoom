"""Minimal runnable example of finite-object reverse identification with PrediLoom.

Run from repository root:
    python examples/minimal_identification.py
"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pl02 import Meter, feasible, guarded_design, plan, posterior_worlds
from prediloom import (
    Matrix,
    adaptive,
    bounds,
    compatible,
    design,
    evaluate_path,
    indices,
    measure,
    remaining,
    worlds,
)


def main():
    # 1. Candidate attribute matrix (finite closed set of 6 objects, 4 binary attributes).
    matrix = Matrix(
        names=("P0", "P1", "P2", "P3"),
        rows=(
            (0, 0, 0, 0),
            (1, 0, 0, 0),
            (0, 1, 0, 0),
            (0, 0, 1, 0),
            (0, 0, 0, 1),
            (1, 1, 0, 0),
        ),
        ids=("ItemA", "ItemB", "ItemC", "ItemD", "ItemE", "ItemF"),
    )

    # 2. Single-predicate (width=1) vs compound positive-OR (width=3) pools.
    single_pool = tuple(matrix.questions(1))
    compound_pool = tuple(matrix.questions(3))

    # 3. Greedy vs joint beam vs guarded optimization at budget=2.
    greedy_single = design(matrix, single_pool, 2, method="greedy")
    beam_single = design(matrix, single_pool, 2, method="beam")
    _, _, guarded_compound = guarded_design(matrix, compound_pool, 2)

    single_metrics = measure(matrix, beam_single.parts)
    compound_metrics = measure(matrix, guarded_compound.parts)
    upper = bounds(matrix, compound_pool, 2)

    assert len(single_pool) == 4
    assert single_metrics["worst_remaining"] == 3
    assert compound_metrics["worst_remaining"] == 2
    assert upper["signature_upper_bound"] == 4

    # 4. Deterministic answer constraint & candidate update for hidden target ItemD (index 3).
    target_idx = matrix.ids.index("ItemD")
    questions = guarded_compound.questions
    answers = tuple(int(any(matrix.rows[target_idx][j] for j in q.terms)) for q in questions)
    survivor_mask = remaining(matrix.all, questions, answers)
    survivors = [matrix.ids[i] for i in indices(survivor_mask)]
    assert "ItemD" in survivors and len(survivors) <= 2

    # 5. Query evaluation cost accounting (PL-01 short-circuit + PL-02 shared-root Meter).
    eval_stats = evaluate_path(matrix, target_idx, questions, batches=1)
    meter = Meter(
        row=matrix.rows[target_idx],
        roots=(0, 0, 1, 1),
        failed=(),
        model="shared",
        prices={"call": 1, "shared_root": 4, "derive": 1, "round": 2},
    )
    meter_answers = meter.batch(tuple(q.terms for q in questions))
    assert meter_answers == answers

    # 6. Multi-round adaptive identification (batch_size=1) to uniquely isolate every object.
    leaves, paths, _ = adaptive(matrix, budget=4, batch_size=1, width=3, method="greedy")
    assert all(leaf.bit_count() == 1 for leaf in leaves)

    # 7. Unknown attributes and logical rule propagation (P2 and P3 mutually exclusive).
    rule = lambda row: not (row[2] and row[3])
    partial_rows = (
        (0, 0, None, 0),
        (1, 0, 0, None),
        (0, 1, None, None),
    )
    completions_no_rule = feasible(partial_rows)
    completions_with_rule = feasible(partial_rows, rule=rule)
    # Candidate 2 has (None, None) on P2, P3: 4 worlds without rule -> 3 worlds with rule.
    assert len(completions_no_rule[2]) == 4
    assert len(completions_with_rule[2]) == 3

    planned_group = plan(completions_with_rule, width=2, budget=2, greedy=False)
    filtered_worlds = posterior_worlds(completions_with_rule, planned_group, (0,) * len(planned_group))
    compat_indices = compatible(partial_rows, (matrix.question((0, 1)),), (0,), rule=rule)
    assert len(tuple(worlds(partial_rows[2], rule=rule))) == 3
    assert compat_indices == (0,)

    def fmt_group(qs):
        return [" OR ".join(matrix.names[j] for j in q.terms) for q in qs]

    print("PrediLoom Minimal Identification Example")
    print(f"Objects ({matrix.n}): {matrix.ids}")
    print(f"Greedy single (k=2):   {fmt_group(greedy_single.questions)} -> expected_remaining={measure(matrix, greedy_single.parts)['expected_remaining']:.3f}")
    print(f"Joint single  (k=2):   {fmt_group(beam_single.questions)} -> expected_remaining={single_metrics['expected_remaining']:.3f}")
    print(f"Guarded OR    (k=2):   {fmt_group(guarded_compound.questions)} -> expected_remaining={compound_metrics['expected_remaining']:.3f}")
    print(f"Target {matrix.ids[target_idx]} answers={answers} -> survivors={survivors}")
    print(f"Cost stats: base_evals={eval_stats['base_evals']}, shared_meter_units={meter.units()}")
    print(f"Adaptive (width=3, batch=1): {len(leaves)}/{matrix.n} unique leaves, max_rounds={max(r for _, r in paths.values())}")
    print(f"Partial-row worlds for row[2]: without_rule={len(completions_no_rule[2])}, with_rule={len(completions_with_rule[2])}, filtered_empty={sum(not w for w in filtered_worlds)}")


if __name__ == "__main__":
    main()
