C="docker run --rm --cpus 1 --memory 1g -v $PWD/../..:/w -w /w/build/d verified-trajectories-rattle timeout 85 ./clause"
$C random 1 1 60000 2 >r11 & $C random 1 0 100000 2 >r10 & { $C random 7 1 1500 2 >r71; } & { $C random 7 0 7000 2 >r70; } & wait
