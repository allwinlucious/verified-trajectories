#!/bin/sh
# Build the velocity export trial and run both callers and the pipe fallback.
# Everything runs in the x86-64 rattle container from docker-compose.yml.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
TRIAL="$ROOT/tools/bindings_trial"
RATTLE_SRC=${RATTLE_SRC:-/Users/allwin/Desktop/verified-trajectories/build/rattle-src}
OUT="$TRIAL/build"

# Another agent may be running Bazel on the same output_base/cache volume.
# Wait for a gap with no rattle-run container for 15 s before starting.
quiet=0
while [ "$quiet" -lt 15 ]; do
    if docker ps --format '{{.Names}}' | grep -q 'rattle-run'; then
        quiet=0
        echo "waiting for another rattle-run container to finish..." >&2
    else
        quiet=$((quiet + 2))
    fi
    sleep 2
done

mkdir -p "$ROOT/rattle/bindings_trial/src" "$ROOT/rattle/bindings_trial/cpp" "$OUT"
cp "$TRIAL/velocity_lib/BUILD.bazel" "$ROOT/rattle/bindings_trial/BUILD.bazel"
cp "$TRIAL/velocity_lib/src/lib.rt" "$ROOT/rattle/bindings_trial/src/lib.rt"
cp "$ROOT/rattle/velocity/src/motion.rt" "$ROOT/rattle/bindings_trial/src/motion.rt"
cp "$TRIAL/cpp/caller.cpp" "$ROOT/rattle/bindings_trial/cpp/caller.cpp"

MODULE="$ROOT/rattle/MODULE.bazel"
cp "$MODULE" "$OUT/MODULE.bazel.orig"
if ! grep -q 'bazel_dep(name = "rules_cc"' "$MODULE"; then
    printf '\nbazel_dep(name = "rules_cc", version = "0.2.18")\n' >> "$MODULE"
fi

cleanup() {
    rm -rf "$ROOT/rattle/bindings_trial"
    if [ -f "$OUT/MODULE.bazel.orig" ]; then
        cp "$OUT/MODULE.bazel.orig" "$MODULE"
        rm -f "$OUT/MODULE.bazel.orig"
    fi
}
trap cleanup EXIT INT TERM

BAZEL_MOUNT=""
if [ -x "$OUT/bazel-x86_64" ]; then
    BAZEL_MOUNT="-v $OUT/bazel-x86_64:/usr/local/bin/bazel:ro"
fi

docker compose -p verified-trajectories run --rm -T \
    $BAZEL_MOUNT \
    -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
    rattle sh -c 'cd /work/rattle &&
        bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
            //bindings_trial:velocity_cpp //bindings_trial:velocity_shared &&
        cp bazel-bin/bindings_trial/velocity_cpp /work/tools/bindings_trial/build/velocity_cpp &&
        cp bazel-bin/bindings_trial/velocity_shared /work/tools/bindings_trial/build/libvelocity_bindings.so'

docker compose -p verified-trajectories run --rm -T \
    -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
    rattle sh -c 'cd /work &&
        ./tools/bindings_trial/build/velocity_cpp &&
        python3 tools/bindings_trial/python/caller.py \
            --lib /work/tools/bindings_trial/build/libvelocity_bindings.so \
            --velocity /work/rattle/bazel-bin/velocity/velocity'
