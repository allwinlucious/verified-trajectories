#!/bin/bash
# big.sh SEED CASES: one joint, three seeds side by side
cd ~/pc-sessions/speed/design
docker run --rm --cpus 3 --memory 1g -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -I../../include cmp1.cpp -o /tmp/o -ldl -lquadmath && { /tmp/o ./today.so $1 $2 0 & /tmp/o ./today.so 1$1 $2 0 & /tmp/o ./today.so 2$1 $2 0 & wait; }"
