"""PrediLoom core binary-identification and uncertainty-handling interfaces.

This package exposes the domain-independent finite binary identification core
from PL-01:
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

Experiment runners (prediloom.experiment, prediloom.summarize), synthetic panel
generators (prediloom.data), and domain adapters (prediloom.domain) remain in
their dedicated submodules.
"""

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

__all__ = [
    "OBJECTIVES",
    "Design",
    "Matrix",
    "Question",
    "adaptive",
    "bounds",
    "compatible",
    "credible_set",
    "design",
    "dominates",
    "evaluate_path",
    "exact",
    "indices",
    "matches",
    "measure",
    "objective_score",
    "partition",
    "partition_scores",
    "path_costs",
    "posterior",
    "refine",
    "remaining",
    "worlds",
]
