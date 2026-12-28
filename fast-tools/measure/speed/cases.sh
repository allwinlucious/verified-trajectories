#!/bin/bash
# cases.sh FILE [LIBRARY]: judges the wrong and the right answers of FILE with the check of LIBRARY (in build/d, by default ./fast.so, the last build); prints the cases with the right answers anew
f=$(realpath $1); lib=${2:-./fast.so}; cd ~/pc-sessions/speed/design; docker run --rm -i --cpus 1 -e FILE=1 -e LIB=$lib -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "g++ -std=gnu++17 -O1 -w -DGROUP -DPLAIN -DPLAINGROUP -I../../include wrong.cpp -o /tmp/w -ldl -lquadmath && /tmp/w x 1 1 1" < "$f"
