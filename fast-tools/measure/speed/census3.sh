#!/bin/bash
# census3.sh LIB SEED: census2's kinds, half the counts for one joint in two seeds, and the starts outside the limits
cd ~/pc-sessions/speed/design; { for k in rest moving through target sampled ties grid tiny tinyrest limit wild kept out-v out-a out-both out-settled out-hair lowered; do for n in 1 2 7; do for j in jerk none; do
[ $j = none ] && case $k in target|out-a|out-settled) continue;; esac; [ $k = kept -a $n != 1 ] && continue
c=1000000; [ $n != 1 ] && c=200000; case $k in out-*|lowered) c=40000; [ $n = 7 ] && c=15000;; esac; p=$((c/250000)); if [ $p -gt 1 ]; then for i in $(seq $p); do echo "./census $1 $k $n $j 250000 $(($2+10*i)) verify"; done; else echo "./census $1 $k $n $j $c $2 verify"; fi; done; done; done; } > build/d/census3.jobs
docker run --rm --cpus 3 --memory 3g -v $PWD/../..:/s -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'xargs -P 3 -d "\n" -I{} sh -c "timeout 900 {} || echo TIMEOUT {}" < census3.jobs'
