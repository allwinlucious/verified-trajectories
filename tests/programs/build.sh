#!/bin/bash
# Builds the test programs of this folder, or those that are named: tests/programs/build.sh [NAME ..]
#
#   cycle_cost     what a call of the library costs: requests for memory, words tried, lengths, times
#                  (tests/checks/check_cycle_cost.py)
#   quick_sample   samples and control cycles in floating point with a bound on the error, a shared library
#                  (tools/quick_speed.cpp)
#
# They are kept out of rattle/, where every target has to be proved (.github/rattle_proofs.sh refuses any
# other): they are built with `proved = False`, cycle_cost because its counting allocator has no proof. They need the
# crates of rattle/ and its Bazel module, so this script links their folders into rattle/ for the time of the
# build and takes the links away again. The programs land in build/.
#
# BAZEL is the command to use, "bazel" if unset; OPTIONS holds the options for all its commands and
# BUILD_OPTIONS those that only a build takes.
set -euo pipefail
cd "$(dirname "$0")/../.."
programs=(cycle_cost quick_sample)
[ $# -eq 0 ] || programs=("$@")
declare -A target=([cycle_cost]=cycle_cost_cli [quick_sample]=quick_shared)
for name in "${programs[@]}"; do
  [ ! -e "rattle/$name" ] && [ ! -L "rattle/$name" ] || { echo "rattle/$name is in the way" >&2; exit 2; }
done
unlink_all() { for name in "${programs[@]}"; do rm -f "rattle/$name"; done; }
trap unlink_all EXIT
for name in "${programs[@]}"; do ln -s "../tests/programs/$name" "rattle/$name"; done
(cd rattle && ${BAZEL:-bazel} build ${OPTIONS:-} ${BUILD_OPTIONS:-} $(for name in "${programs[@]}"; do echo "//$name:${target[$name]}"; done))
mkdir -p build
for name in "${programs[@]}"; do
  install -m 755 "rattle/bazel-bin/$name/${target[$name]}" "build/${target[$name]}"
  echo "built build/${target[$name]}"
done
