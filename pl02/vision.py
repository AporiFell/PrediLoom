"""Measure frozen Stage 18 algorithms on generated CR-01 native-clock videos."""

import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import file_digest
import gzip
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from unittest.mock import patch

from .joint import dump, read_lock


def measure_case(candidate, source, runtime, clock, out, enabled):
    out.mkdir()
    manifest = {
        "video_sha256": candidate.digest(source),
        "pool": [row | {"frame_id": str(row["pts"]), "in_catalog": False} for row in clock],
    }
    (out / "manifest.json").write_text(json.dumps(manifest))
    calls = Counter()
    nanoseconds = Counter()

    def instrument(name, original):
        def wrapped(*args, **kwargs):
            label = f"{name}:{args[-1]}" if name == "describe_groups" else name
            calls[label] += 1
            start = perf_counter_ns()
            try:
                return original(*args, **kwargs)
            finally:
                nanoseconds[label] += perf_counter_ns() - start
        return wrapped

    stream = candidate.raster_stream

    def instrument_stream(*args):
        calls["raster_stream"] += 1
        items = iter(stream(*args))
        while True:
            start = perf_counter_ns()
            try:
                value = next(items)
            except StopIteration:
                break
            finally:
                nanoseconds["raster_stream"] += perf_counter_ns() - start
            yield value

    stages = ("source_tracks", "describe_groups", "reference_model", "relation_rows",
              "fit_point_support", "witness_pair", "build")
    with ExitStack() as stack:
        for name in stages:
            stack.enter_context(patch.object(candidate, name, instrument(name, getattr(candidate, name))))
        stack.enter_context(patch.object(candidate, "raster_stream", instrument_stream))
        start = perf_counter_ns()
        candidate.relations(source, runtime, out, out, set(enabled))
        elapsed = perf_counter_ns() - start
    receipt = json.loads((out / "relations-receipt.json").read_text())
    with gzip.open(out / "measurements.json.gz", "rt") as stream:
        comparisons = json.load(stream)["comparisons"]
    for item in comparisons:
        if (r0 := item.get("R0")) is not None:
            calls[f"R0_status:{r0['state']}"] += 1
        if item["reference"]:
            reference = item["reference"]
            status = reference.get("status") or (
                "chosen_reference" if reference.get("chosen") is not None else "reference_unresolved"
            )
            calls[f"R4_status:{status}"] += 1
    return receipt, comparisons, dict(calls), dict(nanoseconds), elapsed


def run(evidenweft, visureach, out):
    lock = read_lock()
    settings = lock["vision"]
    sys.path.insert(0, str(evidenweft / "research/stage18"))
    import candidate
    import fixture
    import cv2
    import numpy
    import PIL

    cv2.setNumThreads(1)
    collected = []
    with TemporaryDirectory(prefix="pl02-metric-") as dirname:
        temp = Path(dirname)
        for case in (s for s in fixture.cases() if s["name"] in settings["fixture_cases"]):
            fixture.generate(temp, case)
            source = temp / "media" / case["name"] / "source.mp4"
            _, clock = fixture.probe(source)
            profiles = {}
            for repeat in range(settings["repeat"]):
                names = list(settings["profiles"])
                for name in names[repeat:] + names[:repeat]:
                    enabled = settings["profiles"][name]
                    cv2.setRNGSeed(0)
                    run_dir = temp / f"{case['name']}-{name}-{repeat}"
                    receipt, rows, calls, elapsed_by_stage, elapsed = measure_case(
                        candidate, source, visureach / "video_observer_offline060",
                        clock, run_dir, enabled,
                    )
                    with (run_dir / "routes.json").open("rb") as handle:
                        routes_sha = file_digest(handle, "sha256").hexdigest()
                    saved = profiles.setdefault(name, {
                        "receipt": receipt, "rows": rows, "calls": calls, "routes_sha": routes_sha,
                        "timings": [], "stage_timings": [],
                    })
                    assert (saved["receipt"], saved["rows"], saved["calls"], saved["routes_sha"]) == (
                        receipt, rows, calls, routes_sha,
                    )
                    saved["timings"].append(elapsed)
                    saved["stage_timings"].append(elapsed_by_stage)
            for arm in ("R3", "R4"):
                expected = [(x["root"], x["arms"][arm]) for x in profiles[arm.lower()]["rows"]]
                for profile in ("joint", "all"):
                    assert expected == [(x["root"], x["arms"][arm]) for x in profiles[profile]["rows"]]
            for saved in profiles.values():
                saved.pop("rows")
                saved["median_ns"] = median(saved["timings"])
            collected.append({
                "fixture": case, "isolated_joint_output_equality": True,
                "profiles": profiles,
            })
    dump(out, "vision.json", {
        "sources": lock["domain"], "cases": collected,
        "toolchain": {"opencv": cv2.__version__, "numpy": numpy.__version__, "pillow": PIL.__version__,
                      "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0]},
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidenweft", type=Path, required=True)
    parser.add_argument("--visureach", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.evidenweft.resolve(), args.visureach.resolve(), args.output)
