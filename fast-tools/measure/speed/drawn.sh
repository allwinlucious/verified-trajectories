#!/bin/bash
# drawn.sh "LIB COUNT SEED PART [group]"...
cd ~/pc-sessions/speed/design; if [ build/d/drawn -ot build/d/drawn.cpp ]; then docker run --rm --cpus 2 -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'g++ -std=gnu++17 -O2 -w -I../../include drawn.cpp -o drawn ./today.so -ldl -lquadmath -Wl,-rpath,/w/build/d'; fi
printf '%s\n' "$@" | docker run --rm -i -e ALL=1 --cpus 3 -v $PWD:/w -w /w/build/d verified-trajectories-rattle xargs -P 3 -I{} sh -c 'timeout 80 ./drawn {} > "part.$(echo {} | tr -d " ./").out" || echo TIMEOUT {}'; cat build/d/part.*.out > build/d/drawn.txt; rm -f build/d/part.*.out; grep "^drawn\|TIME" build/d/drawn.txt; grep "^longer\|^refused" build/d/drawn.txt | head -${SHOW:-3}
