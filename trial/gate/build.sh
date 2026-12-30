#!/bin/bash
# build.sh: the trial of this folder with today's row (gate.so) and with the rounding of the positions added (gatep.so), and the judge
set -euo pipefail
cd "$(dirname "$0")/../.."
docker run --rm --cpus 3 -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work speed-tools bash -c '
f="-std=gnu++17 -O3 -mavx2 -mfma -Iinclude -Itrial/judge -Itrial/gate"; b=build/judge
g++ $f -Wall -shared -fPIC trial/gate/shim.cpp -o $b/gate.so & g++ $f -DPOSITIONS -shared -fPIC trial/gate/shim.cpp -o $b/gatep.so & 
[ $b/judge -nt trial/judge/judge.cpp ] || g++ $f trial/judge/judge.cpp -o $b/judge -ldl -lquadmath & wait'
