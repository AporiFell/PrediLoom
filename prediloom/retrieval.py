"""Structured requirement retrieval, multi-solution filtering, and question suggestion.

Unlike single-target reverse identification (prediloom.search), this module
supports multi-solution capability retrieval where an Agent expresses needs via
single or compound (up to two ORs / ANDs) binary clauses, explicit exclusions,
and optional unknown / not_needed markers, returning all compatible candidates.
"""

from dataclasses import dataclass, field
from typing import Iterable, Mapping

from .model import Matrix, Question, indices, remaining
from .search import design
from .uncertainty import matches as _world_matches, worlds as _enumerate_worlds
from .weights import AttributeWeight, resolve_attribute_weights, score_candidate

ANSWERS = ("yes", "no", "unknown", "not_needed")
OPERATORS = ("any", "all")


@dataclass(frozen=True)
class CapabilityProfile:
    """One candidate capability entry with binary support and optional unknowns."""

    id: str
    attributes: frozenset[str]
    unknown_attributes: frozenset[str] = frozenset()
    methods: tuple[str, ...] = ()
    weight_ref: str | None = None
    reference_id: str | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)

    def state(self, attr: str) -> int | None:
        if attr in self.unknown_attributes:
            return None
        return 1 if attr in self.attributes else 0


class CapabilityCatalog:
    """Closed catalog of candidate capabilities over named binary attributes."""

    def __init__(self, attribute_names: Iterable[str], profiles: Iterable[CapabilityProfile]):
        self.names = tuple(attribute_names)
        if not self.names or len(set(self.names)) != len(self.names):
            raise ValueError("expected nonempty unique attribute names")
        self.profiles = tuple(profiles)
        if not self.profiles:
            raise ValueError("expected at least one capability profile")
        self.ids = tuple(p.id for p in self.profiles)
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("expected unique capability profile IDs")
        name_set = set(self.names)
        for profile in self.profiles:
            if profile.attributes - name_set or profile.unknown_attributes - name_set:
                raise ValueError(f"profile {profile.id!r} references undeclared attributes")
            if profile.attributes & profile.unknown_attributes:
                raise ValueError(f"profile {profile.id!r} cannot be both True and unknown on an attribute")
        self._by_id = {p.id: p for p in self.profiles}
        self._index_by_name = {name: i for i, name in enumerate(self.names)}
        rows = [[1 if name in p.attributes else 0 for name in self.names] for p in self.profiles]
        self.matrix = Matrix(self.names, rows, ids=self.ids)
        self.unknown_columns = tuple(
            sum(1 << i for i, p in enumerate(self.profiles) if name in p.unknown_attributes)
            for name in self.names
        )
        self.has_theoretical_unknowns = any(self.unknown_columns)

    @classmethod
    def from_profiles(
        cls,
        attribute_names: Iterable[str],
        profiles: Mapping[str, Iterable[str]] | Iterable[CapabilityProfile | Mapping[str, object]],
    ) -> "CapabilityCatalog":
        """Build a CapabilityCatalog from mapping or profile dicts."""
        parsed: list[CapabilityProfile] = []
        if isinstance(profiles, Mapping):
            for cid, attrs in profiles.items():
                parsed.append(CapabilityProfile(id=str(cid), attributes=frozenset(attrs)))
        else:
            for item in profiles:
                if isinstance(item, CapabilityProfile):
                    parsed.append(item)
                elif isinstance(item, Mapping):
                    parsed.append(
                        CapabilityProfile(
                            id=str(item["id"]),
                            attributes=frozenset(item.get("attributes", ())),
                            unknown_attributes=frozenset(item.get("unknown_attributes", ())),
                            methods=tuple(item.get("methods", ())),
                            weight_ref=item.get("weight_ref"),
                            reference_id=item.get("reference_id"),
                            metadata=dict(item.get("metadata", {})),
                        )
                    )
                else:
                    raise TypeError(f"unsupported profile item: {type(item)!r}")
        return cls(attribute_names, parsed)

    @classmethod
    def from_matrix(
        cls,
        matrix: Matrix,
        *,
        metadata: Mapping[str, Mapping[str, object]] | None = None,
    ) -> "CapabilityCatalog":
        """Wrap an existing prediloom.Matrix as a CapabilityCatalog."""
        metadata = metadata or {}
        profiles = [
            CapabilityProfile(
                id=cid,
                attributes=frozenset(name for name, bit in zip(matrix.names, row) if bit),
                metadata=dict(metadata.get(cid, {})),
            )
            for cid, row in zip(matrix.ids, matrix.rows, strict=True)
        ]
        return cls(matrix.names, profiles)

    def profile(self, candidate_id: str) -> CapabilityProfile:
        return self._by_id[candidate_id]

    def index(self, name: str) -> int:
        return self._index_by_name[name]

    def mask_for_clause(self, clause: "RequirementClause") -> tuple[int, int]:
        """Return (definite_true_mask, indeterminate_mask) for a clause."""
        term_indices = tuple(self._index_by_name[name] for name in clause.terms)
        if clause.operator == "any":
            yes_mask = self.matrix.question(term_indices).yes
            unk_any = 0
            for j in term_indices:
                unk_any |= self.unknown_columns[j]
            # If any term is definitely 1, OR is definitely True regardless of unknowns.
            indeterminate = unk_any & ~yes_mask
            return yes_mask, indeterminate
        all_true = self.matrix.all
        any_false = 0
        any_unknown = 0
        for j in term_indices:
            col = self.matrix.columns[j]
            unk = self.unknown_columns[j]
            all_true &= col
            any_unknown |= unk
            any_false |= self.matrix.all ^ col ^ unk
        # If any term is definitely 0, AND is definitely False regardless of unknowns.
        indeterminate = any_unknown & ~any_false
        return all_true, indeterminate


