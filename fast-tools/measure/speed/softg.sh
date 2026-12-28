#!/bin/bash
# softg.sh LIB SEED HALF "KIND JOINTS jerk|none COUNT"...
cd ~/pc-sessions/speed/design; L=$1 S=$2 H=$3; shift 3
if [ build/d/softg -ot build/d/softg.cpp ]; then docker run --rm --cpus 2 -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'g++ -std=gnu++17 -O2 -w -I../../include softg.cpp -o softg ./today.so -ldl -lquadmath -Wl,-rpath,/w/build/d'; fi
printf '%s\n' "$@" | docker run --rm -i --cpus 3 -e HALF=$H -v $PWD/../..:/s -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "xargs -P 3 -I{} sh -c 'set -- {}; timeout 90 ./softg $L \$1 \$2 \$3 \$4 $S ${N:-2} || echo TIMEOUT {}'" > build/d/softg.txt
grep -v "^longer by" build/d/softg.txt; grep "^longer by" build/d/softg.txt | cut -c1-600 | head -${SHOW:-6}
