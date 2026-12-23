#!/bin/sh
# Build the velocity export trial and run both callers and the pipe fallback.
# Everything runs in the x86-64 rattle container from docker-compose.yml.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
TRIAL="$ROOT/tools/bindings_trial"
OUT="$TRIAL/build"
. "$TRIAL/stage.sh"

cp -R "$ROOT/rattle/velocity" "$WORKSPACE/"
PACKAGE="$WORKSPACE/bindings_trial"
cp -R "$TRIAL/velocity_lib" "$PACKAGE"
cp "$WORKSPACE/velocity/src/motion.rt" "$PACKAGE/src/"
cp -R "$TRIAL/cpp" "$PACKAGE/"

set --
if [ -x "$OUT/bazel-x86_64" ]; then
    set -- -v "$OUT/bazel-x86_64:/usr/local/bin/bazel:ro"
fi

wait_for_gap
docker compose -f "$ROOT/docker-compose.yml" -p verified-trajectories run --rm -T "$@" \
    -v "$WORKSPACE:/work/rattle" \
    -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
    rattle sh -c 'cd /work/rattle &&
        bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
            //bindings_trial:velocity_cpp //bindings_trial:velocity_shared //velocity:velocity_cli &&
        out=/work/tools/bindings_trial/build &&
        cp --remove-destination bazel-bin/bindings_trial/velocity_cpp "$out/velocity_cpp" &&
        cp --remove-destination bazel-bin/bindings_trial/velocity_shared "$out/libvelocity_bindings.so" &&
        cp --remove-destination bazel-bin/velocity/velocity_cli "$out/velocity"'

docker compose -f "$ROOT/docker-compose.yml" -p verified-trajectories run --rm -T \
    rattle sh -c 'cd /work/tools/bindings_trial/build &&
        ./velocity_cpp &&
        python3 ../python/caller.py --lib ./libvelocity_bindings.so --velocity ./velocity'
