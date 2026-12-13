"""Optional next actions for a finite laboratory task. No IO, tool execution or production policy."""
from dataclasses import dataclass
from fractions import Fraction

from pl02.domain import filter_capabilities
from pl03.planning import select


@dataclass(frozen=True)
class Need:
    """Human-normalized request. The caller separately binds authorization, clock and ROI."""
    kind: str
    at: int | None = None
    caption_hint: bool = False

    def __post_init__(self):
        if self.kind not in {"first", "exists", "point", "compare", "speech", "identity", "click", "persistence"}:
            raise ValueError("clarify the predicate")
        if self.kind in {"point", "compare"}:
            if type(self.at) is not int:
                raise ValueError("clarify the exact PTS")
        elif self.at is not None:
            raise ValueError("unexpected point")


@dataclass(frozen=True)
class View:
    ticks: tuple[int, ...]  # authorised source clock in requested half-open bounds
    time_base: str
    unseen: tuple[int, ...]
    status: str
    reason: str
    witness: int | None = None
    subtitle: str = "not_checked"
    cue: tuple[int, ...] = ()
    asr: str = "not_checked"
    changes: tuple[int, ...] | None = None  # None = untried, () = no usable lead
    failed: tuple[str, ...] = ()
    analysis_roi: tuple[int, int, int, int] | None = None


# Hand-audited for the pinned tools/list. Missing profiles mean unmodelled, not impossible.
# Input fields are required by the adapter, even if the public schema makes some optional.
PROFILES = {
    "delivery_request": ({"original", "exact"}, {"pts", "reason"}),
    "source_resample": ({"original", "interval"}, {"start", "end", "count", "reason"}),
    "video_text_search": ({"subtitle", "asr"}, {"channel", "query", "start", "end"}),
    "evidence_search": ({"bracket", "roi_filter"}, {"dimension", "start", "end", "page_size", "xywh_analysis"}),
    "change_search": ({"bracket"}, {"dimension", "start", "end", "page_size"}),
    "claim_verify": ({"integrity"}, {"evidence_ids"}),
    "observation_review": ({"audit"}, {"final_claims"}),
    "evidence_detail": ({"saved_field"}, {"result_ref", "path"}),
    "evidence_crop": ({"region"}, {"evidence_id", "native_xywh", "reason"}),
    "visual_compare": ({"measurement"}, {"pts_a", "pts_b"}),
    "relation_figure2": ({"measurement", "region"}, {"pts", "regions_native"}),
    "change_recheck": ({"refinement"}, {"trigger_result_ref", "trigger_id", "start", "end", "fps"}),
}


def discover(tools, goals, *, unavailable=(), uncertain=()):
    """Preserve all definite and possible capabilities, then let the caller decide."""
    rows = []
    for name, (provides, fields) in PROFILES.items():
        entry = tools.get(name)
        if not entry or name in unavailable:
            continue
        schema = entry["inputSchema"]
        if not fields <= schema["properties"].keys() or not set(schema.get("required", ())) <= fields:
            continue
        known = None if not entry.get("description") or name in uncertain else 1
        rows.append({"id": name, "support": [known, *(int(g in provides) for g in goals)]})
    return filter_capabilities(rows, tuple(range(len(goals)+1)), ())


@dataclass(frozen=True)
class Offer:
    tool: str
    args: dict
    why: str
    provides: frozenset[str]
    operations: frozenset[str]


@dataclass(frozen=True)
class Advice:
    decision: str
    why: str
    choice: Offer | None = None
    alternatives: tuple[Offer, ...] = ()


def spread(ticks, n=4):
    """Spread a single batch over the remaining discrete addresses, never invent a PTS."""
    if len(ticks) <= n:
        return ticks
    return tuple(ticks[round(i*(len(ticks)-1)/(n-1))] for i in range(n))


