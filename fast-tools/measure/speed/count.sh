#!/bin/bash
# count.sh TAG PREFIX..: the open goals of each module, and the errors of spec and proof files
cd ~/pc-sessions/speed/design/build/d; t=$1; shift
for x in "$@"; do ./open.sh $x 3 >/dev/null 2>&1; cp dev-$x.log $t-$x.log; echo "$x goals $(grep -c '^    goal' dev-$x.log) other errors $(grep '^error' dev-$x.log | grep -vc 'has goals that')"; done
