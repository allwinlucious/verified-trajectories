#!/usr/bin/env bash
# Checks that Bazel would prove every crate of rattle/, then builds and proves them:
#
#     .github/rattle_proofs.sh          # what CI runs
#     .github/rattle_proofs.sh check    # only the checks, without building (.github/test_rattle_proofs.sh)
#
# Run it from the folder that has rattle/. RATTLE_SOURCES is the pinned Rattle, by default build/rattle-src/rattle.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
sources=$(cd "${RATTLE_SOURCES:-build/rattle-src/rattle}" && pwd)

# Each solver is a proved library and a text program over it (NAME_cli); brake is a program only.
solvers=(fixed_duration moving_axes multi_axis position position_jerk position_jerk_general position_jerk_state position_state scurve velocity velocity_state)
programs=(brake)
# ramps is shared by solvers; motion is the library over them; ffi is its C interface.
libraries=(ramps:ramps motion:motion ffi:motion_ffi)
# translated is a trial and not a shipped crate: velocity and position_jerk with a theorem taken from Lean, on two
# axioms (rattle/translated/README.md). Bazel is told below that its packages do not exist, so nothing here
# builds or packages it, and a shipped crate that used it would fail to load.
trials=(translated)
trial_packages=translated/logic,translated/ml,translated/realmodel,translated/velocity,translated/position_jerk
for package in ${trial_packages//,/ }; do
  test -f "rattle/$package/BUILD.bazel" || { echo "::error::no rattle/$package/BUILD.bazel: correct trial_packages" >&2; exit 1; }
done
listed=$(find "${trials[@]/#/rattle/}" -name BUILD.bazel -printf '%h\n' | sed 's|^rattle/||' | LC_ALL=C sort | paste -sd, -)
[ "$listed" = "$(echo "$trial_packages" | tr , '\n' | LC_ALL=C sort | paste -sd, -)" ] ||
  { echo "::error::trial packages are $listed, not $trial_packages" >&2; exit 1; }
expected=$(printf '%s\n' "${solvers[@]}" "${programs[@]}" "${libraries[@]%%:*}" "${trials[@]}" | LC_ALL=C sort)
found=$(find rattle -mindepth 1 -maxdepth 1 -type d ! -name '.*' ! -name 'bazel-*' -printf '%f\n' | LC_ALL=C sort)
if [ "$found" != "$expected" ]; then
  echo "::error::rattle/ crate directories do not match the explicit list in rattle_proofs.sh" >&2
  diff <(printf '%s\n' "$expected") <(printf '%s\n' "$found") >&2 || true
  exit 1
fi

binaries=()
for crate in "${programs[@]}"; do binaries+=("//$crate:$crate"); done
for crate in "${solvers[@]}"; do
  binaries+=("//$crate:${crate}_cli")
  libraries+=("$crate:$crate")
done
targets=("${binaries[@]}")
for library in "${libraries[@]}"; do targets+=("//$library"); done
# The shared library of include/motion.h: a join of the proved crates, which checks no proof itself.
shared=//ffi:motion_shared

cd rattle
bazel=(bazel --ignore_all_rc_files --host_jvm_args=-Xmx3g)
deps=(--lockfile_mode=error --repository_cache="$HOME/.cache/rattle-downloads" --override_module=rattle="$sources"
  --deleted_packages="$trial_packages")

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
options=("${deps[@]}" --local_resources=memory=5000)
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
