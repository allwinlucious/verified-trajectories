#!/bin/bash
# newgoals.sh: what is open now and was not on the merge, and the reverse; the whole crate in one run
cd ~/pc-sessions/speed/design/build/d; S=/tmp/claude-1000/s/508789539626/scratchpad
~/pc-sessions/build-turn.sh --small docker exec fast-bazel bazel --host_jvm_args=-Xmx2g run {} //fast:fast.dev > all.log 2>&1
echo "goals $(grep -c '^    goal' all.log), other errors $(grep '^error' all.log | grep -vc 'has goals that')"
awk '/^error: `/{f=$2} /^    goal/{print f, $2}' all.log | sort -u > $S/now-goals.txt
awk '{print $1,$2}' $S/base-goals.txt | sort -u > $S/base2.txt
echo "opened:"; comm -13 $S/base2.txt $S/now-goals.txt; echo "closed: $(comm -23 $S/base2.txt $S/now-goals.txt | wc -l)"
awk "/^error/{f=1} /has goals that its tactic/{f=0} f" all.log | grep -v "^ *|\$" | cut -c1-${W:-500} | head -${1:-60}
