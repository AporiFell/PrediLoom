"""External dynamic attribute weights, three-valued logic, and utility scoring.

This module accepts externally measured attribute counts and weights without
computing domain measurements itself and without modifying theoretical binary
capabilities. Empty denominators (n == 0) always yield weight=None and
interval=None rather than defaulting to zero. Compound attributes prioritize
actual joint measurements supplied by the external system and never assume
marginal independence.
"""

from dataclasses import dataclass
from typing import Iterable, Mapping


@dataclass(frozen=True)
class AttributeWeight:
    """Externally supplied attribute measurement summary for one scope."""

    n: int
    passed: int
    failed: int
    unknown: int
    weight: float | None
    interval: tuple[float, float] | None
    theory: bool | None = None
    scope: object = None
    source: str | None = None
    refs: tuple[str, ...] = ()

    def compact_dict(self) -> dict:
        """Return compact counts and confirmed weight for progressive summaries."""
        return {
            "pass": self.passed,
            "fail": self.failed,
            "unknown": self.unknown,
            "n": self.n,
            "weight": self.weight,
        }

    def full_dict(self) -> dict:
        """Return complete weight metadata including interval, theory, and provenance."""
        payload = {
            "n": self.n,
            "pass": self.passed,
            "fail": self.failed,
            "unknown": self.unknown,
            "weight": self.weight,
            "interval": list(self.interval) if self.interval is not None else None,
        }
        if self.theory is not None:
            payload["theory"] = self.theory
        if self.scope is not None:
            payload["scope"] = self.scope
        if self.source is not None:
            payload["source"] = self.source
        if self.refs:
            payload["refs"] = list(self.refs)
        return payload


def make_weight(
    passed: int,
    failed: int,
    unknown: int = 0,
    *,
    theory: bool | None = None,
    scope: object = None,
    source: str | None = None,
    refs: Iterable[str] = (),
) -> AttributeWeight:
    """Construct an AttributeWeight from verified pass/fail/unknown counts."""
    if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in (passed, failed, unknown)):
        raise ValueError("expected nonnegative integer counts for passed, failed, and unknown")
    n = passed + failed + unknown
    if n == 0:
        weight = None
        interval = None
    else:
        weight = passed / n
        interval = (passed / n, (passed + unknown) / n)
    return AttributeWeight(
        n=n,
        passed=passed,
        failed=failed,
        unknown=unknown,
        weight=weight,
        interval=interval,
        theory=theory,
        scope=scope,
        source=source,
        refs=tuple(refs),
    )


def weight_from_observations(
    item_ids: Iterable[object],
    values: Mapping[object, bool | None],
    *,
    theory: bool | None = None,
    scope: object = None,
    source: str | None = None,
    refs: Iterable[str] = (),
) -> AttributeWeight:
    """Summarize deduplicated external observations (True/False/None) into an AttributeWeight."""
    deduped = list(dict.fromkeys(item_ids))
    passed = 0
    failed = 0
    unknown = 0
    for item_id in deduped:
        val = values[item_id]
        if val is True:
            passed += 1
        elif val is False:
            failed += 1
        elif val is None:
            unknown += 1
        else:
            raise ValueError(f"observation value must be True, False, or None; got {val!r}")
    return make_weight(
        passed,
        failed,
        unknown,
        theory=theory,
        scope=scope,
        source=source,
        refs=refs,
    )


