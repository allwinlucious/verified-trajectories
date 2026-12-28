#!/bin/bash
# rt1.sh CASES SEED...: Rattle against the prototype and today's library, one joint; up to three seeds side by side
cd ~/pc-sessions/speed/design; n=$1; shift; r=; for s in "$@"; do r+="/tmp/o ./today.so $s $n 0 $PLAIN &  "; done
docker run --rm --cpus 3 --memory 2g -e SHOW -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -w -I../../include rt1own.cpp -o /tmp/o -ldl -lquadmath && { $r wait; }"
