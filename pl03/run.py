"""Collect real visual receipts and replay frozen offline query policies."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from .measurement import Measurer, load_visual_modules
from .planning import SIGNATURES, SPANS, coverage, coverage_plan, direct_filter, identify
from .protocol import ROOT, action_menu, load_protocol, write_json


def normalize(value):
    return json.loads(json.dumps(value, allow_nan=False, default=lambda item: item.tolist()))


def comparable(row):
    return {key: value for key, value in row.items() if key != "dependencies"}


def read_cached(path, repeat, order):
    start = perf_counter_ns()
    cache = json.loads(path.read_text())
    load = perf_counter_ns() - start
    for _ in range(repeat):
        start = perf_counter_ns()
        rows = [cache[name] for name in order]
        yield rows, load, perf_counter_ns() - start


def run(evidenweft, visureach, directory, output):
    lock = load_protocol()
    actions = action_menu(lock["declared_action_order"])
    weights = lock["operation_weights"]
    by_name = {q.name: q for q in actions}
    modules = load_visual_modules(evidenweft, visureach)
    _, fixture, cv, np, pillow, *_ = modules
    fixtures = {spec["name"]: spec for spec in fixture.cases()}
    catalog_path = directory / "video_observer_offline060/capability_catalog.json"
    catalog = json.loads(catalog_path.read_text())
    matrix = json.loads((ROOT / "data/pl02/visureach_stage18_pl02.json").read_text())
    requested = ("spatial_relation_evidence.scoped_point_and_group_relations",
                 "spatial_relation_evidence.discrete_relation_evolution",
                 "original_access.direct_pts_delivery", "scope_refinement.amr_time_space_refine")
    catalog_data = {
        "schema": catalog["schema_version"],
        "capabilities": {key: {k: catalog["capabilities"][key][k] for k in (
            "tools", "basis", "preconditions", "provides",
        )} for key in requested},
        "filters": direct_filter(matrix),
    }
    evidence, results, timings = [], [], []
    with TemporaryDirectory(prefix="pl03-media-") as dirname:
        work = Path(dirname)
        for case in lock["cases"]:
            print(f"Measuring {case['id']} ({case['fixture']})", flush=True)
            spec = fixtures[case["fixture"]]
            fixture.generate(work, spec)
            source = work / "media" / case["fixture"] / "source.mp4"
            # Only frames and public goals are available to the policies.
            frames, goals = case["frames"], case["goals"]

            def meter(sharing=True):
                cv.setRNGSeed(0)
                return Measurer(modules, source, frames, lock["stationary_roi_xyxy"], sharing=sharing)

            def timed_measure(measurer, order):
                rows = [normalize(measurer.query(action)) for action in order]
                return rows, dict(measurer.counts), dict(measurer.timing)

            condition_rows = {}
            case_times = {"case": case["id"], "conditions": {}, "strategies": [], "binary": []}
            stable_measurements = None
            for trial in range(lock["timed_replays"]):
                modes = ("cold", "shared") if trial % 2 == 0 else ("shared", "cold")
                for mode in modes:
                    runner = meter(mode == "shared")
                    rows, counts, timer = timed_measure(runner, actions)
                    stable = [comparable(row) for row in rows]
                    if stable_measurements is None:
                        stable_measurements = stable
                    if stable_measurements != stable:
                        raise ValueError(f"Different receipts in {case['id']} {mode}")
                    case_times["conditions"].setdefault(mode, []).append(timer)
                    condition_rows[mode] = counts
            reference = {row["action"]: row for row in stable_measurements}
            cachepath = work / f"{case['id']}-indexed.json"
            cachepath.write_text(json.dumps(reference, sort_keys=True))
            for rows, load, lookup in read_cached(cachepath, lock["timed_replays"], by_name):
                assert rows == stable_measurements
                case_times["conditions"].setdefault("cached", []).append({
                    "load": load, "query_total": lookup,
                })
            condition_rows["cached"] = {"lookup": len(actions)}
            evidence.append({
                "case": case["id"], "fixture": spec, "sha256": runner.source_hash,
                "frame_pts": {span: runner.pts(span) for span in SPANS},
                "frames": frames, "time_base": runner.stream["time_base"],
                "queries": reference, "condition_counts": condition_rows,
            })

            c_runs = []
            for budget in lock["budgets"]:
                for strategy in ("independent", "greedy", "joint", "adaptive"):
                    ledger, rounds = coverage_plan(
                        actions, goals, budget, weights, strategy, lambda action: reference[action.name],
                    )
                    group = [row["action"] for row in ledger]
                    item = {
                        "strategy": strategy, "budget": budget, "questions": len(group),
                        "rounds": rounds, "queries": group, **coverage(ledger, goals),
                    }
                    # Cross all budgets on the measured outcomes, and execute the selected
                    # cap-three group afresh to obtain real plan-specific operation counts.
                    if budget == 3:
                        real_runner = meter()
                        actual, actual_rounds = coverage_plan(
                            actions, goals, budget, weights, strategy,
                            lambda action: comparable(normalize(real_runner.query(action))),
                        )
                        assert actual == ledger and actual_rounds == rounds
                        ops, timer = dict(real_runner.counts), dict(real_runner.timing)
                        item["live_operations"] = ops
                        item["live_base_measurements"] = sum(
                            value for key, value in ops.items()
                            if key.split(":")[0] in {"r0", "r3", "r4", "reference", "phase", "raster", "witness_kernel", "join"}
                        )
                        case_times["strategies"].append({"strategy": strategy, **timer})
                    c_runs.append(item)

            b_runs = []
            captured = {
                span: int(reference[f"raster_{span}"]["evidence"][0]["kind"] == "different")
                for span in SPANS
            }
            for budget in lock["binary_budgets"]:
                for strategy, width in (("greedy", 1), ("joint", 1), ("joint", 3), ("adaptive", 3)):
                    run_result = identify(budget, width, strategy, captured.get)
                    if budget == 3:
                        live = meter()
                        def observe(span):
                            receipt = live.query(by_name[f"raster_{span}"])
                            return int(receipt["evidence"][0]["kind"] == "different")
                        assert identify(budget, width, strategy, observe) == run_result
                        run_result["live_operations"] = dict(live.counts)
                        case_times["binary"].append({
                            "strategy": strategy, "width": width, "budget": budget, **dict(live.timing),
                        })
                    b_runs.append({"strategy": strategy, "width": width, "budget": budget, **run_result})
            # Ground truth is evaluated after all planner runs. The independently
            # generated native input is not available as a plan feature.
            generated, *_ = fixture.frames(spec)
            e, m, l = frames
            truth = tuple(int(not np.array_equal(generated[i], generated[j]))
                          for i, j in ((e, m), (m, l), (e, l)))
            expected = next(name for name, sig in SIGNATURES.items() if sig == truth)
            if "expected_partition" in case and expected != case["expected_partition"]:
                raise ValueError(f"Frozen truth mismatch for {case['id']}")
            for row in b_runs:
                row["true_target_retained"] = expected in row["remaining"]
                row["wrong_exclusion"] = expected not in row["remaining"]
            direction = case.get("expected_direction")
            directions = sorted({row["kind"] for row in reference["r0_em"]["evidence"]})
            results.append({
                "case": case["id"], "need": case["need"], "goals": goals,
                "interpretations_retained": case["explanations"],
                "b_truth": expected, "b": b_runs, "c": c_runs,
                "direction_audit": {"expected_subject_direction": direction,
                                    "scoped_point_directions": directions,
                                    "identity_binding_verified": False},
            })
            timings.append(case_times)
    write_json(output, "catalog.json", catalog_data)
    write_json(output, "evidence.json", evidence)
    write_json(output, "policies.json", results)
    write_json(output, "timing.json", {
        "environment": {"opencv": cv.__version__, "numpy": np.__version__, "pillow": pillow.__version__,
                        "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0]},
        "cases": timings,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("evidenweft", "visureach", "directory", "output"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    args = parser.parse_args()
    run(args.evidenweft.resolve(), args.visureach.resolve(), args.directory.resolve(), args.output)
