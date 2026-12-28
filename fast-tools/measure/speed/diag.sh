#!/bin/bash
# diag.sh CASES SEED: which clause refuses a joint's own fastest motion, by the codes of `alone_why`; the source is put back
cd ~/pc-sessions/speed/design; f=rattle/fast/src/group.rt; cp $f /tmp/group.keep; trap "cp /tmp/group.keep $f" EXIT
python3 build/d/diag.py; build/d/rt.sh 40 | grep -v ^note | tail -20; cp build/d/fast.so build/d/diag.so
build/d/rtgd.sh $1 $2 2>&1 | grep "^codes\|exact path\|error" | cut -c1-150
