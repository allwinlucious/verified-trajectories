#!/bin/bash
# run.sh LIB COUNT SEED JOINTS KIND...: the states of the trial that TRIALS names (folders beside this file), three processors
set -euo pipefail
cd "$(dirname "$0")/../.."
docker run --rm -e ROW -e EACH ${TIMES:+-e TIMES=1} ${TRIALS:+-e TRIALS="$TRIALS"} --cpus 3 --memory 3g -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work speed-tools bash -c '
set -e; b=build/judge; mkdir -p $b; lib=$1 count=$2 seed=$3 joints=$4; shift 4
f="-std=gnu++17 -O2 -mavx2 -mfma -Iinclude -Itrial/judge"
[ $b/judge -nt trial/judge/judge.cpp ] && [ $b/judge -nt trial/judge/traps.h ] && [ $b/judge -nt trial/judge/kinds.h ] || g++ $f trial/judge/judge.cpp -o $b/judge -ldl -lquadmath
[ -e $b/committed.so ] || g++ $f -O3 -shared -fPIC -Itrial/judge/committed trial/judge/shim.cpp -o $b/committed.so
[ $b/newest.so -nt trial/judge/newest/one.hpp ] || g++ $f -O3 -shared -fPIC -DWAITS -Itrial/judge/newest trial/judge/shim.cpp -o $b/newest.so
for t in term strict; do [ $b/$t.so -nt trial/judge/$t/one.hpp ] || g++ $f -O3 -shared -fPIC -DWAITS -Itrial/judge/$t trial/judge/shim.cpp -o $b/$t.so; done
[ $b/mended.so -nt trial/judge/mended/one.hpp ] || g++ $f -O3 -shared -fPIC -DWAITS -DMENDED -Itrial/judge/mended trial/judge/shim.cpp -o $b/mended.so
for k in "$@"; do for t in ${TRIALS:-committed newest mended}; do printf "%s\0%s\0" $t "$k"; done; done | xargs -0 -n 2 -P 3 bash -c "o=\$(timeout 100 $b/judge $lib $b/\$0.so $joints \"\$1\" $count $seed $b/cases.\$0.txt 2>&1 || echo \"stopped: \$1\"); echo \"\$0 \$o\"" | sort -k2,4 -k1,1' _ "$@"
