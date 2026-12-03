from types import SimpleNamespace
import unittest
from unittest.mock import patch

from prediloom.model import Matrix

from pl03.planning import SIGNATURES, SPANS, coverage, coverage_plan, identify, select
from pl03.protocol import Action, action_menu, load_protocol


class IdentificationTests(unittest.TestCase):
    def test_binary_partitions_and_joint_design_preserve_every_true_row(self):
        for target, bits in SIGNATURES.items():
            for width in (1, 3):
                for mode in ("greedy", "joint", "adaptive"):
                    result = identify(3, width, mode, dict(zip(SPANS, bits)).get)
                    self.assertEqual(result["remaining"], [target])
                    self.assertTrue(all(len(q["terms"]) <= width for q in result["questions"]))

    def test_unknown_disjunction_still_short_circuits_on_later_true(self):
        matrix = Matrix(SPANS, SIGNATURES.values(), ids=SIGNATURES)
        policy = SimpleNamespace(questions=(matrix.question((0, 1)),))
        with patch("pl03.planning.guarded_design", return_value=(None, None, policy)):
            result = identify(1, 3, "joint", {"em": None, "ml": 1}.get)
            self.assertEqual(result["questions"][0], {"terms": ["em", "ml"], "answer": 1})
            self.assertNotIn("all_equal", result["remaining"])
            unknown = identify(1, 3, "joint", {"em": None, "ml": 0}.get)
            self.assertEqual(unknown["remaining"], list(SIGNATURES))


class PlanningTests(unittest.TestCase):
    def test_plan_uses_public_goals_and_budget_not_measurement_answers(self):
        lock = load_protocol()
        actions = action_menu(lock["declared_action_order"])
        goals = ("distance", "reference", "image_shift")
        for method in ("greedy", "joint"):
            plan = select(actions, goals, 2, lock["operation_weights"], method=method)
            self.assertEqual(len(plan), 2)

    def test_feedback_can_replan_after_abstention_without_treating_it_as_failure_truth(self):
        first = Action("first", frozenset({"x"}), frozenset({"cheap"}))
        second = Action("second", frozenset({"x"}), frozenset({"costly"}))
        def measure(action):
            return {"action": action.name, "status": {"x": True if action == second else None}, "evidence":[]}
        weights = {"cheap": 1, "costly": 2}
        ledger, rounds = coverage_plan((first, second), ("x",), 2, weights, "adaptive", measure)
        self.assertEqual([x["action"] for x in ledger], ["first", "second"])
        self.assertEqual(rounds, 2)
        self.assertEqual(coverage(ledger, ("x",))["unknown_outputs"], 1)

    def test_shared_root_is_not_counted_as_independent_evidence(self):
        row = {"goal":"group", "root":"digest:1/1000:10:20:tracks", "pts":[10,20]}
        row_b = row | {"root":"digest:1/1000:10:20:other_stage"}
        query = {"evidence":[row, row, row_b], "status":{"group":True}}
        metrics = coverage([query, query], ["group"])
        self.assertEqual(metrics["scoped_evidence_cells"], 1)
        self.assertEqual(metrics["unique_algorithm_roots"], 2)
        self.assertEqual(metrics["unique_source_pairs"], 1)


if __name__ == "__main__":
    unittest.main()
