#!/bin/bash
# b.sh OUT.so : builds the crate of the checkout
cd /home/user/verified-trajectories/rattle; o=$(~/bin/bazel --host_jvm_args=-Xmx3g build --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/main --lockfile_mode=off --local_resources=memory=7000 //fast/any:any_shared 2>&1) || { echo "$o" | grep -A14 "^error\|ERROR" | head -${L:-60}; exit 1; }
cp -f bazel-bin/fast/any/any_shared $(cat /tmp/claude-0/s/609004310841/scratchpad/W)/$1
