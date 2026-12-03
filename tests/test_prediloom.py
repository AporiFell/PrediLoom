import json
import tempfile
import unittest
from itertools import combinations, product
from pathlib import Path

from prediloom.data import generate, rules_hold
from prediloom.domain import sensitivity
from prediloom.model import Matrix, bounds, evaluate_path, indices, measure, partition, remaining
from prediloom.search import OBJECTIVES, adaptive, design, dominates, exact, partition_scores
from prediloom.uncertainty import compatible, credible_set, posterior, worlds


class MatrixTests(unittest.TestCase):
    def test_loader_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "matrix.json"
            path.write_text(json.dumps({"names": ["A"], "rows": [[0], [1]], "prior": [3, 1]}))
            self.assertEqual(Matrix.read(path).prior, (0.75, 0.25))
        for rows, prior in (([[0], [None]], None), ([[1], [0]], [0, 0]), ([[0, 1]], None)):
            with self.subTest(rows=rows, prior=prior), self.assertRaises(ValueError):
                Matrix(["A"], rows, prior=prior)

    def test_expression_and_empirical_equivalence(self):
        matrix = Matrix("ABC", [(0, 0, 1), (1, 1, 1), (0, 0, 1)])
        self.assertEqual(matrix.question([1, 0, 1]).terms, (0, 1))
        self.assertEqual([q.terms for q in matrix.questions(3)], [(0,)])
        self.assertEqual(
            [q.terms for q in matrix.questions(3, collapse_patterns=False)], [(0,), (1,), (0, 1)],
        )

    def test_joint_partition_and_attr_inference(self):
        matrix = Matrix("AB", list(product((0, 1), repeat=2)) + [(1, 1)])
        questions = (matrix.question([0]), matrix.question([1]))
        parts = partition(matrix.all, questions)
        info = measure(matrix, parts)
        self.assertEqual(info["signatures"], 4)
        self.assertEqual(info["unique_fraction"], 3 / 5)
        self.assertEqual(info["worst_remaining"], 2)
        self.assertEqual(info["expected_remaining"], 7 / 5)
        self.assertEqual(info["pair_separation"], 0.9)
        self.assertEqual(info["attribute_determined"], 1)
        self.assertEqual(remaining(matrix.all, questions, [1, 1]), 24)
        with self.assertRaises(ValueError):
            remaining(matrix.all, questions, [1])
        upper = bounds(matrix, questions, 1)
        self.assertEqual(upper["signature_upper_bound"], 2)
        self.assertEqual(len(upper["identical_base_classes"]), 4)

    def test_short_circuit_cache_and_zero_round(self):
        matrix = Matrix("ABC", [(1, 0, 1), (0, 1, 0)])
        group = (matrix.question([0, 1]), matrix.question([0, 2]))
        self.assertEqual(evaluate_path(matrix, 0, group, 1)["base_evals"], 1)
        self.assertEqual(evaluate_path(matrix, 0, group, 1)["uncached_evals"], 2)
        self.assertEqual(evaluate_path(matrix, 1, group, 1)["base_evals"], 3)
        self.assertEqual(evaluate_path(matrix, 1, (), 0)["rounds"], 0)


