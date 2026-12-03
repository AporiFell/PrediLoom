"""Frozen inputs and declared capabilities available to planners."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_protocol():
    doc = json.loads((ROOT / "config/PL03_EVALUATION_LOCK.json").read_text())
    for name, digest in doc["history"].items():
        if sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen artifact changed: {name}")
    return doc


def write_json(output, name, data):
    output.mkdir(parents=True, exist_ok=True)
    (output / name).write_text(
        json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )


@dataclass(frozen=True)
class Action:
    name: str
    provides: frozenset
    operations: frozenset


def action_menu(order):
    lookup = {}
    for span in ("em", "ml", "el"):
        def put(kind, goals, phases):
            name = f"{kind}_{span}"
            lookup[name] = Action(name, frozenset(goals), frozenset({"decode", *(
                f"{stage}:{span}" for stage in phases
            )}))
        put("r0", ("distance",), ("r0",))
        put("r3", (f"group_{span}",), ("tracks", "groups", "r3"))
        put("r4", (f"group_{span}", "reference"), ("tracks", "groups", "reference", "r4"))
        put("phase", ("image_shift",), ("phase",))
        put("raster", (f"raster_{span}",), ("raster",))
    operations = {"decode", "join"} | {
        f"{stage}:{span}" for stage in ("tracks", "groups", "r3", "witness") for span in ("em", "ml")
    }
    lookup["e_r3"] = Action("e_r3", frozenset({"group_em", "group_ml", "evolution"}), frozenset(operations))
    return tuple(lookup[name] for name in order)
