"""Independent CR-06 / CR-07 domain-adapter parity example (pure stdlib).

Reproduces the 12 fixed requirement tasks from EvidenWeft CR-06 and the
progressive disclosure contract from CR-07 using PrediLoom PL-04 interfaces,
without importing EvidenWeft, VisuReach, or any visual runtime dependency.

Run from repository root:
    python examples/cr06_cr07_adapter.py
"""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prediloom import (
    CapabilityCatalog,
    CapabilityProfile,
    ProgressiveRequirementView,
    RequirementClause,
    RequirementForm,
    ScopeBinding,
    direct_filter_requirements,
    make_weight,
    retrieve_candidates,
)

CR06_DIMS = tuple(f"D{i}" for i in range(1, 7))
CR06_ATTRIBUTES = (*CR06_DIMS, "clock", "native", "can_resample", "sparse_context", "relation_path")

CR06_PROFILES_RAW = (
    ("source_time", "catalog_search", "multidimensional_evidence", "D6 clock", "T"),
    ("native_original", "delivery_request", "original_access", "clock native", None),
    ("query_D1", "evidence_search", "multidimensional_evidence", "D1 clock", "D1"),
    ("query_D2", "evidence_search", "multidimensional_evidence", "D2 clock", "D2"),
    ("query_D3", "evidence_search", "multidimensional_evidence", "D1 D3 clock", "D3"),
    ("query_D4", "evidence_search", "multidimensional_evidence", "D4 clock", "D4"),
    ("query_D5", "evidence_search", "multidimensional_evidence", "D5 clock", "D5"),
    ("query_D6", "evidence_search", "multidimensional_evidence", "D6 clock", "D6"),
    ("evolution", "evidence_routes", "spatial_relation_evidence", "clock relation_path", None),
    ("native_reference", "cr06:reference.py", "research_remeasurement", "D1 D2 D3 D4 D5 D6 clock can_resample", "union"),
    ("sparse_reference", "cr06:reference.py", "research_remeasurement", "D1 D2 D3 D4 D5 D6 clock can_resample sparse_context", "T"),
    ("range_reference", "cr06:reference.py", "research_remeasurement", "D1 D2 D3 clock can_resample", "D1"),
)

# 12 fixed requirement tasks from EvidenWeft CR-06 (research/cloud-cr06/requirement.py).
CR06_TASKS = (
    ("stable", ("D6",), ((("D6",), "any", "yes"),), (), {}),
    ("residual_or_pair", ("D1", "D2"), ((("D1", "D2"), "any", "yes"),), (), {"D2": 2}),
    ("two_attributes", ("D1", "D2"), ((("D1", "D2"), "all", "yes"),), (), {"D2": 2}),
    ("gap_uncertain", ("D5",), ((("D5",), "any", "unknown"), (("clock",), "any", "yes")), (), {}),
    ("exclude_sparse", ("D2",), ((("D2",), "any", "yes"),), ("sparse_context",), {}),
    ("irrelevant_gap", ("D3",), ((("D3",), "any", "yes"), (("D5",), "any", "not_needed")), (), {}),
    ("clock_and_no_relation_path", ("clock", "relation_path"), ((("clock",), "any", "yes"), (("relation_path",), "any", "no")), (), {}),
    ("three_way", ("D1", "D2", "D4"), ((("D1", "D2", "D4"), "any", "yes"),), (), {}),
    ("only_source", ("native",), ((("native",), "any", "yes"),), (), {}),
    ("conflicting", ("native",), ((("native",), "any", "yes"), (("native",), "any", "no")), (), {}),
    ("range_or_path", ("can_resample", "relation_path"), ((("can_resample", "relation_path"), "any", "yes"),), (), {}),
    ("avoid_view_change", ("D4", "D2"), ((("D4", "D2"), "any", "no"),), ("sparse_context",), {}),
)

