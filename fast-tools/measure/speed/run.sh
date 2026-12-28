#!/bin/bash
# run.sh LIB FILE < "KIND JOINTS jerk|none COUNT SEED" per line: judged, three at a time in one container
cd ~/pc-sessions/speed/design; sed "s|^|./census $1 |;s|$| verify|" > build/d/run.jobs
docker run --rm --cpus 3 --memory 3g -v $PWD/../..:/s -v $PWD:/w -w /w/build/d verified-trajectories-rattle bash -c 'xargs -P 3 -d "\n" -I{} sh -c "timeout ${T:-280} {} || echo TIMEOUT {}" < run.jobs' > $2 2>&1
