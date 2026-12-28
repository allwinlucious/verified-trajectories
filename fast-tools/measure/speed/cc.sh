#!/bin/bash
# cc.sh: builds census; cen.sh ARGS runs it
cd ~/pc-sessions/speed/design; docker run --rm --cpus 3 -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'g++ -std=gnu++17 -O2 -w -I../../include census.cpp -o census ./today.so -ldl -lquadmath -Wl,-rpath,/w/build/d 2>&1 | head -30'
