#!/bin/bash
# The trial next to the library and to Ruckig, in Docker:   trial/bang/run.sh LIB (compare's words)
# LIB is a libmotion.so below build/. Ruckig is fetched at the commit of tests/ruckig/Dockerfile and only linked.
set -euo pipefail
cd "$(dirname "$0")/../.."
docker image inspect bang-tools > /dev/null 2>&1 || docker build -q -t bang-tools - << 'D' > /dev/null
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git g++ binutils valgrind && rm -rf /var/lib/apt/lists/*
D
commit=$(sed -n 's/^ARG RUCKIG_COMMIT=//p' tests/ruckig/Dockerfile)
docker run --rm ${CORE:+--cpuset-cpus $CORE} --cpus "${CPUS:-3}" --memory 4g -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD":/work -w /work bang-tools bash -c '
set -euo pipefail
b=build/bang; mkdir -p $b/o
[ -d $b/ruckig ] || { git clone -q https://github.com/pantor/ruckig $b/ruckig && git -C $b/ruckig checkout -q '"$commit"'; }
[ -e $b/o/done ] || { for f in $b/ruckig/src/ruckig/*.cpp; do case $f in *cloud_client*) ;; *) g++ -std=c++17 -O3 -DNDEBUG -w -I$b/ruckig/include -c $f -o $b/o/$(basename $f .cpp).o;; esac; done; touch $b/o/done; }
[ $b/compare -nt trial/bang/compare.cpp ] && [ $b/compare -nt trial/bang/bang.hpp ] && [ $b/compare -nt trial/bang/front.hpp ] ||
    g++ -std=gnu++17 -O3 -mavx2 -mfma -DNDEBUG -DRUCKIG -Wall -isystem $b/ruckig/include -Iinclude trial/bang/compare.cpp $b/o/*.o -o $b/compare -ldl -lquadmath
[ $b/compare_one -nt trial/bang/compare_one.cpp ] && [ $b/compare_one -nt trial/bang/one.hpp ] && [ $b/compare_one -nt trial/bang/bang.hpp ] ||
    g++ -std=gnu++17 -O3 -mavx2 -mfma -DNDEBUG -Wall -isystem $b/ruckig/include -Iinclude trial/bang/compare_one.cpp $b/o/*.o -o $b/compare_one -ldl -lquadmath
"$@"' _ "$@"
