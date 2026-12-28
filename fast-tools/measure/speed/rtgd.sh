#!/bin/bash
# rtg.sh CASES SEED...: Rattle against the prototype and today's library, groups; up to three seeds side by side
cd ~/pc-sessions/speed/design; n=$1; shift; r=; for s in "$@"; do r+="/tmp/o ./today.so $s $n  &  "; done
docker run --rm --cpus 3 --memory 2g -e SHOW -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -w -I../../include rtgd.cpp -o /tmp/o -ldl -lquadmath && { $r wait; }"