@dataclass(frozen=True)
class RequirementClause:
    """Single or compound (up to 3 terms / 2 ORs) structured requirement item."""

    terms: tuple[str, ...]
    operator: str = "any"
    answer: str = "yes"

    def __post_init__(self):
        terms = tuple(self.terms)
        object.__setattr__(self, "terms", terms)
        if not 1 <= len(terms) <= 3 or len(set(terms)) != len(terms):
            raise ValueError("expected one to three distinct basic attributes per requirement clause")
        if self.operator not in OPERATORS:
            raise ValueError(f"operator must be one of {OPERATORS}, got {self.operator!r}")
        if self.answer not in ANSWERS:
            raise ValueError(f"answer must be one of {ANSWERS}, got {self.answer!r}")


@dataclass(frozen=True)
class RequirementForm:
    """Validated structured requirement form with exclusions, weights, and priorities."""

    questions: tuple[RequirementClause, ...] = ()
    excluded: tuple[str, ...] = ()
    weights_for: tuple[str, ...] = ()
    priorities: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self):
        clauses = tuple(
            q if isinstance(q, RequirementClause) else RequirementClause(**q)
            for q in self.questions
        )
        excluded = tuple(dict.fromkeys(self.excluded))
        weights_for = tuple(dict.fromkeys(self.weights_for))
        priorities = dict(self.priorities)
        if set(priorities) - set(weights_for):
            raise ValueError("priorities require each attribute to be listed in weights_for")
        for key, value in priorities.items():
            if float(value) < 0:
                raise ValueError(f"priority for {key!r} must be nonnegative")
        object.__setattr__(self, "questions", clauses)
        object.__setattr__(self, "excluded", excluded)
        object.__setattr__(self, "weights_for", weights_for)
        object.__setattr__(self, "priorities", priorities)

    @classmethod
    def from_dict(
        cls,
        doc: Mapping[str, object],
        *,
        valid_attributes: Iterable[str] | None = None,
        valid_weight_keys: Iterable[str] | None = None,
    ) -> "RequirementForm":
        """Parse a JSON-compatible requirement form document."""
        clauses = tuple(
            RequirementClause(
                terms=tuple(item["terms"]),
                operator=item.get("operator", "any"),
                answer=item["answer"],
            )
            for item in doc.get("questions", ())
        )
        excluded = tuple(doc.get("excluded", ()))
        weights_for = tuple(doc.get("weights_for", ()))
        priorities = dict(doc.get("priorities", {}))
        form = cls(
            questions=clauses,
            excluded=excluded,
            weights_for=weights_for,
            priorities=priorities,
        )
        if valid_attributes is not None:
            form.validate_attributes(valid_attributes, valid_weight_keys=valid_weight_keys)
        return form

    def validate_attributes(
        self,
        valid_attributes: Iterable[str],
        *,
        valid_weight_keys: Iterable[str] | None = None,
    ) -> None:
        allowed = set(valid_attributes)
        for clause in self.questions:
            if set(clause.terms) - allowed:
                raise ValueError(f"unknown basic attributes in clause: {set(clause.terms) - allowed}")
        if set(self.excluded) - allowed:
            raise ValueError(f"unknown attributes in excluded: {set(self.excluded) - allowed}")
        if valid_weight_keys is not None:
            allowed_weights = allowed | set(valid_weight_keys)
            if set(self.weights_for) - allowed_weights:
                raise ValueError(f"unknown weight keys in weights_for: {set(self.weights_for) - allowed_weights}")


