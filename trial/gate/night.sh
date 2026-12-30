#!/bin/bash
# night.sh FIRST_SEED: known.py without end from the frozen copy in build/night, six at a time. One line for each part in build/night/results.txt. `kill PID` stops it.
cd "$(dirname "$0")/../../build/night"
exec docker run --rm --init --name speed-night -e TINI_KILL_PROCESS_GROUP=1 --cpus 6 --memory 5g --cpu-shares 64 -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work speed-tools nice -n 19 bash -c '
part() {
    row=$1 seed=$2 kind=$3 n=$4 count=$5 so=gate; [ "$row" = positions ] && so=gatep
    out=$(ROW=$row timeout 1800 python3 trial/judge/known.py build/f_u4.so build/$so.so $count $seed "$kind" $n 2>&1) || out="stopped: $kind $n $out"
    echo "$out" | sed "s/^/$row $seed | /" >> results.txt  # one short write
}
export -f part
for ((seed = $1; ; seed++)); do for row in spec positions; do
    for n in 1 2 7; do for kind in "at a tie" "at the speed limit" restarted "tiny move" "restarted far away"; do printf "%s\0" $row $seed "$kind" $n 250; done; done
    for kind in "at the acceleration limit" "ending at the acceleration limit" "next to a jump" "in round phases"; do printf "%s\0" $row $seed "$kind" 1 250; done
done; done | xargs -0 -n 5 -P 6 bash -c "part \"\$@\"" _' _ "$1"
