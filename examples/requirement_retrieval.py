"""Minimal non-visual example of structured requirement retrieval, dynamic weights,
and progressive disclosure using PrediLoom PL-04 interfaces.

Demonstrates a domain-independent document/data-pipeline capability catalog
with zero visual or video concepts.

Run from repository root:
    python examples/requirement_retrieval.py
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
    suggest_requirement_questions,
)


def main():
    # 1. Domain-independent capability catalog (document & tabular processing tools).
    attributes = (
        "schema_check",
        "ocr_text",
        "table_parse",
        "pii_redact",
        "batch_mode",
        "async_queue",
        "audit_log",
    )
    catalog = CapabilityCatalog.from_profiles(
        attributes,
        (
            CapabilityProfile(
                id="fast_csv_validator",
                attributes=frozenset({"schema_check", "table_parse", "batch_mode"}),
                methods=("sync_stream", "batch_file"),
                reference_id="fast_csv_validator",
            ),
            CapabilityProfile(
                id="ocr_pipeline_pro",
                attributes=frozenset({"ocr_text", "table_parse", "pii_redact", "async_queue", "audit_log"}),
                methods=("async_worker",),
                reference_id="ocr_pipeline_pro",
            ),
            CapabilityProfile(
                id="compliance_scanner",
                attributes=frozenset({"schema_check", "pii_redact", "audit_log"}),
                methods=("sync_stream", "audit_export"),
                reference_id="compliance_scanner",
            ),
            CapabilityProfile(
                id="legacy_ocr_lite",
                attributes=frozenset({"ocr_text"}),
                unknown_attributes=frozenset({"table_parse"}),  # Theoretically unresolved column.
                methods=("cli_single",),
                reference_id="legacy_ocr_lite",
            ),
        ),
    )

    # 2. Suggest distinguishing questions (single or compound OR) when exploring the catalog.
    suggested = suggest_requirement_questions(catalog, width=3, budget=2, method="beam")
    assert len(suggested) >= 1

    # 3. Express structured needs:
    #    - Need (ocr_text OR schema_check) -> compound OR ("any")
    #    - Explicitly do NOT want async_queue ("no" requirement negation)
    #    - table_parse is "unknown" (preserves compatible candidates)
    #    - audit_log is "not_needed" (preserves compatible candidates)
    #    - Explicitly exclude "batch_mode" via capability exclusion ("excluded")
    #      Wait: here we exclude "legacy_only" attribute? Let's exclude nothing or exclude "async_queue"
    #      on a second form; here let's exclude "async_queue" separately and negate "batch_mode" in form!
    form = RequirementForm(
        questions=(
            RequirementClause(("ocr_text", "schema_check"), operator="any", answer="yes"),
            RequirementClause(("table_parse",), operator="any", answer="unknown"),
            RequirementClause(("audit_log",), operator="any", answer="not_needed"),
            RequirementClause(("batch_mode",), operator="any", answer="no"),
        ),
        excluded=("async_queue",),
        weights_for=("schema_check", "pii_redact", "schema_check_AND_pii_redact"),
        priorities={"pii_redact": 2.0},
    )

    # 4. Externally measured dynamic weights (PrediLoom does not compute domain metrics).
    #    - Empty denominator (n=0) preserves weight=None (never 0.0).
    #    - Compound key "schema_check_AND_pii_redact" uses actual joint counts, never marginal product.
    external_weights = {
        "compliance_scanner": {
            "schema_check": make_weight(18, 2, 0, scope="tenant-eu-q4", source="eval-ledger-v3", refs=("batch-01",)),
            "pii_redact": make_weight(19, 0, 1, scope="tenant-eu-q4", source="eval-ledger-v3", refs=("batch-01", "batch-02")),
            "schema_check_AND_pii_redact": make_weight(17, 2, 1, scope="tenant-eu-q4", source="eval-ledger-v3", refs=("joint-01",)),
        },
        "legacy_ocr_lite": {
            # Empty measurement scope: n=0 -> weight=None, interval=None.
            "schema_check": make_weight(0, 0, 0, scope="tenant-eu-q4", source="eval-ledger-v3"),
        },
    }

    # 5. Multi-solution retrieval parity check against direct row filtering.
    res_bitmask = retrieve_candidates(catalog, form, external_weights=external_weights, sort_by_priority=True)
    res_direct = direct_filter_requirements(catalog, form, external_weights=external_weights, sort_by_priority=True)
    assert res_bitmask.matches == res_direct.matches == ("compliance_scanner", "legacy_ocr_lite")
    assert res_bitmask.possible_with_unknown == ()
    assert res_bitmask.weights["legacy_ocr_lite"]["schema_check"].weight is None

    # 6. Progressive disclosure with scope-bound handles.
    binding = ScopeBinding(scope_id="tenant-eu-q4", data_version="v3")
    view = ProgressiveRequirementView(
        catalog,
        binding,
        external_weights=external_weights,
        reference_catalog={
            "compliance_scanner": {
                "summary": "Rule-based schema validator and PII redactor with audit trail.",
                "limitations": "Does not run OCR on scanned images.",
            }
        },
        locators={"ledger": "tenant-eu-q4/eval-ledger-v3.json"},
    )
    compact, session = view.open_session(form, sort_by_priority=True)
    full = view.query(form, mode="full", sort_by_priority=True)

    expanded = [session.expand(item["details"]) for item in compact["compatible"]]
    assert expanded == full["options"]

    audit = session.expand(compact["compatible"][0]["details"], include_evidence=True)
    assert audit["evidence"]["schema_check_AND_pii_redact"]["refs"] == ["joint-01"]

    # Cross-scope and filtered-out handles must be rejected.
    try:
        session.expand("other-tenant@v3/compliance_scanner")
    except ValueError:
        pass
    else:
        raise AssertionError("Cross-scope handle should be rejected")

    try:
        session.expand(view.handle("ocr_pipeline_pro"))
    except ValueError:
        pass
    else:
        raise AssertionError("Excluded candidate handle should be rejected")

    compact_bytes = len(json.dumps(compact, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    full_bytes = len(json.dumps(full, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    assert compact_bytes < full_bytes

    print("PrediLoom Non-Visual Requirement Retrieval Example")
    print(f"Suggested distinguishing questions (width<=3): {[tuple(catalog.names[j] for j in q.terms) for q in suggested]}")
    print(f"Compatible matches ({len(res_bitmask.matches)}): {res_bitmask.matches}")
    print(f"Empty-denominator weight preserved as None: {res_bitmask.weights['legacy_ocr_lite']['schema_check'].weight!r}")
    print(f"Disclosure payload bytes: compact={compact_bytes}, full={full_bytes}")


if __name__ == "__main__":
    main()
