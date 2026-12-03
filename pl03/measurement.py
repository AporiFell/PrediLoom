"""On-demand measurements from frozen CR-01–03 and Stage 18 dependencies."""

from collections import Counter
from hashlib import sha256
import sys
from time import perf_counter_ns

from .protocol import Action


def load_visual_modules(evidenweft, visureach):
    sys.path[:0] = [
        str(evidenweft / "research/stage18"),
        str(visureach / "video_observer_offline060/python"),
        str(visureach / "video_observer_offline060/vendor/P2_24"),
    ]
    import candidate
    import fixture
    import cv2
    import numpy
    import PIL
    from local_observation import correspond, fit
    from p1.core import Parameters, pair_metrics

    cv2.setNumThreads(1)
    cv2.setRNGSeed(0)
    return candidate, fixture, cv2, numpy, PIL, correspond, fit, Parameters, pair_metrics


class Measurer:
    def __init__(self, modules, source, frames, roi, *, sharing=True):
        self.c, fixture, self.cv, self.np, _, self.correspond, self.fit, params, self.pair_metrics = modules
        self.source = source
        self.stream, self.clock = fixture.probe(source)
        self.params = params()
        self.source_hash = self.c.digest(source)
        self.roi = roi
        e, m, l = frames
        self.scopes = {"em": (e, m), "ml": (m, l), "el": (e, l)}
        self.cache = {}
        self.features = {}
        self.counts = Counter()
        self.timing = Counter()
        self.sharing = sharing
        self.dependencies = set()

    def memo(self, name, compute):
        self.dependencies.add(name)
        if name not in self.cache:
            start = perf_counter_ns()
            self.cache[name] = compute()
            self.timing[name] += perf_counter_ns() - start
            self.counts[name] += 1
        return self.cache[name]

    def raster_bank(self):
        size = (self.stream["width"], self.stream["height"])
        return self.memo("decode", lambda: tuple(self.c.raster_stream(self.source, size, len(self.clock))))

    def grays(self):
        return self.memo("gray", lambda: tuple(
            self.cv.cvtColor(frame, self.cv.COLOR_BGR2GRAY) for frame in self.raster_bank()
        ))

    def root(self, span):
        return self.source_hash + ":" + self.stream["time_base"] + ":" + ":".join(
            str(self.clock[i]["pts"]) for i in self.scopes[span]
        )

    def pts(self, span):
        return [self.clock[i]["pts"] for i in self.scopes[span]]

    def phase(self, span):
        def compute():
            i, j = self.scopes[span]
            gray = self.grays()
            return self.pair_metrics(gray[i], gray[j], self.params)
        return self.memo(f"phase:{span}", compute)

    def tracks(self, span):
        def compute():
            i, j = self.scopes[span]
            previous = set(self.features)
            elapsed = self.clock[j]["seconds"] - self.clock[i]["seconds"]
            tracked = self.c.source_tracks(self.grays(), i, j, self.features, self.correspond, elapsed)
            for kind, _ in self.features.keys() - previous:
                self.counts[f"feature_cache_fill:{kind}"] += 1
            return tracked
        return self.memo(f"tracks:{span}", compute)

    def groups(self, span):
        def compute():
            a, b, error, methods, _ = self.tracks(span)
            return self.c.describe_groups(a, b, error, methods, "coherent")
        return self.memo(f"groups:{span}", compute)

    def reference(self, span):
        def compute():
            a, b, *_ = self.tracks(span)
            i, j = self.scopes[span]
            gray = self.grays()
            adapter = self.c.phase_adapter(lambda *_: self.phase(span), self.params)
            return self.c.reference_model(a, b, gray[i].shape, gray[i], gray[j], adapter)
        return self.memo(f"reference:{span}", compute)

    def group_records(self, arm, span):
        def compute():
            a, b, error, methods, counts = self.tracks(span)
            groups = self.groups(span)
            active = len(a) and self.np.count_nonzero(self.np.linalg.norm(b - a, axis=1) >= 1.65) >= 3
            reference, hulls = None, None
            if arm == "R4" and active:
                reference, hulls = self.reference(span)
            rows = self.c.relation_rows(groups, a, b, reference, hulls, self.fit) if active else []
            used = {i for group in groups for i in group["points"]}
            i, j = self.scopes[span]
            return {
                "pts": self.pts(span), "frame_indices": [i, j],
                "root": self.root(span) + ":cr02_correspondence",
                "arms": {arm: rows}, "groups": {"coherent": groups},
                "points": {str(k): [a[k].tolist(), b[k].tolist(), int(methods[k]), float(error[k])]
                           for k in sorted(used)},
                "reference": reference or {}, "correspondence": counts,
            }
        return self.memo(f"{arm.lower()}:{span}", compute)

    def scoped(self, positions):
        x0, y0, x1, y1 = self.roi
        return all(x0 <= x < x1 and y0 <= y < y1 for phase in positions for x, y in phase)

    def row_evidence(self, item, arm, span):
        records = []
        groups = item["groups"]["coherent"]
        for row in item["arms"][arm]:
            support = [groups[k] for k in row["groups"]]
            coords = [[g[field] for g in support] for field in ("before", "after")]
            if self.scoped(coords):
                records.append({
                    "goal": f"group_{span}", "kind": row["relation"], "arm": arm,
                    "scope": row["scope"], "root": item["root"], "pts": item["pts"],
                    "support": coords, "groups": row["groups"], "reference": row["reference"],
                })
        return records

    def query(self, action: Action):
        if not self.sharing:
            self.cache.clear()
            self.features.clear()
        self.dependencies.clear()
        start = perf_counter_ns()
        kind, span = action.name.split("_", 1)
        evidence, status, details = [], {}, {}
        if kind == "raster":
            def compare():
                bank = self.raster_bank()
                first, second = (bank[i] for i in self.scopes[span])
                return bool(self.np.array_equal(first, second)), [
                    sha256(frame.tobytes()).hexdigest() for frame in (first, second)
                ]
            equal, hashes = self.memo(f"raster:{span}", compare)
            status[f"raster_{span}"] = True
            evidence.append({"goal": f"raster_{span}", "root": self.root(span) + ":native_raster",
                             "pts": self.pts(span), "kind": "equal" if equal else "different", "sha256": hashes})
        elif kind == "phase":
            result = self.phase(span)
            status["image_shift"] = True if result["motion_supported"] else None
            details = result
            if status["image_shift"]:
                evidence.append({"goal": "image_shift", "root": self.root(span) + ":phase",
                                 "pts": self.pts(span), "kind": "accepted_translation", "measurement": result})
        elif kind == "r0":
            def compare():
                i, j = self.scopes[span]
                gray = self.grays()
                return self.c.fit_point_support(gray[i], gray[j])
            state, rows = self.memo(f"r0:{span}", compare)
            details = {"state": state, "upstream_rows": len(rows)}
            for row in rows:
                if self.scoped((row["before"], row["after"])):
                    evidence.append({"goal": "distance", "root": self.root(span) + ":cr01_point_pair",
                                     "pts": self.pts(span), "kind": row["change"], "measurement": row})
            status["distance"] = True if evidence else None
        elif kind in ("r3", "r4"):
            item = self.group_records(kind.upper(), span)
            evidence.extend(self.row_evidence(item, kind.upper(), span))
            details = {"correspondence": item["correspondence"], "upstream_rows": len(item["arms"][kind.upper()])}
            status[f"group_{span}"] = True if evidence else None
            if kind == "r4":
                chosen = item["reference"].get("chosen")
                details["reference_status"] = item["reference"].get("status", "unresolved")
                status["reference"] = True if chosen is not None else None
                if chosen is not None:
                    evidence.append({"goal": "reference", "root": self.root(span) + ":reference_model",
                                     "pts": self.pts(span), "kind": "heldout_reference", "measurement": chosen})
        elif kind == "e":
            items = [self.group_records("R3", edge) for edge in ("em", "ml")]
            observations = []
            for edge, item in zip(("em", "ml"), items, strict=True):
                scoped_rows = self.row_evidence(item, "R3", edge)
                evidence.extend(scoped_rows)
                status[f"group_{edge}"] = True if scoped_rows else None
                valid_groups = {tuple(row["groups"]) for row in scoped_rows}

                def witness():
                    rows = [row for row in self.c.item_observations(item, "R3")
                            if tuple(row["groups"]) in valid_groups]
                    if rows:
                        self.counts[f"witness_kernel:{edge}"] += 1
                        self.c.witness_pair(item, self.grays(), rows)
                    return rows
                observations.extend(self.memo(f"witness:{edge}", witness))
            routes = self.memo("join", lambda: self.c.build(observations))
            for row in routes["chains"]:
                if row["pts"] == self.pts("em") + self.pts("ml")[1:]:
                    evidence.append({"goal": "evolution", "roots": row["roots"], "pts": row["pts"],
                                     "kind": row["states"], "shared_point_counts": row["shared_point_counts"]})
            status["evolution"] = True if any(row["goal"] == "evolution" for row in evidence) else None
            details = {"support_rows": len(observations), "witnessed": sum(row["witnessed"] for row in observations)}
        else:
            raise ValueError(f"Unknown action: {action.name}")
        self.timing["query_total"] += perf_counter_ns() - start
        return {"action": action.name, "status": status, "evidence": evidence,
                "details": details, "dependencies": sorted(self.dependencies)}
