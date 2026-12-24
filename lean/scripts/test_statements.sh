#!/usr/bin/env bash
# Shows that scripts/Statements.lean fails on a weakened theorem, a changed definition, a claim or record
# that is new or gone, a module that the other gates would not see, a build that is out of date and a changed
# project file, and not on a changed proof. The packages have to be built.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/planted.sh

# The module under test: the definition's body, the theorem's hypothesis, its proof and anything after it.
source_of() {
  cat > Trajectories/Planted.lean <<LEAN
import Mathlib.Tactic.Linarith
import Mathlib.Data.Real.Basic
namespace Trajectories.Planted
def limit (v : ℝ) : ℝ := $1
theorem within (v : ℝ) (h : $2) : v < limit v := $3
${4-}
end Trajectories.Planted
LEAN
}
plant() { source_of "$@"; build; }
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
if grep -qF "changed: theorem Trajectories.Planted.within" check.txt; then
  cat check.txt
  echo "::error::the theorem did not change" >&2
  exit 1
fi

plant '2 * v' '0 < v' "$proof" 'theorem more : True := trivial'
refuses check "not recorded: theorem Trajectories.Planted.more"
update
plant '2 * v' '0 < v' "$proof"
refuses check "recorded and gone: theorem Trajectories.Planted.more"
update
accepts "the record written anew"

# A claim that is written as a definition counts too.
plant '2 * v' '0 < v' "$proof" 'def claim : (0 : ℝ) < 1 := one_pos'
refuses check "not recorded: def Trajectories.Planted.claim"

source_of '2 * v' '1 < v' "$proof"
refuses check "not those of the sources"

plant '2 * v' '0 < v' "$proof"
echo "-- nothing imports this" > Trajectories/Unread.lean
refuses check "files that Trajectories.lean does not import"
rm Trajectories/Unread.lean

# A second library of the project holds a definition that no other gate would look at.
cp lakefile.toml saved
printf '\n[[lean_lib]]\nname = "Aside"\n' >> lakefile.toml
refuses check "changed: lakefile.toml"
echo 'def Aside.two : Nat := 2' > Aside.lean
printf 'import Aside\ntheorem Trajectories.Planted.within : Aside.two = 2 := rfl\n' > Trajectories/Planted.lean
build
refuses check "not of Trajectories, the toolchain or a package" "Aside"
