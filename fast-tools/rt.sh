#!/bin/bash
# builds the Rattle crate to build/d/fast.so
~/pc-sessions/build-turn.sh --small docker exec fast-bazel bazel --host_jvm_args=-Xmx2g build {} //fast:fast_shared > ~/pc-sessions/speed/design/build/d/rt.log 2>&1 || { grep -A14 '^error\|ERROR\|FAILED' ~/pc-sessions/speed/design/build/d/rt.log | head -${1:-60}; exit 1; }
docker exec fast-bazel cat bazel-bin/fast/fast_shared > ~/pc-sessions/speed/design/build/d/fast.so
grep -i 'note\|warn\|waited' ~/pc-sessions/speed/design/build/d/rt.log | tail -5
