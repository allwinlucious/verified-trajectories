run(){ n=$1; shift; s=$SECONDS; timeout ${LIM:-170} $S/chk.sh "$@" > $S/c-$n.log 2>&1; echo "$n exit $? $((SECONDS-s))s: $(grep -v '^$' $S/c-$n.log | tail -1 | cut -c1-260)"; }
