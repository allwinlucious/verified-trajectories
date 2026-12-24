#!/bin/bash
# Builds and proves the attacks on the published contracts: tests/attacks/run.sh [CRATE...]
# Each package holds wrong programs that meet the clauses published before they were found, and proofs that the
# clauses added since refuse their answers. All are linked into rattle/ only while they build, because CI lists the
# packages there. The packages with a rattle_test named "run" also show that the wrong answers are really given.
# BAZEL is the command to use, "bazel" if unset. OPTIONS holds the options for all its commands, and BUILD_OPTIONS
# those that only a build takes. No target may skip a proof.
set -euo pipefail
cd "$(dirname "$0")/../../rattle"
names=("$@"); [ $# -gt 0 ] || names=($(cd ../tests/attacks && ls -d */ | tr -d /))
links=() targets=() packages=() verb=build
trap 'for link in "${links[@]}"; do rm -f "$link"; done' EXIT
for name in "${names[@]}"; do
  [ -d "../tests/attacks/$name" ] || { echo "no attack is named $name" >&2; exit 2; }
done
# All are linked: the attacks on motion use those on the solvers.
for name in $(cd ../tests/attacks && ls -d */ | tr -d /); do
  # -L finds a link whose target is gone, which -e does not.
  if [ -e "attack_$name" ] || [ -L "attack_$name" ]; then echo "rattle/attack_$name exists already" >&2; exit 2; fi
  ln -s "../tests/attacks/$name" "attack_$name"
  links+=("attack_$name")
done
for name in "${names[@]}"; do
  targets+=("//attack_$name:attack_$name") packages+=("//attack_$name/...")
  if grep -q '^rattle_test(' "attack_$name/BUILD.bazel"; then targets+=("//attack_$name:run"); verb=test; fi
done
# The attributes that would let a package build without its proofs, as in .github/rattle_proofs.sh.
loose=$(${BAZEL:-bazel} query ${OPTIONS:-} "let all = set(${packages[*]}) in
  attr(unproved, \"\[.+\]\", \$all) + attr(axioms, \"\[.+\]\", \$all)
  + attr(proves_on_build, 0, \$all) + attr(proved, 0, \$all)")
[ -z "$loose" ] || { echo "unproved modules, axioms or proof-skipping targets in: $loose" >&2; exit 1; }
${BAZEL:-bazel} $verb ${OPTIONS:-} ${BUILD_OPTIONS:-} "${targets[@]}"
