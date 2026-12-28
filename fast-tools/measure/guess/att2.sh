#!/bin/bash
# att2.sh : builds every attack crate with its own proofs (-k), and runs their tests unproved, since fast has open goals
cd ~/pc-sessions/guess/work
cat > $S/att2-in.sh <<'I'
cd /work/rattle
trap 'for d in ../tests/attacks/*/; do rm -f attack_$(basename $d); done; rm -rf attack_zz' EXIT
libs=(); mkdir attack_zz; echo 'load("@rattle//bazel:rules.bzl", "rattle_test")' > attack_zz/BUILD.bazel
for d in ../tests/attacks/*/; do n=$(basename $d); ln -s ../tests/attacks/$n attack_$n; libs+=(//attack_$n:attack_$n)
  grep -q '^rattle_test(' $d/BUILD.bazel && echo "rattle_test(name = \"$n\", crate = \"//attack_$n\", proved = False)" >> attack_zz/BUILD.bazel; done
$BAZEL build -k $BUILD_OPTIONS --noshow_progress "${libs[@]}"; echo "LIBS $?"
$BAZEL test -k $BUILD_OPTIONS --noshow_progress --check_visibility=false --test_output=errors //attack_zz/...; echo "TESTS $?"
$BAZEL build -k $BUILD_OPTIONS --noshow_progress //ffi:motion_shared //fast:fast_shared; echo "SHARED $?"
I
docker cp $S/att2-in.sh guess-bazel:/tmp/att2-in.sh >/dev/null
BAZEL="bazel --host_jvm_args=-Xmx2g" ~/pc-sessions/build-turn.sh docker exec -e OPTIONS -e BUILD_OPTIONS -e BAZEL guess-bazel bash /tmp/att2-in.sh > $S/att2.log 2>&1
grep -E "^(LIBS|TESTS|SHARED) |^ERROR|FAILED|failed to build" $S/att2.log | cut -c1-170 | head -40; echo "passed $(grep -c PASSED $S/att2.log)"; grep -A60 "failed to build\|up-to-date" $S/att2.log | grep "attack_" | grep -v bazel-bin | head -5; tail -1 $S/att2.log | cut -c1-80
