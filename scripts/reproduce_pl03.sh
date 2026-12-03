#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
output=${1:-results/pl03}
python_bin=${PL03_PYTHON:-python3}
export PYTHONDONTWRITEBYTECODE=1
"$python_bin" -m unittest discover -s tests -v
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT

snapshot() {
  local repo=$1 key=$2 folder=$3 revision
  revision=$("$python_bin" -c 'import sys; from pl03.protocol import load_protocol; print(load_protocol()["source_commits"][sys.argv[1]])' "$key")
  mkdir -p "$temp/$folder" "$temp/$folder.git"
  git -C "$temp/$folder.git" init --bare -q
  git -C "$temp/$folder.git" fetch -q --depth=1 "https://github.com/AporiFell/$repo.git" "$revision"
  [[ "$(git -C "$temp/$folder.git" rev-parse FETCH_HEAD)" == "$revision" ]]
  git -C "$temp/$folder.git" archive "$revision" | tar -x -C "$temp/$folder"
}

snapshot EvidenWeft evidenweft_stage18 ew18
snapshot dsh-visureach visureach_stage18 vr18
snapshot dsh-visureach directory directory
mkdir -p "$output"
node pl02/register.mjs "$temp/vr18" "$temp/directory" "$output/registration.json"
"$python_bin" -m pl03.run --evidenweft "$temp/ew18" --visureach "$temp/vr18" --directory "$temp/directory" --output "$output"
node pl03/routes.mjs "$temp/vr18" "$output/evidence.json" "$output"
