#!/bin/bash
# Native x86-64 speed benchmark of the verified Rattle binaries against Ruckig.
# Run on an x86-64 Linux host with Docker from anywhere inside the repo:
#
#   jobs/bench_job.sh                         # uses build/*-bin (or builds them if Rattle is in build/)
#   BIN_DIR=/path/to/bins jobs/bench_job.sh   # uses prebuilt binaries from BIN_DIR
#   N=20000 RUNS=5 jobs/bench_job.sh
#
# Outputs:
#   build/benchmark-native.json  (structured timings, startup, counts, and binary sha256s)
#   build/benchmark-native.md    (host metadata, Ruckig commit, and markdown tables)
#   docs/media/benchmark.png     (updated figure, marked native x86-64)
#
# When committing native numbers, update docs/benchmark.md in the same commit as docs/media/benchmark.png.
set -euo pipefail

cd "$(dirname "$0")/.."
[ "$(uname -m)" = x86_64 ] || { echo "bench_job.sh requires an x86_64 Linux host (got $(uname -m))" >&2; exit 2; }
command -v docker >/dev/null || { echo "docker is required" >&2; exit 2; }

PROJECT=${COMPOSE_PROJECT_NAME:-verified-trajectories}
BIN_DIR=${BIN_DIR:-build}
N=${N:-20000}
RUNS=${RUNS:-5}
REPS=${REPS:-50}
SEED=${SEED:-1}

mkdir -p build "$BIN_DIR"
BIN_DIR_ABS=$(cd "$BIN_DIR" && pwd)

HOST_UNAME=$(uname -srm)
CPU_MODEL=$(awk -F: '/^model name/{sub(/^[ \t]+/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null || true)
: "${CPU_MODEL:=unknown}"
CPU_CORES=$(nproc)

echo "== host"
echo "$HOST_UNAME | $CPU_MODEL | $CPU_CORES cores"

echo "== build py and ruckig images"
docker compose -p "$PROJECT" build ruckig py

echo "== extract ruckig-harness"
docker run --rm --entrypoint cat verified-trajectories-ruckig /usr/local/bin/ruckig-harness > build/ruckig-harness
chmod +x build/ruckig-harness
RUCKIG_COMMIT=$(docker run --rm --entrypoint cat verified-trajectories-ruckig /RUCKIG_COMMIT)
echo "ruckig commit: $RUCKIG_COMMIT"

# Build and install Rattle binaries inside the rattle container when Rattle sources + compiler are present
# and any package binary is missing. (rattle/bazel-bin points into a container volume, not readable on host.)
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
    echo "== build and install rattle binaries inside container"
    docker compose -p "$PROJECT" build rattle
    docker compose -p "$PROJECT" run --rm -T \
      -v "$BIN_DIR_ABS:/bins" \
      rattle sh -c 'cd rattle && bazel build //... && for p in velocity position scurve position_jerk brake; do if [ -x "bazel-bin/$p/$p" ]; then install -m 755 "bazel-bin/$p/$p" "/bins/${p}-bin"; fi; done'
  fi
fi

# Enforce that every verified phase under rattle/ has an executable binary before overwriting benchmark.png.
missing_list=()
found_bins=0
for pkg in velocity position scurve position_jerk brake; do
  if [ -x "$BIN_DIR_ABS/${pkg}-bin" ] || [ -x "$BIN_DIR_ABS/$pkg" ]; then
    found_bins=$((found_bins + 1))
  elif [ -d "rattle/$pkg" ]; then
    missing_list+=("$pkg")
  fi
done
if [ "${#missing_list[@]}" -gt 0 ]; then
  echo "Missing verified binaries in $BIN_DIR_ABS for rattle/ packages: ${missing_list[*]}." >&2
  echo "Every verified phase must be measured. Provide all binaries via BIN_DIR=... or place Rattle in build/rattle-src and build/rattle-bin/rattle." >&2
  exit 1
fi
if [ "$found_bins" -eq 0 ]; then
  echo "No verified binaries found in $BIN_DIR_ABS." >&2
  exit 1
fi

echo "== run native benchmark ($found_bins phases, -n $N, --runs $RUNS)"
{
  echo "Host: $HOST_UNAME | $CPU_MODEL | $CPU_CORES cores"
  echo "Ruckig commit: $RUCKIG_COMMIT"
  echo ""
} | tee build/benchmark-native.md

docker compose -p "$PROJECT" run --rm -T \
  -v "$BIN_DIR_ABS:/bins:ro" \
  py python tools/benchmark.py \
  --native \
  --ruckig build/ruckig-harness \
  --bin-dir /bins \
  -n "$N" --seed "$SEED" --runs "$RUNS" --reps "$REPS" \
  --json build/benchmark-native.json \
  --plot docs/media/benchmark.png \
  | tee -a build/benchmark-native.md
