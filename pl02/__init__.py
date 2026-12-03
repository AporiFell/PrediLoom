"""PL-02 algorithmic extensions and domain/experiment modules.

Reusable PL-02 algorithmic interfaces:
- Guarded joint optimization: guarded_design (pl02.joint)
- Query cost & cache-scope accounting: Meter, compatible_mask (pl02.cost)
- Unknown-attribute completion & rule propagation: feasible, posterior_worlds,
  plan, signature (pl02.constraints)
- Budget forecasting & feedback execution: forecast, execute (pl02.budget)
- Direct capability filtering adapter: filter_capabilities (pl02.domain)

Experiment runners (pl02.reproduce, pl02.*.run) and offline visual measurement
harnesses (pl02.vision, pl02.register.mjs) are kept separate from these imports.
"""

from .budget import execute, forecast
from .constraints import feasible, plan, posterior_worlds, signature
from .cost import Meter, compatible_mask
from .domain import filter_capabilities
from .joint import guarded_design

__all__ = [
    "Meter",
    "compatible_mask",
    "execute",
    "feasible",
    "filter_capabilities",
    "forecast",
    "guarded_design",
    "plan",
    "posterior_worlds",
    "signature",
]
