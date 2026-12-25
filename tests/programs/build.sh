#!/bin/bash
# Builds the test program of this folder: tests/programs/build.sh
#
#   cycle_cost     what a call of the library costs: requests for memory, words tried, lengths, times
#                  (tests/check_cycle_cost.py)
#
# It is kept out of rattle/, where every target has to be proved (.github/rattle_proofs.sh refuses any
# other): cycle_cost is built with `proved = False`, because its counting allocator has no proof. It needs the
# crates of rattle/ and its Bazel module, so this script links its folder into rattle/ for the time of the
# build and takes the link away again. The program lands in build/.
#
# BAZEL is the command to use, "bazel" if unset; OPTIONS holds the options for all its commands and
# BUILD_OPTIONS those that only a build takes, as in tests/pattern_refused.sh.
set -euo pipefail
cd "$(dirname "$0")/../.."
programs=(cycle_cost)
for name in "${programs[@]}"; do
  [ ! -e "rattle/$name" ] && [ ! -L "rattle/$name" ] || { echo "rattle/$name is in the way" >&2; exit 2; }
done
unlink_all() { for name in "${programs[@]}"; do rm -f "rattle/$name"; done; }
trap unlink_all EXIT
for name in "${programs[@]}"; do ln -s "../tests/programs/$name" "rattle/$name"; done
(cd rattle && ${BAZEL:-bazel} build ${OPTIONS:-} ${BUILD_OPTIONS:-} //cycle_cost:cycle_cost_cli)
mkdir -p build
install -m 755 rattle/bazel-bin/cycle_cost/cycle_cost_cli build/cycle_cost_cli
echo "built build/cycle_cost_cli"
