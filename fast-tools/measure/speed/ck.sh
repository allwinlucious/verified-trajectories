#!/bin/bash
# ck.sh LIB COUNT [SEED]: the check's kinds with a jerk limit, in short
cd $(cat /tmp/claude-0/s/609004310841/scratchpad/W); python3 /home/user/verified-trajectories/tests/checks/check_fast.py $1 $2 ${3:-1} | grep "^[okFAIL]* *jerk limit" | sed 's/ with a known motion//;s/, up to/ up to/' | cut -c1-150