def coerce_weight(
    raw: AttributeWeight | Mapping[str, object],
    *,
    theory: bool | None = None,
    default_scope: object = None,
    default_source: str | None = None,
) -> AttributeWeight:
    """Normalize an AttributeWeight or external mapping while preserving None for empty n."""
    if isinstance(raw, AttributeWeight):
        if theory is None and default_scope is None and default_source is None:
            return raw
        return AttributeWeight(
            n=raw.n,
            passed=raw.passed,
            failed=raw.failed,
            unknown=raw.unknown,
            weight=raw.weight,
            interval=raw.interval,
            theory=raw.theory if raw.theory is not None else theory,
            scope=raw.scope if raw.scope is not None else default_scope,
            source=raw.source if raw.source is not None else default_source,
            refs=raw.refs,
        )
    if not isinstance(raw, Mapping):
        raise TypeError("expected AttributeWeight or mapping")
    passed = raw.get("pass", raw.get("passed"))
    unknown = raw.get("unknown", 0)
    failed = raw.get("fail", raw.get("failed"))
    n = raw.get("n")
    if passed is None:
        raise ValueError("external weight record must include 'pass' or 'passed'")
    if failed is None:
        if n is None:
            raise ValueError("external weight record must include 'fail'/'failed' or 'n'")
        failed = n - passed - unknown
    elif n is None:
        n = passed + failed + unknown
    if passed + failed + unknown != n:
        raise ValueError("inconsistent counts: passed + failed + unknown != n")
    record = make_weight(
        passed,
        failed,
        unknown,
        theory=raw.get("theory", theory),
        scope=raw.get("scope", default_scope),
        source=raw.get("source", default_source),
        refs=raw.get("refs", raw.get("context_roots", ())),
    )
    if "weight" in raw and raw["weight"] is not None:
        if record.n == 0:
            raise ValueError("empty denominator (n == 0) must not carry a numeric weight")
        if abs(float(raw["weight"]) - record.weight) > 1e-12:
            raise ValueError("supplied weight does not match passed / n")
    if "interval" in raw and raw["interval"] is not None:
        if record.n == 0:
            raise ValueError("empty denominator (n == 0) must not carry a numeric interval")
        lo, hi = raw["interval"]
        if abs(float(lo) - record.interval[0]) > 1e-12 or abs(float(hi) - record.interval[1]) > 1e-12:
            raise ValueError("supplied interval does not match [passed / n, (passed + unknown) / n]")
    return record


def compose_three_valued(left: bool | None, right: bool | None, operator: str = "and") -> bool | None:
    """Strong Kleene three-valued composition over True, False, and None."""
    for val in (left, right):
        if val is not None and not isinstance(val, bool):
            raise ValueError(f"expected bool or None, got {val!r}")
    if operator == "and":
        if left is False or right is False:
            return False
        if left is True and right is True:
            return True
        return None
    if operator == "or":
        if left is True or right is True:
            return True
        if left is False and right is False:
            return False
        return None
    raise ValueError(f"unknown logical operator: {operator}")


def resolve_attribute_weights(
    external_weights: Mapping[str, AttributeWeight | Mapping[str, object]] | None,
    targets: Iterable[str],
    *,
    theory_map: Mapping[str, bool] | None = None,
    default_scope: object = None,
    default_source: str | None = None,
) -> dict[str, AttributeWeight]:
    """Attach externally measured weights for requested single or compound targets.

    Compound targets are only populated when the external system provides actual
    joint measurements under that target key; marginal weights are never multiplied
    under an independence assumption.
    """
    if not external_weights:
        return {}
    resolved: dict[str, AttributeWeight] = {}
    for target in targets:
        if target in external_weights:
            theory = theory_map[target] if theory_map and target in theory_map else None
            resolved[target] = coerce_weight(
                external_weights[target],
                theory=theory,
                default_scope=default_scope,
                default_source=default_source,
            )
    return resolved


def score_candidate(
    weights: Mapping[str, AttributeWeight],
    targets: Iterable[str],
    *,
    priorities: Mapping[str, float] | None = None,
) -> tuple[float, int, int]:
    """Compute priority-weighted ranking key without treating weight=None as zero.

    Returns (utility_score, measured_count, -missing_or_empty_count).
    """
    priorities = priorities or {}
    utility = 0.0
    measured = 0
    total = 0
    for target in targets:
        total += 1
        item = weights.get(target)
        if item is not None and item.weight is not None:
            utility += float(priorities.get(target, 1.0)) * item.weight
            measured += 1
    return (utility, measured, -(total - measured))
