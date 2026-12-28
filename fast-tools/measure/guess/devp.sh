#!/bin/bash
# P=CRATE N=lines [ONLY=prefix] devp.sh : trial of one crate
cd ~/pc-sessions/guess/work
o=/tmp/claude-1000/s/812735408490/scratchpad/dev-$P.log
a=(); [ -z "$ONLY" ] || a=(-- --only "$ONLY")
~/pc-sessions/build-turn.sh --small docker exec guess-bazel bazel --host_jvm_args=-Xmx2g run --jobs=2 --disk_cache=/disk-cache --noshow_progress --ui_event_filters=-info //${T:-$P:$P}.dev "${a[@]}" > $o 2>&1
echo "errors: $(grep -c '^error' $o)"; grep -vE '^(INFO|Loading|Analyz)' $o | head -${N:-60} | cut -c1-${W:-260}; tail -2 $o
