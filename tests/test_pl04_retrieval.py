import subprocess
import sys
import unittest
from pathlib import Path

from pl02.domain import filter_capabilities
from prediloom import (
    AttributeWeight,
    CapabilityCatalog,
    CapabilityProfile,
    ProgressiveRequirementView,
    RequirementClause,
    RequirementForm,
    ScopeBinding,
    compose_three_valued,
    direct_filter_requirements,
    make_weight,
    resolve_attribute_weights,
    retrieve_candidates,
    score_candidate,
    suggest_requirement_questions,
    weight_from_observations,
)


ROOT = Path(__file__).resolve().parents[1]


class DynamicWeightTests(unittest.TestCase):
    def test_empty_denominator_preserves_none_and_never_zero(self):
        empty = make_weight(0, 0, 0, theory=True, scope="s1", source="ext")
        self.assertEqual(empty.n, 0)
        self.assertIsNone(empty.weight)
        self.assertIsNone(empty.interval)
        self.assertTrue(empty.theory)
        self.assertEqual(empty.compact_dict()["weight"], None)
        obs_empty = weight_from_observations([], {})
        self.assertIsNone(obs_empty.weight)

    def test_dedup_and_three_valued_composition(self):
        w = weight_from_observations(["a", "b", "b", "c"], {"a": True, "b": False, "c": None})
        self.assertEqual((w.n, w.passed, w.failed, w.unknown), (3, 1, 1, 1))
        self.assertAlmostEqual(w.weight, 1 / 3)
        self.assertAlmostEqual(w.interval[0], 1 / 3)
        self.assertAlmostEqual(w.interval[1], 2 / 3)
        self.assertIs(compose_three_valued(False, None, "and"), False)
        self.assertIs(compose_three_valued(True, None, "or"), True)
        self.assertIsNone(compose_three_valued(True, None, "and"))
        self.assertIsNone(compose_three_valued(False, None, "or"))

    def test_compound_weights_prioritize_joint_data_without_independence(self):
        external = {
            "A": {"pass": 8, "fail": 2, "unknown": 0, "n": 10},
            "B": {"pass": 5, "fail": 5, "unknown": 0, "n": 10},
            "A_AND_B": {"pass": 1, "fail": 9, "unknown": 0, "n": 10},
        }
        resolved = resolve_attribute_weights(
            external,
            ("A", "B", "A_AND_B", "A_OR_B"),
            theory_map={"A": True, "B": False},
        )
        # Joint measurement 0.1 != 0.8 * 0.5 = 0.4; A_OR_B absent -> not synthesized.
        self.assertEqual(resolved["A_AND_B"].weight, 0.1)
        self.assertNotIn("A_OR_B", resolved)
        self.assertTrue(resolved["A"].theory)
        self.assertFalse(resolved["B"].theory)

    def test_ranking_keeps_theoretical_truth_intact_and_separates_none(self):
        w_measured = {"A": make_weight(5, 5, 0)}
        w_empty = {"A": make_weight(0, 0, 0)}
        self.assertGreater(
            score_candidate(w_measured, ("A",)),
            score_candidate(w_empty, ("A",)),
        )


class RequirementRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.catalog = CapabilityCatalog.from_profiles(
            ("A", "B", "C", "D", "risky"),
            (
                CapabilityProfile("c1", frozenset({"A"})),
                CapabilityProfile("c2", frozenset({"B"})),
                CapabilityProfile("c3", frozenset({"A", "B", "C"})),
                CapabilityProfile("c4", frozenset({"D"})),
                CapabilityProfile("c5", frozenset({"A", "risky"})),
                CapabilityProfile("c_unk", frozenset({"A"}), unknown_attributes=frozenset({"B"})),
            ),
        )

    def test_requirement_negation_exclusion_unknown_and_not_needed(self):
        form = RequirementForm(
            questions=(
                RequirementClause(("A", "B", "C"), operator="any", answer="yes"),
                RequirementClause(("D",), operator="any", answer="unknown"),
                RequirementClause(("C",), operator="any", answer="not_needed"),
                RequirementClause(("B",), operator="any", answer="no"),
            ),
            excluded=("risky",),
        )
        res = retrieve_candidates(self.catalog, form)
        direct = direct_filter_requirements(self.catalog, form)
        self.assertEqual(res.matches, direct.matches)
        self.assertEqual(res.possible_with_unknown, direct.possible_with_unknown)
        self.assertEqual(res.matches, ("c1",))
        self.assertEqual(res.possible_with_unknown, ("c_unk",))
        self.assertEqual(res.condition_summary["unknown_answers"], 1)
        self.assertEqual(res.condition_summary["not_needed_answers"], 1)
        self.assertEqual(res.condition_summary["no_answers"], 1)
        self.assertEqual(res.condition_summary["explicit_exclusions"], ["risky"])

    def test_parity_with_pl02_filter_capabilities(self):
        form = RequirementForm(
            questions=(RequirementClause(("A",), answer="yes"),),
            excluded=("risky",),
        )
        res = retrieve_candidates(self.catalog, form)
        rows = [
            {"id": p.id, "support": [p.state(name) for name in self.catalog.names]}
            for p in self.catalog.profiles
        ]
        legacy = filter_capabilities(rows, (0,), (4,))
        self.assertEqual(list(res.matches), legacy["matches"])
        self.assertEqual(list(res.possible_with_unknown), legacy["possible_with_unknown"])

    def test_clause_limits_and_question_suggestion(self):
        with self.assertRaises(ValueError):
            RequirementClause(("A", "B", "C", "D"))
        with self.assertRaises(ValueError):
            RequirementForm(priorities={"A": 2.0})  # Not in weights_for
        qs = suggest_requirement_questions(self.catalog, width=3, budget=2)
        self.assertGreaterEqual(len(qs), 1)
        self.assertTrue(all(1 <= len(q.terms) <= 3 for q in qs))

    def test_joint_unsatisfiability_over_unknown_attributes_is_rejected(self):
        catalog = CapabilityCatalog.from_profiles(
            ("A", "B", "C"),
            (
                CapabilityProfile("only_a_unk", frozenset(), unknown_attributes=frozenset({"A"})),
                CapabilityProfile("ab_unk", frozenset(), unknown_attributes=frozenset({"A", "B"})),
                CapabilityProfile("b_true_a_unk", frozenset({"B"}), unknown_attributes=frozenset({"A"})),
                CapabilityProfile("known_sat", frozenset({"B"})),
            ),
        )
        # 1) Same unknown attribute required both yes and no -> no valid completion.
        conflict_form = RequirementForm(
            questions=(
                RequirementClause(("A",), answer="yes"),
                RequirementClause(("A",), answer="no"),
            )
        )
        res = retrieve_candidates(catalog, conflict_form)
        direct = direct_filter_requirements(catalog, conflict_form)
        self.assertEqual(res.matches, ())
        self.assertEqual(res.possible_with_unknown, ())
        self.assertEqual((res.matches, res.possible_with_unknown), (direct.matches, direct.possible_with_unknown))

        # 2) Unknown attribute required yes AND in excluded -> no valid completion.
        excl_conflict = RequirementForm(
            questions=(RequirementClause(("A",), answer="yes"),),
            excluded=("A",),
        )
        res_excl = retrieve_candidates(catalog, excl_conflict)
        direct_excl = direct_filter_requirements(catalog, excl_conflict)
        self.assertEqual(res_excl.possible_with_unknown, ())
        self.assertEqual((res_excl.matches, res_excl.possible_with_unknown), (direct_excl.matches, direct_excl.possible_with_unknown))

        # 3) Coupled compound clauses: (A or B)=no forces A=0, B=0; (A or C)=yes with C=0 is UNSAT.
        coupled_unsat = RequirementForm(
            questions=(
                RequirementClause(("A", "B"), operator="any", answer="no"),
                RequirementClause(("A", "C"), operator="any", answer="yes"),
            )
        )
        res_coupled = retrieve_candidates(catalog, coupled_unsat)
        direct_coupled = direct_filter_requirements(catalog, coupled_unsat)
        self.assertEqual(res_coupled.matches, ())
        self.assertEqual(res_coupled.possible_with_unknown, ())
        self.assertEqual((res_coupled.matches, res_coupled.possible_with_unknown), (direct_coupled.matches, direct_coupled.possible_with_unknown))

        # 4) Coupled AND=yes with exclusion on A -> UNSAT for b_true_a_unk & known_sat.
        and_unsat = RequirementForm(
            questions=(RequirementClause(("A", "B"), operator="all", answer="yes"),),
            excluded=("A",),
        )
        res_and = retrieve_candidates(catalog, and_unsat)
        direct_and = direct_filter_requirements(catalog, and_unsat)
        self.assertEqual(res_and.compatible, ())
        self.assertEqual((res_and.matches, res_and.possible_with_unknown), (direct_and.matches, direct_and.possible_with_unknown))

        # 5) Jointly satisfiable coupled unknowns: (A or B)=yes AND (A and B)=no -> (1,0)/(0,1) valid; known_sat (A=0,B=1) matches definitely.
        coupled_sat = RequirementForm(
            questions=(
                RequirementClause(("A", "B"), operator="any", answer="yes"),
                RequirementClause(("A", "B"), operator="all", answer="no"),
            )
        )
        res_sat = retrieve_candidates(catalog, coupled_sat)
        direct_sat = direct_filter_requirements(catalog, coupled_sat)
        self.assertEqual(res_sat.matches, ("known_sat",))
        self.assertEqual(res_sat.possible_with_unknown, ("only_a_unk", "ab_unk", "b_true_a_unk"))
        self.assertEqual((res_sat.matches, res_sat.possible_with_unknown), (direct_sat.matches, direct_sat.possible_with_unknown))

        # 6) Coupled AND=no with B=1 forces A=0, conflicting with A=yes -> b_true_a_unk rejected; only_a_unk & ab_unk remain valid.
        and_no_conflict = RequirementForm(
            questions=(
                RequirementClause(("A", "B"), operator="all", answer="no"),
                RequirementClause(("A",), answer="yes"),
            )
        )
        res_and_no = retrieve_candidates(catalog, and_no_conflict)
        direct_and_no = direct_filter_requirements(catalog, and_no_conflict)
        self.assertEqual(res_and_no.matches, ())
        self.assertEqual(res_and_no.possible_with_unknown, ("only_a_unk", "ab_unk"))
        self.assertEqual((res_and_no.matches, res_and_no.possible_with_unknown), (direct_and_no.matches, direct_and_no.possible_with_unknown))