@dataclass(frozen=True)
class RetrievalResult:
    """Multi-solution retrieval output separating matches, unknowns, weights, and summary."""

    matches: tuple[str, ...]
    possible_with_unknown: tuple[str, ...]
    ranked_ids: tuple[str, ...]
    weights: Mapping[str, Mapping[str, AttributeWeight]]
    condition_summary: Mapping[str, object]

    @property
    def compatible(self) -> tuple[str, ...]:
        return self.matches + self.possible_with_unknown


def _has_joint_completion(
    catalog: CapabilityCatalog,
    profile: CapabilityProfile,
    form: RequirementForm,
) -> bool:
    """Check joint satisfiability over unknown attributes via constraint propagation and worlds()."""
    forced: dict[int, int] = {}
    for idx, name in enumerate(catalog.names):
        state = profile.state(name)
        if state is not None:
            forced[idx] = state

    def force_var(col_idx: int, val: int) -> bool:
        prev = forced.get(col_idx)
        if prev is not None:
            return prev == val
        forced[col_idx] = val
        return True

    for attr in form.excluded:
        if not force_var(catalog.index(attr), 0):
            return False

    active_clauses: list[tuple[tuple[int, ...], str, int]] = []
    for clause in form.questions:
        if clause.answer in ("unknown", "not_needed"):
            continue
        term_indices = tuple(catalog.index(name) for name in clause.terms)
        active_clauses.append((term_indices, clause.operator, int(clause.answer == "yes")))

    changed = True
    while changed:
        changed = False
        next_clauses: list[tuple[tuple[int, ...], str, int]] = []
        for term_indices, operator, expected in active_clauses:
            if operator == "any" and expected == 0:
                for j in term_indices:
                    if not force_var(j, 0):
                        return False
                changed = True
            elif operator == "all" and expected == 1:
                for j in term_indices:
                    if not force_var(j, 1):
                        return False
                changed = True
            elif operator == "any" and expected == 1:
                if any(forced.get(j) == 1 for j in term_indices):
                    continue
                unforced = [j for j in term_indices if j not in forced]
                if not unforced:
                    return False
                if len(unforced) == 1:
                    if not force_var(unforced[0], 1):
                        return False
                    changed = True
                else:
                    next_clauses.append((tuple(unforced), "any", 1))
            else:  # operator == "all" and expected == 0
                if any(forced.get(j) == 0 for j in term_indices):
                    continue
                unforced = [j for j in term_indices if j not in forced]
                if not unforced:
                    return False
                if len(unforced) == 1:
                    if not force_var(unforced[0], 0):
                        return False
                    changed = True
                else:
                    next_clauses.append((tuple(unforced), "all", 0))
        active_clauses = next_clauses

    if not active_clauses:
        return True

    constrained_unknowns = sorted({j for terms, _, _ in active_clauses for j in terms if j not in forced})
    col_to_pos = {col: pos for pos, col in enumerate(constrained_unknowns)}
    partial_row = tuple(None for _ in constrained_unknowns)
    or_questions = tuple(
        Question(tuple(col_to_pos[j] for j in terms), 0)
        for terms, op, _ in active_clauses
        if op == "any"
    )
    or_answers = (1,) * len(or_questions)
    and_zero_terms = tuple(
        tuple(col_to_pos[j] for j in terms)
        for terms, op, _ in active_clauses
        if op == "all"
    )
    return any(
        _world_matches(world, or_questions, or_answers)
        and all(not all(world[pos] for pos in terms) for terms in and_zero_terms)
        for world in _enumerate_worlds(partial_row)
    )


