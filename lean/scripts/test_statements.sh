#!/usr/bin/env bash
# Shows that scripts/Statements.lean fails on a weakened theorem, a changed definition, a theorem or record
# that is new or gone, and a changed package file, and not on a changed proof. The packages have to be built.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/planted.sh

# The module under test: the definition's body, the theorem's hypothesis, its proof and anything after it.
plant() {
  cat > Trajectories/Planted.lean <<LEAN
import Mathlib.Tactic.Linarith
import Mathlib.Data.Real.Basic
namespace Trajectories.Planted
def limit (v : ℝ) : ℝ := $1
theorem within (v : ℝ) (h : $2) : v < limit v := $3
${4-}
end Trajectories.Planted
LEAN
  build
}
check() { lake env lean scripts/Statements.lean; }
update() { LEAN_STATEMENTS=update lake env lean scripts/Statements.lean > update.txt || { cat update.txt; exit 1; }; }
accepts() {
  check > check.txt 2>&1 || { cat check.txt; echo "::error::Statements.lean refused: $*" >&2; exit 1; }
  echo "accepted: $*"
}

proof='by unfold limit; linarith'
plant '2 * v' '0 < v' "$proof"
rm -f statements.txt
refuses check "not recorded: theorem Trajectories.Planted.within"
update
accepts "the record that it wrote"

plant '2 * v' '0 < v' 'by show v < 2 * v; linarith'
accepts "another proof of the same statement"

plant '2 * v' '1 < v' "$proof"
refuses check "changed: theorem Trajectories.Planted.within" "1 < v"

# The theorem reads as before: only what it speaks of has changed.
plant '3 * v' '0 < v' "$proof"
refuses check "changed: def Trajectories.Planted.limit"
if grep -qF "changed: theorem" check.txt; then echo "::error::the theorem did not change" >&2; exit 1; fi

plant '2 * v' '0 < v' "$proof" 'theorem more : True := trivial'
refuses check "not recorded: theorem Trajectories.Planted.more"
update
plant '2 * v' '0 < v' "$proof"
refuses check "recorded and gone: theorem Trajectories.Planted.more"
update
accepts "the record written anew"

# A package's compiled file with other bytes. Qq is copied, so that the shared packages stay as they are.
rm .lake/packages
mkdir .lake/packages
for p in "$lean_dir"/.lake/packages/*; do ln -s "$p" ".lake/packages/$(basename "$p")"; done
rm .lake/packages/Qq
cp -a "$lean_dir/.lake/packages/Qq" .lake/packages/Qq
accepts "the same bytes in another place"
printf '\0' >> .lake/packages/Qq/.lake/build/lib/lean/Qq/Macro.olean
refuses check "changed: imported package files"
