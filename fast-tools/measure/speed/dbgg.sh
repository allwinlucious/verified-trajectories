#!/bin/bash
cd ~/pc-sessions/speed/design
cat > build/d/dbgg.in
docker run --rm -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 -w -I../../include dbgg.cpp -o /tmp/o -ldl && /tmp/o < dbgg.in"
