#!/bin/bash
# ns a call, alone on one core:   trial/bang/time.sh PROGRAM LIB "JOINTS.." "KIND.."     PROGRAM: compare or compare_one. Says how busy the other processors were.
cd "$(dirname "$0")/../.."
busy() { awk '/^cpu / {print $2+$3+$4+$6+$7+$8, $5}' /proc/stat; }
trial/bang/run.sh true
read -r a b < <(busy)
CORE=${CORE:-6} trial/bang/run.sh bash -c 'for j in $3; do for k in $4; do build/bang/$1 $2 time $j $k 500 1; done; done' _ "$@"
read -r c d < <(busy)
awk -v x=$((c - a)) -v y=$((d - b)) -v n="$(nproc)" 'BEGIN {printf "busy processors in the meantime, this one included: %.1f of %d\n", n * x / (x + y), n}'
