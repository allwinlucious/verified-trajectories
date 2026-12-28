#!/bin/bash
# speed.sh FLAGS CASES1 CASES7: every kind, on one processor and alone
cd ~/pc-sessions/speed/design
docker run --rm --cpus 3 --memory 3g -v $PWD:/w -v ~/pc-sessions/speed/work/build/ruckig-src:/src:ro -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O3 -DNDEBUG -w $1 -isystem /src/include -I../../include speed.cpp rk/*.o ./today.so -Wl,-rpath,/w/build/d -o /w/build/d/${OUT:-speed} 2>&1 | grep -v ruckig | head -20"
~/pc-sessions/build-turn.sh docker run --rm --cpus 1 --cpuset-cpus 4 -v $PWD:/w -w /w/build/d verified-trajectories-rattle env OUT=${OUT:-speed} bash -c "for l in jerk nojerk; do for s in rest moving through; do ./${OUT:-speed} 1 \$s \$l 7 $2 1; done; for s in rest moving through; do ./${OUT:-speed} 7 \$s \$l 7 $3 1; done; done"