CR06_EXPECTED_QUALIFIED = {
    "stable": ("source_time", "query_D6", "native_reference", "sparse_reference"),
    "residual_or_pair": ("query_D1", "query_D2", "query_D3", "native_reference", "sparse_reference", "range_reference"),
    "two_attributes": ("native_reference", "sparse_reference", "range_reference"),
    "gap_uncertain": tuple(row[0] for row in CR06_PROFILES_RAW),
    "exclude_sparse": ("query_D2", "native_reference", "range_reference"),
    "irrelevant_gap": ("query_D3", "native_reference", "sparse_reference", "range_reference"),
    "clock_and_no_relation_path": tuple(row[0] for row in CR06_PROFILES_RAW if row[0] != "evolution"),
    "three_way": ("query_D1", "query_D2", "query_D3", "query_D4", "native_reference", "sparse_reference", "range_reference"),
    "only_source": ("native_original",),
    "conflicting": (),
    "range_or_path": ("evolution", "native_reference", "sparse_reference", "range_reference"),
    "avoid_view_change": ("source_time", "native_original", "query_D1", "query_D3", "query_D5", "query_D6", "evolution"),
}


def build_cr06_catalog() -> CapabilityCatalog:
    profiles = []
    for action, tool, branch, flags, pool in CR06_PROFILES_RAW:
        flag_set = frozenset(flags.split())
        methods = (
            ("A_nominations", "B_native", "C_sparse", "D_ranges")
            if "can_resample" in flag_set
            else ("exact_native_delivery",)
            if "native" in flag_set
            else ("call_the_documented_surface",)
        )
        profiles.append(
            CapabilityProfile(
                id=action,
                attributes=flag_set,
                methods=methods,
                weight_ref=pool if pool is not None else "__none__",
                reference_id=tool,
                metadata={"tool": tool, "branch": branch, "measurement_ref": pool},
            )
        )
    return CapabilityCatalog.from_profiles(CR06_ATTRIBUTES, profiles)


def build_sample_weights() -> dict:
    # Sample external counts matching the CR-06/CR-07 structure (no visual runtime needed).
    pools = ("T", "D1", "D2", "D3", "D4", "D5", "D6", "union")
    sample = {}
    for idx, pool in enumerate(pools):
        sample[pool] = {
            attr: make_weight(
                40 - idx,
                idx + 1,
                1 if attr == "D5" else 0,
                scope="full_native_windows",
                source="cr06_frozen_sample",
                refs=(f"root:{pool}:{attr}",),
            )
            for attr in (*CR06_DIMS, "clock", "native", "can_resample", "relation_path")
        }
    return sample


def run_cr06_cr07_check() -> dict:
    catalog = build_cr06_catalog()
    weights = build_sample_weights()
    binding = ScopeBinding(scope_id="7c5cc6ff84f29d55", data_version="cr07")
    view = ProgressiveRequirementView(
        catalog,
        binding,
        external_weights=weights,
        valid_weight_keys=CR06_ATTRIBUTES,
        locators={"matrix": "external_matrix_ref", "ledger": "external_audit_ref"},
    )
    total_compatible = 0
    compact_total_bytes = 0
    full_total_bytes = 0
    for name, goals, raw_questions, excluded, priorities in CR06_TASKS:
        form = RequirementForm(
            questions=tuple(RequirementClause(terms, op, ans) for terms, op, ans in raw_questions),
            excluded=excluded,
            weights_for=goals,
            priorities=priorities,
        )
        res = retrieve_candidates(catalog, form, external_weights=weights, valid_weight_keys=CR06_ATTRIBUTES)
        direct = direct_filter_requirements(catalog, form, external_weights=weights, valid_weight_keys=CR06_ATTRIBUTES)
        assert res.matches == direct.matches == CR06_EXPECTED_QUALIFIED[name]
        compact, session = view.open_session(form)
        full = view.query(form, mode="full")
        expanded = [session.expand(item["details"]) for item in compact["compatible"]]
        assert expanded == full["options"]
        total_compatible += len(compact["compatible"])
        compact_total_bytes += len(json.dumps(compact, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        full_total_bytes += len(json.dumps(full, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    assert total_compatible == 62
    return {
        "tasks": len(CR06_TASKS),
        "total_compatible": total_compatible,
        "compact_bytes": compact_total_bytes,
        "full_bytes": full_total_bytes,
    }


if __name__ == "__main__":
    summary = run_cr06_cr07_check()
    print(f"CR-06/CR-07 adapter parity verified: {summary}")
