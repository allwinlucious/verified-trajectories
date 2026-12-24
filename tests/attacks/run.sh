#!/bin/bash
# Builds and proves the attacks on the published contracts: tests/attacks/run.sh [CRATE...]
# Each package holds wrong programs that meet the clauses published before they were found, and proofs that the
# clauses added since refuse their answers. It is linked into rattle/ only while it builds, because CI lists the
# packages there. The packages with a rattle_test named "run" also show that the wrong answers are really given.
# BAZEL is the command to use, "bazel" if unset, and OPTIONS holds the options for its build.
set -uo pipefail
cd "$(dirname "$0")/../../rattle"
names=("$@"); [ $# -gt 0 ] || names=($(cd ../tests/attacks && ls -d */ | tr -d /))
links=() targets=() verb=build
trap 'rm -f "${links[@]}"' EXIT
for name in "${names[@]}"; do
  [ -e "attack_$name" ] && { echo "rattle/attack_$name exists already" >&2; exit 2; }
  ln -s "../tests/attacks/$name" "attack_$name"
  links+=("attack_$name") targets+=("//attack_$name:attack_$name")
  if grep -q '^rattle_test(' "attack_$name/BUILD.bazel"; then targets+=("//attack_$name:run"); verb=test; fi
done
${BAZEL:-bazel} $verb ${OPTIONS:-} "${targets[@]}"