def advise(need, view, tools, *, use_changes=True, reread=None, paused=False):
    """Propose one reversible step. An operator may instead choose a different action or stop."""
    if not view.ticks or any(t not in view.ticks for t in view.unseen):
        raise ValueError("invalid scope")
    if any(t is not None and t not in view.ticks for t in (need.at, view.witness, reread)):
        raise ValueError("out of scope")
    if paused:
        return Advice("pause", "interrupted, preserve unresolved obligations")
    if reread is None and view.status != "unknown":
        terminal = {
            "exists": {"present", "absent_on_frame_set"},
            "first": {"first", "absent_on_frame_set"},
            "point": {"stored", "draft"},
            "compare": {"agreement", "conflict"},
        }
        if view.status not in terminal.get(need.kind, set()):
            return Advice("stop_unknown", "non-evidential status")
        if view.status == "absent_on_frame_set":
            if view.unseen or view.witness is not None:
                raise ValueError("incomplete negative")
        elif view.witness is None or view.witness in view.unseen:
            raise ValueError("missing witness")
        elif need.kind == "first" and any(t < view.witness for t in view.unseen):
            raise ValueError("incomplete prefix")
        elif need.at is not None and view.witness != need.at:
            raise ValueError("wrong point")
        elif need.kind == "compare" and (view.subtitle != "cue" or need.at not in view.cue):
            raise ValueError("unpaired channels")
        return Advice("stop_supported", view.reason)
    if reread is None and need.kind in ("identity", "click", "persistence"):
        return Advice("stop_unknown", view.reason)

    def can(*goals):
        return discover(tools, goals, unavailable=view.failed)["matches"]

    options = []
    goals = {"inspect"}
    tick = Fraction(view.time_base)
    span = dict(start=float(view.ticks[0]*tick), end=float(view.ticks[-1]*tick))

    def offer(name, args, why, benefit, cost):
        options.append(Offer(name, args, why, frozenset(benefit), frozenset([cost])))

    remaining = view.unseen
    decision = "continue"
    if reread is not None:
        remaining = (reread,)
        decision = "recheck"
        why = "explicit independent reread"
    elif need.kind == "speech":
        if view.asr == "not_checked" and can("asr"):
            offer("video_text_search", dict(channel="asr", query="saved", **span),
                  "check the requested audio channel independently", {"inspect"}, "track")
        remaining = ()
    elif need.at is not None:
        remaining = (need.at,) if need.at in remaining else ()
        why = "inspect the requested point only"
    elif need.kind == "first" and view.witness is not None:
        remaining = tuple(t for t in remaining if t < view.witness)
        decision = "recheck"
        why = "resolve the unseen prefix before calling this the first occurrence"
    else:
        why = "sample remaining gaps without excluding unsignalled frames"
        if view.subtitle != "not_checked" or view.changes is not None:
            decision = "recheck"

    if (reread is None and view.subtitle == "not_checked" and can("subtitle")
            and (need.kind == "compare" or remaining and need.caption_hint and need.kind in {"first", "exists"})):
        goals.add("locate")
        offer("video_text_search", dict(channel="subtitle", query="saved", **span),
              "compare a timed statement" if need.kind == "compare" else "locate a possible interval",
              {"locate"}, "track")

    if remaining and can("exact", "original") and can("integrity"):
        selected = remaining
        if need.kind in ("first", "exists") and reread is None and view.witness is None:
            local = tuple(t for t in remaining if t in view.cue)
            if local:
                selected, why = local, "inspect the nominal subtitle intersection"
            elif view.changes is not None:
                leads = tuple(t for t in remaining if t in view.changes)
                if leads:
                    selected, why = leads, "inspect measured endpoints, still hypotheses"
            elif (use_changes and len(remaining) > 4 and can("bracket")
                  and not any(o.tool == "video_text_search" for o in options)):
                goals.add("locate")
                params = dict(**span, dimension="D2", page_size=4)
                if view.analysis_roi and can("roi_filter"):
                    offer("evidence_search", dict(**params, xywh_analysis=list(view.analysis_roi)),
                          "look for local changes in the wider authorized window", {"locate"}, "index")
                if "change_search" in can("bracket"):
                    offer("change_search", params, "look for comparison endpoints without a spatial filter",
                          {"locate"}, "index")
        offer("delivery_request", dict(pts=list(spread(selected)), reason=why),
              why, {"inspect"}, "verified_batch")

    if not options:
        return Advice("stop_unknown", view.reason if not remaining else "no verified read available")
    # Historical PL-03 one-step selector, ordinal preferences only. This resets on every decision.
    best, = select(options, goals, 1, {"index": 1, "track": 2, "verified_batch": 3}, method="joint")
    return Advice(decision, best.why, best, tuple(o for o in options if o is not best))
