#!/bin/bash
# census2.sh LIB SEED: all kinds judged; a million of the common kinds for one, two and seven joints, 200000 of the others for groups
cd ~/pc-sessions/speed/design; for k in rest moving through target sampled ties grid tiny tinyrest limit wild kept; do for n in 1 2 7; do for j in jerk none; do
[ $k = target -a $j = none ] && continue; [ $k = kept -a $n != 1 ] && continue
c=1000000; if [ $n != 1 ]; then case $k in rest|moving|through|sampled) for p in 1 2 3 4; do echo "./census $1 $k $n $j 250000 $(($2+10*p)) verify"; done; continue;; esac; c=200000; fi
echo "./census $1 $k $n $j $c $2 verify"; done; done; done > build/d/census2.jobs
docker run --rm --cpus 3 --memory 3g -v $PWD/../..:/s -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'xargs -P 3 -d "\n" -I{} sh -c "{}" < census2.jobs'
