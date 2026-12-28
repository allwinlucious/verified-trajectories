#!/bin/bash
cd ~/pc-sessions/speed/design
docker run --rm -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -w -I../../include dbg2.cpp -o /tmp/o -ldl && while read l; do echo \"== \$l\"; /tmp/o \$l; done <<'X'
$(cat)
X"
