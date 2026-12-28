#!/bin/bash
cd ~/pc-sessions/speed/design
docker run --rm -e SHOW --cpus 1 --memory 1g -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -DDEBUG -I../../include cmpg.cpp -o /tmp/c -ldl -lquadmath && /tmp/c ./today.so $*"
