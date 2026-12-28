#!/bin/bash
# r.sh FLAGS -- ARGS
cd ~/pc-sessions/speed/design; f=(); while [ "$1" != -- ]; do f+=("$1"); shift; done; shift
docker run --rm -e SHOW --cpus 1 --memory 1g -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O2 ${f[*]} -I../../include cmp1.cpp -o /tmp/c -ldl -lquadmath && /tmp/c ./today.so $*"
