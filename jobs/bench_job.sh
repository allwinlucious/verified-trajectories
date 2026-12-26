#!/bin/bash
# Native x86-64 speed benchmark of the verified Rattle binaries against Ruckig.
# Run on an x86-64 Linux host with Docker from anywhere inside the repo:
#
#   jobs/bench_job.sh                         # builds Rattle into build/bench-bins if Rattle is in build/
#   BIN_DIR=/path/to/bins jobs/bench_job.sh   # uses prebuilt binaries from BIN_DIR when Rattle is absent
#   N=20000 RUNS=5 REPS=50 jobs/bench_job.sh
#
# Builds the benchmark's Ruckig harness with `-O3 -DNDEBUG` (leaving oracle/ruckig/Dockerfile at `-O2`
# for the spec tests). When Rattle is present in build/, always builds fresh binaries into build/bench-bins
# and never writes into a user-supplied BIN_DIR.
#
# multi_axis is not measured here; tools/library_speed.py times it, with the C library. fixed_duration_general and
# moving_axes_general are timed by neither.
#
# Outputs:
#   build/benchmark-native.json  (structured timings, startup, counts, and binary sha256s)
#   build/benchmark-native.md    (host metadata, Ruckig commit, and markdown tables)
#   docs/media/benchmark-{light,dark}.png  (updated figures, marked native x86-64)
#
# When committing native numbers, update docs/benchmark.md in the same commit as docs/media/benchmark-{light,dark}.png.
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

mkdir -p build

HOST_UNAME=$(uname -srm)
CPU_MODEL=$(awk -F: '/^model name/{sub(/^[ \t]+/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null || true)
: "${CPU_MODEL:=unknown}"
CPU_CORES=$(nproc)

RUCKIG_COMMIT=$(sed -n 's/^ARG RUCKIG_COMMIT=//p' oracle/ruckig/Dockerfile)
[ -n "$RUCKIG_COMMIT" ] || { echo "Could not read RUCKIG_COMMIT from oracle/ruckig/Dockerfile" >&2; exit 1; }

echo "== host"
echo "$HOST_UNAME | $CPU_MODEL | $CPU_CORES cores"

echo "== build py image"
docker compose -p "$PROJECT" build py

echo "== build release ruckig-harness (-O3 -DNDEBUG, commit $RUCKIG_COMMIT)"
RUCKIG_BENCH_IMG=$(docker build -q -f - oracle/ruckig <<EOF
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git g++ \
    && rm -rf /var/lib/apt/lists/*
RUN git clone -q https://github.com/pantor/ruckig /ruckig && git -C /ruckig checkout -q "$RUCKIG_COMMIT"
COPY harness.cpp /src/harness.cpp
RUN cd /ruckig/src/ruckig && g++ -std=c++17 -O3 -DNDEBUG -I /ruckig/include -o /usr/local/bin/ruckig-harness \
      /src/harness.cpp \$(ls *.cpp | grep -v cloud_client)
EOF
)
trap 'docker image rm -f "$RUCKIG_BENCH_IMG" >/dev/null 2>&1 || true' EXIT
docker run --rm --entrypoint cat "$RUCKIG_BENCH_IMG" /usr/local/bin/ruckig-harness > build/ruckig-harness
chmod +x build/ruckig-harness

# When Rattle sources + compiler are present, always build into a script-owned directory and never touch BIN_DIR.
has_rattle=0
if [ -d build/rattle-src/rattle ]; then
  if [ ! -x build/rattle-src/rattle/build/rattle ] && [ -x build/rattle-bin/rattle ]; then
    install -D -m 755 build/rattle-bin/rattle build/rattle-src/rattle/build/rattle
  fi
  if [ -x build/rattle-src/rattle/build/rattle ]; then
    has_rattle=1
  fi
fi

if [ "$has_rattle" -eq 1 ]; then
  RUN_BIN_DIR="$PWD/build/bench-bins"
  rm -rf "$RUN_BIN_DIR"
  mkdir -p "$RUN_BIN_DIR"
  echo "== build and install rattle binaries into $RUN_BIN_DIR"
  docker compose -p "$PROJECT" build rattle
  docker compose -p "$PROJECT" run --rm -T \
    -v "$RUN_BIN_DIR:/bins" \
    rattle sh -c 'cd rattle && bazel build //... && for p in velocity position position_jerk brake velocity_state position_jerk_state position_jerk_general; do b="bazel-bin/$p/${p}_cli"; if [ -x "$b" ]; then install -m 755 "$b" "/bins/${p}-bin"; fi; done; cp /bins/position-bin /bins/scurve-bin; cp /bins/velocity_state-bin /bins/position_state-bin'  # their rows `jerk` and `pstate`
else
  [ -d "$BIN_DIR" ] || { echo "BIN_DIR does not exist: $BIN_DIR" >&2; exit 1; }
  RUN_BIN_DIR=$(cd "$BIN_DIR" && pwd)
fi

# Enforce that every verified phase under rattle/ has an executable binary supporting --time-solver.
missing_list=()
found_bins=0
for pkg in velocity position scurve position_jerk brake; do
  bin_path=""
  if [ -x "$RUN_BIN_DIR/${pkg}-bin" ]; then
    bin_path="$RUN_BIN_DIR/${pkg}-bin"
  elif [ -x "$RUN_BIN_DIR/$pkg" ]; then
    bin_path="$RUN_BIN_DIR/$pkg"
  fi
  if [ -n "$bin_path" ]; then
    probe=$("$bin_path" --time-solver 1 </dev/null 2>/dev/null || true)
    case "$probe" in
      "solver_time "*) ;;
      *)
        echo "Binary $bin_path does not support --time-solver (rebuild from current rattle/ sources)." >&2
        exit 1
        ;;
    esac
    found_bins=$((found_bins + 1))
  elif [ -d "rattle/$pkg" ]; then
    missing_list+=("$pkg")
  fi
done
if [ "${#missing_list[@]}" -gt 0 ]; then
  echo "Missing verified binaries in $RUN_BIN_DIR for rattle/ packages: ${missing_list[*]}." >&2
  echo "Every verified phase must be measured. Provide all binaries via BIN_DIR=... or place Rattle in build/rattle-src and build/rattle-bin/rattle." >&2
  exit 1
fi
if [ "$found_bins" -eq 0 ]; then
  echo "No verified binaries found in $RUN_BIN_DIR." >&2
  exit 1
fi

echo "== run native benchmark ($found_bins phases, -n $N, --runs $RUNS, --reps $REPS)"
{
  echo "Host: $HOST_UNAME | $CPU_MODEL | $CPU_CORES cores"
  echo "Ruckig commit: $RUCKIG_COMMIT (-O3 -DNDEBUG)"
  echo ""
} | tee build/benchmark-native.md

docker compose -p "$PROJECT" run --rm -T \
  -v "$RUN_BIN_DIR:/bins:ro" \
  py python tools/benchmark.py \
  --native \
  --ruckig build/ruckig-harness \
  --bin-dir /bins \
  -n "$N" --seed "$SEED" --runs "$RUNS" --reps "$REPS" \
  --json build/benchmark-native.json \
  --plot docs/media/benchmark-light.png \
  | tee -a build/benchmark-native.md
