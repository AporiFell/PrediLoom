import unittest

from prediloom.data import generate, rules_hold
from prediloom.model import Matrix
from pl02.budget import execute, forecast
from pl02.constraints import feasible, plan, posterior_worlds
from pl02.cost import Meter, evaluate
from pl02.domain import filter_capabilities
from pl02.joint import guarded_design, read_lock


class JointTests(unittest.TestCase):
    def test_frozen_regression_and_greedy_incumbent(self):
        read_lock()
        matrix = generate("balanced", 256, 12, 67967)
        greedy, legacy, guarded = guarded_design(matrix, matrix.questions(1), 5)
        score = lambda d: sum(x.bit_count() ** 2 for x in d.parts)
        self.assertEqual((score(greedy), score(legacy), score(guarded)), (2136, 2148, 2136))
        for objective in ("unique", "entropy", "worst", "pairs"):
            cap_greedy, cap_beam, chosen = guarded_design(
                matrix, matrix.questions(1), 5, objective=objective, eval_cap=2,
            )
            self.assertIn(chosen, (cap_greedy, cap_beam))
            self.assertLessEqual(len(chosen.questions), 2)


class CostTests(unittest.TestCase):
    prices = dict(call=1, shared_root=4, derive=1, round=2, independent_predicate=3)

    def test_root_accounting_and_cache_across_rounds(self):
        for scope, expected in (("session", 1), ("batch", 2), ("none", 3)):
            meter = Meter((0, 1, 0), (0, 0, 0), (), "shared", self.prices, cache=scope)
            self.assertEqual(meter.batch(((0,), (1, 2))), (0, 1))
            self.assertEqual(meter.batch(((0, 2),)), (0,))
            self.assertEqual(meter.count["shared_root"], expected)
            self.assertEqual(meter.count["call"], 3)

    def test_failed_cost_and_unknown_is_neither_no_nor_free(self):
        meter = Meter((1, 0, 1), (0, 0, 1), (0,), "shared", self.prices)
        self.assertEqual(meter.batch(((0, 1), (0, 2))), (None, 1))
        self.assertEqual(meter.count["failed_attempts"], 1)
        self.assertEqual(meter.units(), 13)
        matrix = Matrix("AB", ((1, 0), (0, 1)))
        result = evaluate(matrix, (((0,),),), (0, 0), [(0,), (0,)], "shared", self.prices)
        self.assertEqual(result["expected_remaining"], 2)
        self.assertEqual(result["counts"]["unknown_answers"], 1)
        self.assertEqual(result["compute_mean"], 4)


class ConstraintBudgetTests(unittest.TestCase):
    def test_constraint_propagation_and_stale_rule(self):
        public = [(None, None, 0, 0, 1)]
        group, answers = ((0,), (1,)), (1, 0)
        without_rules = posterior_worlds(feasible(public), group, answers)
        with_rules = posterior_worlds(feasible(public, rules_hold), group, answers)
        self.assertEqual(without_rules, (((1, 0, 0, 0, 1),),))
        self.assertEqual(with_rules, ((),))
        self.assertLessEqual(len(plan(feasible(public), 3, 2, greedy=False)), 2)

    def test_forecast_is_monotone_and_feedback_respects_both_caps(self):
        matrix = generate("sparse", 24, 7, 59771)
        scores = [item[2]["expected_remaining"] for item in forecast(matrix, tuple(matrix.questions(3)), range(1, 7))]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for rounds in (1, 2, 3):
            result = execute(matrix, 3, 6, rounds, goal=2)
            self.assertLessEqual(result["max_questions"], 6)
            self.assertLessEqual(result["max_rounds"], rounds)


class CapabilityTests(unittest.TestCase):
    def test_direct_filter_returns_all_matches_and_keeps_unknown_separate(self):
        rows = [
            {"id": "r3", "support": [1, 0]},
            {"id": "r4", "support": [1, 0]},
            {"id": "unresolved", "support": [1, None]},
            {"id": "contradicts", "support": [1, 1]},
        ]
        self.assertEqual(filter_capabilities(rows, (0,), (1,)), {
            "matches": ["r3", "r4"], "possible_with_unknown": ["unresolved"],
        })


if __name__ == "__main__":
    unittest.main()
