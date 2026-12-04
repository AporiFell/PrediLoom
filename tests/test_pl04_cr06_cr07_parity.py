import subprocess
import sys
import unittest
from pathlib import Path

from examples.cr06_cr07_adapter import (
    CR06_ATTRIBUTES,
    CR06_EXPECTED_QUALIFIED,
    CR06_TASKS,
    build_cr06_catalog,
    build_sample_weights,
    run_cr06_cr07_check,
)
from pl02.domain import filter_capabilities
from prediloom import (
    ProgressiveRequirementView,
    RequirementClause,
    RequirementForm,
    ScopeBinding,
    direct_filter_requirements,
    retrieve_candidates,
)


ROOT = Path(__file__).resolve().parents[1]


class CR06AndCR07ParityTests(unittest.TestCase):
    def test_cr06_12_tasks_parity_and_unknown_exclusion_behavior(self):
        catalog = build_cr06_catalog()
        weights = build_sample_weights()
        rows = [
            {"id": p.id, "support": [p.state(name) for name in catalog.names]}
            for p in catalog.profiles
        ]
        total_qualified = 0
        for name, goals, raw_questions, excluded, priorities in CR06_TASKS:
            form = RequirementForm(
                questions=tuple(RequirementClause(terms, op, ans) for terms, op, ans in raw_questions),
                excluded=excluded,
                weights_for=goals,
                priorities=priorities,
            )
            res = retrieve_candidates(
                catalog, form, external_weights=weights, valid_weight_keys=CR06_ATTRIBUTES
            )
            direct = direct_filter_requirements(
                catalog, form, external_weights=weights, valid_weight_keys=CR06_ATTRIBUTES
            )
            self.assertEqual(res.matches, CR06_EXPECTED_QUALIFIED[name], msg=name)
            self.assertEqual(direct.matches, CR06_EXPECTED_QUALIFIED[name], msg=name)
            total_qualified += len(res.matches)

            # Verify single-attribute tasks agree with PL-02 direct capability filtering.
            if all(len(c.terms) == 1 or c.answer in ("unknown", "not_needed") for c in form.questions):
                required = tuple(catalog.index(c.terms[0]) for c in form.questions if len(c.terms) == 1 and c.answer == "yes")
                denied = tuple(catalog.index(c.terms[0]) for c in form.questions if len(c.terms) == 1 and c.answer == "no")
                excl_idx = tuple(catalog.index(x) for x in form.excluded)
                legacy = filter_capabilities(rows, required, (*denied, *excl_idx))
                self.assertEqual(set(legacy["matches"]), set(res.matches), msg=name)

            # Verify single vs compound decomposition when operator is 'all'.
            if name == "two_attributes":
                split_form = RequirementForm(
                    questions=(
                        RequirementClause(("D1",), "any", "yes"),
                        RequirementClause(("D2",), "any", "yes"),
                    ),
                )
                self.assertEqual(retrieve_candidates(catalog, split_form).matches, res.matches)

            # Verify De Morgan equivalence for negated OR: not(D4 or D2) == (not D4) and (not D2).
            if name == "avoid_view_change":
                split_form = RequirementForm(
                    questions=(
                        RequirementClause(("D4",), "any", "no"),
                        RequirementClause(("D2",), "any", "no"),
                    ),
                    excluded=("sparse_context",),
                )
                self.assertEqual(retrieve_candidates(catalog, split_form).matches, res.matches)

        self.assertEqual(total_qualified, 62)

    def test_cr07_progressive_disclosure_parity_and_handle_guards(self):
        catalog = build_cr06_catalog()
        weights = build_sample_weights()
        view = ProgressiveRequirementView(
            catalog,
            ScopeBinding(scope_id="7c5cc6ff84f29d55", data_version="cr07"),
            external_weights=weights,
            valid_weight_keys=CR06_ATTRIBUTES,
            reference_catalog={"evidence_search": {"summary": "Scoped query"}},
            locators={"matrix": "matrix/sample.json"},
        )
        summary = run_cr06_cr07_check()
        self.assertEqual(summary["total_compatible"], 62)
        self.assertLess(summary["compact_bytes"], summary["full_bytes"])

        # Check wrong-source rejection, excluded-action rejection, and audit lookup.
        form = RequirementForm(
            questions=(RequirementClause(("D2",), "any", "yes"),),
            excluded=("sparse_context",),
            weights_for=("D2",),
        )
        compact, session = view.open_session(form)
        self.assertGreater(len(compact["compatible"]), 0)
        with self.assertRaises(ValueError):
            session.expand("0" * 64 + "@cr07/query_D2")
        with self.assertRaises(ValueError):
            session.expand(view.handle("sparse_reference"))
        audit = session.expand(compact["compatible"][0]["details"], include_evidence=True)
        self.assertIn("D2", audit["evidence"])

    def test_cr06_cr07_adapter_example_cli(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "examples/cr06_cr07_adapter.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("'total_compatible': 62", result.stdout)


if __name__ == "__main__":
    unittest.main()
