#!/bin/bash
# trace.sh ROUNDED WORDS: the trace of each exact breach among the worst cases of build/judge/cases.gate.txt (false) or cases.gatep.txt (true) whose line has the words
cd "$(dirname "$0")/../.."; f=build/judge/cases.gate$([ "$1" = true ] && echo p).txt
trial/gate/reach.sh $f > /dev/null; grep -E "$2" build/judge/q3/in.txt > build/judge/q3/some.txt
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD":/work -w /work speed-tools bash -c "g++ -std=gnu++17 -O2 -mfma -DROUNDED=$1 -Itrial/gate trial/gate/trace.cpp -o build/judge/trace; while IFS='|' read a b; do echo \"\$a\"; echo \$b | build/judge/trace; done < build/judge/q3/some.txt"
