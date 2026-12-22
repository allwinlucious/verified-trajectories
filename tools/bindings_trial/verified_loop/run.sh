#!/bin/sh
# Build the proved Rattle control-loop trial, run it (valid, bad-input, NaN),
# run both negative verdict cases and measure the per-step cost.
# Everything builds and runs in the x86-64 rattle container.
set -eu

TRIAL=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$TRIAL/../../.." && pwd)
PACKAGE="$ROOT/rattle/verified_loop"
RATTLE_SRC=${RATTLE_SRC:-/Users/allwin/Desktop/verified-trajectories/build/rattle-src}
OUT="$ROOT/tools/bindings_trial/build/verified_loop"
MODULE="$ROOT/rattle/MODULE.bazel"

mkdir -p "$OUT"

wait_for_gap() {
    quiet=0
    while [ "$quiet" -lt 15 ]; do
        if docker ps --format '{{.Names}}' | grep -q 'rattle-run'; then
            quiet=0
            echo "waiting for another rattle-run container to finish..." >&2
        else
            quiet=$((quiet + 3))
        fi
        sleep 3
    done
}

build_package() {
    log=$1
    wait_for_gap
    docker compose -p verified-trajectories run --rm -T \
        -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
        rattle sh -c 'cd /work/rattle &&
            bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 \
                //verified_loop:verified_loop' > "$log" 2>&1
}

cp "$MODULE" "$OUT/MODULE.bazel.orig"
if ! grep -q 'bazel_dep(name = "rules_cc"' "$MODULE"; then
    printf '\nbazel_dep(name = "rules_cc", version = "0.2.18")\n' >> "$MODULE"
fi

cleanup() {
    rm -rf "$PACKAGE"
    if [ -f "$OUT/MODULE.bazel.orig" ]; then
        cp "$OUT/MODULE.bazel.orig" "$MODULE"
        rm -f "$OUT/MODULE.bazel.orig"
    fi
}
trap cleanup EXIT INT TERM

rm -rf "$PACKAGE"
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
docker compose -p verified-trajectories run --rm -T \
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
docker compose -p verified-trajectories run --rm -T \
    -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
    rattle sh -c 'cd /work && ./tools/bindings_trial/build/verified_loop/verified_loop' \
    > "$OUT/valid.out"
grep -q '^step=0 a=2 t=5$' "$OUT/valid.out"
grep -q '^step=3 a=-2 t=10$' "$OUT/valid.out"
grep -q '^step=999999 a=-2 t=84.375$' "$OUT/valid.out"
echo "PASS: valid run exited 0"
cat "$OUT/valid.out"

# Invalid C++ input (out of domain and NaN) must stop before solving/sending.
for mode in 1 n; do
    if docker compose -p verified-trajectories run --rm -T \
        -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
        rattle sh -c "cd /work && VERIFIED_LOOP_BAD_INPUT=$mode ./tools/bindings_trial/build/verified_loop/verified_loop" \
        > "$OUT/bad-$mode.out"; then
        echo "FAIL: bad input mode $mode was accepted"
        exit 1
    fi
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
docker compose -p verified-trajectories run --rm -T \
    -v "$RATTLE_SRC:/work/build/rattle-src:ro" \
    rattle python3 /work/tools/bindings_trial/verified_loop/bench.py \
        /work/tools/bindings_trial/build/verified_loop/verified_loop \
        --steps 1000000 --runs 15 > "$OUT/bench.txt"
cat "$OUT/bench.txt"
