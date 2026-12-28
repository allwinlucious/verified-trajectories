#!/bin/bash
# speed2.sh ROUNDS "JOINTS START JERK CASES"...: today, the prototype, Rattle and Ruckig in one run
cd ~/pc-sessions/speed/design; R=$1; shift
if [ speed2 -ot speed2.cpp ] || [ build/d/speed2 -ot build/d/speed2.cpp ] || [ build/d/speed2 -ot build/d/proto.cpp ]; then docker run --rm --cpus 3 --memory 3g -v $PWD:/w -v ~/pc-sessions/speed/work/build/ruckig-src:/src:ro -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O3 -w -DT=_a -I../../include -c proto.cpp -o pa.o & g++ -std=gnu++17 -O3 -march=x86-64-v3 -w -DT=_b -I../../include -c proto.cpp -o pb.o & g++ -std=gnu++17 -O3 -DNDEBUG -w -isystem /src/include -I../../include -c speed2.cpp -o sp.o & wait; g++ sp.o pa.o pb.o rk/*.o ./today.so ./fast.so -Wl,-rpath,/w/build/d -Wl,--allow-shlib-undefined -o speed2 2>&1 | grep -v ruckig | head -20"; fi
l=; for k in "$@"; do set -- $k; l+="./speed2 $1 $2 $3 $R $4 1; "; done
~/pc-sessions/build-turn.sh docker run --rm --cpus 1 --cpuset-cpus 4 --security-opt seccomp=unconfined --cap-add PERFMON -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "$l" 2>&1 | grep -v 'waited 0'
