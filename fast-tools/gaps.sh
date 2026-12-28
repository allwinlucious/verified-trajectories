#!/bin/bash
# gaps.sh CASES SEED...: the group check against the gaps of check-gaps.md; up to three seeds side by side
cd ~/pc-sessions/speed/design; n=$1; shift; r=; for s in "$@"; do r+="/tmp/o $s $n ${LIB:-./fast.so} & "; done
docker run --rm -e CASES --cpus 3 --memory 2g -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -w -I../../include gaps.cpp -o /tmp/o -ldl -lquadmath && { $r wait; }"
