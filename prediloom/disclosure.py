"""Progressive disclosure and scope-bound handle resolution for requirement retrieval.

Provides:
- Compact compatible candidate summaries with short attribute counts & weights
- Scoped handles constrained by session/source/data-version and active compatible set
- On-demand candidate detail expansion (guaranteed identical to full-output options)
- On-demand external evidence/reference lookup
- Optional direct full-output mode
"""

from dataclasses import dataclass, field
from typing import Callable, Mapping

from .retrieval import CapabilityCatalog, CapabilityProfile, RequirementForm, retrieve_candidates
from .weights import AttributeWeight


@dataclass(frozen=True)
class ScopeBinding:
    """External session, source, or data-version scope constraining disclosure handles."""

    scope_id: str
    data_version: str = ""
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self):
        if not self.scope_id or "/" in self.scope_id:
            raise ValueError("scope_id must be nonempty and must not contain '/'")
        if "/" in self.data_version:
            raise ValueError("data_version must not contain '/'")

    @property
    def handle_prefix(self) -> str:
        return f"{self.scope_id}@{self.data_version}" if self.data_version else self.scope_id

    def to_dict(self) -> dict:
        payload = {"scope_id": self.scope_id}
        if self.data_version:
            payload["data_version"] = self.data_version
        if self.metadata:
            payload.update(self.metadata)
        return payload


@dataclass(frozen=True)
class DisclosureSession:
    """Bound session returned by ProgressiveRequirementView.open_session()."""

    view: "ProgressiveRequirementView"
    form: RequirementForm
    compatible_ids: tuple[str, ...]

    def expand(self, handle: str, *, include_evidence: bool = False) -> dict:
        return self.view.expand(
            handle,
            self.form,
            compatible_ids=self.compatible_ids,
            include_evidence=include_evidence,
        )


