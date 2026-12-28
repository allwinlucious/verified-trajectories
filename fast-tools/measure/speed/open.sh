#!/bin/bash
# open.sh PREFIX [LINES]: the errors of spec and proof files, and the open goals of the functions that begin with PREFIX
cd ~/pc-sessions/speed/design; W=1500 build/d/dev.sh $1 3 >/dev/null
awk '/^error/{f=1} /has goals that its tactic/{f=0} f' build/d/dev-$1.log | grep -v "^ *|$" | cut -c1-600 | head -${2:-80}
awk '/^error/{p=0} /^error: `'$1'/{p=1} p' build/d/dev-$1.log | grep "    goal" | cut -c1-260
