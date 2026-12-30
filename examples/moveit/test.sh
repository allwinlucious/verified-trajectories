#!/usr/bin/env bash
# Builds this package against the archive of packaging/release.py and MoveIt 2.12.4, the binary packages for ROS 2 Jazzy in MoveIt's
# own image, and runs its tests. Downloads the image (1.5 GB) and MoveIt's test file.
#     examples/moveit/test.sh [folder of the archive, default build/release]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
release=$(cd "${1:-$here/../../build/release}" && pwd)
docker run --rm --platform linux/amd64 -v "$release:/release:ro" -v "$here:/ws/src/motion_moveit_adapter:ro" -w /ws \
    moveit/moveit2:jazzy-release@sha256:6c56cfe8e60b2966223290403dd2682e29b92bf3e4d61c13903d17b1ae8de750 bash -ec '
  source /opt/ros/jazzy/setup.bash
  tar -xzf /release/motion-0.1.0-linux-x86_64.tar.gz -C /opt
  colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=/opt/motion-0.1.0-linux-x86_64
  source install/setup.bash
  if ldd install/motion_moveit_adapter/lib/libmotion_moveit_adapter.so | grep "not found"; then exit 1; fi
  colcon test --event-handlers console_direct+ --return-code-on-test-failure
'
