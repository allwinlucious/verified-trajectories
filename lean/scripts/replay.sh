#!/usr/bin/env bash
# Sends every declaration of the compiled Trajectories modules through Lean's kernel again, with
# `leanchecker` from the toolchain that lean-toolchain names. Run it after `lake build`. What this does and
# does not guarantee is in docs/lean-gates.md. scripts/test_replay.sh tests it.
#
#   scripts/replay.sh           replays the Trajectories modules; what they import is taken as it is
#   scripts/replay.sh --fresh   then also replays everything they import, Mathlib included: much memory
#
# REPLAY_JOBS modules are replayed at a time (as many as there are processors, at most 4).
set -euo pipefail
export LC_ALL=C
cd "$(dirname "$0")/.."

case "${1-}" in
  "" | --fresh) ;;
  *) echo "usage: scripts/replay.sh [--fresh]" >&2; exit 2 ;;
esac

if ! lake build --no-build > /dev/null 2>&1; then
  echo "::error::the compiled files are not those of the sources: run lake build" >&2
  exit 1
fi

# Only the modules named Trajectories are replayed, so the project must have compiled no others.
others=$(cd .lake/build/lib/lean && find . -name '*.olean' ! -path './Trajectories.olean' ! -path './Trajectories/*')
if [[ -n $others ]]; then
  echo "::error::compiled modules that are not replayed: $(tr '\n' ' ' <<< "$others")" >&2
  echo "If their sources are gone, remove .lake/build and build again." >&2
  exit 1
fi

lake env lean --run scripts/CheckRoot.lean

# Every module that has a source or a compiled file, one leanchecker process each: one process for all of
# them keeps every module's environment and needs many gigabytes.
modules=$( {
  find Trajectories -name '*.lean' 2> /dev/null || true
  (cd .lake/build/lib/lean && find Trajectories -name '*.olean' 2> /dev/null) || true
} | sed 's/\.o\{0,1\}lean$//; s#/#.#g' | sort -u)
if [[ -z $modules ]]; then
  echo "::error::no modules to replay (count 0)" >&2
  exit 1
fi
jobs=${REPLAY_JOBS:-$(nproc 2> /dev/null || getconf _NPROCESSORS_ONLN 2> /dev/null || sysctl -n hw.ncpu 2> /dev/null || echo 4)}
if ((jobs > 4)); then jobs=4; fi
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT
xargs -P "$jobs" -n 1 sh -c 'lake env leanchecker -v "$1" > "$0/$1.log" 2>&1 || touch "$0/$1.failed"' "$logs" \
  <<< "$modules"

count=0
failed=
for module in $modules; do
  cat "$logs/$module.log"
  if [[ -e $logs/$module.failed ]] || ! grep -qxF "replaying $module" "$logs/$module.log"; then
    failed="$failed $module"
  fi
  count=$((count + 1))
done
if [[ -n $failed ]]; then
  echo "::error::not replayed, or refused by the kernel:$failed" >&2
  exit 1
fi
echo "REPLAY_OK $count modules"

if [[ ${1-} == --fresh ]]; then
  lake env leanchecker -v --fresh Trajectories
  echo "FRESH_REPLAY_OK everything that Trajectories imports"
fi
