#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
output=${1:-results/pl02}
mode=${2:-synthetic}
python_bin=${PL02_PYTHON:-python3}
if [[ "$mode" != synthetic && "$mode" != --vision ]]; then
  printf '%s\n' 'Usage: ./scripts/reproduce_pl02.sh [output-directory] [--vision]' >&2
  exit 2
fi
"$python_bin" -m unittest discover -s tests -v
"$python_bin" -m pl02.reproduce "$output"
if [[ "$mode" == synthetic ]]; then
  exit 0
fi

temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT

snapshot() {
  local repo=$1 key=$2 folder=$3 revision
  revision=$("$python_bin" -c 'import sys; from pl02.joint import read_lock; print(read_lock()["domain"][sys.argv[1]])' "$key")
  mkdir -p "$temp/$folder" "$temp/$folder.git"
  git -C "$temp/$folder.git" init --bare -q
  git -C "$temp/$folder.git" fetch -q --depth=1 "https://github.com/AporiFell/$repo.git" "$revision"
  [[ "$(git -C "$temp/$folder.git" rev-parse FETCH_HEAD)" == "$revision" ]]
  git -C "$temp/$folder.git" archive "$revision" | tar -x -C "$temp/$folder"
}

snapshot EvidenWeft evidenweft_stage18 ew18
snapshot dsh-visureach visureach_stage18 vr18
snapshot dsh-visureach directory directory
node pl02/register.mjs "$temp/vr18" "$temp/directory" "$output/registration.json"
"$python_bin" -m pl02.vision --evidenweft "$temp/ew18" --visureach "$temp/vr18" --output "$output"
