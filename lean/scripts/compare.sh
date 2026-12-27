#!/usr/bin/env bash
# Shows with `lake comparator` that Trajectories proves the statements of Promises.lean, about the definitions
# written there, with the three standard axioms, and that Lean's kernel and nanoda both accept the proofs. The
# theorems have to be those that promises.txt names. Run it after scripts/check_packages.sh: it compiles the project
# itself, in a sandbox. What this does and does not guarantee is in docs/lean-gates.md. scripts/test_compare.sh tests it.
set -euo pipefail
export LC_ALL=C
cd "$(dirname "$0")/.."

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
cp -R scripts/PromiseHelpers.lean Trajectories.lean Trajectories lakefile.toml lake-manifest.json lean-toolchain "$scratch"
mkdir "$scratch/.lake"
ln -s "$(realpath .lake/packages)" "$scratch/.lake/packages"
{ echo "import PromiseHelpers"; cat Promises.lean; } > "$scratch/Promises.lean"
printf '\n[[lean_lib]]\nname = "Promises"\nroots = ["Promises", "PromiseHelpers"]\n' >> "$scratch/lakefile.toml"
lean_dir=$PWD
cd "$scratch"

# Only the statements are compiled outside the sandbox, and before any proof.
lake build Promises
lake env lean --run "$lean_dir/scripts/PromiseNames.lean" "$lean_dir/promises.txt" > comparator.json
lake comparator || {
  cat >&2 <<'END'
::error::The library does not prove what lean/Promises.lean states. The first error above names the theorem or definition.
- Changed on purpose in lean/Trajectories: write it in lean/Promises.lean as it is there now. A theorem there may say
  more than before; if it says less, a promise becomes weaker, and that has to be decided first.
- Renamed or removed ("PANIC ... Constant ... not found in environment"): the same, and its line in lean/promises.txt.
- A name with "_proof_": lean/scripts/PromiseHelpers.lean says how such names arise.
- An axiom, a kernel or a build error: the proof has to be repaired, not lean/Promises.lean.
Then run it again, in lean/: docker compose run --rm comparator. More: docs/lean-gates.md.
END
  exit 1
}
echo "COMPARE_OK $(wc -l < "$lean_dir/promises.txt") theorems"
