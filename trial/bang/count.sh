#!/bin/bash
# Instructions a call by callgrind:   trial/bang/count.sh LIB "WHO.." "JOINTS.." "KIND.."     DETAIL=1: by function of the library
cd "$(dirname "$0")/../.."
trial/bang/run.sh bash -c '
lib=$1; n=${CASES:-400}
one() { f=build/bang/cg.$1.$2.$3; valgrind --tool=callgrind --collect-atstart=no --callgrind-out-file=$f build/bang/compare $4 count $1 $2 $3 $5 1 2>&1 | grep Collected | awk -v n=$5 -v x="$1 $2 $3" "{printf \"%-24s %8.0f\n\", x, \$4 / n}"; }
export -f one
for w in $2; do for j in $3; do for k in $4; do [ $w = textbook ] && [ $j != 1 ] || echo $w $j $k $lib $n; done; done; done | xargs -P 3 -L 1 bash -c "one \$0 \$1 \$2 \$3 \$4" | sort' _ "$@"