class ProgressiveRequirementView:
    """Domain-agnostic progressive disclosure over structured requirement retrieval."""

    def __init__(
        self,
        catalog: CapabilityCatalog,
        binding: ScopeBinding,
        *,
        external_weights: Mapping[str, Mapping[str, AttributeWeight | Mapping[str, object]]] | None = None,
        valid_weight_keys: tuple[str, ...] | None = None,
        reference_catalog: Mapping[str, Mapping[str, object]] | None = None,
        evidence_resolver: Callable[[str, CapabilityProfile, tuple[str, ...], ScopeBinding], Mapping[str, object]]
        | Mapping[str, Mapping[str, object]]
        | None = None,
        locators: Mapping[str, object] | None = None,
    ):
        self.catalog = catalog
        self.binding = binding
        self.external_weights = external_weights or {}
        self.valid_weight_keys = valid_weight_keys
        self.reference_catalog = reference_catalog or {}
        self.evidence_resolver = evidence_resolver
        self.locators = dict(locators or {})

    def handle(self, candidate_id: str) -> str:
        """Mint a scope-bound handle for one candidate capability."""
        if "/" in candidate_id:
            raise ValueError("candidate_id must not contain '/'")
        return f"{self.binding.handle_prefix}/{candidate_id}"

    def _build_option(self, candidate_id: str, weights: Mapping[str, AttributeWeight], *, status: str) -> dict:
        profile = self.catalog.profile(candidate_id)
        weight_payload = {attr: w.full_dict() for attr, w in weights.items()}
        option = {
            "id": candidate_id,
            "compatibility": status,
            "theory": sorted(profile.attributes),
            "unknown_theory": sorted(profile.unknown_attributes),
            "methods": list(profile.methods),
            "current_scope": {
                **self.binding.to_dict(),
                "weight_ref": profile.weight_ref if profile.weight_ref is not None else candidate_id,
                "weights": weight_payload,
            },
        }
        if profile.metadata:
            option["metadata"] = dict(profile.metadata)
        return option

    def _build_full_payload(self, retrieval, form: RequirementForm) -> dict:
        match_set = set(retrieval.matches)
        options = [
            self._build_option(
                cid,
                retrieval.weights[cid],
                status="match" if cid in match_set else "possible_with_unknown",
            )
            for cid in retrieval.ranked_ids
        ]
        return {
            "mode": "full",
            "scope": self.binding.to_dict(),
            "options": options,
            "priority_annotations": dict(form.priorities),
            "condition_summary": dict(retrieval.condition_summary),
            "limits": (
                "Theoretical binary support and external measured weights are kept separate; "
                "empty denominators remain None and unknown answers preserve compatible candidates."
            ),
        }

    def _build_compact_payload(self, retrieval, form: RequirementForm) -> dict:
        match_set = set(retrieval.matches)
        entries = []
        for cid in retrieval.ranked_ids:
            profile = self.catalog.profile(cid)
            compact_weights = {
                attr: w.compact_dict() for attr, w in retrieval.weights[cid].items()
            }
            entry = {
                "id": cid,
                "compatibility": "match" if cid in match_set else "possible_with_unknown",
                "support": sorted(profile.attributes),
                "methods": list(profile.methods),
                "weights": compact_weights,
                "details": self.handle(cid),
            }
            if profile.unknown_attributes:
                entry["unknown_support"] = sorted(profile.unknown_attributes)
            entries.append(entry)
        return {
            "mode": "progressive",
            "scope": self.binding.to_dict(),
            "compatible": entries,
            "priorities": dict(form.priorities),
            "condition_summary": dict(retrieval.condition_summary),
        }

    def query(
        self,
        form: RequirementForm,
        *,
        mode: str = "progressive",
        sort_by_priority: bool = False,
    ) -> dict:
        """Evaluate form and return either progressive summary ('progressive') or full output ('full')."""
        if mode not in ("progressive", "full"):
            raise ValueError(f"mode must be 'progressive' or 'full', got {mode!r}")
        retrieval = retrieve_candidates(
            self.catalog,
            form,
            external_weights=self.external_weights,
            valid_weight_keys=self.valid_weight_keys,
            sort_by_priority=sort_by_priority,
        )
        if mode == "full":
            return self._build_full_payload(retrieval, form)
        return self._build_compact_payload(retrieval, form)

    def open_session(
        self,
        form: RequirementForm,
        *,
        sort_by_priority: bool = False,
    ) -> tuple[dict, DisclosureSession]:
        """Run a progressive query and return (compact_summary, bound_session)."""
        retrieval = retrieve_candidates(
            self.catalog,
            form,
            external_weights=self.external_weights,
            valid_weight_keys=self.valid_weight_keys,
            sort_by_priority=sort_by_priority,
        )
        compact = self._build_compact_payload(retrieval, form)
        session = DisclosureSession(view=self, form=form, compatible_ids=retrieval.ranked_ids)
        return compact, session

    def expand(
        self,
        handle: str,
        form: RequirementForm,
        *,
        compatible_ids: tuple[str, ...] | list[str] | None = None,
        include_evidence: bool = False,
    ) -> dict:
        """Expand a handle into full option detail (identical to full mode) and optional external evidence."""
        prefix, sep, candidate_id = handle.partition("/")
        if not sep or not candidate_id or prefix != self.binding.handle_prefix:
            raise ValueError("Expected a valid handle bound to the active session/data-version/scope")
        retrieval = retrieve_candidates(
            self.catalog,
            form,
            external_weights=self.external_weights,
            valid_weight_keys=self.valid_weight_keys,
        )
        allowed = set(retrieval.compatible if compatible_ids is None else compatible_ids)
        if candidate_id not in allowed or candidate_id not in retrieval.compatible:
            raise ValueError(f"Handle {handle!r} does not refer to a compatible candidate in this query")
        status = "match" if candidate_id in retrieval.matches else "possible_with_unknown"
        option = self._build_option(candidate_id, retrieval.weights[candidate_id], status=status)
        if not include_evidence:
            return option
        profile = self.catalog.profile(candidate_id)
        ref_key = profile.reference_id if profile.reference_id is not None else candidate_id
        reference = dict(self.reference_catalog.get(ref_key, {}))
        if callable(self.evidence_resolver):
            evidence = dict(self.evidence_resolver(candidate_id, profile, form.weights_for, self.binding))
        elif isinstance(self.evidence_resolver, Mapping):
            weight_ref = profile.weight_ref if profile.weight_ref is not None else candidate_id
            raw_evidence = self.evidence_resolver.get(weight_ref, {})
            evidence = {
                attr: raw_evidence[attr]
                for attr in form.weights_for
                if attr in raw_evidence
            }
        else:
            evidence = {
                attr: {"refs": list(w.refs), "source": w.source, "scope": w.scope}
                for attr, w in retrieval.weights[candidate_id].items()
                if w.refs or w.source is not None
            }
        return {
            "option": option,
            "reference": reference,
            "locators": dict(self.locators),
            "evidence": evidence,
        }
