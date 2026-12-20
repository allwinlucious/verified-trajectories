#!/bin/bash
# Native x86-64 speed benchmark of the verified Rattle binaries against Ruckig.
# Run on an x86-64 Linux host with Docker from anywhere inside the repo:
#
#   jobs/bench_job.sh                         # uses build/*-bin (or builds them if Rattle is in build/)
#   BIN_DIR=/path/to/bins jobs/bench_job.sh   # uses prebuilt binaries from BIN_DIR
#   N=20000 RUNS=5 jobs/bench_job.sh
#
# Outputs:
#   build/benchmark-native.json  (structured timings)
#   build/benchmark-native.md    (markdown table + host metadata)
#   docs/media/benchmark.png     (updated figure, marked native x86-64)
set -euo pipefail

cd "$(dirname "$0")/.."
[ "$(uname -m)" = x86_64 ] || { echo "bench_job.sh requires an x86_64 Linux host (got $(uname -m))" >&2; exit 2; }
command -v docker >/dev/null || { echo "docker is required" >&2; exit 2; }

PROJECT=${COMPOSE_PROJECT_NAME:-verified-trajectories}
BIN_DIR=${BIN_DIR:-build}
N=${N:-20000}
RUNS=${RUNS:-5}
SEED=${SEED:-1}

mkdir -p build "$BIN_DIR"
BIN_DIR_ABS=$(cd "$BIN_DIR" && pwd)

echo "== host"
uname -srm
grep -m1 'model name' /proc/cpuinfo || true
nproc

echo "== build py and ruckig images"
docker compose -p "$PROJECT" build ruckig py

echo "== extract ruckig-harness"
docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness > build/ruckig-harness
chmod +x build/ruckig-harness
RUCKIG_COMMIT=$(docker run --rm --entrypoint cat verified-trajectories-ruckig /RUCKIG_COMMIT)
echo "ruckig commit: $RUCKIG_COMMIT"

# Build Rattle binaries when the Rattle sources and compiler are available and any package binary is missing.
missing_bins=0
for pkg in velocity position scurve position_jerk brake; do
  if [ -d "rattle/$pkg" ] && [ ! -x "$BIN_DIR_ABS/${pkg}-bin" ] && [ ! -x "$BIN_DIR_ABS/$pkg" ]; then
    missing_bins=1
  fi
done

if [ "$missing_bins" -eq 1 ] && [ -d build/rattle-src/rattle ]; then
  if [ ! -x build/rattle-src/rattle/build/rattle ] && [ -x build/rattle-bin/rattle ]; then
    install -D -m 755 build/rattle-bin/rattle build/rattle-src/rattle/build/rattle
  fi
  if [ -x build/rattle-src/rattle/build/rattle ]; then
    echo "== build rattle binaries"
    docker compose -p "$PROJECT" build rattle
    docker compose -p "$PROJECT" run --rm -T rattle sh -c 'cd rattle && bazel build //...'
    for pkg in velocity position scurve position_jerk brake; do
      if [ -x "rattle/bazel-bin/$pkg/$pkg" ]; then
        install -m 755 "rattle/bazel-bin/$pkg/$pkg" "$BIN_DIR_ABS/${pkg}-bin"
      fi
    done
  fi
fi

found_bins=0
for pkg in velocity position scurve position_jerk brake; do
  if [ -x "$BIN_DIR_ABS/${pkg}-bin" ] || [ -x "$BIN_DIR_ABS/$pkg" ]; then
    found_bins=$((found_bins + 1))
  fi
done
if [ "$found_bins" -eq 0 ]; then
  echo "No verified binaries found in $BIN_DIR_ABS (expected {velocity,position,scurve,position_jerk}-bin)." >&2
  echo "Provide prebuilt binaries via BIN_DIR=... or place Rattle in build/rattle-src and build/rattle-bin/rattle." >&2
  exit 1
fi

echo "== run native benchmark ($found_bins phases, -n $N, --runs $RUNS)"
docker compose -p "$PROJECT" run --rm -T \
  -v "$BIN_DIR_ABS:/bins:ro" \
  py python tools/benchmark.py \
  --native \
  --ruckig build/ruckig-harness \
  --bin-dir /bins \
  -n "$N" --seed "$SEED" --runs "$RUNS" \
  --json build/benchmark-native.json \
  --plot docs/media/benchmark.png \
  | tee build/benchmark-native.md
