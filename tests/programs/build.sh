#!/bin/bash
# Builds the test programs of this folder: tests/programs/build.sh
#
#   cycle_cost     what a call of the library costs: requests for memory, words tried, lengths, times
#                  (tests/checks/check_cycle_cost.py)
#   fast_any       the planner by itself, from any start: a shared library (tests/checks/check_fast_sided.py)
#
# They are kept out of rattle/, where every target has to be proved (.github/rattle_proofs.sh refuses any
# other): both are built with `proved = False`. They need the
# crates of rattle/ and its Bazel module, so this script links their folders into rattle/ for the time of the
# build and takes the links away again. What is built lands in build/.
#
# BAZEL is the command to use, "bazel" if unset; OPTIONS holds the options for all its commands and
# BUILD_OPTIONS those that only a build takes.
set -euo pipefail
cd "$(dirname "$0")/../.."
programs=(cycle_cost fast_any)
for name in "${programs[@]}"; do
  [ ! -e "rattle/$name" ] && [ ! -L "rattle/$name" ] || { echo "rattle/$name is in the way" >&2; exit 2; }
done
unlink_all() { for name in "${programs[@]}"; do rm -f "rattle/$name"; done; }
trap unlink_all EXIT
for name in "${programs[@]}"; do ln -s "../tests/programs/$name" "rattle/$name"; done
(cd rattle && ${BAZEL:-bazel} build ${OPTIONS:-} ${BUILD_OPTIONS:-} //cycle_cost:cycle_cost_cli //fast_any:fast_any_shared)
mkdir -p build
install -m 755 rattle/bazel-bin/cycle_cost/cycle_cost_cli rattle/bazel-bin/fast_any/fast_any_shared build/
echo "built build/cycle_cost_cli and build/fast_any_shared"
