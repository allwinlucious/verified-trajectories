#!/bin/bash
# soft.sh LIB COUNT SEED HALF "KIND jerk|none"...
cd ~/pc-sessions/speed/design; L=$1 C=$2 S=$3 H=$4; shift 4
if [ build/d/soft -ot build/d/soft.cpp ]; then docker run --rm --cpus 2 -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'g++ -std=gnu++17 -O2 -w -I../../include soft.cpp -o soft ./today.so -ldl -lquadmath -Wl,-rpath,/w/build/d'; fi
printf '%s\n' "$@" | docker run --rm -i --cpus ${P:-2} -e WORDS=1 -e HALF=$H -e N=${N:-1} -v $PWD/../..:/s -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "xargs -P ${P:-2} -I{} sh -c 'set -- {}; timeout 100 ./soft $L \$1 \$2 $C $S ${N:-1} > soft-\$1-\$2.txt || echo TIMEOUT {} > soft-\$1-\$2.txt'"
K=("$@"); for a in "${K[@]}"; do tail -qn1 build/d/soft-${a/ /-}.txt | sed 's/asked, shorter within half of the row by more than 1e-12/longer/'; done
for a in "${K[@]}"; do grep -h -A1 "^longer" build/d/soft-${a/ /-}.txt; done | cut -c1-330 | head -${SHOW:-5}