class ProgressiveDisclosureTests(unittest.TestCase):
    def test_progressive_vs_full_and_scope_guard(self):
        catalog = CapabilityCatalog.from_profiles(
            ("X", "Y", "Z"),
            (
                CapabilityProfile("p1", frozenset({"X", "Y"}), methods=("m1",)),
                CapabilityProfile("p2", frozenset({"X"}), methods=("m2",)),
                CapabilityProfile("p3", frozenset({"Z"}), methods=("m3",)),
            ),
        )
        weights = {
            "p1": {"X": make_weight(9, 1, 0, refs=("r1",))},
            "p2": {"X": make_weight(0, 0, 0)},
        }
        view = ProgressiveRequirementView(
            catalog,
            ScopeBinding(scope_id="sess-42", data_version="v2"),
            external_weights=weights,
            reference_catalog={"p1": {"summary": "P1 summary"}},
            evidence_resolver={"p1": {"X": {"sample_ids": [1, 2, 3]}}},
        )
        form = RequirementForm(
            questions=(RequirementClause(("X",), answer="yes"),),
            weights_for=("X",),
        )
        compact, session = view.open_session(form)
        full = view.query(form, mode="full")
        self.assertEqual([item["id"] for item in compact["compatible"]], ["p1", "p2"])
        self.assertIsNone(compact["compatible"][1]["weights"]["X"]["weight"])

        expanded = [session.expand(item["details"]) for item in compact["compatible"]]
        self.assertEqual(expanded, full["options"])

        with_ev = session.expand(compact["compatible"][0]["details"], include_evidence=True)
        self.assertEqual(with_ev["reference"]["summary"], "P1 summary")
        self.assertEqual(with_ev["evidence"]["X"]["sample_ids"], [1, 2, 3])

        for bad_handle in (
            "invalid_no_slash",
            "sess-99@v2/p1",
            "sess-42@v1/p1",
            "sess-42@v2/p3",  # Filtered out by X=yes
        ):
            with self.subTest(handle=bad_handle), self.assertRaises(ValueError):
                session.expand(bad_handle)

    def test_non_visual_example_runs_without_video_modules(self):
        code = (
            "import json, sys; "
            "import examples.requirement_retrieval as ex; "
            "ex.main(); "
            "banned = {'cv2','numpy','PIL','evidenweft','visureach','pl02.vision','pl03'}; "
            "assert not (banned & set(sys.modules)), banned & set(sys.modules)"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("PrediLoom Non-Visual Requirement Retrieval Example", result.stdout)
        self.assertIn("Empty-denominator weight preserved as None: None", result.stdout)


if __name__ == "__main__":
    unittest.main()
