#!/bin/sh
# Build the proved Rattle control-loop trial, run it (valid, bad-input, NaN),
# run both negative verdict cases and measure the per-step cost.
# Everything builds and runs in the x86-64 rattle container.
set -eu

TRIAL=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$TRIAL/../../.." && pwd)
OUT="$ROOT/tools/bindings_trial/build/verified_loop"
. "$TRIAL/../stage.sh"
PACKAGE="$WORKSPACE/verified_loop"

build_package() {
    log=$1
    wait_for_gap
    docker compose -f "$ROOT/docker-compose.yml" -p verified-trajectories run --rm -T \
        -v "$WORKSPACE:/work/rattle" \
        -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
        rattle sh -c 'cd /work/rattle &&
            bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
                //verified_loop:verified_loop' > "$log" 2>&1
}

mkdir -p "$PACKAGE/src" "$PACKAGE/specs" "$PACKAGE/proofs"
cp "$TRIAL/BUILD.bazel" "$PACKAGE/BUILD.bazel"
cp "$TRIAL/loop.cpp" "$PACKAGE/loop.cpp"
cp "$TRIAL/src/main.rt" "$PACKAGE/src/main.rt"
cp "$ROOT/rattle/velocity/src/motion.rt" "$PACKAGE/src/motion.rt"
cp "$ROOT/rattle/velocity/specs/"*.antt "$PACKAGE/specs/"
for f in "$ROOT/rattle/velocity/proofs/"*.antt; do
    sed 's/Rattle\.velocity/Rattle.verified_loop/g' "$f" > "$PACKAGE/proofs/$(basename "$f")"
done
cp "$TRIAL/proofs/Invariants.antt" "$PACKAGE/proofs/Invariants.antt"

# Positive: the proved binary and its printed axiom list.
wait_for_gap
docker compose -f "$ROOT/docker-compose.yml" -p verified-trajectories run --rm -T \
    -v "$WORKSPACE:/work/rattle" \
    -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
    rattle sh -c 'cd /work/rattle &&
        bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
            //verified_loop:verified_loop &&
        rm -f /work/tools/bindings_trial/build/verified_loop/verified_loop /work/tools/bindings_trial/build/verified_loop/verified_loop.verdict.axioms &&
        cp bazel-bin/verified_loop/verified_loop /work/tools/bindings_trial/build/verified_loop/verified_loop &&
        cp bazel-bin/verified_loop/verified_loop.verdict.axioms /work/tools/bindings_trial/build/verified_loop/verified_loop.verdict.axioms' \
    > "$OUT/verified_loop-build.log" 2>&1 || {
        cat "$OUT/verified_loop-build.log"
        exit 1
    }
grep -q 'Build completed successfully' "$OUT/verified_loop-build.log"
grep -q '^axiom verified_loop::read_state' "$OUT/verified_loop.verdict.axioms"
grep -q '^axiom verified_loop::send_result' "$OUT/verified_loop.verdict.axioms"
echo "PASS: proved verdict built; axiom list copied to $OUT/verified_loop.verdict.axioms"

# Valid run.
docker compose -f "$ROOT/docker-compose.yml" -p verified-trajectories run --rm -T \
    rattle sh -c 'cd /work && ./tools/bindings_trial/build/verified_loop/verified_loop' \
    > "$OUT/valid.out"
grep -q '^step=0 a=2 t=5$' "$OUT/valid.out"
grep -q '^step=3 a=-2 t=10$' "$OUT/valid.out"
grep -q '^step=999999 a=-2 t=84.375$' "$OUT/valid.out"
echo "PASS: valid run exited 0"
cat "$OUT/valid.out"

# Invalid C++ input (out of domain and NaN) must stop before solving/sending.
for mode in 1 n; do
    docker compose -f "$ROOT/docker-compose.yml" -p verified-trajectories run --rm -T \
        rattle sh -c '
            status=0
            VERIFIED_LOOP_BAD_INPUT="$1" /work/tools/bindings_trial/build/verified_loop/verified_loop || status=$?
            if [ "$status" -ne 1 ]; then
                echo "FAIL: bad input mode $1 exited $status, expected 1" >&2
                exit 1
            fi' sh "$mode" > "$OUT/bad-$mode.out"
    [ ! -s "$OUT/bad-$mode.out" ] || { echo "FAIL: bad input mode $mode sent a result"; exit 1; }
done
echo "PASS: out-of-range and NaN inputs rejected with status 1 before send_result"

# Negative 1: no validation before velocity::fastest -> theorem fails on Inputs.
cp "$TRIAL/negative/unvalidated.rt" "$PACKAGE/src/main.rt"
if build_package "$OUT/negative-unvalidated.log"; then
    echo "FAIL: unvalidated variant unexpectedly built"
    exit 1
fi
grep -q 'fastest-profile-requires' "$OUT/negative-unvalidated.log"
grep -q 'specs.Inputs' "$OUT/negative-unvalidated.log"
echo "PASS: unvalidated variant rejected (goal fastest-profile-requires, specs.Inputs)"
cp "$TRIAL/src/main.rt" "$PACKAGE/src/main.rt"

# Negative 2: remove send_result from axioms -> verdict refuses the import.
sed '/"verified_loop::send_result",/d' "$TRIAL/BUILD.bazel" > "$PACKAGE/BUILD.bazel"
if build_package "$OUT/negative-removed-axiom.log"; then
    echo "FAIL: removed-axiom variant unexpectedly built"
    exit 1
fi
grep -q 'no `--axiom` allows that' "$OUT/negative-removed-axiom.log"
grep -q 'verified_loop::send_result' "$OUT/negative-removed-axiom.log"
echo "PASS: removed-axiom variant rejected by the verdict"
cp "$TRIAL/BUILD.bazel" "$PACKAGE/BUILD.bazel"

# Cost per loop step (external wall clock, inside the emulated x86-64 container).
docker compose -f "$ROOT/docker-compose.yml" -p verified-trajectories run --rm -T \
    rattle python3 /work/tools/bindings_trial/verified_loop/bench.py \
        /work/tools/bindings_trial/build/verified_loop/verified_loop \
        --steps 1000000 --runs 15 > "$OUT/bench.txt"
cat "$OUT/bench.txt"
