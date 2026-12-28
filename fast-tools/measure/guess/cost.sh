cd ~/pc-sessions/guess/work
~/pc-sessions/build-turn.sh --small docker exec -e BAZEL="bazel --host_jvm_args=-Xmx2g" -e BUILD_OPTIONS="--disk_cache=/disk-cache --noshow_progress --ui_event_filters=-info" guess-bazel bash /work/tests/programs/build.sh 2>&1 | tail -n 4
P(){ docker run --rm -i --cpus 1 -m 1200m -v $PWD:/work -w /work -e PYTHONDONTWRITEBYTECODE=1 verified-trajectories-rattle "$@"; }
P python3 tests/checks/check_cycle_cost.py cases > $S/cc.txt; P build/cycle_cost_cli < $S/cc.txt > $S/cr.txt
docker run --rm -v $PWD:/work -v $S:/w -w /work verified-trajectories-rattle python3 tests/checks/check_cycle_cost.py check /w/cc.txt /w/cr.txt 2>&1 | tail -n 5; echo "cost ${PIPESTATUS[0]}"
ls rattle | grep -c "attack\|cycle_cost"
