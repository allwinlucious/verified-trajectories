#!/bin/bash
# dev.sh PREFIX [LINES]: what is open in the functions of that prefix; the full text is in dev-PREFIX.log
l=~/pc-sessions/speed/design/build/d/dev-$1.log
~/pc-sessions/build-turn.sh --small docker exec fast-bazel bazel --host_jvm_args=-Xmx2g run {} //fast:fast.dev -- --only $1 > $l 2>&1
grep -v '^INFO\|^Load\|^Analy\|^\[\|^Target\|^Computing\|bazel-bin\|^$' $l | cut -c1-${W:-220} | head -${2:-60}
