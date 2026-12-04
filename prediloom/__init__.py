"""PrediLoom core binary-identification, uncertainty, and requirement-retrieval interfaces.

This package exposes two distinct, pure-stdlib layers:
1. Single-target finite binary identification (PL-01):
   - Candidate matrix & bitmask helpers: Matrix, indices
   - Predicate generation: Question (with Matrix.question / Matrix.questions)
   - Distinguishability analysis: refine, partition, measure, bounds,
     partition_scores, objective_score, OBJECTIVES
   - Query group optimization: Design, design, exact, dominates
   - Multi-round querying: adaptive
   - Answer constraints & candidate updates: remaining
   - Unknown attributes, rule propagation & noisy priors:
     matches, worlds, compatible, posterior, credible_set
   - Query evaluation cost accounting: evaluate_path, path_costs
2. Multi-solution structured requirement retrieval, dynamic weights, and
   progressive disclosure (PL-04):
   - Requirement retrieval: CapabilityProfile, CapabilityCatalog,
     RequirementClause, RequirementForm, RetrievalResult,
     retrieve_candidates, direct_filter_requirements, suggest_requirement_questions
   - External dynamic weights: AttributeWeight, make_weight,
     weight_from_observations, compose_three_valued, resolve_attribute_weights,
     score_candidate
   - Progressive disclosure: ScopeBinding, DisclosureSession, ProgressiveRequirementView

Experiment runners (prediloom.experiment, prediloom.summarize), synthetic panel
generators (prediloom.data), and domain adapters (prediloom.domain) remain in
their dedicated submodules.
"""

from .disclosure import DisclosureSession, ProgressiveRequirementView, ScopeBinding
from .model import (
    Matrix,
    Question,
    bounds,
    evaluate_path,
    indices,
    measure,
    partition,
    path_costs,
    refine,
    remaining,
)
from .retrieval import (
    CapabilityCatalog,
    CapabilityProfile,
    RequirementClause,
    RequirementForm,
    RetrievalResult,
    direct_filter_requirements,
    retrieve_candidates,
    suggest_requirement_questions,
)
from .search import (
    OBJECTIVES,
    Design,
    adaptive,
    design,
    dominates,
    exact,
    objective_score,
    partition_scores,
)
from .uncertainty import (
    compatible,
    credible_set,
    matches,
    posterior,
    worlds,
)
from .weights import (
    AttributeWeight,
    compose_three_valued,
    make_weight,
    resolve_attribute_weights,
    score_candidate,
    weight_from_observations,
)

__all__ = [
    "OBJECTIVES",
    "AttributeWeight",
    "CapabilityCatalog",
    "CapabilityProfile",
    "Design",
    "DisclosureSession",
    "Matrix",
    "ProgressiveRequirementView",
    "Question",
    "RequirementClause",
    "RequirementForm",
    "RetrievalResult",
    "ScopeBinding",
    "adaptive",
    "bounds",
    "compatible",
    "compose_three_valued",
    "credible_set",
    "design",
    "direct_filter_requirements",
    "dominates",
    "evaluate_path",
    "exact",
    "indices",
    "make_weight",
    "matches",
    "measure",
    "objective_score",
    "partition",
    "partition_scores",
    "path_costs",
    "posterior",
    "refine",
    "remaining",
    "resolve_attribute_weights",
    "retrieve_candidates",
    "score_candidate",
    "suggest_requirement_questions",
    "weight_from_observations",
    "worlds",
]
