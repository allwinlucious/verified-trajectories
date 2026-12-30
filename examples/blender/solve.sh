#!/usr/bin/env bash
# Asks the verified binaries for the motions of a loop again and records their answers in its answers.json.
#     examples/blender/solve.sh arm        or humanoid, hand or delta; BIN and PROJECT as in examples/run.sh --solve
# The programs that gave the recorded answers are those of commit 3027e4a3: build them there.
set -euo pipefail
cd "$(dirname "$0")/../.."
BIN=${BIN:-/work/rattle/bazel-bin}
case "${1:-}" in
  arm) here=examples/blender folder=build/blender ;;
  humanoid) here=examples/blender/humanoid folder=build/blender-humanoid ;;
  hand) here=examples/blender/hand folder=build/blender-hand ;;
  delta) here=examples/blender/delta folder=build/blender-delta ;;
  *) sed -n '2,4p' "$0"; exit 1 ;;
esac
export_() { docker compose -f examples/docker-compose.yml run --rm -T demo python "$here/export.py" "$@"; }

export_ --requests
docker compose ${PROJECT:+-p "$PROJECT"} run --rm -T -e BIN="$BIN" -e SOLVER="$folder/solver" rattle bash -euc '
  cd "$SOLVER"
  for t in *.txt; do
    p=${t%.txt}
    b="$BIN/$p/${p}_cli"
    "$b" < "$t" > "$p.out"
    echo "$p $(sha256sum < "$b" | cut -d" " -f1)" >> sha256
  done'
export_ --record
