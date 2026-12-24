#!/usr/bin/env bash
# Shows that scripts/replay.sh fails on a compiled proof that the kernel never accepted, and on a source that
# was not compiled. The packages have to be built already.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/planted.sh

cat > Trajectories/Planted.lean <<'LEAN'
theorem Trajectories.Planted.sound : 1 + 1 = 2 := rfl
LEAN
build
scripts/replay.sh > check.txt 2>&1 || { cat check.txt; echo "::error::replay.sh refused a sound module" >&2; exit 1; }
echo "accepted: a sound module"

# A "proof" of False by `True.intro`, put into the compiled file past the kernel, as a tampered or
# wrongly built file would be. The build passes, and `#print axioms` finds nothing.
cat > Trajectories/Planted.lean <<'LEAN'
import Lean.Elab.Command
open Lean Elab Command

run_cmd liftCoreM <| withOptions (fun o => o.setBool `debug.skipKernelTC true) <|
  addDecl <| .thmDecl
    { name := `Trajectories.Planted.tampered, levelParams := [], type := mkConst ``False, value := mkConst ``True.intro }

#print axioms Trajectories.Planted.tampered
LEAN
build
grep -qF "'Trajectories.Planted.tampered' does not depend on any axioms" build.txt ||
  { cat build.txt; echo "::error::the planted proof did not pass the axiom check" >&2; exit 1; }
refuses scripts/replay.sh "leanchecker found a problem in Trajectories.Planted" "Trajectories.Planted.tampered"

touch Trajectories/Uncompiled.lean
cat > Trajectories/Planted.lean <<'LEAN'
theorem Trajectories.Planted.sound : 1 + 1 = 2 := rfl
LEAN
build
refuses scripts/replay.sh "not replayed: Trajectories.Uncompiled"
