#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
output=${1:-results/pl01}
export MPLCONFIGDIR="${MPLCONFIGDIR:-${TMPDIR:-/tmp}/prediloom-matplotlib}"
python3 -m unittest discover -s tests -v
python3 -m prediloom.experiment --output "$output"
python3 -m prediloom.domain --output "$output"
python3 -m prediloom.summarize --output "$output"
