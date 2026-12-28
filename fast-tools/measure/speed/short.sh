#!/bin/bash
# short.sh SEED CASES [LIBRARY]: very short times between large accelerations, with the target moved beyond the table's row
cd ~/pc-sessions/speed/design; docker run --rm -e CASES --cpus 2 --memory 2g -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -w -I../../include short.cpp -o /tmp/o -ldl -lquadmath && /tmp/o $1 $2 ${3:-./fast.so}"
