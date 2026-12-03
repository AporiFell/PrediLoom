"""Direct capability filtering preserves every row compatible with the task."""

import json

from .joint import ROOT


def filter_capabilities(rows, required, excluded):
    certain, possible = [], []
    for row in rows:
        values = [row["support"][j] for j in required] + [
            None if row["support"][j] is None else 1 - row["support"][j] for j in excluded
        ]
        if 0 in values:
            continue
        (possible if None in values else certain).append(row["id"])
    return {"matches": certain, "possible_with_unknown": possible}


def run():
    data = json.loads((ROOT / "data/pl02/visureach_stage18_pl02.json").read_text())
    names = data["predicates"]
    results = []
    for must, must_not in (
        (("coherent_lk_sift_group_relation",), ()),
        (("coherent_lk_sift_group_relation", "validated_reference_compensated_group_relation"), ()),
        (("exact_native_original_attachment",), ("witnessed_discrete_evolution",)),
        (("exact_native_original_attachment", "witnessed_discrete_evolution"), ()),
    ):
        results.append({
            "required": must, "excluded": must_not,
            **filter_capabilities(data["rows"], tuple(map(names.index, must)), tuple(map(names.index, must_not))),
        })
    return results
