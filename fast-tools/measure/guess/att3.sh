# att3.sh CRATE... : these attack crates alone, with their proofs
cd ~/pc-sessions/guess/work
sed "s#^for d in ../tests/attacks/\*/; do n=.*; ln#for d in ../tests/attacks/*/; do n=\$(basename \$d); ln#; s#libs+=(//attack_\$n:attack_\$n)#:#; s#\"\${libs\[@\]}\"#$(printf '//attack_%s ' "$@")#" $S/att2-in.sh | grep -v "test -k\|SHARED" > $S/att3-in.sh
docker cp $S/att3-in.sh guess-bazel:/tmp/att3-in.sh >/dev/null
BUILD_OPTIONS=--disk_cache=/disk-cache BAZEL="bazel --host_jvm_args=-Xmx2g" ~/pc-sessions/build-turn.sh docker exec -e OPTIONS -e BUILD_OPTIONS -e BAZEL guess-bazel bash /tmp/att3-in.sh > $S/att3.log 2>&1
grep -E "^LIBS" $S/att3.log; grep -E -A${N:-9} "^error" $S/att3.log | cut -c1-${W:-300} | head -${L:-70}
