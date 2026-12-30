#!/bin/bash
# times.sh LIB TRIAL...: each kind for one and seven joints, the least of 15 rounds over 500 requests, with both locks held
cd "$(dirname "$0")/../.."; lib=$1; shift
timeout 280 flock ~/pc-sessions/.build-turn/small.lock ~/pc-sessions/build-turn.sh docker run --rm --cpuset-cpus 5 --memory 2g -u "$(id -u):$(id -g)" -e TIMES=1 -e N -v "$PWD":/work -w /work speed-tools bash -c '
lib=$1; shift; uptime; for n in ${N:-1 7}; do for k in rest moving through onward tie ties "+both ends" "+again" "+sided" "+short" "-beside" "+faint" all; do for t in "$@"; do echo "$t $(build/judge/judge $lib build/judge/$t.so $n "$k" 10 3 | grep library.*us)"; done; done; done' _ "$lib" "$@"
