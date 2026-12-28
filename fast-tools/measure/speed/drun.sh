# drun.sh LIB COUNT SEEDS... : parts .75 .5 for groups, four at a time
L=$1 N=$2; shift 2; for i in $@; do for p in .75 .5 .2; do echo "$L $N $i $p group"; done; done | ALL=1 xargs -P4 -d '\n' -I{} sh -c 'timeout 110 ./drawn {} > "dr.$(echo {}|tr -d " ./")" || echo TIMEOUT {}'
grep -h "^drawn" dr.* | awk '{a+=$6;r+=$8;l+=$10}END{print a,"asked",r,"refused",l,"longer"}'; cat dr.* | grep "^longer" > left.txt; mkdir -p old.$$; mv dr.* old.$$/
