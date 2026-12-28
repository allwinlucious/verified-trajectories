#!/bin/bash
# att.sh: what is open in tests/attacks/fast_group
~/pc-sessions/build-turn.sh --small docker exec fast-bazel bazel --host_jvm_args=-Xmx2g run {} //attack_fast_group:attack_fast_group.dev > ~/pc-sessions/speed/design/build/d/att.log 2>&1
grep -v '^INFO\|^Load\|^Analy\|^\[\|^Target\|^Computing\|bazel-bin\|^$' ~/pc-sessions/speed/design/build/d/att.log | cut -c1-${W:-300} | head -${1:-60}
