#!/usr/bin/env bash
# Shows that scripts/compare.sh fails on a theorem of the library with one more hypothesis, on a renamed one, on another
# definition under the same theorem, on an axiom, on a `sorry`, on a proof that no kernel accepted, on a definition in
# Promises.lean that nothing compares, and on a theorem that is in only one of Promises.lean and promises.txt. The
# packages have to be built already.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/planted.sh

double='def double (n : Nat) : Nat := 2 * n'
even='theorem even (n : Nat) : double n % 2 = 0'
proof='by simp [double]'

promises() {
  printf '%s\n' 'namespace Trajectories.Planted' "$@" "$even := sorry" > Promises.lean
}

library() {
  printf '%s\n' 'import Lean.Elab.Command' 'namespace Trajectories.Planted' "$@" > Trajectories/Planted.lean
}

echo Trajectories.Planted.even > promises.txt
promises "$double"
library "$double" "$even := $proof"
scripts/compare.sh > check.txt 2>&1 || { cat check.txt; echo "::error::compare.sh refused a sound library" >&2; exit 1; }
grep -qF "nanoda kernel accepts the solution" check.txt
grep -qF "Lean default kernel accepts the solution" check.txt
echo "accepted: a sound library"

library "$double" "theorem even (n : Nat) (_ : 0 < n) : double n % 2 = 0 := $proof"
refuses scripts/compare.sh "theorem statement do not match: 'Trajectories.Planted.even'" "write it in lean/Promises.lean"

library "$double" "theorem renamed (n : Nat) : double n % 2 = 0 := $proof"
refuses scripts/compare.sh "Trajectories.Planted.even" "not found in environment" "its line in lean/promises.txt"

library 'def double (n : Nat) : Nat := 4 * n' "$even := by unfold double; omega"
refuses scripts/compare.sh "Const does not match" "'Trajectories.Planted.double'" "write it in lean/Promises.lean"

library "$double" 'axiom fact (n : Nat) : double n % 2 = 0' "$even := fact n"
refuses scripts/compare.sh "Illegal axiom detected: 'Trajectories.Planted.fact'"

library "$double" "$even := sorry"
refuses scripts/compare.sh "Illegal axiom detected: 'sorryAx'"

library "$double" 'open Lean Elab Command' "$(tr -d '\n' <<< 'run_cmd
  liftCoreM <| withOptions (·.setBool `debug.skipKernelTC true) <| addDecl <| .thmDecl {
  name := `Trajectories.Planted.lie, levelParams := [], type := mkConst ``False, value := mkConst ``True.intro }')" \
  "$even := lie.elim"
refuses scripts/compare.sh "nanoda kernel rejected the solution" "Lean default kernel rejected the solution"

library "$double" "$even := $proof"
promises "$double" 'def triple (n : Nat) : Nat := 3 * n'
refuses scripts/compare.sh "definitions that no theorem uses" "Trajectories.Planted.triple"

promises "$double" 'theorem zero : double 0 = 0 := sorry'
refuses scripts/compare.sh "unlisted theorems [Trajectories.Planted.zero]"

promises "$double"
echo Trajectories.Planted.zero >> promises.txt
refuses scripts/compare.sh "missing theorems [Trajectories.Planted.zero]"
