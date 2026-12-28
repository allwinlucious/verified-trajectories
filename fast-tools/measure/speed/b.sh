#!/bin/bash
# b.sh: builds fast.so, and says so if it does not
cd ~/pc-sessions/speed/design; build/d/rt.sh 60 > build/d/b.txt 2>&1; if grep -q "^error\|^ERROR" build/d/b.txt; then grep -A9 "^error" build/d/b.txt; rm -f build/d/fast.so; exit 1; fi
