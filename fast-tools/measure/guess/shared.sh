cd ~/pc-sessions/guess/work
~/pc-sessions/build-turn.sh docker exec guess-bazel bash -c 'cd /work/rattle && bazel --host_jvm_args=-Xmx2g build --disk_cache=/disk-cache --noshow_progress --ui_event_filters=-info //ffi:motion_shared //fast:fast_shared' 2>&1 | tail -4 | cut -c1-200
for f in ffi/motion_shared fast/fast_shared; do docker cp -L guess-bazel:/work/rattle/bazel-bin/$f $S/lib/ ; done
