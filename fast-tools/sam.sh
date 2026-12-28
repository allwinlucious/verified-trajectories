#!/bin/bash
cd ~/pc-sessions/speed/design
docker run --rm --cpus 3 --memory 3g -e LINES=1 -v $PWD:/w -v ~/pc-sessions/speed/work/build/ruckig-src:/src:ro -w /w/build/d verified-trajectories-rattle bash -c 'g++ -std=gnu++17 -O2 -DLINES -w -isystem /src/include -I../../include speed.cpp rk/*.o ./today.so -Wl,-rpath,/w/build/d -o /tmp/s 2>&1 | grep -v ruckig | grep error | head; /tmp/s 7 sampled jerk 1 1500 1 & /tmp/s 7 sampled nojerk 1 1500 1 & /tmp/s 1 sampled nojerk 1 10000 1 & wait' | sed 's/|.*exact/| exact/'
