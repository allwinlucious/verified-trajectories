#!/usr/bin/env bash
# Shows that scripts/replay.sh fails on a compiled proof that the kernel never accepted (in Trajectories or in
# another module of the project), on a source that was not compiled, on a build that is out of date and on a
# project with no module to replay. The packages have to be built already.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/planted.sh

sound() {
  echo 'theorem Trajectories.Planted.sound : 1 + 1 = 2 := rfl' > Trajectories/Planted.lean
}

# A "proof" of False by `True.intro`, put into the compiled file past the kernel, as a tampered or
# wrongly built file would be. The build passes, and `#print axioms` finds nothing.
tampered() {
  cat <<LEAN
import Lean.Elab.Command
open Lean Elab Command

run_cmd
  liftCoreM <| withOptions (fun o => o.setBool \`debug.skipKernelTC true) <|
    addDecl <| .thmDecl
      { name := \`$1, levelParams := [], type := mkConst \`\`False, value := mkConst \`\`True.intro }

#print axioms $1
LEAN
}

sound
build
scripts/replay.sh > check.txt 2>&1 || { cat check.txt; echo "::error::replay.sh refused a sound module" >&2; exit 1; }
echo "accepted: a sound module"
refuses "scripts/replay.sh --fres" "usage:"

echo "-- edited after the build" >> Trajectories/Planted.lean
refuses scripts/replay.sh "not those of the sources"

tampered Trajectories.Planted.tampered > Trajectories/Planted.lean
build
grep -qF "'Trajectories.Planted.tampered' does not depend on any axioms" build.txt ||
  { cat build.txt; echo "::error::the planted proof did not pass the axiom check" >&2; exit 1; }
refuses scripts/replay.sh "leanchecker found a problem in Trajectories.Planted" "Trajectories.Planted.tampered"

sound
touch Trajectories/Uncompiled.lean
build
refuses scripts/replay.sh "refused by the kernel: Trajectories.Uncompiled"
rm Trajectories/Uncompiled.lean

# The same tampered proof in the root module, which leanchecker cannot be asked for by itself.
sound
build
{ echo "import Trajectories.Planted"; tampered Trajectories.tampered; } > root
# `import` lines come first in a file.
{ echo "import Trajectories.Planted"; grep '^import' root | tail -n +2; grep -v '^import' root; } > Trajectories.lean
build
refuses scripts/replay.sh "Trajectories.lean has declarations"
echo "import Trajectories.Planted" > Trajectories.lean

# A project with no module at all: a pass with 0 modules would hide a missing project.
rm -rf .lake/build Trajectories/*.lean
: > Trajectories.lean
build
refuses scripts/replay.sh "no modules to replay (count 0)"
echo "import Trajectories.Planted" > Trajectories.lean

# The same tampered proof in a second library of the project, which the kernel replay would take as it is.
printf '\n[[lean_lib]]\nname = "Aside"\n' >> lakefile.toml
tampered Aside.tampered > Aside.lean
printf 'import Aside\ntheorem Trajectories.Planted.sound : False := Aside.tampered\n' > Trajectories/Planted.lean
build
refuses scripts/replay.sh "compiled modules that are not replayed" "Aside.olean"
