#!/bin/bash
# wrong.sh CASES KEEP VERSION...: three versions side by side
cd ~/pc-sessions/speed/design; N=$1 K=$2; shift 2
docker run --rm -e KINDS -e ONLY --cpus 3 --memory 3g -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c "
one(){ k=\$1; if [ \$((10#\$k)) -ge 40 ]; then h=\$PWD; i=.; f='-DGROUP -DPLAIN -DPLAINGROUP'; so=./old/\$k.so; else i=old/snap/\$k; so=; f=; [ -e \$i/group.hpp ] && f+=' -DGROUP'; [ -e \$i/plain.hpp ] && f+=' -DPLAIN' && grep -q plan_plain_group \$i/plain.hpp && f+=' -DPLAINGROUP'; fi
 (cd \$i && g++ -std=gnu++17 -O2 -w \$f -I. -I/w/include -x c++ - -o /tmp/w\$k -ldl -lquadmath < /w/build/d/wrong.cpp 2> /w/build/d/old/\$k.err) && /tmp/w\$k v\$k ${SEED:-1} $N $K \$so > old/\$k.wrong 2> old/\$k.sum || echo \"v\$k failed\"; }
export -f one; printf '%s\n' $* | xargs -P 3 -I{} bash -c 'one {}'; cat old/*.sum"
