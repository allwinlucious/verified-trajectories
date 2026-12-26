#!/usr/bin/env bash
# Checks that Bazel would prove every crate of rattle/, then builds and proves them:
#
#     .github/rattle_proofs.sh          # what CI runs
#     .github/rattle_proofs.sh check    # only the checks, without building (.github/test_rattle_proofs.sh)
#
# Run it from the folder that has rattle/. RATTLE_SOURCES is the pinned Rattle, by default build/rattle-src/rattle.
# RATTLE_DISK_CACHE names a folder where Bazel keeps what it built and proved, and takes it from when all inputs are the
# same (docs/trust.md); without it, everything that this checkout has not built yet is proved here. The checks below are
# the same: each verdict and each theorem has to be there. RATTLE_MEMORY is what the proofs may reserve together, in MB: a
# crate's theorem reserves 3520, so the usual 5000 proves one at a time.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
sources=$(cd "${RATTLE_SOURCES:-build/rattle-src/rattle}" && pwd)

# Each solver is a proved library and a text program over it (NAME_cli), brake too.
solvers=(brake durations fixed_duration_general fixed_duration_state moving_axes_general multi_axis position position_jerk position_jerk_directional position_jerk_general position_jerk_state queries recovery unlimited velocity velocity_state)
# ramps is shared by solvers; motion is the library over them, outside the start outside the limits over motion and recovery, controller the online loop over
# motion and brake, joint_modes several joints over motion, joint_loop their online loop; any_joints one list for the two solvers under durations; shared_motion the motion of a joint in a group over motion, group_motion all joints of a group over that and durations; ffi is the C
# interface of the library and the loops. late_durations is durations for joints that begin at different times, and outside_joints is joint_modes with starts outside the limits, over that and outside. determinism_and_steps is the pattern for spec/determinism-and-running-time.md: it is proved, and nothing of it is in the shared library.
libraries=(ramps:ramps motion:motion outside:outside outside_joints:outside_joints late_durations:late_durations controller:controller joint_modes:joint_modes joint_loop:joint_loop any_joints:any_joints shared_motion:shared_motion group_motion:group_motion ffi:motion_ffi determinism_and_steps:determinism_and_steps)
expected=$(printf '%s\n' "${solvers[@]}" "${libraries[@]%%:*}" | LC_ALL=C sort)
found=$(find rattle -mindepth 1 -maxdepth 1 -type d ! -name '.*' ! -name 'bazel-*' -printf '%f\n' | LC_ALL=C sort)
if [ "$found" != "$expected" ]; then
  echo "::error::rattle/ crate directories do not match the explicit list in rattle_proofs.sh" >&2
  diff <(printf '%s\n' "$expected") <(printf '%s\n' "$found") >&2 || true
  exit 1
fi

binaries=()
for crate in "${solvers[@]}"; do
  binaries+=("//$crate:${crate}_cli")
  libraries+=("$crate:$crate")
done
# A program that times this solver beside the general one.
binaries+=("//position_jerk_directional:position_jerk_directional_timing")
targets=("${binaries[@]}")
for library in "${libraries[@]}"; do targets+=("//$library"); done
# The shared library of include/motion.h and the two controller headers: a join of the proved crates, which checks no proof itself.
shared=//ffi:motion_shared

cd rattle
bazel=(bazel --ignore_all_rc_files --host_jvm_args=-Xmx3g)
deps=(--lockfile_mode=error --repository_cache="$HOME/.cache/rattle-downloads" --override_module=rattle="$sources")

# query includes manual targets, such as the NAME.tests library that each crate has beside it.
rules='kind("^(_binary|_library|_conditional_binary|_hosted_binary) rule$", //...)'
# A local rule can reuse the same action names, so check the defining module too.
found=$("${bazel[@]}" query "${deps[@]}" "$rules" --output=streamed_jsonproto --proto:rule_classes |
  python3 -c '
import json, sys
for line in sys.stdin:
    rule = json.loads(line)["rule"]
    print(rule["name"], rule["ruleClassKey"])
' | LC_ALL=C sort)
expected=$({
  printf '%s @@rattle+//bazel:rules.bzl%%_binary\n' "${binaries[@]}"
  printf '//%s @@rattle+//bazel:rules.bzl%%_library\n' "${libraries[@]}"
  printf '%s.tests @@rattle+//bazel:rules.bzl%%_library\n' "${targets[@]}"
  printf '%s @@rattle+//bazel:rules.bzl%%_hosted_binary\n' "$shared"
} | LC_ALL=C sort)
diff -u <(echo "$expected") <(echo "$found")

# query reads every branch of a select(), whichever this build would take.
loose=$("${bazel[@]}" query "${deps[@]}" \
  'attr(unproved, "\[.+\]", //...) + attr(axioms, "\[.+\]", //...) + attr(proves_on_build, 0, //...) + attr(proved, 0, //...)')
[ -z "$loose" ] || { echo "::error::unproved modules, axioms or proof-skipping targets in: $loose" >&2; exit 1; }

# The actions that this build would run, once every select() is resolved. If rattle.cquery calls fail(), cquery
# still exits with 0, but leaves the target out.
options=("${deps[@]}" --local_resources=memory="${RATTLE_MEMORY:-5000}")
# Bazel leaves what no later step reads in the cache, so ask for the verdicts and theorems that are checked below.
[ -z "${RATTLE_DISK_CACHE:-}" ] || options+=(--disk_cache="$RATTLE_DISK_CACHE"
  '--remote_download_regex=.*/bin/[a-z_]+/[a-z_]+\.(verdict|theorem)$')
expected=$(printf '%s\n' "${targets[@]}" | LC_ALL=C sort)
proved=$("${bazel[@]}" cquery "${options[@]}" "set(${targets[*]})" \
  --output=starlark --starlark:file="$here/rattle.cquery" | LC_ALL=C sort)
diff -u <(echo "$expected") <(echo "$proved")
if [ "${1:-}" = check ]; then
  echo "Every crate would be proved: ${targets[*]}"
  exit 0
fi

# Building a library checks its theorem.
"${bazel[@]}" build "${options[@]}" "${targets[@]}" "$shared"

for binary in "${binaries[@]}"; do
  path="bazel-bin/${binary#//}"
  path="${path/://}"
  test -s "$path.verdict" || { echo "::error::missing proof verdict: $path.verdict" >&2; exit 1; }
  test -x "$path" || { echo "::error::missing built binary: $path" >&2; exit 1; }
done
for library in "${libraries[@]}"; do
  theorem="bazel-bin/${library/://}.theorem"
  test -s "$theorem" || { echo "::error::missing theorem: $theorem" >&2; exit 1; }
done
echo "Built and proved: ${targets[*]}"