def _evaluate_binary_constraints(catalog: CapabilityCatalog, form: RequirementForm) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Evaluate requirement clauses and exclusions using PrediLoom bitmask constraints and joint completions."""
    definite, possible = _evaluate_binary_constraints_mask(catalog, form)
    matches = tuple(catalog.ids[i] for i in indices(definite))
    uncertain = tuple(
        catalog.ids[i]
        for i in indices(possible & ~definite)
        if _has_joint_completion(catalog, catalog.profiles[i], form)
    )
    return matches, uncertain


def _attach_weights_and_rank(
    catalog: CapabilityCatalog,
    form: RequirementForm,
    matches: tuple[str, ...],
    possible_with_unknown: tuple[str, ...],
    external_weights: Mapping[str, Mapping[str, AttributeWeight | Mapping[str, object]]] | None,
    *,
    sort_by_priority: bool,
) -> RetrievalResult:
    compatible = matches + possible_with_unknown
    weights_by_id: dict[str, dict[str, AttributeWeight]] = {}
    for cid in compatible:
        profile = catalog.profile(cid)
        ref_key = profile.weight_ref if profile.weight_ref is not None else cid
        raw_map = external_weights.get(ref_key) if external_weights else None
        theory_map = {name: (name in profile.attributes) for name in catalog.names if name not in profile.unknown_attributes}
        weights_by_id[cid] = resolve_attribute_weights(
            raw_map,
            form.weights_for,
            theory_map=theory_map,
        )
    if sort_by_priority and form.weights_for:
        order_index = {cid: i for i, cid in enumerate(compatible)}
        match_set = set(matches)
        ranked = tuple(
            sorted(
                compatible,
                key=lambda cid: (
                    cid not in match_set,
                    tuple(-x for x in score_candidate(weights_by_id[cid], form.weights_for, priorities=form.priorities)),
                    order_index[cid],
                ),
            )
        )
    else:
        ranked = compatible
    summary = {
        "yes_answers": sum(q.answer == "yes" for q in form.questions),
        "no_answers": sum(q.answer == "no" for q in form.questions),
        "unknown_answers": sum(q.answer == "unknown" for q in form.questions),
        "not_needed_answers": sum(q.answer == "not_needed" for q in form.questions),
        "explicit_exclusions": list(form.excluded),
        "matches": len(matches),
        "possible_with_unknown": len(possible_with_unknown),
        "total_compatible": len(compatible),
    }
    return RetrievalResult(
        matches=matches,
        possible_with_unknown=possible_with_unknown,
        ranked_ids=ranked,
        weights=weights_by_id,
        condition_summary=summary,
    )


def retrieve_candidates(
    catalog: CapabilityCatalog,
    form: RequirementForm,
    *,
    external_weights: Mapping[str, Mapping[str, AttributeWeight | Mapping[str, object]]] | None = None,
    valid_weight_keys: Iterable[str] | None = None,
    sort_by_priority: bool = False,
) -> RetrievalResult:
    """Retrieve all compatible candidates using PrediLoom bitmask constraints and external weights."""
    form.validate_attributes(catalog.names, valid_weight_keys=valid_weight_keys)
    matches, possible_with_unknown = _evaluate_binary_constraints(catalog, form)
    return _attach_weights_and_rank(
        catalog,
        form,
        matches,
        possible_with_unknown,
        external_weights,
        sort_by_priority=sort_by_priority,
    )


def direct_filter_requirements(
    catalog: CapabilityCatalog,
    form: RequirementForm,
    *,
    external_weights: Mapping[str, Mapping[str, AttributeWeight | Mapping[str, object]]] | None = None,
    valid_weight_keys: Iterable[str] | None = None,
    sort_by_priority: bool = False,
) -> RetrievalResult:
    """Direct row-by-row requirement filter (equivalent parity check to retrieve_candidates)."""
    form.validate_attributes(catalog.names, valid_weight_keys=valid_weight_keys)
    matches: list[str] = []
    uncertain: list[str] = []
    for profile in catalog.profiles:
        excluded_states = [profile.state(attr) for attr in form.excluded]
        if 1 in excluded_states:
            continue
        indeterminate = None in excluded_states
        rejected = False
        for clause in form.questions:
            if clause.answer in ("unknown", "not_needed"):
                continue
            states = [profile.state(term) for term in clause.terms]
            if clause.operator == "any":
                val = 1 if 1 in states else (None if None in states else 0)
            else:
                val = 0 if 0 in states else (None if None in states else 1)
            expected = int(clause.answer == "yes")
            if val is None:
                indeterminate = True
            elif val != expected:
                rejected = True
                break
        if rejected:
            continue
        if indeterminate:
            if _has_joint_completion(catalog, profile, form):
                uncertain.append(profile.id)
        else:
            matches.append(profile.id)
    return _attach_weights_and_rank(
        catalog,
        form,
        tuple(matches),
        tuple(uncertain),
        external_weights,
        sort_by_priority=sort_by_priority,
    )


def suggest_requirement_questions(
    catalog: CapabilityCatalog,
    form: RequirementForm | None = None,
    *,
    width: int = 3,
    budget: int = 1,
    method: str = "beam",
    objective: str = "pairs",
) -> tuple[Question, ...]:
    """Suggest distinguishing single/compound OR questions to help express needs without forcing a singleton."""
    if catalog.has_theoretical_unknowns:
        active = 0
        res = retrieve_candidates(catalog, form) if form is not None else None
        ids = res.matches if res is not None else catalog.ids
        id_set = set(ids)
        for i, cid in enumerate(catalog.ids):
            if cid in id_set:
                active |= 1 << i
    elif form is not None:
        definite, _ = _evaluate_binary_constraints_mask(catalog, form)
        active = definite
    else:
        active = catalog.matrix.all
    if active.bit_count() < 2 or budget <= 0:
        return ()
    pool = tuple(catalog.matrix.questions(width, active))
    if not pool:
        return ()
    return design(catalog.matrix, pool, budget, active=active, method=method, objective=objective).questions


def _evaluate_binary_constraints_mask(catalog: CapabilityCatalog, form: RequirementForm) -> tuple[int, int]:
    definite = catalog.matrix.all
    possible = catalog.matrix.all
    for clause in form.questions:
        if clause.answer in ("unknown", "not_needed"):
            continue
        yes_mask, indeterminate = catalog.mask_for_clause(clause)
        term_indices = tuple(catalog.index(name) for name in clause.terms)
        if clause.answer == "yes":
            definite = remaining(definite, (Question(term_indices, yes_mask),), (1,))
            possible = remaining(possible, (Question(term_indices, yes_mask | indeterminate),), (1,))
        else:
            definite = remaining(definite, (Question(term_indices, yes_mask | indeterminate),), (0,))
            possible = remaining(possible, (Question(term_indices, yes_mask),), (0,))
    for attr in form.excluded:
        idx = catalog.index(attr)
        unk = catalog.unknown_columns[idx]
        col = catalog.matrix.columns[idx]
        definite = remaining(definite, (Question((idx,), col | unk),), (0,))
        possible = remaining(possible, (Question((idx,), col),), (0,))
    return definite, possible
