#!/bin/bash
# Builds and proves the attacks on the published contracts: tests/attacks/run.sh [CRATE...]
# Each package holds wrong programs that meet the clauses published before they were found, and proofs that the
# clauses added since refuse their answers. The tests of a package run its wrong programs. It is linked into rattle/ only while it builds, because CI lists the
# packages there. BAZEL names the command to use, "bazel" if unset.
set -uo pipefail
cd "$(dirname "$0")/../../rattle"
names=("$@"); [ $# -gt 0 ] || names=($(cd ../tests/attacks && ls -d */ | tr -d /))
links=() targets=() tests=()
trap 'rm -f "${links[@]}"' EXIT
# All are linked: the attacks on motion use those on the solvers.
for name in $(cd ../tests/attacks && ls -d */ | tr -d /); do
  [ -e "attack_$name" ] && { echo "rattle/attack_$name exists already" >&2; exit 2; }
  ln -s "../tests/attacks/$name" "attack_$name"
  links+=("attack_$name")
done
for name in "${names[@]}"; do
  targets+=("//attack_$name:attack_$name")
  grep -q rattle_test "attack_$name/BUILD.bazel" && tests+=("//attack_$name/...")
done
${BAZEL:-bazel} build "${targets[@]}" || exit
[ ${#tests[@]} -eq 0 ] || ${BAZEL:-bazel} test --test_output=errors "${tests[@]}"
