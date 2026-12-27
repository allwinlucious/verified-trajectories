#!/bin/bash
# gall.sh FLAGS SEED GROUPS JOINTS: groups with two seeds and one joint, side by side
cd ~/pc-sessions/speed/design
docker run --rm --cpus 3 --memory 2g -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "(g++ -std=gnu++17 -O2 $1 -I../../include cmpg.cpp -o /tmp/c -ldl -lquadmath & g++ -std=c++17 -O2 $1 -I../../include cmp1.cpp -o /tmp/o -ldl & wait) && { /tmp/c ./today.so $2 $3 & /tmp/c ./today.so 1$2 $3 & /tmp/o ./today.so $2 $4 0 & wait; }"
