#!/usr/bin/env bash
# Asks the verified binaries for the motions of the cycle again and records their answers in answers.json.
#     examples/blender/solve.sh        BIN and PROJECT as in examples/run.sh --solve
set -euo pipefail
cd "$(dirname "$0")/../.."
BIN=${BIN:-/work/rattle/bazel-bin}
export_() { docker compose -f examples/docker-compose.yml run --rm -T demo python examples/blender/export.py "$@"; }

export_ --requests
docker compose ${PROJECT:+-p "$PROJECT"} run --rm -T -e BIN="$BIN" rattle bash -euc '
  cd build/blender/solver
  for t in *.txt; do
    p=${t%.txt}
    b="$BIN/$p/${p}_cli"
    "$b" < "$t" > "$p.out"
    echo "$p $(sha256sum < "$b" | cut -d" " -f1)" >> sha256
  done'
export_ --record