class SearchTests(unittest.TestCase):
    def test_exact_certificates_against_independent_signature_enumeration(self):
        matrix = generate("balanced", 8, 4, 113)
        pool = tuple(matrix.questions(3))
        result, count = exact(matrix, pool, (0, 1, 2, 3))
        all_choices = [group for k in range(4) for group in combinations(pool, k)]
        self.assertEqual(count, len(all_choices))
        for budget, (best, frontier) in result.items():
            candidates = [g for g in all_choices if len(g) <= budget]
            candidate_vectors = []
            for group in candidates:
                signatures = [
                    tuple(any(row[j] for j in q.terms) for q in group)
                    for row in matrix.rows
                ]
                partitions = [
                    sum(1 << i for i, signature in enumerate(signatures) if signature == key)
                    for key in set(signatures)
                ]
                candidate_vectors.append((
                    *partition_scores(partitions).values(),
                    -len(group), -sum(len(q.terms) for q in group),
                ))
            expected = {v for v in candidate_vectors if not any(dominates(w, v) for w in candidate_vectors)}
            self.assertEqual(set(frontier), expected)
            for i, objective in enumerate(OBJECTIVES):
                value = partition_scores(partition(matrix.all, best[objective]))[objective]
                self.assertEqual(value, max(v[i] for v in candidate_vectors))

    def test_hard_cost_cap_across_every_target(self):
        matrix = generate("sparse", 32, 8, 447)
        pool = tuple(matrix.questions(3, collapse_patterns=False))
        for cap in (0, 1, 3, 5):
            result = design(matrix, pool, 6, eval_cap=cap)
            self.assertTrue(all(
                evaluate_path(matrix, i, result.questions, 1)["base_evals"] <= cap
                for i in range(matrix.n)
            ))
            self.assertLessEqual(len(result.questions), 6)

    def test_adaptive_has_valid_transcripts_and_no_query_for_duplicate_class(self):
        matrix = Matrix("AB", [(0, 0), (0, 0), (0, 1), (1, 1)])
        for batch in (1, 2, 4):
            leaves, paths, _ = adaptive(matrix, 4, batch, 3)
            self.assertEqual(set(paths), set(range(matrix.n)))
            self.assertEqual(sum(part.bit_count() for part in leaves), matrix.n)
            for leaf in leaves:
                for target in indices(leaf):
                    questions, rounds = paths[target]
                    answers = [(q.yes >> target) & 1 for q in questions]
                    self.assertEqual(remaining(matrix.all, questions, answers), leaf)
                    self.assertLessEqual(len(questions), 4)
                    self.assertLessEqual(rounds, (4 + batch - 1) // batch)
        _, paths, _ = adaptive(Matrix("A", [(0,), (0,)]), 10, 1, 3)
        self.assertEqual(paths, {0: ((), 0), 1: ((), 0)})


class DomainTests(unittest.TestCase):
    def test_sensitivity_keeps_unresolved_rows_out_of_binary_scenarios(self):
        path = Path(__file__).resolve().parents[1] / "data/pl01/visureach_capabilities.json"
        result = sensitivity(path)
        self.assertEqual(result["withheld"], ["R3 identifier unresolved"])
        self.assertEqual(len(result["scenarios"]), 9)
        for row in result["scenarios"]:
            classes = row["complete_equivalence_classes"]
            self.assertEqual(sum(map(len, classes)), 12)
            self.assertLessEqual(row["signatures"], min(len(classes), 2 ** row["budget"]))


class UncertaintyTests(unittest.TestCase):
    def test_positive_and_negative_compound_constraints(self):
        matrix = Matrix("ABC", list(product((0, 1), repeat=3)))
        questions = (matrix.question([0, 1]), matrix.question([1, 2]))
        answers = (1, 0)
        surviving = [world for world in worlds([None] * 3) if compatible([world], questions, answers)]
        self.assertEqual(surviving, [(1, 0, 0)])
        self.assertEqual(compatible([(None, 0, 0)], questions, (None, 0)), (0,))

    def test_rule_worlds_preserve_truth(self):
        matrix = generate("rules", 32, 6, 17)
        self.assertTrue(all(rules_hold(row) for row in matrix.rows))
        self.assertLess(len(tuple(worlds([None] * 5, rules_hold))), 32)
        self.assertTrue(all(row in tuple(worlds((None, *row[1:]), rules_hold)) for row in matrix.rows))

    def test_shared_channel_joint_likelihood_and_contradiction(self):
        matrix = Matrix("AB", [(0, 0), (1, 1)])
        group = (matrix.question([0]), matrix.question([1]))
        weights = posterior(matrix, group, (1, 1), common_flip=0.2, false_yes=0, false_no=0)
        self.assertEqual(weights, (0.2, 0.8))
        self.assertEqual(credible_set(weights), (1, 0))
        self.assertIsNone(posterior(matrix, group, (1, 0), common_flip=0, false_yes=0, false_no=0))


if __name__ == "__main__":
    unittest.main()
