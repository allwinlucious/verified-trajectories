#!/usr/bin/env bash
# Plans, checks and draws the demos, all in Docker.
#     examples/run.sh rail                  one demo: rail, two_joint_arm, gantry, franka, humanoid, delta
#     examples/run.sh all                   all of them
#     examples/run.sh front-page            pictures of docs/math.md and the rail's page (options of shared/front_page.py)
#     examples/run.sh delta --test          the delta robot's tests
#     examples/run.sh rail --check          only the checks (any option of shared/run.py works here)
#     examples/run.sh --solve               ask the verified binaries again and record their answers for the demos
# The programs that gave the recorded answers are those of commit 3027e4a3: build them there.
# For --solve, BIN is where the rattle service finds the binaries and PROJECT is the Docker project that holds
# Rattle's build cache.
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || { sed -n '2,11p' "$0"; exit 1; }
mkdir -p build     # or Docker makes it for root, and later commands cannot write there
demo() { docker compose -f examples/docker-compose.yml run --rm -T "$@"; }
# An image that is there is not rebuilt on its own. Without network it is used as it is.
docker compose -f examples/docker-compose.yml build -q demo || {
  docker image inspect verified-trajectories-examples > /dev/null 2>&1 || exit 1
  echo "the image cannot be built now: the one that is there is used" >&2
}

if [ "$1" = --solve ]; then
  BIN=${BIN:-/work/rattle/bazel-bin}
  demo fetch examples/fetch_models.sh       # the Franka demo's requests come from its model
  for n in rail two_joint_arm gantry franka humanoid delta; do
    demo demo python examples/shared/run.py "$n" --requests
    docker compose ${PROJECT:+-p "$PROJECT"} run --rm -T -e BIN="$BIN" rattle bash -euc '
      cd build/examples/solver
      for t in *.txt; do
        p=${t%.txt}
        b="$BIN/$p/${p}_cli"
        "$b" < "$t" > "$p.out"
        echo "$p $(sha256sum < "$b" | cut -d" " -f1)" >> sha256
      done'
    demo demo python examples/shared/run.py "$n" --record
  done
  exit
fi

name=$1; shift
if [ "$name" = front-page ]; then
  demo fetch examples/fetch_models.sh
  demo demo python examples/shared/front_page.py "$@"
  exit
fi
names=$name
[ "$name" = all ] && names="rail two_joint_arm gantry franka humanoid delta"
case " $names " in *" franka "*|*" humanoid "*|*" delta "*) demo fetch examples/fetch_models.sh ;; esac
for n in $names; do
  if [ "$n" = delta ] && [ "${1:-}" = --test ]; then
    demo demo python examples/delta/test_delta.py
  elif [ "$n" = delta ]; then
    demo demo python examples/delta/demo.py "$@"
  else
    demo demo python examples/shared/run.py "$n" "$@"
  fi
done
