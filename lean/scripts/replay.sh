#!/usr/bin/env bash
# Sends every declaration of the compiled Trajectories modules through Lean's kernel again, with
# `leanchecker` from the toolchain that lean-toolchain names. Run it after `lake build`. What this does and
# does not guarantee is in docs/lean-gates.md. scripts/test_replay.sh tests it.
#
#   scripts/replay.sh           replays the Trajectories modules; what they import is taken as it is
#   scripts/replay.sh --fresh   replays everything they import too, Mathlib included: slow, much memory
set -euo pipefail
cd "$(dirname "$0")/.."
# One module a thread, each with its own environment: more threads need more memory.
export LEAN_NUM_THREADS=${LEAN_NUM_THREADS:-2}

if [[ ${1-} == --fresh ]]; then
  lake env leanchecker -v --fresh Trajectories
  echo "REPLAY_OK everything that Trajectories imports"
  exit
fi

log=$(mktemp)
trap 'rm -f "$log"' EXIT
if ! lake env leanchecker -v Trajectories 2>&1 | tee "$log"; then
  echo "::error::the kernel replay refused a compiled module" >&2
  exit 1
fi

# leanchecker takes its modules from the compiled files it finds, so make sure none of the sources is missing.
sources=$( { echo Trajectories; find Trajectories -name '*.lean' | sed 's/\.lean$//; s#/#.#g'; } | sort -u)
replayed=$(sed -n 's/^replaying //p' "$log" | sort -u)
missing=$(comm -23 <(echo "$sources") <(echo "$replayed"))
if [[ -n $missing ]]; then
  echo "::error::not replayed: $(echo "$missing" | tr '\n' ' ')" >&2
  exit 1
fi
echo "REPLAY_OK $(echo "$sources" | wc -l | tr -d ' ') modules"
