#!/bin/bash
# census.sh LIB ONE GROUP SEED: all kinds; the requests of each kind for one joint and for groups
cd ~/pc-sessions/speed/design; for k in rest moving through target sampled ties grid tiny tinyrest limit wild kept; do for n in 1 2 7; do for j in jerk none; do
[ $k = target -a $j = none ] && continue; [ $k = kept -a $n != 1 ] && continue
c=$3; [ $n = 1 ] && c=$2; [ $n = 7 ] && c=$(($3/2)); echo "./census $1 $k $n $j $c $4 $5"; done; done; done > build/d/census.jobs
docker run --rm --cpus 3 --memory 3g -v $PWD/../..:/s -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'xargs -P 3 -d "\n" -I{} sh -c "{}" < census.jobs' | sort -k2,2 -k3,3n -k1,1
