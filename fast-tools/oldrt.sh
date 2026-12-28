#!/bin/bash
# oldrt.sh SRC-COPY VERSION...: builds old versions of the crate, then puts the source back
S=~/pc-sessions/speed/design/rattle/fast/src; K=$1; shift; cd ~/pc-sessions/speed/design/build/d
back(){ rsync -a --delete $K/ $S/; cp keepw/fast_now.so fast.so; }; trap back EXIT
for v in "$@"; do rsync -a --delete old/snap/$v/src/ $S/; if ./rt.sh 2 > old/$v.build 2>&1; then cp fast.so old/$v.so; echo "$v ok"; else echo "$v no build"; fi; done
