C="docker run --rm --cpus 1 --memory 1g -v $PWD/../..:/w -w /w/build/d verified-trajectories-rattle timeout 100 ./clause"
$C loop 1 1 110 1 >l11 & $C loop 1 0 150 1 >l10 & $C loop 7 1 2 3 >l71 & $C loop 7 0 9 1 >l70 & wait
