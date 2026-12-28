# cen.sh LIB COUNT SEEDS OPT "KIND N jerk|none"... : the census, four at a time
L=$1 N=$2 S=$3 O=$4; shift 4; for a in "$@"; do set -- $a; for s in $S; do echo "$L $1 $2 $3 $N $s $O"; done; done | xargs -P4 -d '\n' -I{} sh -c 'timeout 300 ./census {} || echo TIMEOUT {}'
