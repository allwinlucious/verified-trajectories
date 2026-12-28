#!/bin/bash
# cen.sh ARGS: one census in the container
cd ~/pc-sessions/speed/design; docker run --rm --cpus 1 -v $PWD/../..:/s -v $PWD:/w -w /w/build/d verified-trajectories-rattle ./census "$@"
